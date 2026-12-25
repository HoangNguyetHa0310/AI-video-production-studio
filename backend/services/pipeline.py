from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import json
import math
import subprocess
import uuid
import os
import tempfile
import re
from pathlib import Path
from typing import get_args

from backend.config import CHROME_BIN, FFMPEG_BIN, PROJECTS_DIR, ROOT_DIR, find_executable, get_settings
from backend.models import MotionGraphicSpec, Project, SceneContent, SceneTemplate, SeoMetadata, Shot, SubShot, VisualBeat
from backend.services.art_library import artwork_key, inspect_image, select_art, subject_query
from backend.services.beat_analyzer import align_shot_cuts_to_music, analyze_audio_beats
from backend.services.character_bible import (
    build_shot_character_prompt,
    compact_character_hint,
    ensure_project_characters,
)
from backend.services.line_story import default_voice, detect_language, direct_lines, render_beats, script_board
from backend.services.llm_director import build_storyboard_from_input, schedule_sub_shots, shorten_narration
from backend.services.speech_timing import event_times
from backend.services.voice_engine import align_recording
from backend.services.sfx_engine import build_master_soundtrack, pick_licensed_music_track, synthesize_sfx_for_shot
from backend.services.storyboard_table import read_table
from backend.services.race_table import apply_scores, read_scores
from backend.services.style_extractor import get_style_preset
from backend.services.prerender_qa import run_prerender_qa_and_heal
from backend.services.thumbnail_engine import generate_youtube_thumbnail
from backend.services.visual_engine import generate_visual_for_shot, limit_artwork_zoom, illustration_available
from backend.services.visual_review import apply_qa, graphic_error, render_graphic, review_project, run_vision_self_qa
from backend.services.voice_engine import export_srt_subtitles, get_spoken_narration, synthesize_voiceover_for_shot


def _project_language(project: Project) -> str:
    lang = (getattr(project, "language", "") or "").lower().split("-")[0]
    if lang:
        return lang
    return "vi" if (project.voice_id or "").lower().startswith(("vi-", "vieneu:")) else "en"


def _normalize_data_race_continuity(shots: list[Shot], language: str) -> None:
    """Ensure continuous lead-change counting, local keyframe timing, localized HUD labels, and intro/outro modes."""
    race_shots = [s for s in shots if s.shot_type == "motion_graphic" and s.motion_graphic.template == "star_trail_race" and s.motion_graphic.data_race]
    if not race_shots:
        return
    is_vi = language == "vi"
    running_changes = 0
    prev_leader = ""
    for i, shot in enumerate(race_shots):
        spec = shot.motion_graphic.data_race
        assert spec is not None
        if shot.review_status == "locked" and spec.keyframes:
            prev_leader, running_changes = spec.keyframes[-1].leader_id, spec.keyframes[-1].lead_changes
            continue
        if not spec.metric_label or spec.metric_label == "NO.1 · LEADERBOARD":
            spec.metric_label = "NO.1 · BẢNG XẾP HẠNG" if is_vi else "NO.1 · LEADERBOARD"
        if not spec.change_label or spec.change_label == "Lead changes":
            spec.change_label = "Đổi ngôi" if is_vi else "Lead changes"
        if i == 0 and spec.mode == "race":
            spec.mode = "intro"
        elif len(race_shots) >= 3 and i == len(race_shots) - 1 and spec.mode == "race":
            spec.mode = "outro"
        # The LLM times are immutable inputs. Only the resolved times drive audio and video.
        kfs = spec.keyframes
        if not kfs:
            continue
        for kf in kfs:
            if kf.source_sec is None:
                kf.source_sec = kf.at_sec
        kfs.sort(key=lambda k: k.source_sec)
        start, end = kfs[0].source_sec, kfs[-1].source_sec
        duration = shot.duration_sec
        span = duration * 0.88
        gap = min(0.35, span / len(kfs))
        names = {e.id: e.name.casefold() for e in spec.entities}
        previous = -gap
        for idx, kf in enumerate(kfs):
            if kf.scores:
                high = max(kf.scores.values())
                winners = sorted(key for key, value in kf.scores.items() if value == high)
                kf.leader_id = prev_leader if prev_leader in winners else winners[0]
            changed = bool(prev_leader and kf.leader_id and kf.leader_id != prev_leader)
            running_changes += int(changed)
            if kf.event_type in ("none", "overtake"):
                kf.event_type = "overtake" if changed else "none"
            kf.lead_changes = running_changes
            prev_leader = kf.leader_id or prev_leader
            if idx == 0:
                previous = kf.at_sec = 0.0
                continue
            fraction = ((kf.source_sec - start) / (end - start)
                        if end > start else idx / (len(kfs) - 1))
            ideal = fraction * span
            lower = previous + gap
            upper = duration * 0.94 - (len(kfs) - idx - 1) * gap
            tokens = {str(int(d)) for d in re.findall(r"\d{2,}", kf.date_label)}
            tokens.update(re.findall(r"[a-z0-9]{3,}", names.get(kf.leader_id, "")))
            candidates = []
            for word in shot.word_timestamps:
                value = re.sub(r"[^\w]", "", word.word.casefold())
                value = str(int(value)) if value.isdecimal() else value
                at = word.start_ms / 1000
                if value in tokens and lower <= at <= upper:
                    candidates.append(at)
            chosen = min(candidates, key=lambda x: abs(x - ideal), default=ideal)
            previous = kf.at_sec = round(min(upper, max(lower, chosen)), 3)


_SAVE_LOCK = asyncio.Lock()
_RENDER_LOCK = asyncio.Lock()

# Scene templates the renderer knows how to draw. Kept in sync with
# renderer/DocumentaryVideo.tsx; anything else falls back to a still image.
SCENE_TEMPLATES = get_args(SceneTemplate)


def _now_iso() -> str:
    return dt.datetime.now().isoformat(timespec="seconds")


def project_dir(project_id: str) -> Path:
    return PROJECTS_DIR / project_id


def save_project(project: Project) -> Project:
    pdir = project_dir(project.id)
    pdir.mkdir(parents=True, exist_ok=True)
    project.updated_at = _now_iso()
    # Atomic replace prevents a partially written project after a crash.
    payload = project.model_dump_json(indent=2)
    fd, tmp_name = tempfile.mkstemp(prefix="project.", suffix=".json", dir=pdir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_name, pdir / "project.json")
    finally:
        Path(tmp_name).unlink(missing_ok=True)
    return project


async def _save_project_async(project: Project) -> None:
    async with _SAVE_LOCK:
        save_project(project)


def _set_stage(project: Project, stage: str, message: str | None = None) -> None:
    project.pipeline_stage = stage
    project.stage_history.append({"stage": stage, "at": _now_iso()})
    if message:
        project.progress_message = message


def _local_asset(project: Project, url: str | None) -> Path | None:
    if not url:
        return None
    clean = url.split("?", 1)[0]
    name = Path(clean).name
    parent = "exports" if "/exports/" in clean else "assets"
    return project_dir(project.id) / parent / name


def load_project(project_id: str) -> Project:
    pfile = project_dir(project_id) / "project.json"
    if not pfile.exists():
        raise FileNotFoundError(f"Không tìm thấy project {project_id}")
    return Project.model_validate_json(pfile.read_text(encoding="utf-8"))


def list_all_projects() -> list[Project]:
    items: list[Project] = []
    if not PROJECTS_DIR.exists():
        return items
    for sub in PROJECTS_DIR.iterdir():
        pfile = sub / "project.json"
        if sub.is_dir() and pfile.exists():
            try:
                items.append(Project.model_validate_json(pfile.read_text(encoding="utf-8")))
            except Exception:
                continue
    items.sort(key=lambda x: x.created_at, reverse=True)
    return items


