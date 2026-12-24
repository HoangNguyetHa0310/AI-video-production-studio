from __future__ import annotations

import asyncio
import base64
import sys
import os
import json
import shutil
import subprocess
import time
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from backend.config import CHROME_BIN, get_settings
from backend.models import Shot
from backend.services.llm_director import STYLE_BIBLE, generate_svg_illustration_for_shot

# Circuit breaker TTL (seconds) when a provider fails due to quota/billing exhaustion.
_PROVIDER_COOLDOWN_SEC = 180.0


@dataclass
class ProviderFailure:
    provider: str
    reason: str
    detail: str
    until_ts: float


_PROVIDER_COOLDOWN: dict[str, ProviderFailure] = {}


def reset_provider_health() -> None:
    """Clear cached quota/billing circuit breakers (useful after updating keys or in tests)."""
    _PROVIDER_COOLDOWN.clear()


def _mark_provider_cooldown(provider: str, reason: str, detail: str) -> None:
    _PROVIDER_COOLDOWN[provider] = ProviderFailure(
        provider=provider,
        reason=reason,
        detail=detail[:240],
        until_ts=time.monotonic() + _PROVIDER_COOLDOWN_SEC,
    )


def _active_cooldown(provider: str) -> ProviderFailure | None:
    entry = _PROVIDER_COOLDOWN.get(provider)
    if not entry:
        return None
    if time.monotonic() >= entry.until_ts:
        _PROVIDER_COOLDOWN.pop(provider, None)
        return None
    return entry


def get_provider_health_snapshot() -> dict[str, Any]:
    """Return configured image/vision providers and any active quota/billing cooldowns."""
    s = get_settings()

    def _entry(name: str, configured: bool, model: str) -> dict[str, Any]:
        cd = _active_cooldown(name)
        return {
            "configured": configured,
            "model": model,
            "status": (
                "unconfigured"
                if not configured
                else (f"cooldown:{cd.reason}" if cd else "ready")
            ),
            "detail": cd.detail if cd else "",
        }

    local = getattr(s, "llm_provider", "ollama") == "ollama"
    vector = "ollama_2d_vector" if local else "nhubcode_2d_vector"
    return {
        "auto_order": ["gemini", "openai", "fal", "mflux", vector],
        "providers": {
            "gemini": _entry("gemini", bool(s.gemini_api_key), s.gemini_image_model),
            "openai": _entry("openai", bool(s.openai_api_key), s.openai_image_model),
            "fal": _entry("fal", bool(s.fal_key), "fal-ai/flux/schnell"),
            "mflux": _mflux_health(),
            vector: ({"configured": True, "model": getattr(s, "ollama_model", "qwen3:4b"), "status": "local"}
                     if local else _entry(vector, bool(s.nhubcode_api_key), s.nhubcode_model)),
        },
        "vision_qa": {
            "provider": "gemini",
            "configured": bool(s.gemini_api_key),
            "model": s.gemini_vision_model,
        },
    }


def _dedupe_models(primary: str, fallbacks: list[str]) -> list[str]:
    ordered: list[str] = []
    for m in [primary, *fallbacks]:
        clean = (m or "").strip()
        if clean and clean not in ordered:
            ordered.append(clean)
    return ordered


def _build_art_prompt(base_prompt: str, visual_style: str, width: int, height: int) -> str:
    style_hint = STYLE_BIBLE.get(visual_style, STYLE_BIBLE["dark_historical_2d"])
    orientation = "vertical 9:16 portrait framing" if height > width else "widescreen 16:9 cinematic framing"
    cleaned = (base_prompt or "").strip()
    if style_hint[:28].lower() not in cleaned.lower():
        cleaned = f"{cleaned}. {style_hint}" if cleaned else style_hint
    return f"{cleaned}. {orientation}. Clean full-bleed artwork with zero embedded text, letters, or watermarks."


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


