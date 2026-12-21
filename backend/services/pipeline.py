from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import json
import math
import shutil
import subprocess
import uuid
import os
import tempfile
import re
from pathlib import Path
from typing import get_args

from backend.config import CHROME_BIN, FFMPEG_BIN, PROJECTS_DIR, ROOT_DIR, find_executable, get_settings
from backend.models import MotionGraphicSpec, Project, SceneContent, SceneTemplate, SeoMetadata, Shot, SubShot, VisualBeat
from backend.services.beat_analyzer import align_shot_cuts_to_music, analyze_audio_beats
from backend.services.llm_director import build_storyboard_from_input, schedule_sub_shots
from backend.services.sfx_engine import build_master_soundtrack, pick_licensed_music_track, synthesize_sfx_for_shot
from backend.services.style_extractor import get_style_preset
from backend.services.visual_engine import generate_visual_for_shot, limit_artwork_zoom
from backend.services.visual_review import graphic_error, render_graphic, review_project, run_vision_self_qa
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
        if not spec.metric_label or spec.metric_label == "NO.1 · LEADERBOARD":
            spec.metric_label = "NO.1 · BẢNG XẾP HẠNG" if is_vi else "NO.1 · LEADERBOARD"
        if not spec.change_label or spec.change_label == "Lead changes":
            spec.change_label = "Đổi ngôi" if is_vi else "Lead changes"
        if i == 0 and spec.mode == "race":
            spec.mode = "intro"
        elif len(race_shots) >= 3 and i == len(race_shots) - 1 and spec.mode == "race":
            spec.mode = "outro"
        # Remap global LLM keyframe timestamps (e.g. 15.0..21.5s) onto LOCAL [0, shot_dur * 0.88]
        # so keyframes always sync smoothly to the spoken shot instead of freezing on kf[0].
        kfs = spec.keyframes
        if len(kfs) >= 2 and shot.duration_sec > 1.5:
            times = [float(kf.at_sec) for kf in kfs]
            min_t, max_t = min(times), max(times)
            target_span = max(1.0, float(shot.duration_sec) * 0.88)
            if min_t > 0.5 or max_t > shot.duration_sec or (max_t - min_t) < target_span * 0.5:
                src_span = max(0.001, max_t - min_t)
                for idx_kf, kf in enumerate(kfs):
                    if max_t > min_t:
                        kf.at_sec = round(((float(kf.at_sec) - min_t) / src_span) * target_span, 2)
                    else:
                        kf.at_sec = round((idx_kf / max(1, len(kfs) - 1)) * target_span, 2)
            # Snap overtake / milestone keyframes to actual spoken word_timestamps when available
            if shot.word_timestamps:
                entity_names = {e.id: e.name.lower() for e in spec.entities}
                last_snapped = 0.0
                for idx_kf, kf in enumerate(kfs):
                    if idx_kf == 0:
                        last_snapped = float(kf.at_sec)
                        continue
                    # Extract key tokens from date_label (e.g. "27.03.2025" -> "27", "2025") and leader name
                    date_nums = [str(int(d)) for d in re.findall(r"\d+", kf.date_label or "") if len(d) >= 2]
                    leader_tokens = [
                        tok for tok in re.findall(r"[a-z0-9]+", entity_names.get(kf.leader_id, ""))
                        if len(tok) >= 3
                    ]
                    match_tokens = set(date_nums + leader_tokens)
                    if not match_tokens:
                        continue
                    for wt in shot.word_timestamps:
                        w_norm = re.sub(r"[^\w]+", "", wt.word.lower())
                        w_num = str(int(w_norm)) if w_norm.isdecimal() else w_norm
                        if w_num in match_tokens and wt.start >= last_snapped + 0.35:
                            snapped = min(float(shot.duration_sec) * 0.92, max(last_snapped + 0.4, float(wt.start) - 0.15))
                            kf.at_sec = round(snapped, 2)
                            last_snapped = kf.at_sec
                            break
        elif len(kfs) == 1:
            kfs[0].at_sec = 0.0
        for kf in spec.keyframes:
            if prev_leader and kf.leader_id and kf.leader_id != prev_leader:
                running_changes += 1
                if kf.event_type == "none":
                    kf.event_type = "overtake"
            elif kf.lead_changes > running_changes:
                running_changes = kf.lead_changes
            kf.lead_changes = running_changes
            if kf.leader_id:
                prev_leader = kf.leader_id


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
    language: str = "en",
    voice_id: str = "en-US-ChristopherNeural",
    visual_style: str = "dark_historical_2d",
    visual_provider: str = "auto",
    subtitles_enabled: bool = True,
    style_preset_id: str = "",
    target_duration_sec: int | None = None,
) -> Project:
    pid = dt.datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    now = _now_iso()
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
        snippet = " ".join(shot.narration_en.split()[:6]).rstrip(".,;:")
        chapters.append(f"{mm:02d}:{ss:02d} — Shot {shot.shot_id}: {snippet}...")
        cursor = shot.end_sec
    project.total_duration_sec = round(cursor, 2)
    project.seo.chapters = chapters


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
        kind = shot["shot_type"]
        if kind not in ("2d_cinematic", "motion_graphic"):
            raise ValueError(f"Cảnh {sid} có loại hình ảnh không hợp lệ.")
        if kind == "2d_cinematic" and not str(shot.get("art_prompt_en") or "").strip():
            raise ValueError(f"Cảnh {sid} thiếu prompt minh họa.")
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
    settings = get_settings()
    if settings.gemini_api_key or settings.fal_key:
        project.visual_notice = ""
    else:
        project.visual_provider = "svg_2d"
        project.visual_notice = "Chưa có khóa tạo ảnh. Tất cả cảnh minh họa mới dùng vector 2D để giữ đồng nhất."


