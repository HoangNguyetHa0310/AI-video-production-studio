from __future__ import annotations

import base64
import hashlib
import subprocess
import urllib.parse
from io import BytesIO
from pathlib import Path
import httpx
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from backend.config import CHROME_BIN, get_settings
from backend.models import Shot
from backend.services.llm_director import generate_svg_illustration_for_shot

def _rasterize_svg_to_png(svg_code: str, out_png: Path, width: int, height: int) -> Path:
    """Renders a self-contained SVG scene into a razor-sharp 1080p PNG via local Chrome Headless."""
    out_png.parent.mkdir(parents=True, exist_ok=True)
    html_wrapper = out_png.with_suffix(".render.html")
    html_doc = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html, body {{
    width: {width}px;
    height: {height}px;
    overflow: hidden;
    background: #050B14;
  }}
  svg {{
    width: {width}px;
    height: {height}px;
    display: block;
  }}
</style>
</head>
<body>
{svg_code}
</body>
</html>"""
    html_wrapper.write_text(html_doc, encoding="utf-8")
    try:
        chrome_args = [
            CHROME_BIN,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--window-size={width},{height}",
            f"--screenshot={out_png}",
            f"file://{html_wrapper}",
        ]
        if get_settings().chrome_no_sandbox:
            chrome_args.insert(1, "--no-sandbox")
        subprocess.run(
            chrome_args,
            check=True,
            capture_output=True,
            timeout=25,
        )
    finally:
        html_wrapper.unlink(missing_ok=True)

    if not out_png.exists() or out_png.stat().st_size < 1000:
        raise RuntimeError("Chrome headless không xuất được ảnh PNG từ SVG.")
    return out_png


async def _try_gemini_imagen(prompt: str, width: int, height: int, api_key: str) -> bytes | None:
    aspect = "9:16" if height > width else "16:9"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/imagen-3.0-generate-002:predict?key={api_key}"
    payload = {
        "instances": [{"prompt": prompt}],
        "parameters": {"sampleCount": 1, "aspectRatio": aspect},
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post(url, json=payload)
        if resp.status_code == 200:
            preds = resp.json().get("predictions", [])
            if preds and "bytesBase64Encoded" in preds[0]:
                return base64.b64decode(preds[0]["bytesBase64Encoded"])
    return None


async def _try_fal_flux(prompt: str, width: int, height: int, fal_key: str) -> bytes | None:
    size_preset = "portrait_16_9" if height > width else "landscape_16_9"
    headers = {"Authorization": f"Key {fal_key}", "Content-Type": "application/json"}
    payload = {"prompt": prompt, "image_size": size_preset, "num_images": 1}
    async with httpx.AsyncClient(timeout=45.0) as client:
        resp = await client.post("https://fal.run/fal-ai/flux/schnell", headers=headers, json=payload)
        if resp.status_code == 200:
            images = resp.json().get("images", [])
            if images and images[0].get("url"):
                img_resp = await client.get(images[0]["url"])
                if img_resp.status_code == 200:
                    return img_resp.content
    return None


async def _try_free_pollinations_flux(prompt: str, width: int, height: int, seed: int) -> bytes | None:
    # Retain the full art direction, including the style bible at the end.
    encoded = urllib.parse.quote(" ".join(prompt.split()), safe="")
    # Ask for the real render size: a 1280x720 request upscaled to 1920x1080
    # was the main reason free-tier shots looked soft on the timeline.
    req_w = min(2048, max(512, width))
    req_h = min(2048, max(512, height))
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={req_w}&height={req_h}&nologo=true&seed={seed}"
    async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "CineBoardStudio/1.0"})
        if resp.status_code == 200 and "image" in (resp.headers.get("content-type") or ""):
            if len(resp.content) > 8000:
                return resp.content
    return None


def _save_and_upscale_image(raw_bytes: bytes, out_png: Path, width: int, height: int) -> Path:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(BytesIO(raw_bytes)) as im:
        rgb = im.convert("RGB")
        resized = rgb.resize((width, height), Image.Resampling.LANCZOS)
        metadata = PngInfo()
        metadata.add_text("cineboard_original_size", f"{im.width}x{im.height}")
        resized.save(out_png, format="PNG", optimize=True, pnginfo=metadata)
    return out_png


def limit_artwork_zoom(path: Path, source: str) -> bool:
    """Old free images may already have been enlarged from 720p on disk."""
    with Image.open(path) as image:
        original = image.info.get("cineboard_original_size", "")
        if isinstance(original, str) and original.count("x") == 1:
            w, h = original.split("x")
            if w.isdecimal() and h.isdecimal():
                return int(w) < image.width or int(h) < image.height or min(image.size) < 1080
        return source == "flux_2d_free" or min(image.size) < 1080


async def generate_visual_for_shot(
    shot: Shot,
    out_png: Path,
    aspect_ratio: str = "16:9",
    visual_style: str = "dark_historical_2d",
    visual_provider: str = "auto",
    variation_nonce: int = 0,
) -> tuple[Path, str, str]:
    """
    Generates 1080p 2D artwork for a `2d_cinematic` shot using a resilient multi-tier cascade:
      1. Google Imagen 3 (if GEMINI_API_KEY configured & provider != svg_2d)
      2. fal.ai Flux Schnell (if FAL_KEY configured & provider != svg_2d)
      3. Free Pollinations Flux (auto/ai_image only when both image keys are absent)
      4. Claude Sonnet 5.5 Bespoke Multi-Layer 2D Vector Graphic-Novel Illustration + Chrome 1080p Rasterizer
    """
    width = 1080 if aspect_ratio == "9:16" else 1920
    height = 1920 if aspect_ratio == "9:16" else 1080
    settings = get_settings()
    prompt = shot.art_prompt_en or shot.visual_description_vi
    seed = int(hashlib.md5(f"{shot.shot_id}-{variation_nonce}".encode()).hexdigest()[:6], 16)
    failed: list[str] = []

    if visual_provider != "svg_2d":
        if settings.gemini_api_key:
            try:
                img_bytes = await _try_gemini_imagen(prompt, width, height, settings.gemini_api_key)
                if img_bytes:
                    return _save_and_upscale_image(img_bytes, out_png, width, height), "gemini_imagen3", ""
            except Exception:
                pass
            failed.append("Gemini Imagen")

        if settings.fal_key:
            try:
                img_bytes = await _try_fal_flux(prompt, width, height, settings.fal_key)
                if img_bytes:
                    return _save_and_upscale_image(img_bytes, out_png, width, height), "fal_flux_schnell", _fallback_warning(failed)
            except Exception:
                pass
            failed.append("fal.ai")

        # The free tier is a last resort: with a real key configured we would
        # rather use the Claude vector illustration than ship a soft free image.
        if visual_provider in ("auto", "ai_image") and not (settings.gemini_api_key or settings.fal_key):
            try:
                img_bytes = await _try_free_pollinations_flux(prompt, width, height, seed=seed)
                if img_bytes:
                    note = "Đang dùng ảnh miễn phí từ Pollinations; thêm GEMINI_API_KEY hoặc FAL_KEY để có hình nét hơn."
                    return _save_and_upscale_image(img_bytes, out_png, width, height), "flux_2d_free", note
            except Exception:
                pass
            failed.append("Pollinations")

    # Guaranteed high-precision 2D Graphic-Novel Vector Illustration via Claude + Chrome 1080p
    svg_code, procedural = await generate_svg_illustration_for_shot(
        shot=shot,
        width=width,
        height=height,
        visual_style=visual_style,
    )
    out_svg = out_png.with_suffix(".svg")
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    out_svg.write_text(svg_code, encoding="utf-8")
    _rasterize_svg_to_png(svg_code, out_png, width, height)
    warning = _fallback_warning(failed)
    if procedural:
        warning = (warning + " " if warning else "") + "Không tạo được SVG bằng LLM; đang dùng hình minh họa dự phòng đơn giản."
    return out_png, "procedural_svg" if procedural else "claude_2d_vector", warning


def _fallback_warning(failed: list[str]) -> str:
    if not failed:
        return ""
    return "Không nhận được ảnh hợp lệ từ " + ", ".join(failed) + "; đã dùng nguồn dự phòng. Kiểm tra kết nối, khóa hoặc trạng thái dịch vụ."