def _extract_gemini_inline_image(payload: dict[str, Any]) -> bytes | None:
    for cand in payload.get("candidates") or []:
        parts = (cand.get("content") or {}).get("parts") or []
        for part in parts:
            inline = part.get("inlineData") or part.get("inline_data")
            if inline and inline.get("data"):
                return base64.b64decode(inline["data"])
    return None


async def _try_gemini_native_image(
    prompt: str,
    width: int,
    height: int,
    api_key: str,
    primary_model: str = "gemini-3.1-flash-image",
    reference_images: list[tuple[str, bytes]] | None = None,
) -> tuple[bytes | None, str, str]:
    """Generate a raster image via Gemini Native Image Generation (`generateContent`).

    When `reference_images` (prior shots containing the same character) are provided,
    attaches them as inlineData so Gemini preserves exact face, gender, hair, and outfit.
    Returns `(image_bytes_or_None, source_tag, failure_note)`.
    """
    aspect = "9:16" if height > width else "16:9"
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}
    models = _dedupe_models(
        primary_model,
        ["gemini-3.1-flash-image", "gemini-3-pro-image", "gemini-2.5-flash-image"],
    )

    parts: list[dict[str, Any]] = []
    refs = list(reference_images or [])[:2]
    if refs:
        parts.append(
            {
                "text": (
                    "CHARACTER IDENTITY REFERENCE: Keep the EXACT same face, gender, hairstyle, "
                    "clothing colors, and 2D illustration style of the character(s) shown in the "
                    "following reference image(s). Change ONLY the pose, expression, camera angle, "
                    "and background to match the new scene below."
                )
            }
        )
        for label, img_data in refs:
            if label:
                parts.append({"text": f"Reference for {label}:"})
            parts.append(
                {
                    "inlineData": {
                        "mimeType": "image/png",
                        "data": base64.b64encode(img_data).decode("ascii"),
                    }
                }
            )
    parts.append({"text": prompt})

    last_note = ""
    quota_hits = 0
    async with httpx.AsyncClient(timeout=60.0) as client:
        for model in models:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            bodies = [
                {
                    "contents": [{"parts": parts}],
                    "generationConfig": {
                        "responseModalities": ["IMAGE"],
                        "imageConfig": {"aspectRatio": aspect},
                    },
                },
                {
                    "contents": [{"parts": parts}],
                    "generationConfig": {"responseModalities": ["IMAGE"]},
                },
            ]
            for idx, body in enumerate(bodies):
                resp = await client.post(url, headers=headers, json=body)
                if resp.status_code == 200:
                    img_bytes = _extract_gemini_inline_image(resp.json())
                    if img_bytes:
                        tag = f"gemini_{model.replace('-', '_').replace('.', '_')}"
                        return img_bytes, tag, ""
                    last_note = f"Gemini ({model}) không trả về dữ liệu ảnh."
                    break
                if resp.status_code == 400 and idx == 0:
                    # Retry once without imageConfig for older image models.
                    continue
                if resp.status_code == 429:
                    quota_hits += 1
                    body_txt = resp.text[:220]
                    if "Free Tier" in body_txt or "limit: 0" in body_txt or "quota" in body_txt.lower():
                        last_note = "Gemini Image chưa có hạn mức (Free Tier limit = 0; cần bật Pay-as-you-go tại AI Studio)"
                    else:
                        last_note = f"Gemini ({model}) bị giới hạn tốc độ (429)"
                    break
                if resp.status_code in (401, 403):
                    _mark_provider_cooldown("gemini", "auth", f"HTTP {resp.status_code}: kiểm tra GEMINI_API_KEY")
                    return None, "", "Gemini API key không hợp lệ hoặc bị từ chối (401/403)"
                if resp.status_code == 404:
                    last_note = f"Model {model} không khả dụng (404)"
                    break
                last_note = f"Gemini ({model}) lỗi HTTP {resp.status_code}"
                break

    if quota_hits >= len(models) and models:
        _mark_provider_cooldown("gemini", "quota", last_note)
    return None, "", last_note or "Gemini Image không trả về ảnh"