async def step1_parse_storyboard(project_id: str) -> Project:
    project = load_project(project_id)
    effective_lang = _project_language(project)
    lang_label = "Tiếng Việt" if effective_lang == "vi" else "Tiếng Anh"
    project.status = "parsing"
    project.progress_percent = 8
    project.progress_message = f"Đạo diễn AI (Claude Sonnet 5.5) đang bóc tách phân cảnh ({lang_label})..."
    _set_stage(project, "parse", project.progress_message)
    save_project(project)

    from backend.services.style_extractor import get_style_preset

    preset_obj = get_style_preset(project.style_preset_id)
    parsed = await build_storyboard_from_input(
        raw_input=project.raw_input,
        input_mode=project.input_mode,
        visual_style=project.visual_style,
        reference_brief=project.reference_brief,
        target_duration_sec=project.target_duration_sec,
        style_preset=preset_obj.model_dump() if preset_obj else None,
        voice_id=project.voice_id,
        language=effective_lang,
    )
    validate_storyboard(parsed, project.raw_input, project.input_mode)

    project.title = parsed.get("title") or "Untitled Documentary"
    project.subtitle_en = parsed.get("subtitle_en") or ""

    shots: list[Shot] = []
    for idx, sdata in enumerate(parsed.get("shots", []), start=1):
        shot_type = sdata["shot_type"]
        mg = (MotionGraphicSpec.model_validate(sdata["motion_graphic"])
              if shot_type == "motion_graphic" else MotionGraphicSpec())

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
                scene_content=content,
                art_prompt_en=str(sdata.get("art_prompt_en") or ""),
                atmosphere_vfx=vfx,  # type: ignore[arg-type]
                camera_motion=cam,  # type: ignore[arg-type]
                camera_description_vi=str(sdata.get("camera_description_vi") or ""),
                sfx_description_vi=str(sdata.get("sfx_description_vi") or ""),
                sfx_tags=[str(t) for t in (sdata.get("sfx_tags") or [])],
                motion_graphic=mg,
                beats=(
                    _parse_beats(sdata.get("beats"))
                    if shot_type == "2d_cinematic" and scene_template == "none" else []
                ),
            )
        )

    seo_raw = parsed.get("seo") or {}
    project.seo = SeoMetadata(
        youtube_title=str(seo_raw.get("youtube_title") or project.title),
        youtube_description=str(seo_raw.get("youtube_description") or ""),
        tiktok_caption=str(seo_raw.get("tiktok_caption") or ""),
        facebook_caption=str(seo_raw.get("facebook_caption") or ""),
        hashtags=[str(h) for h in (seo_raw.get("hashtags") or [])],
    )
    project.shots = shots
    _normalize_data_race_continuity(project.shots, effective_lang)
    _configure_illustrations(project)
    _recompute_timeline_and_chapters(project)
    project.status = "ready_to_generate"
    project.progress_percent = 20
    project.progress_message = f"Đã tách thành công {len(shots)} phân cảnh điện ảnh."
    return save_project(project)