def create_project_record(
    raw_input: str,
    reference_brief: str = "",
    input_mode: str = "script",
    aspect_ratio: str = "16:9",
    language: str = "auto",
    voice_id: str = "auto",
    visual_style: str = "dark_historical_2d",
    visual_provider: str = "line_art",
    subtitles_enabled: bool = True,
    style_preset_id: str = "",
    target_duration_sec: int | None = None,
) -> Project:
    pid = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    now = _now_iso()
    language = (language or "auto").lower().split("-")[0]
    if language == "auto":
        language = detect_language(raw_input)
    if not voice_id or voice_id == "auto":
        voice_id = default_voice(language)
    style_snap = get_style_preset(style_preset_id)
    # If the user selected a learned template StylePreset, automatically honor its StyleDNA engine when default mode is used
    if style_snap and style_snap.style_dna:
        dna = style_snap.style_dna
        if style_snap.visual_mode == "data_race":
            visual_provider = "line_art"
        elif style_preset_id not in ("", "dark_documentary_2d", "clean_explainer_ui", "star_trail_race"):
            if dna.engine_family == "comic_rig_2d" and visual_provider in ("line_art", "bouzuu_comic"):
                visual_provider = "bouzuu_comic"
                visual_style = "bouzuu_comic_2d"
            elif dna.engine_family == "minimal_explainer" and visual_provider in ("line_art", "bouzuu_comic"):
                visual_provider = "line_art"
            elif dna.engine_family == "cinematic_2d" and illustration_available(get_settings()) and visual_provider == "auto":
                visual_style = dna.visual_style_key or visual_style

    proj = Project(
        id=pid,
        title="Dự án Video AI mới",
        input_mode=input_mode,  # type: ignore[arg-type]
        raw_input=raw_input,
        reference_brief=reference_brief,
        aspect_ratio=aspect_ratio,  # type: ignore[arg-type]
        language=(language or "en").lower().split("-")[0],
        voice_id=voice_id,
        visual_style=visual_style,
        style_preset_id=style_preset_id,
        style_snapshot=style_snap,
        target_duration_sec=target_duration_sec,
        visual_provider=visual_provider,  # type: ignore[arg-type]
        subtitles_enabled=subtitles_enabled,
        status="created",
        progress_percent=2,
        progress_message="Đã khởi tạo dự án...",
        created_at=now,
        updated_at=now,
    )
    return save_project(proj)


_BEAT_FRAMINGS = ["medium", "close", "medium", "extreme_close", "wide"]
_BEAT_INTERVAL_SEC = 6.2


def _auto_beats(shot_id: str, duration_sec: float) -> list[VisualBeat]:
    """Deterministic beat plan used when the director supplied none.

    A single illustration held for 30+ seconds is the main reason an export
    reads as a slideshow, so long shots always get an internal rhythm even if
    the storyboard step produced nothing.
    """
    span = duration_sec - 1.0
    if span < 5.0:
        return []
    count = min(6, max(2, int(round(span / _BEAT_INTERVAL_SEC))))
    h = int(hashlib.md5(shot_id.encode()).hexdigest()[:6], 16)
    beats: list[VisualBeat] = []
    for index in range(count):
        focus_x = 0.5 + (((h >> (index * 3)) % 17) - 8) * 0.012
        focus_y = 0.5 + (((h >> (index * 5 + 2)) % 13) - 6) * 0.010
        beats.append(
            VisualBeat(
                at_sec=round(span * (index + 1) / (count + 1), 2),
                framing=_BEAT_FRAMINGS[(index + h) % len(_BEAT_FRAMINGS)],  # type: ignore[arg-type]
                focus_x=round(focus_x, 3),
                focus_y=round(focus_y, 3),
                cut=index % 2 == 0,
                transition_sec=1.1,
            )
        )
    return beats


def _fit_beats_to_duration(shot: Shot) -> None:
    """Keeps beats inside the final shot length.

    The director writes `at_sec` before the voiceover exists, so the real
    duration can be several times longer. Rescaling preserves the planned order
    and spacing instead of leaving the tail of the shot frozen.
    """
    if shot.shot_type != "2d_cinematic" or shot.scene_template != "none":
        shot.beats = []
        return
    duration = shot.duration_sec
    usable = [beat for beat in shot.beats if beat.at_sec > 0.08 and math.isfinite(beat.at_sec)]
    if usable:
        latest = max(beat.at_sec for beat in usable)
        target = max(0.5, duration - 1.0)
        if latest < target * 0.6 or latest >= duration - 0.6:
            factor = target / latest
            usable = [
                beat.model_copy(update={"at_sec": round(beat.at_sec * factor, 2)})
                for beat in usable
            ]
    usable = [beat for beat in usable if 0.08 < beat.at_sec < duration - 0.6]
    if not usable:
        usable = _auto_beats(shot.shot_id, duration)
    shot.beats = sorted(usable, key=lambda beat: beat.at_sec)


def _clamp_unit(value: object, default: float = 0.5) -> float:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return round(min(0.88, max(0.12, number)), 3) if math.isfinite(number) else default


def _parse_beats(raw_beats: object) -> list[VisualBeat]:
    """Validates director-supplied beats; anything unusable is dropped."""
    if not isinstance(raw_beats, list):
        return []
    beats: list[VisualBeat] = []
    for raw in raw_beats:
        if not isinstance(raw, dict):
            continue
        try:
            at_sec = float(raw.get("at_sec") or 0)
        except (TypeError, ValueError):
            continue
        if not math.isfinite(at_sec) or at_sec <= 0:
            continue
        framing = raw.get("framing")
        if framing not in ("wide", "medium", "close", "extreme_close"):
            framing = "wide"
        try:
            transition = float(raw.get("transition_sec") or 0.9)
        except (TypeError, ValueError):
            transition = 0.9
        beats.append(
            VisualBeat(
                at_sec=round(min(600.0, at_sec), 2),
                framing=framing,  # type: ignore[arg-type]
                focus_x=_clamp_unit(raw.get("focus_x")),
                focus_y=_clamp_unit(raw.get("focus_y")),
                cut=str(raw.get("cut", True)).strip().lower() not in ("false", "0"),
                transition_sec=round(min(3.0, max(0.2, transition)), 2),
            )
        )
    return sorted(beats, key=lambda beat: beat.at_sec)


def _recompute_timeline_and_chapters(project: Project) -> None:
    cursor = 0.0
    chapters: list[str] = []
    for shot in project.shots:
        shot.start_sec = round(cursor, 2)
        shot.end_sec = round(cursor + shot.duration_sec, 2)
        mm = int(shot.start_sec) // 60
        ss = int(shot.start_sec) % 60
        snippet = " ".join(get_spoken_narration(shot, _project_language(project)).split()[:6]).rstrip(".,;:")
        chapters.append(f"{mm:02d}:{ss:02d} — Shot {shot.shot_id}: {snippet}...")
        cursor = shot.end_sec
    project.total_duration_sec = round(cursor, 2)
    project.seo.chapters = chapters


def _preserve_script_rows(parsed: dict, raw: str, language: str) -> None:
    """Only take verbatim text from an unambiguous, language-labelled six-column table."""
    source_language, table = read_table(raw)
    rows = {row[0]: row for row in table}
    for shot in parsed.get("shots") or []:
        if not isinstance(shot, dict):
            continue
        row = rows.get(shot.get("shot_id"))
        if not row:
            continue
        line = row[2].strip()
        if line.startswith('"') and line.endswith('"'):
            line = line[1:-1].strip()
        if source_language == language and line:
            shot["narration_" + language] = line
            if language == "vi":
                shot["narration_en"] = line
        if re.search(r"motion[ _]graphic|đồ họa chuyển động", row[3], re.I) and shot.get("shot_type") == "motion_graphic":
            graphic = shot.get("motion_graphic")
            if isinstance(graphic, dict) and graphic.get("template") in ("quote_card", "vintage_journal_quote"):
                quotes = re.findall(r"""(?<!\w)['"‘“](.+?)['"’”](?!\w)""", line)
                if len(quotes) == 1:
                    graphic["quote_text"] = quotes[0]


def validate_storyboard(parsed: dict, raw_input: str = "", input_mode: str = "script") -> None:
    shots = parsed.get("shots")
    if not isinstance(shots, list) or not shots:
        raise ValueError("Storyboard không có cảnh nào. Hãy thử lại hoặc kiểm tra kịch bản.")
    ids = []
    for index, shot in enumerate(shots, 1):
        if not isinstance(shot, dict):
            raise ValueError(f"Cảnh {index} không hợp lệ.")
        for field in ("shot_id", "narration_en", "visual_description_vi", "shot_type"):
            if not isinstance(shot.get(field), str) or not shot[field].strip():
                raise ValueError(f"Cảnh {index} thiếu {field}.")
        sid = shot["shot_id"].strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", sid):
            raise ValueError(f"Mã cảnh không hợp lệ: {sid}")
        if sid in ids:
            raise ValueError(f"Mã cảnh bị trùng: {sid}")
        ids.append(sid)
        kind = str(shot.get("shot_type") or "").strip().lower()
        if kind not in ("2d_cinematic", "motion_graphic"):
            kind = "motion_graphic" if any(k in kind for k in ("motion", "graphic", "chart", "radar", "journal")) else "2d_cinematic"
            shot["shot_type"] = kind
        if kind == "2d_cinematic" and not str(shot.get("art_prompt_en") or "").strip():
            shot["art_prompt_en"] = str(shot.get("visual_description_vi") or shot.get("narration_en") or "").strip()
        if kind == "motion_graphic":
            mg = shot.get("motion_graphic")
            try:
                spec = MotionGraphicSpec.model_validate(mg)
            except ValueError as exc:
                raise ValueError(f"Cảnh {sid} có dữ liệu đồ họa không hợp lệ: {exc}") from exc
            error = graphic_error(spec)
            if error:
                raise ValueError(f"Cảnh {sid} {error}.")
            for key in ("bg_color", "accent_color"):
                if mg.get(key) and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(mg[key])):
                    raise ValueError(f"Cảnh {sid} có màu {key} không hợp lệ.")
    # Only infer IDs from unambiguous Markdown table rows; free-form input varies widely.
    if input_mode == "script":
        rows = re.findall(r"(?m)^\s*\|\s*(?:\*\*)?([0-9]+\.[0-9]+)(?:\*\*)?\s*\|(.*)$", raw_input)
        source_ids = [sid for sid, _ in rows]
        if source_ids and source_ids != ids:
            raise ValueError("Mã hoặc thứ tự cảnh không khớp bảng kịch bản đầu vào.")
        for shot, (_, row) in zip(shots, rows):
            colors = {color.lower() for color in re.findall(r"#[0-9a-fA-F]{6}\b", row)}
            if colors and shot["shot_type"] == "motion_graphic":
                graphic = shot["motion_graphic"]
                actual = {str(graphic.get(k, "")).lower() for k in ("bg_color", "accent_color")}
                if not colors.issubset(actual):
                    raise ValueError(f"Cảnh {shot['shot_id']} chưa giữ đủ mã màu từ kịch bản.")


