"""Shot-level editorial checks, separate from MP4 stream validation."""
from __future__ import annotations

import asyncio
import math
import base64
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageDraw

from backend.config import FFMPEG_BIN, FFPROBE_BIN, get_settings
from backend.models import MotionGraphicSpec, Project, Shot


def graphic_error(spec: MotionGraphicSpec) -> str:
    kind = spec.template
    if kind == "none":
        return "thiếu mẫu đồ họa hợp lệ"
    if kind == "star_trail_race":
        race = spec.data_race
        if not race or len(race.entities) < 2 or len(race.keyframes) < 2:
            return "cần ít nhất 2 thực thể và 2 mốc thời gian (keyframes) cho star_trail_race"
        ids = {entity.id for entity in race.entities}
        if len(ids) != len(race.entities):
            return "có mã đối thủ trùng"
        for k in race.keyframes:
            if not k.scores or not set(k.scores) <= ids or any(
                not math.isfinite(v) or not 0 <= v <= 100 for v in k.scores.values()
            ):
                return "cần điểm 0–100 cho các đối thủ đã khai báo"
        return ""
    if kind in ("quote_card", "vintage_journal_quote"):
        return "" if spec.quote_text.strip() else "thiếu nội dung trích dẫn (quote_text)"
    if not spec.headline.strip():
        return "thiếu tiêu đề đồ họa (headline)"
    if kind == "data_stat_card" and not spec.stat_value.strip():
        return "thiếu số liệu (stat_value)"
    if kind == "naval_radar_map" and not (spec.telemetry_label.strip() or spec.coordinates.strip()):
        return "thiếu nhãn hoặc tọa độ radar"
    if kind == "map_focus" and not (spec.coordinates.strip() or (
        spec.latitude is not None and spec.longitude is not None
    )):
        return "thiếu tọa độ địa điểm"
    if kind == "timeline" and (len(spec.events) < 2 or any(
        not event.date.strip() or not event.label.strip() for event in spec.events
    )):
        return "cần ít nhất hai mốc có ngày và nội dung"
    if kind == "network" and (len(spec.labels) < 2 or any(not label.strip() for label in spec.labels)):
        return "cần ít nhất hai nhãn mạng lưới"
    return ""


