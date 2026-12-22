"""Local, structural analysis for authorised reference videos.

The service deliberately produces timing and pacing information only.  It does
not download social-platform media, retain uploaded video, extract a transcript,
or reuse a reference asset in a generated project.
"""
from __future__ import annotations

import asyncio
import json
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from fastapi import UploadFile

from backend.config import FFPROBE_BIN
from backend.services.reference_features import classify_reference, inspect_reference

_MAX_UPLOAD_BYTES = 1024 * 1024 * 1024  # 1 GiB, enough for a high-quality reference.
_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}
_SUPPORTED_REFERENCE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be",
    "tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com",
}


def _validate_source_url(source_url: str) -> str:
    value = source_url.strip()
    if not value:
        return ""
    parsed = urlparse(value)
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or host not in _SUPPORTED_REFERENCE_HOSTS:
        raise ValueError("Link tham chiếu chỉ hỗ trợ URL YouTube hoặc TikTok hợp lệ.")
    return value


def _probe_video(path: Path) -> dict:
    try:
        completed = subprocess.run(
            [FFPROBE_BIN, "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate", "-of", "json", str(path)],
            capture_output=True,
            text=True,
            check=True,
            timeout=30,
        )
        payload = json.loads(completed.stdout)
    except FileNotFoundError as exc:
        raise ValueError("Thiếu ffprobe. Cài FFmpeg trước khi phân tích video.") from exc
    except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise ValueError("Không đọc được metadata của tệp video tham chiếu.") from exc

    video = next((s for s in payload.get("streams", []) if s.get("codec_type") == "video"), None)
    if not video:
        raise ValueError("Tệp không chứa luồng hình ảnh hợp lệ.")
    try:
        duration = round(float(payload.get("format", {}).get("duration", 0)), 2)
    except (TypeError, ValueError):
        duration = 0.0
    if duration <= 0 or duration > 3 * 60 * 60:
        raise ValueError("Video tham chiếu phải có thời lượng từ 1 giây đến 3 giờ.")
    return {"duration_sec": duration, "width": int(video.get("width") or 0), "height": int(video.get("height") or 0), "fps": str(video.get("r_frame_rate") or "")}


def _detect_scenes(path: Path) -> list[tuple[float, float]]:
    try:
        from scenedetect import ContentDetector, detect
    except ImportError as exc:
        raise ValueError("Chưa cài PySceneDetect. Chạy pip install -e . để bật phân tích nhịp cảnh.") from exc
    try:
        scenes = detect(str(path), ContentDetector(threshold=27.0, min_scene_len=15), show_progress=False)
    except Exception as exc:
        raise ValueError(f"Không thể nhận diện cảnh: {exc}") from exc
    return [(round(start.get_seconds(), 2), round(end.get_seconds(), 2)) for start, end in scenes]


def _build_structural_brief(metadata: dict, scenes: list[tuple[float, float]]) -> str:
    duration = metadata["duration_sec"]
    lengths = [end - start for start, end in scenes if end > start]
    average = sum(lengths) / len(lengths) if lengths else duration
    hook_end = min(duration, 15.0)
    scene_preview = ", ".join(f"{start:.1f}-{end:.1f}s" for start, end in scenes[:18]) or "Không phát hiện được cut rõ ràng"
    return "\n".join([
        "STRUCTURAL REFERENCE ONLY (do not copy source material):",
        f"- Runtime: {duration:.1f}s; frame: {metadata['width']}x{metadata['height']}; detected scenes: {len(scenes)}.",
        f"- Average detected shot length: {average:.1f}s. Use this as a pacing range, not a shot-for-shot template.",
        f"- Suggested original narrative roles: hook 0-{hook_end:.0f}s, then setup, development, and a distinct final payoff/CTA.",
        "- Scene timing sample: " + scene_preview + ".",
        "- Preserve only the abstract rhythm. Write new narration and design original scenes, artwork, graphics, sound, and transitions.",
    ])


async def analyze_reference_video(video_file: UploadFile, source_url: str = "") -> dict:
    source_url = _validate_source_url(source_url)
    suffix = Path(video_file.filename or "reference.mp4").suffix.lower()
    if suffix not in _VIDEO_SUFFIXES:
        raise ValueError("Chỉ nhận MP4, MOV, MKV, WebM hoặc M4V.")

    fd, temp_name = tempfile.mkstemp(prefix="cineboard-reference-", suffix=suffix)
    os.close(fd)
    path = Path(temp_name)
    copied = 0
    try:
        with path.open("wb") as output:
            while chunk := await video_file.read(1024 * 1024):
                copied += len(chunk)
                if copied > _MAX_UPLOAD_BYTES:
                    raise ValueError("Tệp tham chiếu vượt giới hạn 1 GiB.")
                output.write(chunk)
        metadata = await asyncio.to_thread(_probe_video, path)
        scenes = await asyncio.to_thread(_detect_scenes, path)
        measurements = await asyncio.to_thread(inspect_reference, path, metadata["duration_sec"],
                                               metadata["width"], metadata["height"])
        mode, confident = classify_reference(measurements)
        hint = f"\n- Layout hint: {mode}." if confident else ""
        if measurements["beat_sec"]:
            hint += f" Median interval between visual changes: {measurements['beat_sec']}s."
        return {
            "source_url": source_url,
            "analysis_scope": "structural_only",
            "media": metadata, "measurements": measurements, "visual_mode": mode,
            "scene_count": len(scenes),
            "scenes": [{"start_sec": start, "end_sec": end, "duration_sec": round(end - start, 2)} for start, end in scenes[:80]],
            "reference_brief": _build_structural_brief(metadata, scenes) + hint,
            "notice": "Tệp được xóa ngay sau phân tích. Kết quả không chứa transcript, frame, âm thanh hoặc tài sản của video tham chiếu.",
        }
    finally:
        await video_file.close()
        path.unlink(missing_ok=True)