def _configure_illustrations(project: Project) -> None:
    project.visual_notice = ""
    if project.visual_provider in ("line_art", "bouzuu_comic"):
        return
    if project.visual_provider == "svg_2d":
        project.visual_notice = "Vector chỉ dùng phác thảo. Thay ảnh trước khi xuất."
    elif project.visual_provider in ("library", "archive"):
        project.visual_notice = "Dùng tư liệu sẵn có. Duyệt nội dung và nguồn ảnh trước khi xuất."
    elif project.visual_provider != "mflux" and not illustration_available(get_settings()):
        project.visual_notice = "Thiếu nguồn ảnh. Có thể chọn ảnh từ máy. Studio không tự chuyển sang vector."


def _preset(project: Project):
    if project.style_snapshot is None:
        project.style_snapshot = get_style_preset(project.style_preset_id)
    return project.style_snapshot


def _authored_subs(data: dict) -> list[SubShot]:
    # Accept creative direction, never accept URLs from model output.
    subs = []
    ids = set()
    for idx, item in enumerate(data.get("sub_shots") or []):
        if not isinstance(item, dict):
            raise ValueError(f"Cảnh {data['shot_id']} có cảnh con không hợp lệ.")
        sid = item.get("sub_shot_id") or f"{data['shot_id']}_{idx+1}"
        if sid in ids:
            raise ValueError(f"Mã cảnh con bị trùng {sid}")
        ids.add(sid)
        subs.append(SubShot(sub_shot_id=sid, art_prompt_en=item.get("art_prompt_en") or "",
                            visual_focus=item.get("visual_focus") or "",
                            camera_motion=item.get("camera_motion") or data.get("camera_motion") or "slow_zoom_in",
                            start_sec=item.get("start_sec", 0), end_sec=item.get("end_sec", 4)))
    return subs


async def step1_parse_storyboard(project_id: str) -> Project:
    project = load_project(project_id)
    effective_lang = _project_language(project)
    lang_label = "Tiếng Việt" if effective_lang == "vi" else "Tiếng Anh"
    project.status = "parsing"
    project.progress_percent = 8
    model = get_settings().llm_model
    project.progress_message = f"{model} đang phân tích phân cảnh ({lang_label})..."
    _set_stage(project, "parse", project.progress_message)
    save_project(project)

    preset_obj = _preset(project)
    table = read_scores(project.raw_input) if preset_obj and preset_obj.visual_mode == "data_race" else {}

    def parsing_progress(message: str) -> None:
        project.progress_message = f"{model} · {message}"
        batch = re.match(r"(?:Cảnh|Chọn chuyển động) (\d+)–\d+/(\d+)", message)
        if batch:
            project.progress_percent = 9 + int(10 * (int(batch[1]) - 1) / int(batch[2]))
        else:
            project.progress_percent = max(9, project.progress_percent)
        save_project(project)

    parsed = None
    if (project.visual_provider in ("line_art", "bouzuu_comic") and project.input_mode == "script"
            and (not preset_obj or preset_obj.visual_mode not in ("motion_graphic_ui", "data_race"))):
        parsed = script_board(project.raw_input, effective_lang)
    if parsed is None:
        parsed = await build_storyboard_from_input(
            progress=parsing_progress,
            raw_input=project.raw_input,
            input_mode=project.input_mode,
            visual_style=project.visual_style,
            reference_brief=project.reference_brief,
            target_duration_sec=project.target_duration_sec,
            style_preset=preset_obj.model_dump() if preset_obj else None,
            voice_id=project.voice_id,
            language=effective_lang,
        )
    if project.input_mode == "script":
        _preserve_script_rows(parsed, project.raw_input, effective_lang)
    validate_storyboard(parsed, project.raw_input, project.input_mode)

    project.continuity = str(parsed.get("continuity") or "")[:1200]
    if preset_obj and preset_obj.locked:
        required = {"data_race": "star_trail_race", "motion_graphic_ui": "explainer_card"}.get(preset_obj.visual_mode)
        for item in parsed["shots"]:
            if required and (item["shot_type"] != "motion_graphic" or
                             (item.get("motion_graphic") or {}).get("template") != required):
                raise ValueError(f"Cảnh {item['shot_id']} không khớp mẫu đã khóa {preset_obj.name}. "
                                 "Hãy chọn mẫu phù hợp hoặc thử lại bước kịch bản.")
    project.title = parsed.get("title") or "Untitled Documentary"
    project.subtitle_en = parsed.get("subtitle_en") or ""

    shots: list[Shot] = []
    for idx, sdata in enumerate(parsed.get("shots", []), start=1):
        shot_type = sdata["shot_type"]
        mg = (MotionGraphicSpec.model_validate(sdata["motion_graphic"])
              if shot_type == "motion_graphic" else MotionGraphicSpec())

        if preset_obj and mg.template == "explainer_card":
            if "bg_color" not in mg.model_fields_set:
                mg.bg_color = preset_obj.bg_color
            if "accent_color" not in mg.model_fields_set:
                mg.accent_color = preset_obj.accent_color

        cam = sdata.get("camera_motion", "slow_zoom_in")
        valid_cams = {
            "shake_push_in",
            "split_pan_down_up",
            "topdown_zoom_out",
            "closeup_pan",
            "birdseye_descend",
            "orbital_dissolve",
            "macro_tilt",
            "establishing_pan_right",
            "slow_zoom_in",
        }
        if cam not in valid_cams:
            cam = "slow_zoom_in"

        vfx = sdata.get("atmosphere_vfx", "none")
        valid_vfx = {"explosion_fire", "underwater_abyss", "dawn_glare", "ocean_sharks", "sunny_ocean", "dust_motes", "none"}
        if vfx not in valid_vfx:
            vfx = "none"

        scene_template = sdata.get("scene_template", "none")
        if scene_template not in SCENE_TEMPLATES or shot_type != "2d_cinematic":
            scene_template = "none"

        raw_content = sdata.get("scene_content") if scene_template != "none" else None
        # The director sometimes emits count=0 for templates that don't use it.
        # Network nodes come from labels, and street/coast layouts are procedural.
        if isinstance(raw_content, dict) and scene_template in ("parallax_city_walk", "cretaceous_coast", "signal_network"):
            raw_content = raw_content.copy()
            raw_content.pop("count", None)
        try:
            content = SceneContent.model_validate(raw_content or {})
        except ValueError as exc:
            raise ValueError(f"Cảnh {sdata['shot_id']} có tham số hoạt hình không hợp lệ: {exc}") from exc
        if scene_template == "signal_network" and (len(content.labels) < 2 or not all(t.strip() for t in content.labels)):
            raise ValueError(f"Cảnh {sdata['shot_id']} cần ít nhất hai nhãn mạng lưới.")
        shots.append(
            Shot(
                shot_id=str(sdata.get("shot_id") or f"1.{idx}"),
                timing_hint=str(sdata.get("timing_hint") or ""),
                narration_vi=str(sdata.get("narration_vi") or ""),
                narration_en=str(sdata.get("narration_en") or ""),
                visual_description_vi=str(sdata.get("visual_description_vi") or ""),
                shot_type=shot_type,  # type: ignore[arg-type]
                scene_template=scene_template,  # type: ignore[arg-type]
                character_ids=[str(c) for c in (sdata.get("character_ids") or []) if isinstance(c, str)],
                scene_content=content,
                art_prompt_en=str(sdata.get("art_prompt_en") or ""),
                atmosphere_vfx=vfx,  # type: ignore[arg-type]
                camera_motion=cam,  # type: ignore[arg-type]
                camera_description_vi=str(sdata.get("camera_description_vi") or ""),
                sfx_description_vi=str(sdata.get("sfx_description_vi") or ""),
                cut_phrases=[str(v) for v in (sdata.get("cut_phrases") or [])],
                image_queries=[subject_query(str(v)) for v in (sdata.get("image_queries") or [])],
                cue_phrases={v["tag"]: v["phrase"] for v in (sdata.get("sound_cues") or [])
                             if isinstance(v, dict) and isinstance(v.get("tag"), str)
                             and isinstance(v.get("phrase"), str)},
                sfx_tags=[str(t) for t in (sdata.get("sfx_tags") or [])],
                motion_graphic=mg,
                sub_shots=_authored_subs(sdata) if shot_type == "2d_cinematic" else [],
                beats=(
                    _parse_beats(sdata.get("beats"))
                    if shot_type == "2d_cinematic" and scene_template == "none" else []
                ),
            )
        )

    apply_scores([s.motion_graphic.data_race for s in shots if s.motion_graphic.data_race], table)
    seo_raw = parsed.get("seo") or {}
    project.seo = SeoMetadata(
        youtube_title=str(seo_raw.get("youtube_title") or project.title),
        youtube_description=str(seo_raw.get("youtube_description") or ""),
        tiktok_caption=str(seo_raw.get("tiktok_caption") or ""),
        facebook_caption=str(seo_raw.get("facebook_caption") or ""),
        hashtags=[str(h) for h in (seo_raw.get("hashtags") or [])],
    )
    project.shots = shots
    if project.visual_provider in ("line_art", "bouzuu_comic"):
        await direct_lines(project.shots, effective_lang, parsing_progress)
        if project.visual_provider == "bouzuu_comic":
            for s in project.shots:
                if s.scene_template == "line_art":
                    s.scene_template = "bouzuu_comic"
    ensure_project_characters(
        project,
        llm_characters=parsed.get("characters") if isinstance(parsed, dict) else None,
        force_rebuild=True,
    )
    _configure_illustrations(project)
    _recompute_timeline_and_chapters(project)
    project.status = "ready_to_generate"
    project.progress_percent = 20
    project.progress_message = f"Đã tách thành công {len(shots)} phân cảnh điện ảnh."
    return save_project(project)


