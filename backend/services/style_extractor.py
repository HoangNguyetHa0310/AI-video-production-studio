"""Deep Style Blueprint (`StyleDNA`) extractor and StylePreset persistence.

Analyzes local reference videos in `video-template/` (or uploaded files) using
FFprobe/FFmpeg + OpenCV/Pillow visual grammar features + optional Gemini Vision
to produce a reusable multi-style `StylePreset` with `StyleDNA` and reference frames.
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from PIL import Image, ImageStat

from backend.config import FFMPEG_BIN, FFPROBE_BIN, STYLE_PRESETS_DIR, VIDEO_TEMPLATE_DIR, get_settings
from backend.models import StyleDNA, StylePreset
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
            style_dna=StyleDNA(
                engine_family="minimal_explainer",
                recommended_provider="line_art",
                visual_style_key="kurzgesagt_vector",
                caption_style="minimal_clean",
                character_head_scale=0.95,
                stroke_width=5.5,
                face_fill="#FFFFFF",
                ink_color="#0F172A",
                vignette_strength=0.15,
                motion_intensity="dynamic",
                atmosphere_palette=["#F8FAFC", "#EFF6FF", "#2563EB", "#0F172A"],
                vision_summary_vi="Đồ họa giải thích thẻ UI nền sáng, chữ sắc nét, chuyển động nhanh gọn.",
            ),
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
            style_dna=StyleDNA(
                engine_family="data_motion",
                recommended_provider="line_art",
                visual_style_key="dark_historical_2d",
                caption_style="dark_glass",
                character_head_scale=1.0,
                stroke_width=5.0,
                face_fill="#F8FAFC",
                ink_color="#0F172A",
                vignette_strength=0.45,
                motion_intensity="dynamic",
                atmosphere_palette=["#030712", "#0F172A", "#38BDF8", "#A855F7"],
                vision_summary_vi="Đồ họa đua dữ liệu không gian sâu kèm HUD thứ hạng trực tiếp.",
            ),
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
            style_dna=StyleDNA(
                engine_family="cinematic_2d",
                recommended_provider="auto",
                visual_style_key="dark_historical_2d",
                caption_style="karaoke_pill",
                character_head_scale=0.92,
                stroke_width=6.5,
                face_fill="#E2E8F0",
                ink_color="#0B1118",
                vignette_strength=0.72,
                motion_intensity="calm",
                atmosphere_palette=["#081B29", "#152B42", "#C93B2B", "#F1F5F9"],
                vision_summary_vi="Phim tài liệu minh họa 2D điện ảnh có chiều sâu ánh sáng chiaroscuro.",
            ),
        ),
    ]


def infer_style_dna(
    metrics: dict[str, float],
    visual_mode: str,
    bg_color: str,
    text_color: str,
    accent_color: str,
    source_video: str = "",
    reference_frames: list[str] | None = None,
) -> StyleDNA:
    """Deterministically infer `StyleDNA` from OpenCV visual grammar metrics."""
    src_low = (source_video or "").lower()
    is_light = metrics.get("light", 0.0) >= 0.65
    flat_cartoon = metrics.get("flat_cartoon", 0.0)
    ink_outline = metrics.get("ink_outline", 0.0)
    pure_dark = metrics.get("pure_dark_bg", 0.0)
    white_sub = metrics.get("white_sub_box", 0.0)
    brightness = metrics.get("brightness", 60.0)

    # 1. Data-driven Star-Trail / Leaderboard Race
    if visual_mode == "data_race" or (metrics.get("multiple", 0) >= 0.70 and metrics.get("hud", 0) >= 0.60 and not is_light):
        return StyleDNA(
            engine_family="data_motion",
            recommended_provider="line_art",
            visual_style_key="dark_historical_2d",
            caption_style="dark_glass",
            character_head_scale=1.0,
            stroke_width=5.0,
            face_fill="#F8FAFC",
            ink_color="#0F172A",
            vignette_strength=0.45,
            motion_intensity="dynamic",
            atmosphere_palette=[bg_color, "#0F172A", accent_color, text_color],
            reference_frames=list(reference_frames or [])[:4],
            vision_summary_vi="Đồ họa đua dữ liệu chuyển động nhanh trên nền tối kèm HUD trực tiếp.",
        )

    # 2. Clean UI / Minimal Stickman Explainer (pure dark black stage OR crisp light UI cards)
    if visual_mode == "motion_graphic_ui" or (pure_dark >= 0.70 and white_sub < 0.25 and brightness < 32):
        return StyleDNA(
            engine_family="minimal_explainer",
            recommended_provider="line_art",
            visual_style_key="kurzgesagt_vector" if is_light else "dark_historical_2d",
            caption_style="minimal_clean" if is_light else "karaoke_pill",
            character_head_scale=0.95,
            stroke_width=5.0,
            face_fill="#FFFFFF" if is_light else "#F5F8F5",
            ink_color="#0F172A" if is_light else "#080C0D",
            vignette_strength=0.18 if is_light else 0.35,
            motion_intensity="moderate",
            atmosphere_palette=[bg_color, accent_color, text_color],
            reference_frames=list(reference_frames or [])[:4],
            vision_summary_vi=(
                "Đồ họa giải thích thẻ UI nền sáng tối giản."
                if is_light
                else "Hoạt hình nét vẽ giải thích tối giản trên sân khấu nền đen kèm tiêu đề nhấn."
            ),
        )

    # 3. 2D Indie Character Cartoon / Storytime (Bouzuu, Gấu Review, Odd1sOut, Domics)
    is_comic_2d = (
        white_sub >= 0.18
        or (flat_cartoon >= 0.56 and ink_outline >= 0.012)
        or any(k in src_low for k in ("bouzuu", "gau-review", "gaureview", "comic", "cartoon", "storytime"))
        or (38.0 <= brightness <= 125.0 and metrics.get("multiple", 0.0) < 0.45)
    )
    if is_comic_2d:
        stroke = round(min(10.5, max(6.5, 7.2 + ink_outline * 42.0)), 1)
        face_hex = "#FFFFFF" if is_light else "#ECEFED"
        vig = 0.25 if is_light else 0.68
        cap = "white_box" if (white_sub >= 0.12 or not is_light) else "minimal_clean"
        return StyleDNA(
            engine_family="comic_rig_2d",
            recommended_provider="bouzuu_comic",
            visual_style_key="bouzuu_comic_2d",
            caption_style=cap,  # type: ignore[arg-type]
            character_head_scale=1.04 if not is_light else 0.98,
            stroke_width=stroke,
            face_fill=face_hex,
            ink_color="#111416",
            vignette_strength=vig,
            motion_intensity="moderate",
            atmosphere_palette=[bg_color, "#2D383F", accent_color, face_hex],
            reference_frames=list(reference_frames or [])[:4],
            vision_summary_vi=(
                f"Hoạt hình 2D nhân vật đầu tròn viền mực đen dày ({stroke}px), "
                f"tông nền {bg_color}, phụ đề {'hộp trắng chữ đen' if cap == 'white_box' else 'tối giản'}."
            ),
        )

    # 4. Rich Cinematic 2D Illustrated Documentary (Fern, Lemmino, Imperial, Noir)
    return StyleDNA(
        engine_family="cinematic_2d",
        recommended_provider="auto",
        visual_style_key="noir_thriller_2d" if brightness < 42 else "dark_historical_2d",
        caption_style="karaoke_pill",
        character_head_scale=0.92,
        stroke_width=6.5,
        face_fill="#E2E8F0",
        ink_color="#0E1318",
        vignette_strength=0.74,
        motion_intensity="calm",
        atmosphere_palette=[bg_color, accent_color, text_color],
        reference_frames=list(reference_frames or [])[:4],
        vision_summary_vi="Phim tài liệu minh họa 2D điện ảnh giàu chiều sâu ánh sáng và chuyển động parallax.",
    )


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


def _backfill_legacy_preset_dna(preset: StylePreset) -> StylePreset:
    """Upgrade pre-v17 saved presets in memory so legacy JSON files immediately gain accurate StyleDNA."""
    raw_fields = preset.model_fields_set
    if "style_dna" in raw_fields and preset.style_dna.vision_summary_vi:
        return preset
    refs = [
        p.name
        for p in sorted(STYLE_PRESETS_DIR.glob(f"{_slugify(preset.id)}_ref_*.jpg"))
        if p.is_file()
    ]
    preset.style_dna = infer_style_dna(
        metrics=preset.measurements or {},
        visual_mode=preset.visual_mode,
        bg_color=preset.bg_color,
        text_color=preset.text_color,
        accent_color=preset.accent_color,
        source_video=preset.source_video,
        reference_frames=refs,
    )
    return preset


def list_style_presets() -> list[StylePreset]:
    """Return built-in presets merged with user-saved presets in `style_presets/`."""
    STYLE_PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    presets: dict[str, StylePreset] = {p.id: p for p in _builtin_presets()}
    for path in sorted(STYLE_PRESETS_DIR.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            has_explicit_dna = "style_dna" in data and bool((data.get("style_dna") or {}).get("vision_summary_vi"))
            preset = StylePreset.model_validate(data)
            if not has_explicit_dna:
                preset = _backfill_legacy_preset_dna(preset)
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
    slug = _slugify(preset_id)
    target = STYLE_PRESETS_DIR / f"{slug}.json"
    for extra in STYLE_PRESETS_DIR.glob(f"{slug}_ref_*.jpg"):
        extra.unlink(missing_ok=True)
    (STYLE_PRESETS_DIR / f"{slug}.jpg").unlink(missing_ok=True)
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


def _extract_reference_frames_and_palette(
    video_path: Path,
    duration_sec: float,
    preset_id: str,
) -> tuple[dict[str, Any], list[Path]]:
    """Sample 6 candidate timestamps, keep the 3 richest non-black reference frames, and compute palette."""
    STYLE_PRESETS_DIR.mkdir(parents=True, exist_ok=True)
    timestamps = [
        round(duration_sec * frac, 2)
        for frac in (0.12, 0.28, 0.44, 0.60, 0.76, 0.88)
        if duration_sec * frac > 0.2
    ] or [0.5]

    luminances: list[float] = []
    bg_samples: list[tuple[int, int, int]] = []
    accent_samples: list[tuple[int, int, int]] = []
    scored_frames: list[tuple[float, Image.Image]] = []

    with tempfile.TemporaryDirectory(prefix="style-frames-") as tmp_dir:
        for idx, ts in enumerate(timestamps):
            frame_path = Path(tmp_dir) / f"frame_{idx}.jpg"
            cmd = [
                FFMPEG_BIN, "-y", "-ss", str(ts), "-i", str(video_path),
                "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", str(frame_path),
            ]
            res = subprocess.run(cmd, capture_output=True, timeout=20)
            if res.returncode != 0 or not frame_path.exists():
                continue
            with Image.open(frame_path) as img:
                rgb = img.convert("RGB").copy()
                stat = ImageStat.Stat(rgb)
                std_score = sum(stat.stddev) / 3.0
                mean_score = sum(stat.mean) / 3.0
                # Prefer visually rich, non-black, non-blown-out frames
                richness = std_score * (1.0 if 18.0 <= mean_score <= 235.0 else 0.25)
                scored_frames.append((richness, rgb))

                small = rgb.resize((64, 64))
                pixels = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
                avg_r = sum(p[0] for p in pixels) / len(pixels)
                avg_g = sum(p[1] for p in pixels) / len(pixels)
                avg_b = sum(p[2] for p in pixels) / len(pixels)
                lum = 0.2126 * avg_r + 0.7152 * avg_g + 0.0722 * avg_b
                luminances.append(lum)
                bg_samples.append((int(avg_r), int(avg_g), int(avg_b)))
                best = max(pixels, key=lambda p: max(p) - min(p))
                if (max(best) - min(best)) > 40:
                    accent_samples.append(best)

    saved_refs: list[Path] = []
    if scored_frames:
        scored_frames.sort(key=lambda item: item[0], reverse=True)
        slug = _slugify(preset_id)
        for k, (_score, frame_im) in enumerate(scored_frames[:3]):
            ref_file = STYLE_PRESETS_DIR / f"{slug}_ref_{k}.jpg"
            frame_im.save(ref_file, format="JPEG", quality=86, optimize=True)
            saved_refs.append(ref_file)
        # Also save the sharpest representative frame as the main gallery preview `<slug>.jpg`
        preview_jpg = STYLE_PRESETS_DIR / f"{slug}.jpg"
        scored_frames[0][1].save(preview_jpg, format="JPEG", quality=88, optimize=True)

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

    palette = {
        "is_light": is_light,
        "bg_color": bg_hex,
        "text_color": text_hex,
        "accent_color": accent_hex,
    }
    return palette, saved_refs


def extract_style_preset_from_video(video_path: Path, name: str = "") -> StylePreset:
    """Analyze a local reference video and return a structured StylePreset with StyleDNA."""
    if not video_path.exists():
        raise FileNotFoundError(f"Không tìm thấy video mẫu: {video_path}")

    preset_name = name.strip() or f"Style từ {video_path.stem}"
    preset_id = _slugify(preset_name)
    media = _probe_basic_media(video_path)
    palette, ref_paths = _extract_reference_frames_and_palette(video_path, media["duration_sec"], preset_id)
    aspect_ratio = "9:16" if media["height"] > media["width"] else "16:9"
    is_light = palette["is_light"]

    metrics = inspect_reference(video_path, media["duration_sec"], media["width"], media["height"])
    visual_mode, confident = classify_reference(metrics)
    dna = infer_style_dna(
        metrics=metrics,
        visual_mode=visual_mode,
        bg_color=palette["bg_color"],
        text_color=palette["text_color"],
        accent_color=palette["accent_color"],
        source_video=video_path.name,
        reference_frames=[p.name for p in ref_paths],
    )

    camera_style = "spring_ui" if confident or dna.engine_family in ("data_motion", "minimal_explainer") else "cinematic_parallax"
    music_mood = "upbeat" if visual_mode == "data_race" else ("tech_explainer" if is_light else "dark_documentary")
    beat = metrics["beat_sec"] or (3 if confident else 5)
    min_cut = round(max(1.2, min(beat * 0.6, 3.0)), 2)
    max_cut = round(max(3.0, min(beat * 1.65, 8.0)), 2)

    family_labels = {
        "comic_rig_2d": "2D Comic Nhân vật",
        "cinematic_2d": "2D Tài liệu Điện ảnh",
        "minimal_explainer": "2D Nét vẽ Giải thích",
        "data_motion": "Đua dữ liệu Động",
    }
    fam_vi = family_labels.get(dna.engine_family, "2D")

    style_bible = (
        f"Reference-matched {dna.engine_family} style from {video_path.name}: "
        f"canvas {palette['bg_color']}, ink {dna.ink_color}, accent {palette['accent_color']}, "
        f"stroke {dna.stroke_width}px, pacing {min_cut:.1f}-{max_cut:.1f}s per beat"
    )

    return StylePreset(
        id=preset_id,
        name=preset_name,
        description=(
            f"{fam_vi} · Giải phẫu từ {video_path.name} ({media['width']}×{media['height']}, "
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
        style_dna=dna,
        created_at=datetime.now(timezone.utc).isoformat(),
    )


async def enrich_style_preset_with_vision(preset: StylePreset) -> StylePreset:
    """Optionally refine `preset.style_dna` via Gemini Vision (`gemini-3-flash-preview`) using extracted frames."""
    settings = get_settings()
    if not settings.gemini_api_key or not preset.style_dna.reference_frames:
        return preset

    parts: list[dict[str, Any]] = [
        {
            "text": (
                "Analyze these reference frames extracted from a YouTube/TikTok template video and classify its visual grammar.\n"
                "Return STRICT JSON ONLY with keys:\n"
                '{"engine_family": "comic_rig_2d"|"cinematic_2d"|"minimal_explainer"|"data_motion", '
                '"caption_style": "white_box"|"dark_glass"|"karaoke_pill"|"minimal_clean", '
                '"stroke_width": 3.0..12.0, "character_head_scale": 0.8..1.25, '
                '"face_fill": "#RRGGBB", "ink_color": "#RRGGBB", '
                '"style_bible_en": "concise 25-word English visual style prompt", '
                '"vision_summary_vi": "1 câu tiếng Việt mô tả chính xác phong cách hình ảnh và phụ đề"}'
            )
        }
    ]
    loaded = 0
    for fname in preset.style_dna.reference_frames[:3]:
        fpath = STYLE_PRESETS_DIR / Path(fname).name
        if fpath.is_file():
            parts.append(
                {
                    "inline_data": {
                        "mime_type": "image/jpeg",
                        "data": base64.b64encode(fpath.read_bytes()).decode("ascii"),
                    }
                }
            )
            loaded += 1
    if not loaded:
        return preset

    model = settings.gemini_vision_model or "gemini-3-flash-preview"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        async with httpx.AsyncClient(timeout=18.0) as client:
            resp = await client.post(
                url,
                headers={"x-goog-api-key": settings.gemini_api_key, "Content-Type": "application/json"},
                json={"contents": [{"parts": parts}], "generationConfig": {"temperature": 0.1}},
            )
        if resp.status_code != 200:
            return preset
        cand_parts = (resp.json().get("candidates") or [{}])[0].get("content", {}).get("parts") or []
        raw = "".join(str(p.get("text") or "") for p in cand_parts)
        cleaned = re.sub(r"```(?:json)?\s*|\s*```", "", raw).strip()
        s, e = cleaned.find("{"), cleaned.rfind("}")
        if s == -1 or e <= s:
            return preset
        parsed = json.loads(cleaned[s : e + 1])

        dna = preset.style_dna
        fam = str(parsed.get("engine_family") or "")
        # Never override a high-confidence data_race detection from OpenCV
        if preset.visual_mode != "data_race" and fam in ("comic_rig_2d", "cinematic_2d", "minimal_explainer", "data_motion"):
            dna.engine_family = fam  # type: ignore[assignment]
            dna.recommended_provider = (
                "bouzuu_comic" if fam == "comic_rig_2d"
                else ("line_art" if fam in ("minimal_explainer", "data_motion") else "auto")
            )
            dna.visual_style_key = "bouzuu_comic_2d" if fam == "comic_rig_2d" else "dark_historical_2d"

        cap = str(parsed.get("caption_style") or "")
        if cap in ("white_box", "dark_glass", "karaoke_pill", "minimal_clean"):
            dna.caption_style = cap  # type: ignore[assignment]
        for key, lo, hi in (("stroke_width", 2.0, 14.0), ("character_head_scale", 0.7, 1.35)):
            try:
                val = float(parsed.get(key))
                if lo <= val <= hi:
                    setattr(dna, key, round(val, 2))
            except (TypeError, ValueError):
                pass
        for color_key in ("face_fill", "ink_color"):
            cval = str(parsed.get(color_key) or "").strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", cval):
                setattr(dna, color_key, cval)
        if parsed.get("vision_summary_vi"):
            dna.vision_summary_vi = str(parsed["vision_summary_vi"]).strip()[:220]
        if parsed.get("style_bible_en"):
            preset.style_bible_suffix = f"{parsed['style_bible_en'].strip()}. {preset.style_bible_suffix}"[:360]
    except Exception:
        pass
    return preset