async def _try_openai_image(
    prompt: str,
    width: int,
    height: int,
    api_key: str,
    primary_model: str = "gpt-image-1",
) -> tuple[bytes | None, str, str]:
    """Generate a raster image via OpenAI Images API (`gpt-image-1` / `gpt-image-1-mini`).

    Returns `(image_bytes_or_None, source_tag, failure_note)`.
    """
    size = "1024x1536" if height > width else "1536x1024"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    models = _dedupe_models(primary_model, ["gpt-image-1", "gpt-image-1-mini"])

    last_note = ""
    quota_hits = 0
    async with httpx.AsyncClient(timeout=75.0) as client:
        for model in models:
            payload = {
                "model": model,
                "prompt": prompt,
                "n": 1,
                "size": size,
                "quality": "medium",
            }
            resp = await client.post(
                "https://api.openai.com/v1/images/generations",
                headers=headers,
                json=payload,
            )
            if resp.status_code == 200:
                data = resp.json().get("data") or []
                if data:
                    if data[0].get("b64_json"):
                        raw = base64.b64decode(data[0]["b64_json"])
                        return raw, f"openai_{model.replace('-', '_')}", ""
                    if data[0].get("url"):
                        img_resp = await client.get(data[0]["url"])
                        if img_resp.status_code == 200:
                            return img_resp.content, f"openai_{model.replace('-', '_')}", ""
                last_note = f"OpenAI ({model}) không trả về dữ liệu ảnh."
                continue

            if resp.status_code == 429:
                quota_hits += 1
                body_txt = resp.text[:220]
                if "insufficient_quota" in body_txt or "no credits" in body_txt.lower() or "billing" in body_txt.lower():
                    last_note = "OpenAI API hết credit (cần nạp credit tại platform.openai.com/settings/organization/billing)"
                    _mark_provider_cooldown("openai", "quota", last_note)
                    return None, "", last_note
                last_note = f"OpenAI ({model}) vượt giới hạn tốc độ (429)"
                continue
            if resp.status_code in (401, 403):
                _mark_provider_cooldown("openai", "auth", f"HTTP {resp.status_code}: kiểm tra OPENAI_API_KEY")
                return None, "", "OpenAI API key không hợp lệ hoặc bị từ chối (401/403)"
            last_note = f"OpenAI ({model}) lỗi HTTP {resp.status_code}"

    if quota_hits >= len(models) and models:
        _mark_provider_cooldown("openai", "quota", last_note)
    return None, "", last_note or "OpenAI Image không trả về ảnh"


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