def invalidate_outputs(project: Project) -> None:
    # Keep files on disk. Stale links must not be offered as the current edit.
    project.outputs.clear()
    project.quality_checks.clear()
    project.qa_events.clear()
    project.thumbnail_url = None
    project.status = "assets_ready" if all(s.status == "ready" for s in project.shots) else "ready_to_generate"
    project.pipeline_stage = "review"
    project.progress_message = "Đã sửa cảnh. Hãy cập nhật tài nguyên thiếu và xuất lại."


def _exists(project: Project, url: str | None) -> bool:
    path = _local_asset(project, url)
    return bool(path and path.is_file())


def _asset_url(project: Project, path: Path) -> str:
    return f"/media/{project.id}/assets/{path.name}"


async def _record(project: Project, shot: Shot) -> None:
    path = project_dir(project.id) / "assets" / f"shot_{shot.shot_id}_voice_{uuid.uuid4().hex[:8]}.mp3"
    duration, words = await synthesize_voiceover_for_shot(
        text=get_spoken_narration(shot, _project_language(project)),
        voice_id=project.voice_id, out_audio_path=path)
    rest = float(shot.asset_manifest.get("rest_sec", "0"))
    shot.duration_sec = round(max(1.2, duration + 0.70 + rest), 2)
    shot.voice_url = _asset_url(project, path)
    shot.word_timestamps = words
    shot.sfx_url = shot.preview_url = None


async def _align_existing(project: Project, shot: Shot) -> None:
    if shot.review_status == "locked" or not shot.voice_url:
        return
    if shot.word_timestamps and any(w.source != "estimated" for w in shot.word_timestamps):
        return
    path = _local_asset(project, shot.voice_url)
    if path and path.is_file():
        lang = _project_language(project)
        duration = shot.duration_sec - .70 - float(shot.asset_manifest.get("rest_sec", 0))
        shot.word_timestamps = await asyncio.to_thread(
            align_recording, path, get_spoken_narration(shot, lang), max(duration, .1), lang)


def _schedule(project: Project, shot: Shot) -> None:
    if shot.review_status == "locked":
        return
    if shot.scene_template in ("line_art", "bouzuu_comic"):
        return
    if shot.scene_template == "none":
        _fit_beats_to_duration(shot)
    preset = _preset(project)
    max_cut = min(8, preset.max_cut_sec if preset else 7.5)
    if shot.duration_sec <= max_cut and not shot.sub_shots and len(shot.image_queries) < 2:
        return
    old = {sub.sub_shot_id: sub for sub in shot.sub_shots}
    items = schedule_sub_shots(shot, min_cut_sec=preset.min_cut_sec if preset else 2, max_cut_sec=max_cut)
    shot.sub_shots = [old[i["sub_shot_id"]].model_copy(update=i)
                      if i["sub_shot_id"] in old else SubShot(**i) for i in items]


async def _make_sfx(project: Project, shot: Shot, index: int) -> None:
    spec = shot.motion_graphic.data_race if shot.motion_graphic.template == "star_trail_race" else None
    events = [k.model_dump() for k in spec.keyframes] if spec else []
    cues = event_times(shot)
    version = hashlib.sha256(json.dumps([shot.duration_sec, shot.sfx_tags, events, cues], sort_keys=True).encode()).hexdigest()[:16]
    if shot.asset_manifest.get("sound_version") == version and _exists(project, shot.sfx_url):
        return
    path = project_dir(project.id) / "assets" / f"shot_{shot.shot_id}_sfx_{version}.wav"
    await asyncio.to_thread(synthesize_sfx_for_shot, shot.sfx_tags, shot.duration_sec, path,
                            seed=index * 53 + 17, race_keyframes=events, cues=cues)
    shot.sfx_url = _asset_url(project, path)
    shot.asset_manifest.update(sound_version=version, sfx=shot.sfx_url)


