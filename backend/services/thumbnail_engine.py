"""YouTube 1280x720 thumbnail generator using Pillow."""
from __future__ import annotations

import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def generate_youtube_thumbnail(
    title: str,
    out_path: Path,
    source_image_path: Path | None = None,
    bg_color: str = "#081B29",
    accent_color: str = "#C93B2B",
) -> Path:
    """Create a 1280x720 YouTube thumbnail from a hero frame + high-contrast title."""
    width, height = 1280, 720
    if source_image_path and source_image_path.exists():
        with Image.open(source_image_path) as img:
            base = img.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    else:
        base = Image.new("RGB", (width, height), color=bg_color)

    # Add bottom-left dark gradient scrim for crisp title readability
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw_ov = ImageDraw.Draw(overlay)
    for y in range(int(height * 0.35), height):
        alpha = int(215 * ((y - height * 0.35) / (height * 0.65)))
        draw_ov.line([(0, y), (width, y)], fill=(5, 10, 20, alpha))

    composed = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    draw = ImageDraw.Draw(composed)

    # Accent bar
    draw.rectangle([(64, height - 240), (140, height - 228)], fill=accent_color)

    # Wrapped bold title (max 2 lines)
    font = _load_font(68)
    clean_title = (title or "UNTITLED VIDEO").strip().upper()
    lines = textwrap.wrap(clean_title, width=22)[:2]
    y_cursor = height - 205
    for line in lines:
        draw.text((66, y_cursor + 3), line, font=font, fill="#000000")
        draw.text((64, y_cursor), line, font=font, fill="#FFFFFF")
        y_cursor += 82

    out_path.parent.mkdir(parents=True, exist_ok=True)
    composed.save(out_path, format="JPEG", quality=92)
    return out_path
