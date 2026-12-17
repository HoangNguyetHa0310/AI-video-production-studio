"""Shot-level editorial checks, separate from MP4 stream validation."""
from __future__ import annotations

import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat

from backend.config import FFMPEG_BIN
from backend.models import MotionGraphicSpec, Project, Shot


def graphic_error(spec: MotionGraphicSpec) -> str:
    kind = spec.template
    if kind == "none":
        return "thiếu mẫu đồ họa hợp lệ"
    if kind == "star_trail_race":
        race = spec.data_race
        if not race or len(race.entities) < 2 or len(race.keyframes) < 2:
            return "cần ít nhất 2 thực thể và 2 mốc thời gian (keyframes) cho star_trail_race"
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
    target = (1080, 1920) if ratio == "9:16" else (1920, 1080)
    for shot in project.shots:
        notes = shot.review_notes = []
        source = " " + _normalized(source_text(project, shot)) + " "
        if shot.shot_type == "motion_graphic":
            spec = shot.motion_graphic
            error = graphic_error(spec)
            if error:
                notes.append(error)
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
            for label in [spec.headline, spec.subheadline, spec.telemetry_label, spec.attribution]:
                words = _normalized(label).split()
                terms = {word for word in words if len(word) > 3}
                numbers = {word for word in words if word.isdecimal()}
                if (terms and not terms.intersection(source.split())) or not numbers.issubset(source.split()):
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
    if len(sources) > 1 and not set(sources) <= {"remotion_2d", "claude_2d_vector"}:
        for name, shots in sources.items():
            for shot in shots:
                shot.review_notes.append(f"Phim trộn {len(sources)} nguồn ảnh. Cảnh này dùng {name}.")

    # Deterministic pacing & repetition checks (v1 plan).
    prev_template = "none"
    for shot in project.shots:
        if shot.duration_sec > 12.0 and not shot.sub_shots:
            shot.review_notes.append(
                f"Cảnh dài {shot.duration_sec:.1f}s nhưng chưa chia cú máy con (SubShot > 8s)."
            )
        elif shot.sub_shots:
            long_subs = [
                sub.sub_shot_id for sub in shot.sub_shots
                if (sub.end_sec - sub.start_sec) > 8.5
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
        if ratio_diff > 0.35:
            duration_warning = (
                f"Thời lượng thực tế {project.total_duration_sec:.0f}s lệch hơn 35% so với mục tiêu {project.target_duration_sec}s."
            )

    flagged = [s.shot_id for s in project.shots if s.review_notes]
    return {"visual_sources": ", ".join(sorted(sources)), "visual_source_count": str(len(sources)),
            "graphic_templates": ", ".join(sorted(graphics)),
            "animated_templates": ", ".join(sorted(templates)),
            "duration_warning": duration_warning,
            "editorial_ok": not flagged and not duration_warning, "review_shots": ", ".join(flagged)}


def render_self_qa(video_path: Path, sample_count: int = 5) -> dict[str, Any]:
    """Automated Render Self-QA: inspect rendered video frames for blank or frozen segments."""
    if not video_path.exists():
        return {"qa_ok": False, "issues": ["Không tìm thấy tệp video đã render."], "sampled_frames": 0}

    issues: list[str] = []
    frames: list[Image.Image] = []
    with tempfile.TemporaryDirectory(prefix="render-qa-") as tmp:
        pattern = str(Path(tmp) / "qa_%02d.jpg")
        cmd = [
            FFMPEG_BIN, "-y", "-i", str(video_path),
            "-vf", "fps=1/2,scale=320:-1",
            "-vframes", str(max(2, sample_count)),
            pattern,
        ]
        res = subprocess.run(cmd, capture_output=True, timeout=30)
        if res.returncode != 0:
            return {"qa_ok": False, "issues": ["FFmpeg không thể trích khung hình nghiệm thu."], "sampled_frames": 0}

        for img_path in sorted(Path(tmp).glob("qa_*.jpg")):
            with Image.open(img_path) as im:
                frames.append(im.convert("RGB").copy())

    if not frames:
        return {"qa_ok": False, "issues": ["Không trích xuất được khung hình nào."], "sampled_frames": 0}

    blank_count = 0
    frozen_pairs = 0
    for idx, frame in enumerate(frames):
        stat = ImageStat.Stat(frame)
        mean_lum = sum(stat.mean) / 3.0
        stddev = sum(stat.stddev) / 3.0
        if mean_lum < 2.5 and stddev < 2.0:
            blank_count += 1
        if idx > 0:
            diff = ImageChops.difference(frames[idx - 1], frame)
            diff_mean = sum(ImageStat.Stat(diff).mean) / 3.0
            if diff_mean < 0.8:
                frozen_pairs += 1

    if blank_count > 0:
        issues.append(f"Phát hiện {blank_count} khung hình đen/trống.")
    if frozen_pairs >= max(2, len(frames) - 1):
        issues.append("Video có dấu hiệu đứng hình liên tiếp giữa các mốc kiểm tra.")

    return {
        "qa_ok": len(issues) == 0,
        "sampled_frames": len(frames),
        "blank_frames": blank_count,
        "frozen_pairs": frozen_pairs,
        "issues": issues,
    }