async def _artwork(project: Project, shot: Shot, ratio: str, *, regenerate: bool = False) -> None:
    if shot.shot_type == "motion_graphic":
        shot.visual_source = f"remotion_{shot.motion_graphic.template}"
        return
    if project.visual_provider in ("line_art", "bouzuu_comic") and shot.scene_template == "none":
        await direct_lines([shot], _project_language(project), lambda _: None)
        if project.visual_provider == "bouzuu_comic" and shot.scene_template == "line_art":
            shot.scene_template = "bouzuu_comic"
    if shot.scene_template != "none":
        if not shot.image_url:
            shot.visual_source = f"remotion_{shot.scene_template}"
        return
    slug = ratio.replace(":", "x")
    assets = project_dir(project.id) / "assets"
    preset = _preset(project)
    provider = project.visual_provider
    settings = get_settings()
    model_info = [str(getattr(settings, name, "")) for name in
                  ("gemini_image_model", "openai_image_model", "llm_model", "llm_provider")]
    items = shot.sub_shots or [shot]
    old_url = shot.image_url
    used = set()
    warnings = []
    for idx, item in enumerate(items):
        # For free Pollinations Flux, generate 1 high-detail 2D comic artwork per shot and reuse across sub-shots
        # (different camera framing/zoom per sub-shot) to cut rate-limit load in half and keep scene continuity.
        if provider == "pollinations" and idx > 0 and items[0].image_url and _exists(project, items[0].image_url) and not regenerate:
            item.image_url = items[0].image_url
            item.visual_source = items[0].visual_source or "pollinations_flux"
            continue
        previous = item.image_url
        source = item.visual_source
        # Keep local overrides and locked art independent of AI model selection.
        if shot.review_status == "locked":
            if not _exists(project, previous):
                raise RuntimeError(f"Cảnh {shot.shot_id} đã khóa và thiếu ảnh.")
            continue
        selected = source == "upload" or shot.asset_manifest.get(f"selected_{idx}") == previous
        if selected and _exists(project, previous) and not regenerate:
            used.add(shot.asset_manifest.get(f"credit_{idx}", ""))
            continue
        query = shot.image_queries[idx] if idx < len(shot.image_queries) else ""
        if not query and shot.image_queries:
            query = shot.image_queries[-1]
        query = subject_query(query)
        prompt = (item.art_prompt_en or shot.art_prompt_en).strip()
        # Repeated or style-only directions cannot replace the authoritative row.
        repeated = sum(i.art_prompt_en == prompt for i in items) > 1
        if repeated or any(other is not shot and other.art_prompt_en == prompt for other in project.shots):
            prompt = f"{shot.visual_description_vi}. {query}. {item.camera_motion}. View {idx+1} of {len(items)}."
        elif query:
            prompt = f"Required subject and action: {query}. {prompt}"
        if not project.characters:
            ensure_project_characters(project)
        prompt = build_shot_character_prompt(project, shot, prompt)
        extra_style = preset.style_bible_suffix if preset else ""
        # Only append generic continuity if no structured Character Bible already locked this shot.
        suffix = " ".join(filter(None, ["" if shot.character_ids and project.characters else project.continuity, extra_style]))
        prompt = f"{prompt}. {suffix}" if suffix else prompt
        retrieval = provider in ("library", "archive")
        key = artwork_key(ratio, provider, [idx, query] if retrieval else
                          [idx, prompt, shot.visual_description_vi, model_info, project.visual_style, project.reference_brief])
        cached = shot.asset_manifest.get(key)
        credit_key = f"credit_{idx}"
        if not regenerate and _exists(project, cached):
            item.image_url = cached
            item.visual_source = shot.asset_manifest.get(key + "_source", "")
            if retrieval:
                shot.asset_manifest[credit_key] = shot.asset_manifest.get(key + "_credit", "")
                used.add(shot.asset_manifest[credit_key])
            continue
        nonce = uuid.uuid4().int % 2147483647
        dst = assets / f"shot_{shot.shot_id}_{idx}_{slug}_{nonce}.png"
        if retrieval:
            if regenerate:
                used.add(shot.asset_manifest.get(credit_key, ""))
            try:
                source, credit = await select_art(query, dst, ratio, provider == "archive", used)
            except (ValueError, RuntimeError) as exc:
                if regenerate:
                    raise
                # A missing picture must not lose speech, other images, or trigger paid fallback.
                warnings.append(f"Ảnh {idx+1} · {exc}")
                item.image_url = None
                item.visual_source = ""
                shot.asset_manifest.pop(credit_key, None)
                continue
            shot.asset_manifest[key + "_credit"] = shot.asset_manifest[credit_key] = credit
            shot.review_status = "review"
            used.add(credit)
        else:
            ref_images: list[tuple[str, bytes]] = []
            char_by_id = {c.id: c for c in project.characters}
            for cid in shot.character_ids[:2]:
                ch = char_by_id.get(cid)
                if ch and ch.reference_image_url:
                    ref_path = _local_asset(project, ch.reference_image_url)
                    if ref_path and ref_path.is_file():
                        try:
                            ref_images.append((ch.name, ref_path.read_bytes()))
                        except OSError:
                            pass
            cast_seed = int(hashlib.sha256(f"{project.id}:{'-'.join(shot.character_ids[:2])}".encode()).hexdigest()[:6], 16)
            _, source, warning = await generate_visual_for_shot(
                shot=shot,
                out_png=dst,
                aspect_ratio=ratio,
                visual_style=project.visual_style,
                visual_provider=provider,
                variation_nonce=nonce if regenerate else 0,
                prompt_override=prompt,
                reference_images=ref_images or None,
                character_hint=compact_character_hint(project, shot),
                consistency_seed=cast_seed,
            )
            shot.asset_manifest.pop(credit_key, None)
            if warning:
                warnings.append(warning)
            # Lock the first clean solo illustration of a character as its visual reference for subsequent shots.
            if (
                len(shot.character_ids) == 1
                and dst.is_file()
                and source
                and not source.endswith("_vector")
                and source != "procedural_svg"
            ):
                lead_char = char_by_id.get(shot.character_ids[0])
                if lead_char and not lead_char.reference_image_url:
                    lead_char.reference_image_url = _asset_url(project, dst)
        item.image_url, item.visual_source = _asset_url(project, dst), source
        shot.asset_manifest[key], shot.asset_manifest[key + "_source"] = item.image_url, source
    first_url, first_source = items[0].image_url, items[0].visual_source
    if first_url != old_url or regenerate:
        shot.hero_enabled = False
        shot.hero_video_url = shot.preview_url = None
        shot.visual_warning = ""
    shot.image_url, shot.visual_source = first_url, first_source
    if warnings or provider in ("library", "archive"):
        shot.visual_warning = " ".join(dict.fromkeys(warnings))
    shot.asset_manifest["image"] = first_url or ""


def check_artwork(project: Project) -> list[str]:
    """Review every source before rendering. Approvals cannot bypass invalid pixels."""
    blocked = []
    seen = {}
    for shot in project.shots:
        if shot.shot_type != "2d_cinematic" or shot.scene_template != "none":
            continue
        for item in shot.sub_shots or [shot]:
            label = getattr(item, "sub_shot_id", shot.shot_id)
            path = _local_asset(project, item.image_url)
            try:
                if not path:
                    raise ValueError("Thiếu ảnh.")
                fingerprint, warning = inspect_image(path)
                if item.visual_source.endswith("_vector") or item.visual_source == "procedural_svg":
                    raise ValueError("Hình phác thảo. Hãy thay ảnh trước khi xuất.")
                if fingerprint in seen:
                    warning = f"Ảnh trùng với {seen[fingerprint]}."
                seen[fingerprint] = label
                if item.visual_source in ("library", "openverse") and not warning:
                    warning = "Đối chiếu ảnh tư liệu và nguồn với lời bình."
                if warning and shot.review_status not in ("approved", "locked"):
                    raise ValueError(warning)
            except ValueError as exc:
                message = f"{label} · {exc}"
                if message not in shot.review_notes:
                    shot.review_notes.append(message)
                blocked.append(shot.shot_id)
    return list(dict.fromkeys(blocked))


async def _pause_for_art(project: Project) -> bool:
    blocked = await asyncio.to_thread(check_artwork, project)
    if not blocked:
        return False
    project.status = "needs_review"
    ids = ", ".join(blocked)
    project.quality_checks.update(artwork_ok=False, review_shots=ids, editorial_ok=False)
    _set_stage(project, "review", f"Dừng trước khi xuất. Kiểm tra ảnh cảnh {ids}.")
    save_project(project)
    return True


async def _subtitles(project: Project) -> None:
    path = project_dir(project.id) / "exports" / "subtitles_en.srt"
    await asyncio.to_thread(export_srt_subtitles, project.shots, path, project.aspect_ratio, _project_language(project))
    project.outputs["srt"] = f"/media/{project.id}/exports/{path.name}"


