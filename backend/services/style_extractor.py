"""Style Blueprint extractor and StylePreset persistence.

Analyzes local reference videos in `video-template/` (or uploaded files) using
FFprobe/FFmpeg + Pillow color statistics to produce a reusable StylePreset JSON.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from PIL import Image

from backend.config import FFMPEG_BIN, FFPROBE_BIN, STYLE_PRESETS_DIR, VIDEO_TEMPLATE_DIR
from backend.models import StylePreset
from backend.services.reference_features import classify_reference, inspect_reference

_VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v"}


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")
    return slug[:48] or "custom_style"


def _builtin_presets() -> list[StylePreset]:
    return [
        StylePreset(
            id="clean_explainer_ui",
            name="Clean Motion Graphic Explainer",
            description="Phong cách giải thích công nghệ/AI nền sáng, thẻ UI, highlight từ khóa và nhịp cắt nhanh 2–5s.",
            visual_mode="motion_graphic_ui",
            aspect_ratio="16:9",
            bg_color="#F8FAFC",
            text_color="#0F172A",
            accent_color="#2563EB",
            font_family="Inter, sans-serif",
            min_cut_sec=1.8,
            max_cut_sec=5.0,
            camera_style="spring_ui",
            music_mood="tech_explainer",
            voice_id="en-US-ChristopherNeural",
            trim_silence=True,
            style_bible_suffix=(
                "Clean editorial motion-graphic explainer aesthetic, crisp light canvas #F8FAFC, "
                "deep slate ink #0F172A, cobalt blue accent #2563EB, UI cards, subtle shadows, high legibility"
            ),
            locked=True,
        ),
        StylePreset(
            id="star_trail_race",
            name="Star-Trail Data Race (Kiểu video-mau1)",
            description="Đồ họa dữ liệu không gian sâu với vệt sao băng đua tốc độ, HUD ngày tháng, bảng NO.1, shockwave đổi ngôi và mini-chart.",
            visual_mode="data_race",
            aspect_ratio="9:16",
            bg_color="#030712",
            text_color="#F8FAFC",
            accent_color="#38BDF8",
            font_family="Inter, sans-serif",
            min_cut_sec=1.5,
            max_cut_sec=4.0,
            camera_style="spring_ui",
            music_mood="upbeat",
            voice_id="en-US-ChristopherNeural",
            trim_silence=True,
            style_bible_suffix=(
                "Deep-space data visualization race, glowing colored meteor trails, live HUD date and NO.1 leader counter, "
                "overtake shockwave rings, high-energy pacing"
            ),
            source_video="video-mau1.mp4",
            locked=True,
        ),
        StylePreset(
            id="dark_documentary_2d",
            name="Cinematic 2D Documentary",
            description="Phong cách phim tài liệu hoạt hình 2D điện ảnh (Fern/Lemmino), ánh sáng có chiều sâu, nhịp 3–7.5s.",
            visual_mode="2d_documentary",
            aspect_ratio="16:9",
            bg_color="#081B29",
            text_color="#F1F5F9",
            accent_color="#C93B2B",
            font_family="Inter, sans-serif",
            min_cut_sec=2.5,
            max_cut_sec=7.5,
            camera_style="cinematic_parallax",
            music_mood="dark_documentary",
            voice_id="en-US-ChristopherNeural",
            trim_silence=True,
            style_bible_suffix=(
                "Cinematic 2D animated documentary illustration, moody chiaroscuro lighting, "
                "foreground/midground/background depth layers, painterly texture, no text"
            ),
            locked=True,
        ),
    ]


def list_template_videos() -> list[dict[str, Any]]:
    """List video files placed in `video-template/`."""
    VIDEO_TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    items: list[dict[str, Any]] = []
    for path in sorted(VIDEO_TEMPLATE_DIR.iterdir()):
        if path.is_file() and path.suffix.lower() in _VIDEO_SUFFIXES:
            stat = path.stat()
            items.append({
                "filename": path.name,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "path": str(path),
            })
    return items


def list_style_presets() -> list[StylePreset]:
    """Return built-in presets merged with user-saved presets in `style_presets/`."""
    STYLE_PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    presets: dict[str, StylePreset] = {p.id: p for p in _builtin_presets()}
    for path in sorted(STYLE_PRESETS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            preset = StylePreset.model_validate(data)
            presets[preset.id] = preset
        except Exception:
            continue
    return list(presets.values())


def get_style_preset(preset_id: str) -> StylePreset | None:
    if not preset_id:
        return None
    for preset in list_style_presets():
        if preset.id == preset_id:
            return preset
    return None


def save_style_preset(preset: StylePreset) -> StylePreset:
    STYLE_PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    if not preset.id:
        preset.id = _slugify(preset.name)
    if not preset.created_at:
        preset.created_at = datetime.now(timezone.utc).isoformat()
    target = STYLE_PRESETS_DIR / f"{_slugify(preset.id)}.json"
    target.write_text(preset.model_dump_json(indent=2), encoding="utf-8")
    return preset


def delete_style_preset(preset_id: str) -> bool:
    target = STYLE_PRESETS_DIR / f"{_slugify(preset_id)}.json"
    if target.exists():
        target.unlink()
        return True
    return False


def _probe_basic_media(video_path: Path) -> dict[str, Any]:
    completed = subprocess.run(
        [
            FFPROBE_BIN,
            "-v", "error",
            "-show_entries", "format=duration:stream=codec_type,width,height",
            "-of", "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    payload = json.loads(completed.stdout)
    video = next((s for s in payload.get("streams", []) if s.get("codec_type") == "video"), {})
    duration = float(payload.get("format", {}).get("duration", 0.0) or 0.0)
    width = int(video.get("width") or 1920)
    height = int(video.get("height") or 1080)
    return {"duration_sec": round(duration, 2), "width": width, "height": height}


def _sample_palette_from_video(video_path: Path, duration_sec: float) -> dict[str, Any]:
    """Extract up to 4 evenly-spaced frames and estimate light/dark theme and colors."""
    timestamps = [
        round(duration_sec * frac, 2)
        for frac in (0.15, 0.4, 0.65, 0.85)
        if duration_sec * frac > 0.2
    ] or [0.5]

    luminances: list[float] = []
    bg_samples: list[tuple[int, int, int]] = []
    accent_samples: list[tuple[int, int, int]] = []

    with tempfile.TemporaryDirectory(prefix="style-frames-") as tmp_dir:
        for idx, ts in enumerate(timestamps):
            frame_path = Path(tmp_dir) / f"frame_{idx}.jpg"
            cmd = [
                FFMPEG_BIN, "-y", "-ss", str(ts), "-i", str(video_path),
                "-frames:v", "1", "-q:v", "4", str(frame_path),
            ]
            res = subprocess.run(cmd, capture_output=True, timeout=20)
            if res.returncode != 0 or not frame_path.exists():
                continue
            with Image.open(frame_path) as img:
                small = img.convert("RGB").resize((64, 64))
                pixels = list(small.getdata())
                avg_r = sum(p[0] for p in pixels) / len(pixels)
                avg_g = sum(p[1] for p in pixels) / len(pixels)
                avg_b = sum(p[2] for p in pixels) / len(pixels)
                lum = 0.2126 * avg_r + 0.7152 * avg_g + 0.0722 * avg_b
                luminances.append(lum)
                bg_samples.append((int(avg_r), int(avg_g), int(avg_b)))
                # Pick highest-saturation pixel as accent candidate
                best = max(pixels, key=lambda p: max(p) - min(p))
                if (max(best) - min(best)) > 40:
                    accent_samples.append(best)

    mean_lum = sum(luminances) / len(luminances) if luminances else 40.0
    is_light = mean_lum >= 145.0
    if is_light:
        bg_hex = "#F8FAFC"
        text_hex = "#0F172A"
    elif bg_samples:
        r = sum(c[0] for c in bg_samples) // len(bg_samples)
        g = sum(c[1] for c in bg_samples) // len(bg_samples)
        b = sum(c[2] for c in bg_samples) // len(bg_samples)
        bg_hex = f"#{r:02X}{g:02X}{b:02X}"
        text_hex = "#F8FAFC"
    else:
        bg_hex = "#081B29"
        text_hex = "#F8FAFC"

    if accent_samples:
        ar = sum(c[0] for c in accent_samples) // len(accent_samples)
        ag = sum(c[1] for c in accent_samples) // len(accent_samples)
        ab = sum(c[2] for c in accent_samples) // len(accent_samples)
        accent_hex = f"#{ar:02X}{ag:02X}{ab:02X}"
    else:
        accent_hex = "#2563EB" if is_light else "#C93B2B"

    return {
        "is_light": is_light,
        "bg_color": bg_hex,
        "text_color": text_hex,
        "accent_color": accent_hex,
    }


def extract_style_preset_from_video(video_path: Path, name: str = "") -> StylePreset:
    """Analyze a local reference video and return a structured StylePreset."""
    if not video_path.exists():
        raise FileNotFoundError(f"Không tìm thấy video mẫu: {video_path}")

    media = _probe_basic_media(video_path)
    palette = _sample_palette_from_video(video_path, media["duration_sec"])
    aspect_ratio = "9:16" if media["height"] > media["width"] else "16:9"
    is_light = palette["is_light"]

    preset_name = name.strip() or f"Style từ {video_path.stem}"
    preset_id = _slugify(preset_name)
    metrics = inspect_reference(video_path, media["duration_sec"], media["width"], media["height"])
    visual_mode, confident = classify_reference(metrics)
    camera_style = "spring_ui" if confident else "hybrid"
    music_mood = "upbeat" if visual_mode == "data_race" else "tech_explainer" if is_light else "dark_documentary"
    beat = metrics["beat_sec"] or (3 if confident else 5)
    min_cut = round(max(1.2, min(beat * .6, 3.0)), 2)
    max_cut = round(max(3.0, min(beat * 1.65, 8.0)), 2)

    style_bible = (
        f"Reference-matched {visual_mode} style from {video_path.name}: "
        f"canvas {palette['bg_color']}, ink {palette['text_color']}, accent {palette['accent_color']}, "
        f"pacing {min_cut:.1f}-{max_cut:.1f}s per beat"
    )

    return StylePreset(
        id=preset_id,
        name=preset_name,
        description=(
            f"Giải phẫu tự động từ {video_path.name} ({media['width']}x{media['height']}, "
            f"{media['duration_sec']:.0f}s, nền {'sáng' if is_light else 'tối'})."
        ),
        visual_mode=visual_mode,
        aspect_ratio=aspect_ratio,
        bg_color=palette["bg_color"],
        text_color=palette["text_color"],
        accent_color=palette["accent_color"],
        font_family="Inter, sans-serif",
        min_cut_sec=min_cut,
        max_cut_sec=max_cut,
        camera_style=camera_style,
        music_mood=music_mood,
        voice_id="en-US-ChristopherNeural",
        trim_silence=True,
        style_bible_suffix=style_bible,
        source_video=video_path.name,
        locked=confident,
        measurements=metrics,
        created_at=datetime.now(timezone.utc).isoformat(),
    )