def _save_and_upscale_image(raw_bytes: bytes, out_png: Path, width: int, height: int) -> Path:
    out_png.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(BytesIO(raw_bytes)) as im:
        rgb = im.convert("RGB")
        # Preserve aspect ratio via center-crop before resizing so artwork never stretches.
        src_ratio = rgb.width / max(1, rgb.height)
        dst_ratio = width / max(1, height)
        if abs(src_ratio - dst_ratio) > 0.03:
            if src_ratio > dst_ratio:
                new_w = int(round(rgb.height * dst_ratio))
                left = max(0, (rgb.width - new_w) // 2)
                rgb = rgb.crop((left, 0, left + new_w, rgb.height))
            else:
                new_h = int(round(rgb.width / dst_ratio))
                top = max(0, (rgb.height - new_h) // 2)
                rgb = rgb.crop((0, top, rgb.width, top + new_h))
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


def _str_key(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


_MFLUX_LOCK = asyncio.Semaphore(1)
_mflux_generated = False


def _mflux_bin() -> str | None:
    local = Path(sys.executable).with_name("mflux-generate")
    return str(local) if local.is_file() and os.access(local, os.X_OK) else shutil.which("mflux-generate")


def _is_mflux_available() -> bool:
    return bool(_mflux_bin())


def _mflux_health() -> dict[str, Any]:
    cache = Path(os.getenv("HF_HUB_CACHE", str(Path(os.getenv("HF_HOME", "~/.cache/huggingface")) / "hub"))).expanduser()
    cached = False
    for folder in cache.glob("models--*--*schnell*/snapshots/*"):
        indices = list(folder.glob("*/model.safetensors.index.json"))
        try:
            weights = [index.parent / part for index in indices
                       for part in set(json.loads(index.read_text())["weight_map"].values())]
            if len(indices) >= 4 and weights and all(path.is_file() for path in weights):
                cached = True
                break
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return {"configured": _is_mflux_available(), "model": "FLUX.1-schnell · 4 bit",
            "status": "generated" if _mflux_generated else "cli_only" if _is_mflux_available() else "unconfigured",
            "weights_detected": cached, "generated": _mflux_generated}


def illustration_available(settings: Any) -> bool:
    return any(_str_key(getattr(settings, field, "")) for field in
               ("gemini_api_key", "openai_api_key", "fal_key")) or (_is_mflux_available() and _mflux_health()["weights_detected"])



def _try_mflux_local(prompt: str, width: int, height: int, out_png: Path, seed: int = 0) -> bytes | None:
    """Runs local FLUX.1-schnell 4-bit via Apple MLX (`mflux-generate`) in an isolated subprocess."""
    bin_path = _mflux_bin()
    if not bin_path:
        return None
    # Keep generation resolution lightweight for 16GB Apple Silicon; upscaled cleanly afterward.
    gen_w, gen_h = (720, 1280) if height > width else (1280, 720)
    tmp_out = out_png.with_suffix(".mflux.png")
    cmd = [
        bin_path,
        "--model", "schnell",
        "--quantize", "4",
        "--steps", "4",
        "--width", str(gen_w),
        "--height", str(gen_h),
        "--prompt", prompt,
        "--output", str(tmp_out),
    ]
    if seed > 0:
        cmd.extend(["--seed", str(seed)])
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=240,
                       env={**os.environ, "HF_HUB_OFFLINE": "1"})
        if tmp_out.exists() and tmp_out.stat().st_size > 1000:
            return tmp_out.read_bytes()
    finally:
        tmp_out.unlink(missing_ok=True)
    return None


def _resolve_provider_order(visual_provider: str) -> list[str]:
    if visual_provider == "svg_2d":
        return []
    if visual_provider in ("mflux", "openai", "gemini"):
        return [visual_provider]
    if visual_provider == "pollinations":
        return ["pollinations"]
    if visual_provider in ("archive", "library", "line_art", "bouzuu_comic"):
        return []
    # "auto" or "ai_image": cloud APIs first, then local 0 USD mflux MLX, then free Pollinations Flux.
    return ["gemini", "openai", "fal", "mflux", "pollinations"]


_POLLINATIONS_LOCK = asyncio.Semaphore(1)


async def _try_pollinations_flux(
    art_prompt: str,
    width: int,
    height: int,
    seed: int = 42,
    character_hint: str = "",
) -> bytes | None:
    """Free, keyless 2D illustration generation via Pollinations.ai Flux (serialized to avoid 429 rate-limits)."""
    import urllib.parse

    gen_w = 576 if height > width else 1024
    gen_h = 1024 if height > width else 576
    # Put concise style + locked character identity FIRST so URL length never drops character consistency.
    style_prefix = ""
    if "bouzuu" in art_prompt.lower() or "round-head" in art_prompt.lower():
        style_prefix = "2D flat cartoon comic illustration, simple white round-head characters, thick black ink outlines, muted dark 2D background, no text: "
    scene_part = art_prompt.split("2D indie storytelling")[0].strip()
    char_prefix = (character_hint.strip() + " ") if character_hint and character_hint.strip().lower() not in scene_part.lower() else ""
    compact_prompt = (style_prefix + char_prefix + scene_part)[:680]
    encoded = urllib.parse.quote(compact_prompt, safe="")
    url = f"https://image.pollinations.ai/prompt/{encoded}?width={gen_w}&height={gen_h}&model=flux&nologo=true&seed={seed}"
    backoffs = (3.0, 6.0, 10.0, 15.0)
    async with _POLLINATIONS_LOCK:
        for attempt in range(len(backoffs) + 1):
            try:
                async with httpx.AsyncClient(timeout=httpx.Timeout(75, connect=15), follow_redirects=True) as client:
                    resp = await client.get(url)
                    ctype = (resp.headers.get("content-type") or "").lower()
                    if resp.status_code == 200 and ctype.startswith("image/") and len(resp.content) > 5000:
                        # Crop bottom 6% to strip any bottom-right watermark cleanly.
                        img = Image.open(BytesIO(resp.content)).convert("RGB")
                        iw, ih = img.size
                        cropped = img.crop((0, 0, iw, int(ih * 0.94)))
                        buf = BytesIO()
                        cropped.save(buf, format="PNG")
                        await asyncio.sleep(1.5)
                        return buf.getvalue()
                    if attempt < len(backoffs):
                        await asyncio.sleep(backoffs[attempt])
                        continue
            except httpx.HTTPError:
                if attempt < len(backoffs):
                    await asyncio.sleep(backoffs[attempt])
                    continue
    return None


async def generate_visual_for_shot(
    shot: Shot,
    out_png: Path,
    aspect_ratio: str = "16:9",
    visual_style: str = "dark_historical_2d",
    visual_provider: str = "auto",
    variation_nonce: int = 0,
    prompt_override: str = "",
    reference_images: list[tuple[str, bytes]] | None = None,
    character_hint: str = "",
    consistency_seed: int = 0,
) -> tuple[Path, str, str]:
    """
    Generates 1080p 2D artwork for a `2d_cinematic` shot (or SubShot) using a resilient multi-tier cascade:
      1. Gemini Native Image (`gemini-3.1-flash-image` -> `gemini-3-pro-image` -> `gemini-2.5-flash-image`)
      2. OpenAI Images (`gpt-image-1` -> `gpt-image-1-mini`)
      3. fal.ai Flux Schnell (if FAL_KEY configured)
      4. Local MFLUX. Vector sketches require explicit selection.
    """
    width = 1080 if aspect_ratio == "9:16" else 1920
    height = 1920 if aspect_ratio == "9:16" else 1080
    settings = get_settings()
    raw_prompt = (prompt_override or shot.art_prompt_en or shot.visual_description_vi).strip()
    art_prompt = _build_art_prompt(raw_prompt, visual_style, width, height)
    failed_notes: list[str] = []

    gemini_key = _str_key(getattr(settings, "gemini_api_key", ""))
    openai_key = _str_key(getattr(settings, "openai_api_key", ""))
    fal_key = _str_key(getattr(settings, "fal_key", ""))
    gemini_model = _str_key(getattr(settings, "gemini_image_model", "")) or "gemini-3.1-flash-image"
    openai_model = _str_key(getattr(settings, "openai_image_model", "")) or "gpt-image-1"

    for provider in _resolve_provider_order(visual_provider):
        if provider == "gemini" and gemini_key:
            cd = _active_cooldown("gemini")
            if cd:
                failed_notes.append(cd.detail or "Gemini đang tạm bỏ qua do hết hạn mức")
                continue
            try:
                img_bytes, src_tag, note = await _try_gemini_native_image(
                    art_prompt,
                    width,
                    height,
                    gemini_key,
                    gemini_model,
                    reference_images=reference_images,
                )
                if img_bytes:
                    return _save_and_upscale_image(img_bytes, out_png, width, height), src_tag, _fallback_warning(failed_notes)
                failed_notes.append(note or "Gemini Image")
            except Exception as exc:
                failed_notes.append(f"Gemini Image ({exc.__class__.__name__})")

        elif provider == "openai" and openai_key:
            cd = _active_cooldown("openai")
            if cd:
                failed_notes.append(cd.detail or "OpenAI đang tạm bỏ qua do hết credit")
                continue
            try:
                img_bytes, src_tag, note = await _try_openai_image(
                    art_prompt, width, height, openai_key, openai_model
                )
                if img_bytes:
                    return _save_and_upscale_image(img_bytes, out_png, width, height), src_tag, _fallback_warning(failed_notes)
                failed_notes.append(note or "OpenAI Image")
            except Exception as exc:
                failed_notes.append(f"OpenAI Image ({exc.__class__.__name__})")

        elif provider == "fal" and fal_key:
            try:
                img_bytes = await _try_fal_flux(art_prompt, width, height, fal_key)
                if img_bytes:
                    return _save_and_upscale_image(img_bytes, out_png, width, height), "fal_flux_schnell", _fallback_warning(failed_notes)
                failed_notes.append("fal.ai")
            except Exception as exc:
                failed_notes.append(f"fal.ai ({exc.__class__.__name__})")

        elif provider == "pollinations":
            try:
                if consistency_seed > 0:
                    seed = (consistency_seed + (variation_nonce % 17 if variation_nonce else 0)) % 999999 + 1
                else:
                    seed = abs(hash((shot.shot_id, variation_nonce, raw_prompt[:40]))) % 999999 + 1
                img_bytes = await _try_pollinations_flux(
                    art_prompt,
                    width,
                    height,
                    seed=seed,
                    character_hint=character_hint,
                )
                if img_bytes:
                    return _save_and_upscale_image(img_bytes, out_png, width, height), "pollinations_flux", _fallback_warning(failed_notes)
                failed_notes.append("Pollinations Flux")
            except Exception as exc:
                failed_notes.append(f"Pollinations Flux ({exc.__class__.__name__})")

        elif provider == "mflux" and _is_mflux_available():
            if not _mflux_health()["weights_detected"]:
                failed_notes.append("MFLUX chưa có đủ trọng số trong bộ nhớ đệm")
                continue
            try:
                global _mflux_generated
                async with _MFLUX_LOCK:
                    img_bytes = await asyncio.to_thread(_try_mflux_local, art_prompt, width, height, out_png, variation_nonce)
                if img_bytes:
                    path = await asyncio.to_thread(_save_and_upscale_image, img_bytes, out_png, width, height)
                    _mflux_generated = True
                    return path, "mflux_local_4bit", _fallback_warning(failed_notes)
                failed_notes.append("mflux local")
            except Exception as exc:
                failed_notes.append(f"mflux local ({exc.__class__.__name__})")

    if visual_provider == "mflux":
        reason = " · ".join(failed_notes) or "Không thấy CLI mflux-generate"
        raise RuntimeError(f"Chỉ dùng MFLUX cho ảnh. {reason}. Kiểm tra model và bộ nhớ máy.")

    if visual_provider != "svg_2d":
        reason = " · ".join(failed_notes) or "Chưa cấu hình nguồn ảnh khả dụng"
        raise RuntimeError(f"{reason}. Chọn ảnh từ máy hoặc thử lại.")

    # Sketch mode is explicit and cannot silently replace a production image.
    svg_shot = shot.model_copy(update={"art_prompt_en": raw_prompt}) if prompt_override else shot
    svg_code, procedural = await generate_svg_illustration_for_shot(
        shot=svg_shot,
        width=width,
        height=height,
        visual_style=visual_style,
    )
    out_svg = out_png.with_suffix(".svg")
    out_svg.parent.mkdir(parents=True, exist_ok=True)
    out_svg.write_text(svg_code, encoding="utf-8")
    await asyncio.to_thread(_rasterize_svg_to_png, svg_code, out_png, width, height)
    warning = _fallback_warning(failed_notes)
    if procedural:
        warning = (warning + " " if warning else "") + "Không tạo được SVG bằng LLM; đang dùng hình minh họa dự phòng đơn giản."
    vector = "nhubcode_2d_vector" if settings.llm_provider == "nhubcode" else "ollama_2d_vector"
    return out_png, "procedural_svg" if procedural else vector, warning


def _fallback_warning(failed: list[str]) -> str:
    if not failed:
        return ""
    deduped = list(dict.fromkeys(f for f in failed if f))
    return "Đã chuyển sang nguồn dự phòng vì: " + " | ".join(deduped) + "."