async def step2_generate_assets(project_id: str) -> Project:
    project = load_project(project_id)
    _configure_illustrations(project)
    assets = project_dir(project_id) / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    invalidate_outputs(project)
    project.status = "generating_assets"
    project.progress_percent = 24
    _set_stage(project, "voice", "Đang thu lời bình và đo thời lượng...")
    save_project(project)
    sem = asyncio.Semaphore(get_settings().asset_concurrency)
    active = [(i, s) for i, s in enumerate(project.shots) if s.review_status != "locked"]

    async def process(index: int, shot: Shot, voice: bool):
        async with sem:
            try:
                if voice:
                    shot.status = "generating"
                    shot.error_message = ""
                    shot.generation_attempt += 1
                    if not _exists(project, shot.voice_url):
                        await _record(project, shot)
                    else:
                        await _align_existing(project, shot)
                else:
                    _schedule(project, shot)
                    await _make_sfx(project, shot, index)
                    await _artwork(project, shot, project.aspect_ratio)
                    shot.asset_manifest["voice"] = shot.voice_url or ""
                    shot.asset_manifest.pop("pending", None)
                    if (shot.shot_type == "2d_cinematic" and shot.scene_template == "none"
                            and any(not item.image_url for item in shot.sub_shots or [shot])):
                        shot.status = "draft"
                        shot.asset_manifest["pending"] = "1"
                    else:
                        shot.status = "ready"
                    if shot.review_status != "approved":
                        shot.review_status = "review"
                    done = sum(s.status == "ready" for _, s in active)
                    project.progress_percent = 40 + int(26 * done / max(1, len(active)))
                    project.progress_message = f"Đã dựng tài nguyên {done}/{len(active)} cảnh."
            except Exception as exc:
                shot.status = "error"
                shot.error_message = str(exc)
            await _save_project_async(project)

    for voice in (True, False):
        if not voice:
            _recompute_timeline_and_chapters(project)
            target = project.target_duration_sec
            fresh_idea = (project.input_mode == "idea" and not project.duration_adjusted and
                          all(s.review_status == "draft" for s in project.shots))
            if target and fresh_idea and project.total_duration_sec < target * .9:
                # Leave breathing room after a phrase. Cap the hold even if a brief is far too short.
                missing = target - project.total_duration_sec
                for _, shot in active:
                    rest = round(min(.55, .08 * shot.duration_sec, missing / len(active)), 2)
                    shot.asset_manifest["rest_sec"] = str(rest)
                    shot.duration_sec = round(shot.duration_sec + rest, 2)
                project.duration_adjusted = True
                _recompute_timeline_and_chapters(project)
            if target and fresh_idea and project.total_duration_sec > target * 1.10:
                project.duration_adjusted = True
                save_project(project)
                lang = _project_language(project)
                revised = await shorten_narration(project.shots, lang, target / project.total_duration_sec)
                for _, shot in active:
                    if shot.shot_id in revised:
                        shot.narration_en, shot.narration_vi = revised[shot.shot_id]
                        shot.voice_url = None
                        shot.line_beats.clear()
                save_project(project)
                await asyncio.gather(*(process(i, s, True) for i, s in active if not s.voice_url))
                _recompute_timeline_and_chapters(project)
            _normalize_data_race_continuity(project.shots, _project_language(project))
            if project.visual_provider in ("line_art", "bouzuu_comic"):
                missing = [s for _, s in active if s.scene_template in ("line_art", "bouzuu_comic") and not s.line_beats]
                if missing:
                    await direct_lines(missing, _project_language(project), lambda _: None)
                    if project.visual_provider == "bouzuu_comic":
                        for s in missing:
                            if s.scene_template == "line_art":
                                s.scene_template = "bouzuu_comic"
            ensure_project_characters(project)
            _set_stage(project, "visual", f"Giọng và khoảng nghỉ dài {project.total_duration_sec:.1f}s. Đang tạo hình và SFX.")
            project.progress_percent = 40
            save_project(project)
        if not any(s.status == "error" for _, s in active) or voice:
            await asyncio.gather(*(process(i, s, voice) for i, s in active))
        # Auto-retry transient image/network failures (up to 3 rounds) so the user never has to click Retry manually.
        for retry_round in range(1, 4):
            failed_pairs = [(i, s) for i, s in active if s.status == "error"]
            if not failed_pairs:
                break
            project.progress_message = f"Tự động thử lại {len(failed_pairs)} cảnh còn thiếu (lượt {retry_round}/3)..."
            save_project(project)
            await asyncio.sleep(8)
            for _, s in failed_pairs:
                s.status = "generating"
                s.error_message = ""
            await asyncio.gather(*(process(i, s, voice) for i, s in failed_pairs))
        failures = [s for _, s in active if s.status == "error"]
        if failures:
            project.status = "error"
            project.pipeline_stage = "assets_failed"
            project.progress_message = f"Lỗi cảnh {failures[0].shot_id}: {failures[0].error_message}"
            return save_project(project)

    await _subtitles(project)
    # Shift-Left Pre-Render Storyboard Preview + Auto-Heal BEFORE pause/export
    try:
        await run_prerender_qa_and_heal(project, composition_props, _artwork)
    except Exception:
        pass
    project.quality_checks.update(review_project(project, assets, project.aspect_ratio))
    if await _pause_for_art(project):
        return project
    project.status = "assets_ready"
    _set_stage(project, "review", "Đã tạo tài nguyên. Bạn có thể xem thử hoặc xuất video.")
    project.progress_percent = 68
    return save_project(project)