def _normalized(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def source_text(project: Project, shot: Shot) -> str:
    raw = project.raw_input
    if project.input_mode == "script":
        rows = re.findall(r"(?m)^\s*\|\s*(?:\*\*)?([\w.-]+)(?:\*\*)?\s*\|(.*)$", raw)
        raw = dict(rows).get(shot.shot_id, raw)
    return " ".join((raw, shot.narration_en, shot.narration_vi))


def render_graphic(project: Project, shot: Shot) -> MotionGraphicSpec:
    """Keep legacy projects readable without displaying an unrelated radar."""
    spec = shot.motion_graphic
    if spec.template == "naval_radar_map":
        context = source_text(project, shot)
        if not re.search(r"\b(radar|ra[- ]?đa|sonar)\b", context, re.I):
            return spec.model_copy(update={"template": "network", "coordinates": "", "telemetry_label": ""})
    return spec


def review_project(project: Project, assets: Path, ratio: str) -> dict[str, str | bool]:
    sources: dict[str, list[Shot]] = {}
    templates: set[str] = set()
    graphics: set[str] = set()
    last_date = ""
    target = (1080, 1920) if ratio == "9:16" else (1920, 1080)
    for shot in project.shots:
        notes = shot.review_notes = []
        source = " " + _normalized(source_text(project, shot)) + " "
        if shot.shot_type == "motion_graphic":
            spec = shot.motion_graphic
            error = graphic_error(spec)
            if error:
                notes.append(error)
            if spec.template == "star_trail_race" and spec.data_race:
                for frame in spec.data_race.keyframes:
                    date = frame.date_label.strip()
                    iso = r"\d{4}-\d{2}(?:-\d{2})?"
                    if date and (date == last_date or (
                            re.fullmatch(iso, date) and re.fullmatch(iso, last_date) and date < last_date)):
                        warning = "Mốc đua bị lặp hoặc đi ngược thời gian. Đối chiếu lại bảng điểm."
                        if warning not in notes:
                            notes.append(warning)
                    last_date = date
                if any(not value or value not in project.raw_input
                       for k in spec.data_race.keyframes for entity in k.scores
                       for value in [k.sources.get(entity, k.source)]):
                    notes.append("Điểm minh họa chưa có nguồn trong kịch bản. Đối chiếu trước khi đăng.")
                if any(k.scores and k.scores.get(k.leader_id) != max(k.scores.values())
                       for k in spec.data_race.keyframes):
                    notes.append("Người dẫn đầu không khớp điểm.")
            rendered = render_graphic(project, shot)
            graphics.add(rendered.template)
            if rendered.template != spec.template:
                notes.append("Kịch bản không yêu cầu radar. Bản xuất dùng sơ đồ liên kết thay thế.")
            claims = [spec.quote_text, spec.stat_value, spec.coordinates, *spec.labels]
            if spec.latitude is not None and spec.longitude is not None:
                claims += [str(spec.latitude), str(spec.longitude)]
            for event in spec.events:
                claims.extend([event.date, event.label])
            for claim in claims:
                if claim and f" {_normalized(claim)} " not in source:
                    notes.append(f"Đối chiếu với lời bình hoặc kịch bản: {claim}")
            _hud_allow = {
                "no.1", "no1", "leader", "leaderboard", "code", "red", "score", "index",
                "dẫn", "đầu", "bảng", "xếp", "hạng", "ai", "đang", "sẽ", "nào", "đứng",
                "vươn", "lên", "số", "một", "đổi", "ngôi", "cuộc", "đua", "who", "leads",
                "next", "top", "race",
            }
            source_words = set(source.split())
            source_numbers = {str(int(w)) for w in source_words if w.isdecimal()}
            for label in [spec.headline, spec.subheadline, spec.telemetry_label, spec.attribution]:
                words = _normalized(label).split()
                if words and all(w in _hud_allow for w in words):
                    continue
                terms = {word for word in words if len(word) > 3 and word not in _hud_allow and not word.isdecimal()}
                numbers = {str(int(word)) for word in words if word.isdecimal()}
                if (terms and not terms.intersection(source_words)) or not numbers.issubset(source_numbers):
                    notes.append(f"Kiểm tra nhãn chưa khớp lời bình: {label}")
            continue
        if shot.scene_template != "none":
            family = "remotion_3d" if shot.scene_template == "cretaceous_coast" else "remotion_2d"
            sources.setdefault(family, []).append(shot)
            templates.add(shot.scene_template)
            labels = shot.scene_content.labels if shot.scene_template == "signal_network" else []
            if shot.scene_template == "signal_network" and len(labels) < 2:
                notes.append("Thiếu nhãn mạng lưới.")
            for label in labels:
                if f" {_normalized(label)} " not in source:
                    notes.append(f"Kiểm tra nhãn hoạt hình: {label}")
            continue
        if shot.hero_enabled:
            if not shot.hero_video_url or not (assets / Path(shot.hero_video_url).name).is_file():
                notes.append("Thiếu clip điểm nhấn. Cảnh dùng lại ảnh minh họa.")
            else:
                templates.add("wan_image_to_video")
        for sub in shot.sub_shots:
            if sub.visual_source == "openverse" and sub.image_url and sub.image_url != shot.image_url:
                try:
                    with Image.open(assets / Path(sub.image_url).name) as img:
                        original = img.info.get("cineboard_original_size", "chưa rõ")
                    notes.append(f"{sub.sub_shot_id} · Ảnh tư liệu gốc {original}. Kiểm tra độ nét.")
                except OSError:
                    notes.append(f"{sub.sub_shot_id} · Thiếu ảnh tư liệu.")
        if shot.visual_source == "ollama_2d_vector":
            notes.append("Kiểm tra bản phác thảo SVG của Ollama có đúng chủ thể và hành động trong kịch bản.")
        if shot.visual_warning:
            notes.append(shot.visual_warning)
        sources.setdefault(shot.visual_source or "unknown", []).append(shot)
        if not shot.image_url:
            notes.append("Thiếu ảnh minh họa.")
            continue
        path = assets / Path(shot.image_url.split("?", 1)[0]).name
        try:
            with Image.open(path) as image:
                size = image.size
                original = str(image.info.get("cineboard_original_size", ""))
        except OSError:
            notes.append("Không đọc được ảnh minh họa.")
            continue
        if re.fullmatch(r"\d{1,6}x\d{1,6}", original):
            size = tuple(map(int, original.split("x")))
        elif shot.visual_source == "flux_2d_free":
            notes.append("Ảnh cũ chưa rõ kích thước gốc. Đã giới hạn mức phóng.")
        if size[0] < target[0] or size[1] < target[1]:
            notes.append(f"Ảnh nguồn {size[0]}×{size[1]} nhỏ hơn khung xuất {target[0]}×{target[1]}.")
    # Vector illustrations and 2D animated scenes can share the same visual style.
    if len(sources) > 1 and not set(sources) <= {"remotion_2d", "claude_2d_vector", "ollama_2d_vector", "nhubcode_2d_vector"}:
        for name, shots in sources.items():
            for shot in shots:
                shot.review_notes.append(f"Phim trộn {len(sources)} nguồn ảnh. Cảnh này dùng {name}.")

    # Deterministic pacing & repetition checks (v1 plan).
    prev_template = "none"
    for shot in project.shots:
        if shot.shot_type == "2d_cinematic" and shot.scene_template == "none":
            last_url, held = "", 0
            for sub in shot.sub_shots:
                url = sub.image_url or shot.image_url
                held = (held if url == last_url else 0) + sub.end_sec - sub.start_sec
                if held > 8.001:
                    shot.review_notes.append("Ảnh minh họa lặp quá 8 giây. Đổi hành động hoặc tạo ảnh con khác.")
                    break
                last_url = url
        if shot.scene_template in ("line_art", "bouzuu_comic"):
            if not shot.line_beats:
                shot.review_notes.append("Thiếu chuyển động cho cảnh hoạt hình 2D.")
            prev_template = "none"
            continue
        limit = 8.0 if shot.shot_type == "2d_cinematic" and shot.scene_template == "none" else 12.0
        if shot.duration_sec > limit and not shot.sub_shots:
            shot.review_notes.append(
                f"Cảnh dài {shot.duration_sec:.1f}s nhưng chưa chia cú máy con (SubShot > 8s)."
            )
        elif shot.sub_shots:
            long_subs = [
                sub.sub_shot_id for sub in shot.sub_shots
                if (sub.end_sec - sub.start_sec) > 8.001
            ]
            if long_subs:
                shot.review_notes.append(
                    f"Cú máy con quá 8s cần cắt nhỏ thêm: {', '.join(long_subs)}."
                )
        if shot.scene_template != "none" and shot.scene_template == prev_template:
            shot.review_notes.append(
                f"Lặp mẫu cảnh '{shot.scene_template}' liền kề với cảnh trước."
            )
        prev_template = shot.scene_template

    duration_warning = ""
    if project.target_duration_sec and project.total_duration_sec > 0:
        ratio_diff = abs(project.total_duration_sec - project.target_duration_sec) / project.target_duration_sec
        if ratio_diff > 0.10 + 1e-9:
            duration_warning = (
                f"Thời lượng thực tế {project.total_duration_sec:.0f}s lệch hơn 10% so với mục tiêu {project.target_duration_sec}s."
            )

    flagged = [s.shot_id for s in project.shots if s.review_notes]
    return {"visual_sources": ", ".join(sorted(sources)), "visual_source_count": str(len(sources)),
            "graphic_templates": ", ".join(sorted(graphics)),
            "animated_templates": ", ".join(sorted(templates)),
            "duration_warning": duration_warning,
            "editorial_ok": not flagged and not duration_warning, "review_shots": ", ".join(flagged)}


def render_self_qa(video_path: Path, sample_count: int = 5) -> dict[str, Any]:
    """Scan every frame. sample_count is retained for callers of the former sampler."""
    error = {"qa_ok": False, "sampled_frames": 0, "events": []}
    if not video_path.is_file():
        return {**error, "issues": ["Không tìm thấy video đã xuất."]}
    cmd = [FFMPEG_BIN, "-nostdin", "-hide_banner", "-nostats", "-xerror", "-i", str(video_path),
           "-map", "0:v:0", "-an", "-vf",
           "scale=480:-2,blackdetect=d=0.8:pic_th=0.998:pix_th=0.025,freezedetect=n=-60dB:d=3",
           "-progress", "pipe:1", "-f", "null", "-"]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=300)
        frames = int(re.findall(r"(?m)^frame=\s*(\d+)", proc.stdout)[-1])
        if not frames or "progress=end" not in proc.stdout:
            raise ValueError("incomplete scan")
    except (OSError, subprocess.SubprocessError, ValueError, IndexError, TypeError):
        return {**error, "issues": ["FFmpeg chưa quét xong toàn bộ video."]}
    events = []
    for label, pattern in (("Khung đen", r"black_start:([0-9.]+)"),
                           ("Đứng hình", r"freeze_start:\s*([0-9.]+)")):
        for match in re.finditer(pattern, proc.stderr):
            events.append({"label": label, "at_sec": round(float(match[1]), 3)})
    events.sort(key=lambda event: event["at_sec"])
    return {"qa_ok": not events, "sampled_frames": frames, "events": events,
            "issues": [f"{e['label']} tại {e['at_sec']:.2f}s" for e in events]}