async def step2_generate_assets(project_id: str) -> Project:
    project = load_project(project_id)
    _configure_illustrations(project)
    pdir = project_dir(project_id)
    assets_dir = pdir / "assets"
    exports_dir = pdir / "exports"
    assets_dir.mkdir(parents=True, exist_ok=True)
    exports_dir.mkdir(parents=True, exist_ok=True)

    project.status = "generating_assets"
    project.progress_percent = 24
    lang_label = "Tiếng Việt" if _project_language(project) == "vi" else "Tiếng Anh"
    project.progress_message = f"Đang thu âm giọng đọc {lang_label}, hiệu ứng SFX và tạo hình cho từng cảnh..."
    _set_stage(project, "assets", project.progress_message)
    save_project(project)

    sem = asyncio.Semaphore(get_settings().asset_concurrency)
    total_shots = max(1, len(project.shots))
    completed_count = 0

    async def _process_one_shot(idx: int, shot: Shot) -> None:
        nonlocal completed_count
        async with sem:
            if shot.review_status == "locked":
                return
            shot.status = "generating"
            shot.error_message = ""
            shot.generation_attempt += 1
            slug = shot.shot_id.replace(".", "_").replace(" ", "_")

            # 1. Voiceover + Word-level timestamps
            vo_path = assets_dir / f"shot_{slug}_voice.mp3"
            if shot.voice_url and _local_asset(project, shot.voice_url) and _local_asset(project, shot.voice_url).exists():
                vo_dur = shot.duration_sec - 0.95
            else:
                vo_dur, words = await synthesize_voiceover_for_shot(
                    text=get_spoken_narration(shot, _project_language(project)),
                    voice_id=project.voice_id,
                    out_audio_path=vo_path,
                )
                shot.duration_sec = round(max(5.5, vo_dur + 0.95), 2)
                shot.voice_url = f"/media/{project.id}/assets/{vo_path.name}"
                shot.word_timestamps = words

            # A temporary template must not erase the saved illustration plan.
            if shot.scene_template == "none":
                _fit_beats_to_duration(shot)

            # Align / generate timed SubShots for shots longer than preset max_cut_sec.
            preset = get_style_preset(project.style_preset_id)
            min_cut = preset.min_cut_sec if preset else 2.0
            max_cut = preset.max_cut_sec if preset else 7.5
            if shot.duration_sec > max_cut or len(shot.sub_shots) > 1:
                scheduled = schedule_sub_shots(shot, min_cut_sec=min_cut, max_cut_sec=max_cut)
                existing_by_id = {s.sub_shot_id: s for s in shot.sub_shots}
                merged_subs: list[SubShot] = []
                for item in scheduled:
                    prev_sub = existing_by_id.get(item["sub_shot_id"])
                    merged_subs.append(
                        SubShot(
                            sub_shot_id=item["sub_shot_id"],
                            start_sec=item["start_sec"],
                            end_sec=item["end_sec"],
                            visual_focus=item["visual_focus"],
                            art_prompt_en=item["art_prompt_en"],
                            camera_motion=item["camera_motion"],
                            shot_type=item["shot_type"],
                            image_url=prev_sub.image_url if prev_sub else None,
                            preview_url=prev_sub.preview_url if prev_sub else None,
                            visual_source=prev_sub.visual_source if prev_sub else "",
                        )
                    )
                shot.sub_shots = merged_subs

            # 2. Procedural Studio SFX stem
            sfx_path = assets_dir / f"shot_{slug}_sfx.wav"
            if not (shot.sfx_url and _local_asset(project, shot.sfx_url) and _local_asset(project, shot.sfx_url).exists()):
                race_spec = getattr(getattr(shot, "scene_content", None), "data_race", None)
                race_kfs = (
                    [kf.model_dump() for kf in race_spec.keyframes]
                    if race_spec and race_spec.keyframes
                    else None
                )
                await asyncio.to_thread(
                    synthesize_sfx_for_shot,
                    shot.sfx_tags,
                    shot.duration_sec,
                    sfx_path,
                    idx * 53 + 17,
                    race_kfs,
                )
                shot.sfx_url = f"/media/{project.id}/assets/{sfx_path.name}"

            # Only the still-image renderer needs external artwork.
            if shot.shot_type == "2d_cinematic" and shot.scene_template == "none":
                img_path = assets_dir / f"shot_{slug}_{project.aspect_ratio.replace(':', 'x')}.png"
                if not (shot.image_url and _local_asset(project, shot.image_url) and _local_asset(project, shot.image_url).exists()):
                    _, source_name, shot.visual_warning = await generate_visual_for_shot(
                        shot=shot,
                        out_png=img_path,
                        aspect_ratio=project.aspect_ratio,
                        visual_style=project.visual_style,
                        visual_provider=project.visual_provider,
                    )
                    shot.image_url = f"/media/{project.id}/assets/{img_path.name}"
                    shot.hero_video_url = None
                    shot.hero_enabled = False
                    shot.visual_source = source_name

                # Generate distinct artwork for SubShots that specify unique visual prompts
                # (up to 4 per shot, avoiding slow redundant calls when primary fell back to procedural SVG).
                if len(shot.sub_shots) >= 2 and shot.visual_source != "procedural_svg":
                    for sub_idx, sub in enumerate(shot.sub_shots[:4]):
                        if sub_idx == 0:
                            sub.image_url = shot.image_url
                            sub.visual_source = shot.visual_source
                            continue
                        sub_prompt = (sub.art_prompt_en or "").strip()
                        if not sub_prompt or sub_prompt == (shot.art_prompt_en or "").strip():
                            sub.image_url = shot.image_url
                            sub.visual_source = shot.visual_source
                            continue
                        existing_sub = _local_asset(project, sub.image_url)
                        if existing_sub and existing_sub.exists():
                            continue
                        sub_slug = sub.sub_shot_id.replace(".", "_").replace(" ", "_")
                        sub_png = assets_dir / f"subshot_{sub_slug}_{project.aspect_ratio.replace(':', 'x')}.png"
                        try:
                            _, sub_src, _ = await generate_visual_for_shot(
                                shot=shot,
                                out_png=sub_png,
                                aspect_ratio=project.aspect_ratio,
                                visual_style=project.visual_style,
                                visual_provider=project.visual_provider,
                                prompt_override=sub_prompt,
                            )
                            sub.image_url = f"/media/{project.id}/assets/{sub_png.name}"
                            sub.visual_source = sub_src
                        except Exception:
                            sub.image_url = shot.image_url
                            sub.visual_source = shot.visual_source
            elif shot.shot_type == "motion_graphic":
                shot.visual_source = f"remotion_{shot.motion_graphic.template}"
            elif not shot.image_url:
                # Preserve the cached illustration source when a temporary template is active.
                shot.visual_source = f"remotion_{shot.scene_template}"

            shot.status = "ready"
            shot.review_status = "review"
            shot.asset_manifest = {
                "voice": shot.voice_url or "",
                "sfx": shot.sfx_url or "",
                "image": shot.image_url or "",
            }
            completed_count += 1
            project.progress_percent = 24 + int((completed_count / total_shots) * 42)
            project.progress_message = (
                f"Đã tạo xong tài nguyên cảnh {shot.shot_id} ({completed_count}/{total_shots})..."
            )
            await _save_project_async(project)

    results = await asyncio.gather(*[_process_one_shot(i, s) for i, s in enumerate(project.shots)], return_exceptions=True)
    failures = [str(r) for r in results if isinstance(r, Exception)]
    if failures:
        for shot, result in zip(project.shots, results):
            if isinstance(result, Exception):
                shot.status = "error"
                shot.error_message = str(result)
        project.status = "error"
        project.pipeline_stage = "assets_failed"
        project.progress_message = f"Lỗi ở {len(failures)} cảnh. Bạn có thể chạy lại pipeline để tiếp tục từ asset còn thiếu."
        return save_project(project)

    _recompute_timeline_and_chapters(project)
    _normalize_data_race_continuity(project.shots, _project_language(project))

    # Export SRT Subtitles
    srt_path = exports_dir / "subtitles_en.srt"
    await asyncio.to_thread(export_srt_subtitles, project.shots, srt_path, project.aspect_ratio, _project_language(project))
    project.outputs["srt"] = f"/media/{project.id}/exports/{srt_path.name}"

    # Save Thumbnail from first 2D shot
    first_img_shot = next((s for s in project.shots if s.image_url), None)
    if first_img_shot and first_img_shot.image_url:
        src_img = assets_dir / Path(first_img_shot.image_url).name
        if src_img.exists():
            thumb_path = exports_dir / "thumbnail.png"
            shutil.copyfile(src_img, thumb_path)
            project.outputs["thumbnail"] = f"/media/{project.id}/exports/{thumb_path.name}"

    project.quality_checks = review_project(project, assets_dir, project.aspect_ratio)
    project.status = "assets_ready"
    _set_stage(project, "review", "Tài nguyên đã sẵn sàng. Hãy duyệt/khóa các shot trước khi render.")
    project.progress_percent = 68
    project.progress_message = "Tất cả giọng đọc, tranh 2D, đồ họa động & SFX đã sẵn sàng kết xuất!"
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

    # Ensure any 2d_cinematic shot has artwork if rendering a new aspect ratio
    for shot in project.shots:
        expected_suffix = target_ratio.replace(":", "x")
        existing_image = _local_asset(project, shot.image_url)
        if shot.shot_type == "2d_cinematic" and shot.scene_template == "none" and (
            not shot.image_url
            or not existing_image
            or not existing_image.exists()
            or expected_suffix not in existing_image.stem
        ):
            if shot.review_status == "locked":
                raise RuntimeError(f"Cảnh {shot.shot_id} đã khóa nhưng chưa có ảnh cho tỷ lệ {target_ratio}. Hãy mở khóa hoặc dùng tỷ lệ cũ.")
            slug = shot.shot_id.replace(".", "_").replace(" ", "_")
            img_path = assets_dir / f"shot_{slug}_{target_ratio.replace(':', 'x')}.png"
            _, src_name, shot.visual_warning = await generate_visual_for_shot(
                shot=shot,
                out_png=img_path,
                aspect_ratio=target_ratio,
                visual_style=project.visual_style,
                visual_provider=project.visual_provider,
            )
            shot.image_url = f"/media/{project.id}/assets/{img_path.name}"
            shot.hero_video_url = None
            shot.hero_enabled = False
            shot.visual_source = src_name

    _recompute_timeline_and_chapters(project)

    # Older projects may predate both camera beats and punctuation-aware SRT.
    for shot in project.shots:
        if shot.shot_type == "2d_cinematic" and shot.scene_template == "none":
            _fit_beats_to_duration(shot)
    if any(shot.word_timestamps for shot in project.shots):
        await asyncio.to_thread(export_srt_subtitles, project.shots, exports_dir / "subtitles_en.srt", target_ratio, _project_language(project))
        project.outputs["srt"] = f"/media/{project.id}/exports/subtitles_en.srt"
    project.quality_checks = review_project(project, assets_dir, target_ratio)
    save_project(project)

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
    preset = get_style_preset(project.style_preset_id)
    music_mood = preset.music_mood if preset else "dark_documentary"
    licensed_track = pick_licensed_music_track(music_mood)
    if licensed_track:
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
    remotion_shots = []
    _normalize_data_race_continuity(project.shots, _project_language(project))
    for shot in project.shots:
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
                "scene_content": shot.scene_content.model_dump(),
                "art_prompt_en": shot.art_prompt_en,
                "atmosphere_vfx": shot.atmosphere_vfx,
                "camera_motion": shot.camera_motion,
                "duration_sec": shot.duration_sec,
                "start_sec": shot.start_sec,
                "end_sec": shot.end_sec,
                "asset_rel_path": rel_asset,
                "hero_rel_path": hero_path,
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

    props_payload = {
        "projectId": project.id,
        "title": project.title,
        "subtitle_en": project.subtitle_en,
        "aspectRatio": target_ratio,
        "subtitlesEnabled": subs_on,
        "totalDurationSec": project.total_duration_sec,
        "shots": remotion_shots,
    }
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
        proc = subprocess.run(cmd, cwd=str(ROOT_DIR), capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"Remotion render thất bại:\n{proc.stderr[-800:]}\n{proc.stdout[-400:]}")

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

    # 5. Automated Render Self-QA + Gemini Vision QA (contact sheet)
    try:
        qa_sheet = exports_dir / f"qa_contact_sheet_{ratio_slug}.jpg"
        vqa = await run_vision_self_qa(final_mp4, qa_sheet, project=project)
        if qa_sheet.exists():
            project.outputs["qa_contact_sheet"] = f"/media/{project.id}/exports/{qa_sheet.name}"
        project.quality_checks["self_qa_ok"] = bool(vqa.get("qa_ok", True))
        project.quality_checks["vision_qa_score"] = str(vqa.get("vision_score", ""))
        project.quality_checks["vision_qa_summary"] = str(vqa.get("vision_summary", ""))
        if vqa.get("retry_shot_ids"):
            project.quality_checks["vision_retry_shots"] = ", ".join(vqa["retry_shot_ids"])
    except Exception:
        pass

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