def inspect_render(path: Path, ratio: str, duration: float, srt: Path, subtitles: bool) -> dict[str, str | bool]:
    checks: dict[str, str | bool] = {
        "file_ok": path.is_file() and path.stat().st_size > 0,
        "subtitles_ok": not subtitles or (srt.is_file() and srt.stat().st_size > 0),
        "video_ok": False, "audio_ok": False, "dimensions_ok": False, "duration_ok": False,
    }
    try:
        probe = subprocess.run(
            [find_executable("ffprobe", "/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height", "-of", "json", str(path)],
            check=True, capture_output=True, text=True, timeout=30,
        )
        data = json.loads(probe.stdout)
        streams = data.get("streams", [])
        video = next((s for s in streams if s.get("codec_type") == "video"), None)
        checks["video_ok"] = video is not None
        checks["audio_ok"] = any(s.get("codec_type") == "audio" for s in streams)
        checks["dimensions_ok"] = bool(video and (video.get("width"), video.get("height")) == ((1080, 1920) if ratio == "9:16" else (1920, 1080)))
        actual = float(data["format"]["duration"])
        checks["duration_ok"] = abs(actual - duration) < 1.5
        checks["rendered_duration_sec"] = f"{actual:.3f}"
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        checks["ffprobe_error"] = str(exc)
    return checks


def composition_props(project: Project, single: Shot | None = None) -> dict:
    """Shared contract for stills, interactive previews and full exports."""
    # Backfill locked character profiles for legacy projects without mutating locked shots.
    if not project.characters or any(not s.character_ids for s in project.shots):
        ensure_project_characters(project)
    assets_dir = project_dir(project.id) / "assets"
    preset = _preset(project)
    remotion_shots = []
    for shot in ([single] if single else project.shots):
        illustrated = shot.shot_type == "2d_cinematic" and shot.scene_template == "none"
        rel_asset = None
        limit_zoom = False
        hero_path = None
        if illustrated and shot.image_url:
            img_name = Path(shot.image_url.split("?", 1)[0]).name
            limit_zoom = limit_artwork_zoom(assets_dir / img_name, shot.visual_source)
            rel_asset = f"{project.id}/assets/{img_name}"
            clip = (assets_dir / img_name).with_suffix(".hero.mp4")
            if shot.hero_enabled and shot.hero_video_url and clip.name == Path(shot.hero_video_url).name and clip.is_file():
                hero_path = f"{project.id}/assets/{clip.name}"
        effective_lang = _project_language(project)
        remotion_shots.append(
            {
                "shot_id": shot.shot_id,
                "timing_hint": shot.timing_hint,
                "narration_vi": shot.narration_vi,
                "narration_en": get_spoken_narration(shot, effective_lang),
                "visual_description_vi": shot.visual_description_vi,
                "shot_type": shot.shot_type,
                "scene_template": shot.scene_template,
                "character_ids": list(shot.character_ids),
                "line_beats": render_beats(shot, effective_lang),
                "scene_content": shot.scene_content.model_dump(),
                "art_prompt_en": shot.art_prompt_en,
                "atmosphere_vfx": shot.atmosphere_vfx,
                "camera_motion": shot.camera_motion,
                "duration_sec": shot.duration_sec,
                "voice_url": shot.voice_url,
                "sfx_url": shot.sfx_url,
                "start_sec": 0 if single else shot.start_sec,
                "end_sec": shot.duration_sec if single else shot.end_sec,
                "asset_rel_path": rel_asset,
                "hero_rel_path": hero_path,
                "event_times": event_times(shot),
                "word_timestamps": [w.model_dump() for w in shot.word_timestamps],
                "motion_graphic": render_graphic(project, shot).model_dump(),
                "limit_zoom": limit_zoom,
                "beats": [beat.model_dump() for beat in shot.beats] if illustrated else [],
                "sub_shots": [
                    {
                        **sub.model_dump(),
                        "asset_rel_path": (
                            f"{project.id}/assets/{Path(sub.image_url.split('?', 1)[0]).name}"
                            if sub.image_url
                            else rel_asset
                        ),
                    }
                    for sub in shot.sub_shots
                ],
            }
        )

    return {
        "projectId": project.id,
        "title": project.title,
        "subtitle_en": project.subtitle_en,
        "aspectRatio": project.aspect_ratio,
        "subtitlesEnabled": project.subtitles_enabled,
        "totalDurationSec": single.duration_sec if single else project.total_duration_sec,
        "style": (
            {
                **preset.model_dump(include={"font_family", "bg_color", "text_color", "accent_color"}),
                "style_dna": preset.style_dna.model_dump() if preset.style_dna else None,
            }
            if preset
            else None
        ),
        "characters": [c.model_dump() for c in project.characters],
        "shots": remotion_shots,
    }


def _line_previews(project: Project, movie: Path) -> None:
    """Timeline thumbnails are actual frames. They are never inputs to the animation."""
    for shot in project.shots:
        if shot.scene_template not in ("line_art", "bouzuu_comic"):
            continue
        thumb = project_dir(project.id) / "assets" / f"line_{shot.shot_id}.jpg"
        try:
            subprocess.run([FFMPEG_BIN, "-y", "-ss", str(shot.start_sec + shot.duration_sec * .45),
                            "-i", str(movie), "-frames:v", "1", "-vf", "scale=480:-2",
                            "-q:v", "3", str(thumb)], check=True, capture_output=True, timeout=8)
            if thumb.is_file():
                shot.preview_url = _asset_url(project, thumb) + f"?v={thumb.stat().st_mtime_ns}"
        except (OSError, subprocess.SubprocessError):
            shot.preview_url = None


def _render_frames(cmd: list[str], project: Project) -> None:
    # The noninteractive Remotion CLI emits one line per frame. Save only percent changes.
    log_tail = ""
    with subprocess.Popen(cmd, cwd=str(ROOT_DIR), stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, errors="replace") as proc:
        for line in proc.stdout:
            log_tail = (log_tail + line)[-1200:]
            match = re.search(r"Rendered (\d+)/(\d+)", line)
            if not match:
                continue
            done, total = map(int, match.groups())
            percent = 80 + int(14 * done / max(1, total))
            if project.progress_percent < percent <= 94:
                project.progress_percent = percent
                project.progress_message = f"Đã dựng {done}/{total} khung hình ({project.aspect_ratio})."
                save_project(project)
    if proc.returncode:
        raise RuntimeError(f"Remotion render thất bại:\n{log_tail}")


async def _step3_render_video_unlocked(
    project_id: str,
    aspect_ratio: str | None = None,
    subtitles_enabled: bool | None = None,
) -> Project:
    project = load_project(project_id)
    _configure_illustrations(project)
    target_ratio = aspect_ratio or project.aspect_ratio
    subs_on = project.subtitles_enabled if subtitles_enabled is None else subtitles_enabled

    pdir = project_dir(project_id)
    assets_dir = pdir / "assets"
    exports_dir = pdir / "exports"
    work_dir = pdir / "work"
    exports_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    project.status = "rendering"
    project.progress_percent = 72
    project.progress_message = f"Đang hòa âm Master Soundtrack (-14 LUFS + Audio Ducking) cho bản {target_ratio}..."
    _set_stage(project, "render", project.progress_message)
    save_project(project)

    project.aspect_ratio = target_ratio
    project.subtitles_enabled = subs_on
    _normalize_data_race_continuity(project.shots, _project_language(project))
    for idx, shot in enumerate(project.shots):
        if shot.scene_template in ("line_art", "bouzuu_comic") and not shot.line_beats:
            raise ValueError(f"Cảnh {shot.shot_id} thiếu chuyển động. Hãy tiếp tục sản xuất trước khi xuất.")
        if shot.asset_manifest.get("pending"):
            raise ValueError(f"Cảnh {shot.shot_id} chưa cập nhật. Hãy tiếp tục sản xuất trước khi xuất.")
        if shot.review_status != "locked":
            await _align_existing(project, shot)
            # Export is read-only with respect to imagery. Never spend quota or change
            # the reviewed selection because a legacy cache key or ratio changed.
            if shot.sub_shots and shot.shot_type == "2d_cinematic" and shot.scene_template == "none":
                original = shot.sub_shots
                _schedule(project, shot)
                if len(shot.sub_shots) != len(original):
                    shot.sub_shots = original
            await _make_sfx(project, shot, idx)

    _recompute_timeline_and_chapters(project)

    # Older projects may predate both camera beats and punctuation-aware SRT.
    for shot in project.shots:
        if (shot.shot_type == "2d_cinematic" and shot.scene_template == "none"
                and shot.review_status != "locked"):
            _fit_beats_to_duration(shot)
    if any(shot.word_timestamps for shot in project.shots):
        await asyncio.to_thread(export_srt_subtitles, project.shots, exports_dir / "subtitles_en.srt", target_ratio, _project_language(project))
        project.outputs["srt"] = f"/media/{project.id}/exports/subtitles_en.srt"
    project.quality_checks = review_project(project, assets_dir, target_ratio)
    save_project(project)

    if await _pause_for_art(project):
        return project

    # 1. Build Master Audio Track (VO + Foley SFX + Dark Documentary Score + Audio Ducking)
    shot_timings = []
    for shot in project.shots:
        vo_file = assets_dir / Path(shot.voice_url).name if shot.voice_url else None
        sfx_file = assets_dir / Path(shot.sfx_url).name if shot.sfx_url else None
        shot_timings.append(
            {
                "start_sec": shot.start_sec,
                "duration_sec": shot.duration_sec,
                "voice_path": vo_file,
                "sfx_path": sfx_file,
            }
        )

    master_wav = work_dir / "master_soundtrack.wav"
    preset = _preset(project)
    music_mood = preset.music_mood if preset else "dark_documentary"
    licensed_track = pick_licensed_music_track(music_mood)
    project.quality_checks["music_track"] = licensed_track.name if licensed_track else "Nhạc tổng hợp dự phòng"
    if licensed_track:
        credits = licensed_track.parent / "credits.txt"
        prefix = f"[{licensed_track.name}] "
        if credits.is_file():
            project.quality_checks["music_credit"] = next((
                line[len(prefix):] for line in credits.read_text(encoding="utf-8", errors="replace").splitlines()
                if line.startswith(prefix)), "")
        try:
            beat_info = await asyncio.to_thread(analyze_audio_beats, licensed_track)
            snapped = align_shot_cuts_to_music(project.shots, beat_info.get("beats_sec") or [])
            project.quality_checks["music_track"] = licensed_track.name
            project.quality_checks["music_bpm"] = str(beat_info.get("bpm") or 0)
            project.quality_checks["beats_snapped"] = str(snapped)
            project.quality_checks["beat_engine"] = str(beat_info.get("engine") or "scipy_onset")
        except Exception:
            pass

    await asyncio.to_thread(
        build_master_soundtrack,
        shot_timings,
        project.total_duration_sec,
        work_dir,
        master_wav,
        music_mood,
    )

    project.progress_percent = 80
    project.progress_message = f"Đang render khung hình chuyển động Remotion 1080p ({target_ratio})..."
    save_project(project)

    # 2. Build Remotion JSON Props
    props_payload = composition_props(project)
    props_file = work_dir / f"remotion_props_{target_ratio.replace(':', 'x')}.json"
    props_file.write_text(json.dumps(props_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    ratio_slug = target_ratio.replace(":", "x")
    silent_mp4 = work_dir / f"silent_{ratio_slug}.mp4"
    final_mp4 = exports_dir / f"video_{ratio_slug}.mp4"

    # 3. Run Remotion Renderer
    remotion_bin = ROOT_DIR / "node_modules" / ".bin" / "remotion"
    entry_ts = ROOT_DIR / "renderer" / "index.ts"
    cfg_ts = ROOT_DIR / "remotion.config.ts"

    def _run_remotion() -> None:
        cmd = [
            str(remotion_bin),
            "render",
            str(entry_ts),
            "Documentary16x9",
            str(silent_mp4),
            f"--props={props_file}",
            f"--config={cfg_ts}",
            f"--browser-executable={CHROME_BIN}",
            f"--concurrency={get_settings().remotion_concurrency}",
            "--muted",
        ]
        if any(shot.scene_template == "cretaceous_coast" for shot in project.shots):
            cmd.append("--gl=swangle")
        if project.visual_provider in ("line_art", "bouzuu_comic") and all(
            s.scene_template != "none" or s.shot_type == "motion_graphic" for s in project.shots
        ):
            # These scenes contain no staticFile references. Avoid copying older projects into Chrome.
            with tempfile.TemporaryDirectory() as empty:
                _render_frames([*cmd, f"--public-dir={empty}"], project)
        else:
            _render_frames(cmd, project)

    await asyncio.to_thread(_run_remotion)

    project.progress_percent = 95
    project.progress_message = "Đang ghép Master Audio AAC 192kbps và đóng gói MP4 hoàn chỉnh..."
    save_project(project)

    # 4. Mux Video + Master Soundtrack via FFmpeg
    def _mux_final() -> None:
        subprocess.run(
            [
                FFMPEG_BIN,
                "-y",
                "-i",
                str(silent_mp4),
                "-i",
                str(master_wav),
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                "-movflags",
                "+faststart",
                "-shortest",
                str(final_mp4),
            ],
            check=True,
            capture_output=True,
        )

    await asyncio.to_thread(_mux_final)

    project.quality_checks.update(inspect_render(final_mp4, target_ratio, project.total_duration_sec, exports_dir / "subtitles_en.srt", subs_on))

    if project.visual_provider in ("line_art", "bouzuu_comic"):
        await asyncio.to_thread(_line_previews, project, final_mp4)

    # 5. Automated Render Self-QA + Gemini Vision QA (contact sheet)
    try:
        qa_sheet = exports_dir / f"qa_contact_sheet_{ratio_slug}.jpg"
        vqa = await run_vision_self_qa(final_mp4, qa_sheet, project=project)
        if qa_sheet.exists():
            project.outputs["qa_contact_sheet"] = f"/media/{project.id}/exports/{qa_sheet.name}"
        apply_qa(project, vqa)
    except Exception as exc:
        apply_qa(project, {"issues": [f"Lỗi kiểm tra bản xuất ({type(exc).__name__})"]})

    try:
        await asyncio.to_thread(make_thumbnail, project, final_mp4)
    except (OSError, ValueError, subprocess.SubprocessError):
        project.quality_checks["thumbnail_ok"] = False

    ts_bust = int(dt.datetime.now().timestamp())
    project.outputs[target_ratio] = f"/media/{project.id}/exports/{final_mp4.name}?v={ts_bust}"
    passed = all(value for key, value in project.quality_checks.items() if key.endswith("_ok"))
    project.status = "needs_review" if not passed else "completed"
    message = "Video đã xuất; cần kiểm tra chất lượng hoặc ảnh dự phòng." if project.status == "needs_review" else f"Hoàn tất! Video {target_ratio} ({project.total_duration_sec:.1f}s) đã sẵn sàng phát & tải về."
    if project.quality_checks.get("review_shots"):
        message = f"Đã xuất video. Kiểm tra cảnh {project.quality_checks['review_shots']} trong bảng phân cảnh."
    _set_stage(project, project.status, message)
    project.progress_percent = 100
    project.progress_message = message
    return save_project(project)


def make_thumbnail(project: Project, video: Path | None = None) -> None:
    folder = project_dir(project.id)
    if video is None:
        video = _local_asset(project, project.outputs.get(project.aspect_ratio))
    source = next((_local_asset(project, s.image_url) for s in project.shots if _exists(project, s.image_url)), None)
    preset = _preset(project)
    out = folder / "exports" / "thumbnail_1280x720.jpg"
    with tempfile.TemporaryDirectory() as tmp:
        if video and video.is_file():
            frame = Path(tmp) / "frame.jpg"
            selected = next((s for s in project.shots if s.review_status in ("locked", "approved")), None)
            moment = selected.start_sec + selected.duration_sec / 2 if selected else project.total_duration_sec * 0.35
            subprocess.run([FFMPEG_BIN, "-v", "error", "-ss", str(moment), "-i", str(video),
                            "-frames:v", "1", "-vf", "scale=1280:720:force_original_aspect_ratio=decrease,"
                            "pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0x081B29", str(frame)],
                           check=True, capture_output=True, timeout=35)
            source = frame
        generate_youtube_thumbnail(project.seo.youtube_title or project.title, out, source,
                                   preset.bg_color if preset else "#081B29", preset.accent_color if preset else "#C93B2B")
    project.thumbnail_url = f"/media/{project.id}/exports/{out.name}"
    project.outputs["thumbnail"] = project.thumbnail_url
    project.quality_checks["thumbnail_ok"] = True


async def step3_render_video(
    project_id: str,
    aspect_ratio: str | None = None,
    subtitles_enabled: bool | None = None,
) -> Project:
    """Serialize expensive browser/FFmpeg renders within this process."""
    if _RENDER_LOCK.locked():
        queued = load_project(project_id)
        queued.status = "rendering"
        _set_stage(queued, "render", "Đang chờ lượt xuất. Studio sẽ tự tiếp tục khi máy dựng xong video trước.")
        save_project(queued)
    async with _RENDER_LOCK:
        return await _step3_render_video_unlocked(
            project_id=project_id,
            aspect_ratio=aspect_ratio,
            subtitles_enabled=subtitles_enabled,
        )


async def run_full_production_pipeline(project_id: str) -> Project:
    try:
        project = load_project(project_id)
        # Resume from the last durable checkpoint instead of rebuilding work.
        if not project.shots or (
            project.pipeline_stage in ("created", "parse", "parse_failed")
            and project.status not in ("assets_ready", "completed")
        ):
            project = await step1_parse_storyboard(project_id)
        if project.status not in ("assets_ready", "completed") or any(
            shot.status != "ready" and shot.review_status != "locked" for shot in project.shots
        ):
            project = await step2_generate_assets(project_id)
        if project.status == "needs_review":
            return project
        if project.status not in ("assets_ready", "completed"):
            raise RuntimeError(project.progress_message or "Asset generation did not complete")
        if project.status != "completed":
            project = await step3_render_video(project_id)
        return project
    except Exception as exc:
        proj = load_project(project_id)
        proj.status = "error"
        proj.progress_message = f"Lỗi xử lý: {exc}"
        return save_project(proj)


async def regenerate_shot_asset(
    project_id: str,
    shot_id: str,
    target: str = "visual",
) -> Project:
    project = load_project(project_id)
    _configure_illustrations(project)
    pdir = project_dir(project_id)
    assets_dir = pdir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)

    shot = next((s for s in project.shots if s.shot_id == shot_id), None)
    if not shot:
        raise ValueError(f"Không tìm thấy cảnh {shot_id}")
    if shot.review_status == "locked":
        raise ValueError(f"Cảnh {shot_id} đã khóa và không thể tự động tạo lại.")

    if target not in ("visual", "audio", "all"):
        raise ValueError("Loại tài nguyên không hợp lệ.")
    invalidate_outputs(project)
    shot.preview_url = None
    if shot.scene_template in ("line_art", "bouzuu_comic"):
        target_tpl = shot.scene_template
        await direct_lines([shot], _project_language(project), lambda _: None)
        if target_tpl == "bouzuu_comic" and shot.scene_template == "line_art":
            shot.scene_template = "bouzuu_comic"
        ensure_project_characters(project)
        shot.sfx_url = None
    if target in ("audio", "all"):
        await _record(project, shot)
        _schedule(project, shot)
        _recompute_timeline_and_chapters(project)
        _normalize_data_race_continuity(project.shots, _project_language(project))
        await _make_sfx(project, shot, project.shots.index(shot))
        shot.asset_manifest["voice"] = shot.voice_url
    if shot.scene_template in ("line_art", "bouzuu_comic") and target == "visual":
        await _make_sfx(project, shot, project.shots.index(shot))
    if target in ("visual", "all"):
        await _artwork(project, shot, project.aspect_ratio, regenerate=True)
    elif shot.image_url and any(not sub.image_url for sub in shot.sub_shots):
        await _artwork(project, shot, project.aspect_ratio)
    needs_image = shot.shot_type == "2d_cinematic" and shot.scene_template == "none"
    ready = shot.voice_url and shot.sfx_url and (not needs_image or shot.image_url)
    shot.status = "ready" if ready else "draft"
    if ready:
        shot.asset_manifest.pop("pending", None)
    else:
        shot.asset_manifest["pending"] = "1"
    if all(s.voice_url for s in project.shots):
        await _subtitles(project)
    shot.review_status = "review"
    shot.generation_attempt += 1
    project.quality_checks = review_project(project, assets_dir, project.aspect_ratio)
    if all(s.status == "ready" for s in project.shots):
        project.status = "assets_ready"
    return save_project(project)


async def render_shot_still_preview(
    project_id: str,
    shot_id: str,
    frame_ratio: float = 0.5,
) -> dict[str, str]:
    """Render a fast single-frame preview PNG of one shot via `remotion still`."""
    project = load_project(project_id)
    shot = next((s for s in project.shots if s.shot_id == shot_id), None)
    if not shot:
        raise ValueError(f"Không tìm thấy cảnh {shot_id}")

    pdir = project_dir(project_id)
    assets_dir = pdir / "assets"
    work_dir = pdir / "work"
    assets_dir.mkdir(parents=True, exist_ok=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    props_payload = composition_props(project, shot)
    slug = shot.shot_id.replace(".", "_").replace(" ", "_")
    props_file = work_dir / f"still_props_{slug}.json"
    props_file.write_text(json.dumps(props_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    out_png = assets_dir / f"still_{slug}.png"
    fps = 30
    target_frame = max(0, min(int(shot.duration_sec * fps) - 1, int(shot.duration_sec * fps * max(0.05, min(0.95, frame_ratio)))))
    remotion_bin = ROOT_DIR / "node_modules" / ".bin" / "remotion"
    entry_ts = ROOT_DIR / "renderer" / "index.ts"
    cfg_ts = ROOT_DIR / "remotion.config.ts"

    def _run_still() -> None:
        cmd = [
            str(remotion_bin),
            "still",
            str(entry_ts),
            "Documentary16x9",
            str(out_png),
            f"--frame={target_frame}",
            f"--props={props_file}",
            f"--config={cfg_ts}",
            f"--browser-executable={CHROME_BIN}",
        ]
        if shot.scene_template == "cretaceous_coast":
            cmd.append("--gl=swangle")
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True, timeout=90)
        if proc.returncode != 0 or not out_png.exists():
            raise RuntimeError(f"Remotion still thất bại:\n{proc.stderr[-500:]}\n{proc.stdout[-300:]}")

    async with _RENDER_LOCK:
        await asyncio.to_thread(_run_still)

    ts_bust = int(dt.datetime.now().timestamp())
    preview_url = f"/media/{project.id}/assets/{out_png.name}?v={ts_bust}"
    shot.preview_url = preview_url
    save_project(project)
    return {"shot_id": shot.shot_id, "preview_url": preview_url, "frame": str(target_frame)}