def apply_qa(project: Project, result: dict) -> None:
    checks = project.quality_checks
    project.qa_events = result.get("events", [])
    for event in project.qa_events:
        event["shot_id"] = next((s.shot_id for s in project.shots
                                  if s.start_sec <= event["at_sec"] < s.end_sec), "")
    checks.update(self_qa_ok=bool(result.get("technical_ok", result.get("qa_ok", False))),
                  scan_summary=" ".join(result.get("issues", [])),
                  frames_scanned=str(result.get("sampled_frames", 0)),
                  vision_checked=bool(result.get("vision_checked")),
                  vision_state=result.get("vision_verdict", "error"),
                  vision_qa_score=str(result["vision_score"]) if result.get("vision_checked") else "",
                  vision_qa_summary=result.get("vision_summary", ""),
                  vision_retry_shots=", ".join(result.get("retry_shot_ids", [])))
    if checks["vision_state"] == "skipped":
        checks.pop("vision_ok", None)
    else:
        checks["vision_ok"] = checks["vision_state"] == "pass"


def _probe_video_duration(video_path: Path) -> float:
    try:
        res = subprocess.run(
            [
                FFPROBE_BIN, "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if res.returncode == 0:
            val = float((res.stdout or "").strip() or "0")
            if val > 0:
                return val
    except Exception:
        pass
    return 10.0


def build_qa_contact_sheet(
    video_path: Path,
    out_jpg: Path,
    sample_count: int = 6,
) -> tuple[Path, list[float]]:
    """Extract evenly spaced rendered frames and assemble a 3x2 labeled QA contact sheet."""
    if not video_path.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp video: {video_path}")

    duration = _probe_video_duration(video_path)
    count = max(2, min(9, int(sample_count)))
    fractions = [(i + 0.5) / count for i in range(count)]
    timestamps = [round(max(0.15, min(duration - 0.15, duration * frac)), 2) for frac in fractions]

    tiles: list[tuple[float, Image.Image]] = []
    with tempfile.TemporaryDirectory(prefix="qa-sheet-") as tmp:
        for idx, ts in enumerate(timestamps):
            frame_file = Path(tmp) / f"f_{idx:02d}.jpg"
            res = subprocess.run(
                [
                    FFMPEG_BIN, "-y", "-ss", str(ts), "-i", str(video_path),
                    "-frames:v", "1", "-q:v", "3", str(frame_file),
                ],
                capture_output=True,
                timeout=20,
            )
            if res.returncode == 0 and frame_file.exists():
                with Image.open(frame_file) as im:
                    tiles.append((ts, im.convert("RGB").copy()))

    if not tiles:
        raise RuntimeError("Không trích xuất được khung hình nào để ghép Contact Sheet.")

    sample_w, sample_h = tiles[0][1].size
    is_vertical = sample_h > sample_w
    tile_w, tile_h = (270, 480) if is_vertical else (480, 270)
    cols = 3
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tile_w, rows * tile_h), (8, 12, 20))
    draw = ImageDraw.Draw(sheet)

    for idx, (ts, im) in enumerate(tiles):
        r, c = divmod(idx, cols)
        resized = im.resize((tile_w, tile_h), Image.Resampling.LANCZOS)
        x0, y0 = c * tile_w, r * tile_h
        sheet.paste(resized, (x0, y0))
        badge = f" #{idx + 1} · {ts:.1f}s "
        draw.rectangle([x0 + 8, y0 + 8, x0 + 8 + len(badge) * 7 + 8, y0 + 30], fill=(9, 13, 24))
        draw.text((x0 + 12, y0 + 13), badge, fill=(248, 250, 252))

    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_jpg, format="JPEG", quality=88, optimize=True)
    return out_jpg, [t for t, _ in tiles]