async def step3_render_video(
    project_id: str,
    aspect_ratio: str | None = None,
    subtitles_enabled: bool | None = None,
) -> Project:
    """Serialize expensive browser/FFmpeg renders within this process."""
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

    slug = shot.shot_id.replace(".", "_").replace(" ", "_")
    nonce = int(dt.datetime.now().timestamp()) % 10000

    if target in ("visual", "all") and shot.shot_type == "2d_cinematic" and shot.scene_template == "none":
        img_path = assets_dir / f"shot_{slug}_{project.aspect_ratio.replace(':', 'x')}_{nonce}.png"
        _, src_name, shot.visual_warning = await generate_visual_for_shot(
            shot=shot,
            out_png=img_path,
            aspect_ratio=project.aspect_ratio,
            visual_style=project.visual_style,
            visual_provider=project.visual_provider,
            variation_nonce=nonce,
        )
        shot.image_url = f"/media/{project.id}/assets/{img_path.name}"
        shot.hero_video_url = None
        shot.hero_enabled = False
        shot.visual_source = src_name

    if target in ("audio", "all"):
        vo_path = assets_dir / f"shot_{slug}_voice_{nonce}.mp3"
        vo_dur, words = await synthesize_voiceover_for_shot(
            text=get_spoken_narration(shot, _project_language(project)),
            voice_id=project.voice_id,
            out_audio_path=vo_path,
        )
        shot.duration_sec = round(max(5.5, vo_dur + 0.95), 2)
        shot.voice_url = f"/media/{project.id}/assets/{vo_path.name}"
        shot.word_timestamps = words

        sfx_path = assets_dir / f"shot_{slug}_sfx_{nonce}.wav"
        race_spec = getattr(getattr(shot, "scene_content", None), "data_race", None)
        race_kfs = (
            [kf.model_dump() for kf in race_spec.keyframes]
            if race_spec and race_spec.keyframes
            else None
        )
        await asyncio.to_thread(
            synthesize_sfx_for_shot,
            shot.sfx_tags,
            shot.duration_sec,
            sfx_path,
            nonce,
            race_kfs,
        )
        shot.sfx_url = f"/media/{project.id}/assets/{sfx_path.name}"
        if shot.scene_template == "none":
            _fit_beats_to_duration(shot)
        _recompute_timeline_and_chapters(project)
        await asyncio.to_thread(export_srt_subtitles, project.shots, pdir / "exports" / "subtitles_en.srt", project.aspect_ratio, _project_language(project))

    shot.status = "ready"
    shot.review_status = "review"
    shot.generation_attempt += 1
    shot.asset_manifest = {
        "voice": shot.voice_url or "",
        "sfx": shot.sfx_url or "",
        "image": shot.image_url or "",
    }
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

    illustrated = shot.shot_type == "2d_cinematic" and shot.scene_template == "none"
    rel_asset = None
    if illustrated and shot.image_url:
        img_name = Path(shot.image_url.split("?", 1)[0]).name
        rel_asset = f"{project.id}/assets/{img_name}"

    single_shot_props = {
        "shot_id": shot.shot_id,
        "timing_hint": shot.timing_hint,
        "narration_vi": shot.narration_vi,
        "narration_en": shot.narration_en,
        "visual_description_vi": shot.visual_description_vi,
        "shot_type": shot.shot_type,
        "scene_template": shot.scene_template,
        "scene_content": shot.scene_content.model_dump(),
        "art_prompt_en": shot.art_prompt_en,
        "atmosphere_vfx": shot.atmosphere_vfx,
        "camera_motion": shot.camera_motion,
        "duration_sec": max(2.0, shot.duration_sec),
        "start_sec": 0.0,
        "end_sec": max(2.0, shot.duration_sec),
        "asset_rel_path": rel_asset,
        "hero_rel_path": None,
        "word_timestamps": [w.model_dump() for w in shot.word_timestamps],
        "motion_graphic": render_graphic(project, shot).model_dump(),
        "limit_zoom": False,
        "beats": [b.model_dump() for b in shot.beats] if illustrated else [],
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

    props_payload = {
        "projectId": project.id,
        "title": project.title,
        "subtitle_en": project.subtitle_en,
        "aspectRatio": project.aspect_ratio,
        "subtitlesEnabled": project.subtitles_enabled,
        "totalDurationSec": max(2.0, shot.duration_sec),
        "shots": [single_shot_props],
    }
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