def _parse_vision_json(raw_text: str) -> dict[str, Any]:
    cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", raw_text or "").strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        return json.loads(cleaned[start : end + 1])
    raise ValueError("Vision QA không trả về JSON hợp lệ.")


async def run_vision_self_qa(
    video_path: Path,
    out_contact_sheet: Path,
    project: Project | None = None,
) -> dict[str, Any]:
    """Run pixel Self-QA + Gemini Vision (`gemini-3-flash-preview`) inspection on a rendered video."""
    pixel_qa = await asyncio.to_thread(render_self_qa, video_path, sample_count=6)
    result: dict[str, Any] = {
        **pixel_qa,
        "technical_ok": pixel_qa["qa_ok"],
        "contact_sheet": "",
        "sampled_timestamps": [],
        "vision_checked": False,
        "vision_score": None,
        "vision_verdict": "error",
        "vision_summary": "",
        "vision_issues": [],
        "retry_shot_ids": [],
    }
    if not video_path.exists():
        return result

    try:
        sheet_path, timestamps = await asyncio.to_thread(build_qa_contact_sheet, video_path, out_contact_sheet, sample_count=6)
        result["contact_sheet"] = str(sheet_path)
        result["sampled_timestamps"] = timestamps
    except Exception as exc:
        result["qa_ok"] = False
        result["vision_summary"] = f"Không tạo được contact sheet: {exc}"
        return result

    settings = get_settings()
    if project and project.visual_provider in ("library", "archive", "line_art"):
        result["vision_verdict"] = "skipped"
        result["vision_summary"] = "Đã kiểm tra khung hình trên máy."
        return result
    if not settings.gemini_api_key:
        result["vision_verdict"] = "skipped"
        result["vision_summary"] = "Chưa có GEMINI_API_KEY; mới chạy kiểm tra pixel cơ bản."
        return result

    shot_map_lines = []
    if project:
        for s in project.shots:
            shot_map_lines.append(f"- Shot {s.shot_id}: {s.start_sec:.1f}s..{s.end_sec:.1f}s ({s.shot_type}/{s.motion_graphic.template})")

    prompt = (
        "You are a strict YouTube Video QA Director inspecting a 3x2 contact sheet of rendered video frames.\n"
        "Evaluate 4 criteria: (1) overlapping or clipped text/HUD/subtitles, (2) blank/black/broken frames, "
        "(3) visual style consistency across frames, (4) readability on mobile screens.\n"
        + ("Shot timeline map:\n" + "\n".join(shot_map_lines) + "\n" if shot_map_lines else "")
        + 'Return STRICT JSON only: {"score": 0-100, "verdict": "pass"|"needs_fix", '
        '"summary_vi": "1-2 câu tóm tắt tiếng Việt", "issues": ["lỗi cụ thể bằng tiếng Việt"], '
        '"retry_shot_ids": ["1.2"]}'
    )

    img_b64 = base64.b64encode(sheet_path.read_bytes()).decode("ascii")
    model = settings.gemini_vision_model or "gemini-3-flash-preview"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    headers = {"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"}
    body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt},
                    {"inline_data": {"mime_type": "image/jpeg", "data": img_b64}},
                ]
            }
        ],
        "generationConfig": {"temperature": 0.1},
    }

    try:
        async with httpx.AsyncClient(timeout=35.0) as client:
            resp = await client.post(url, headers=headers, json=body)
        if resp.status_code != 200:
            result["qa_ok"] = False
            result["vision_summary"] = f"Gemini Vision QA tạm lỗi HTTP {resp.status_code}; giữ kết quả pixel QA."
            return result
        parts = (resp.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or []
        text = "".join(str(p.get("text") or "") for p in parts)
        parsed = _parse_vision_json(text)
        score = int(max(0, min(100, int(parsed["score"]))))
        verdict = "pass" if str(parsed.get("verdict", "")).lower() == "pass" and score >= 75 else "needs_fix"
        vision_issues = [str(x) for x in (parsed.get("issues") or []) if str(x).strip()]
        retry_ids = [str(x) for x in (parsed.get("retry_shot_ids") or []) if str(x).strip()]
        result.update(
            {
                "vision_checked": True,
                "vision_model": model,
                "vision_score": score,
                "vision_verdict": verdict,
                "vision_summary": str(parsed.get("summary_vi") or "").strip(),
                "vision_issues": vision_issues,
                "retry_shot_ids": retry_ids,
                "qa_ok": bool(pixel_qa.get("qa_ok")) and verdict == "pass",
            }
        )
    except Exception as exc:
        result["qa_ok"] = False
        result["vision_summary"] = f"Không chạy được Vision QA ({exc.__class__.__name__}); giữ kết quả pixel QA."
    return result
