"""Reusable local artwork and opt-in archival search. No generative API calls."""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import uuid
import unicodedata
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageStat

from backend.config import ROOT_DIR
from backend.services.openverse_client import search_openverse_images
from backend.services.visual_engine import _save_and_upscale_image

LIBRARY = ROOT_DIR / "image_library"
MAX_BYTES = 16 * 1024 * 1024
_SEARCH = asyncio.Semaphore(2)


def subject_query(text: str) -> str:
    """Remove camera directions, but keep all subject terms and proper names."""
    cleaned = re.sub(r"\b(?:(?:wide|aerial|medium|low angle|high angle|establishing|cinematic)[ -]+(?:shot|view)|"
                     r"close[ -]?up|top[ -]?down|panoramic view|bird.s eye view|zoom (?:in|out)|"
                     r"toàn cảnh|cận cảnh|trung cảnh|góc rộng)\b(?: of\b)?", " ", text, flags=re.I)
    return " ".join(re.findall(r"[^\W_]+", cleaned)[:6])[:100]


def terms(value: str) -> set[str]:
    text = unicodedata.normalize("NFC", value.casefold())
    return {word.removesuffix("s") if len(word) > 4 and word.isascii() else word
            for word in re.findall(r"[^\W_]+", text)
            if word not in {"the", "and", "with", "of", "in", "on", "a", "an", "và", "của", "trên"}}


def matches(query: str, title: str) -> bool:
    required = terms(query)
    return bool(required) and required <= terms(title)


def inspect_image(path: Path) -> tuple[str, str]:
    """Fingerprint visible pixels before captions and overlays. Dark art requires review."""
    try:
        with Image.open(path) as image:
            if image.width * image.height > 32_000_000:
                raise ValueError("Ảnh quá lớn.")
            small = image.convert("RGB").resize((64, 36), Image.Resampling.BOX)
            if max(ImageStat.Stat(small).stddev) < 1:
                raise ValueError("Ảnh gần như một màu. Chọn ảnh có chủ thể rõ hơn.")
            light = ImageStat.Stat(small.convert("L"))
            warning = "Ảnh tối hoặc ít chi tiết." if light.mean[0] < 19 or light.stddev[0] < 7 else ""
            return hashlib.sha256(small.tobytes()).hexdigest(), warning
    except (OSError, Image.DecompressionBombError) as exc:
        raise ValueError("Không đọc được ảnh.") from exc


def import_image(raw: bytes, dst: Path, ratio: str) -> None:
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Ảnh phải nhỏ hơn 16 MB.")
    try:
        with Image.open(BytesIO(raw)) as im:
            if im.format not in ("PNG", "JPEG", "WEBP") or im.width*im.height > 32_000_000:
                raise ValueError("Dùng JPG, PNG hoặc WebP tối đa 32 megapixel.")
        _save_and_upscale_image(raw, dst, *((1080, 1920) if ratio == "9:16" else (1920, 1080)))
        inspect_image(dst)
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        dst.unlink(missing_ok=True)
        raise ValueError(str(exc) if isinstance(exc, ValueError) else "Không đọc được ảnh.") from exc


def _local(query: str, excluded: set[str]) -> list[tuple[Path, str]]:
    choices = []
    LIBRARY.mkdir(parents=True, exist_ok=True)
    for path in LIBRARY.glob("*"):
        if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"} or path.is_symlink():
            continue
        if path.name in excluded or not matches(query, path.stem) or path.stat().st_size > MAX_BYTES:
            continue
        choices.append((path, path.name))
    return sorted(choices, key=lambda pair: (len(pair[1]), pair[1]))


def archive_url(url: str) -> bool:
    try:
        parsed = urlsplit(url)
        return (parsed.scheme == "https" and parsed.netloc in
                {"upload.wikimedia.org", "live.staticflickr.com", "images.unsplash.com"})
    except ValueError:
        return False


async def _download(url: str) -> bytes:
    async with httpx.AsyncClient(timeout=12, follow_redirects=False) as client:
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.aiter_bytes():
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    raise ValueError("Ảnh quá lớn.")
            return bytes(data)


async def select_art(query: str, dst: Path, ratio: str, online: bool, excluded: set[str]) -> tuple[str, str]:
    """Only return candidates matching the requested terms. Attribution stays with the project."""
    query = subject_query(query)
    if not terms(query):
        raise ValueError("Thiếu từ khóa tìm ảnh.")
    for path, name in await asyncio.to_thread(_local, query, excluded):
        try:
            await asyncio.to_thread(import_image, path.read_bytes(), dst, ratio)
            return "library", name
        except (OSError, ValueError):
            continue
    # Previously collected archive assets are local even when the network is disabled.
    cache = LIBRARY / ".archive" / hashlib.sha256(query.casefold().encode()).hexdigest()
    for record in sorted(cache.glob("*.json")):
        try:
            meta = json.loads(record.read_text())
            if meta["credit"] not in excluded:
                await asyncio.to_thread(import_image, record.with_suffix(".bin").read_bytes(), dst, ratio)
                return "openverse", meta["credit"]
        except (OSError, ValueError, KeyError):
            continue
    if online:
        async with _SEARCH:
            try:
                items = await search_openverse_images(query, limit=12, licenses="cc0,pdm")
            except httpx.HTTPError as exc:
                raise ValueError("Không kết nối được Openverse. Thử lại hoặc chọn ảnh từ máy.") from exc
            attempts = 0
            for item in items:
                url = item["url"]
                if (item["license"] not in {"CC0", "PDM"} or not archive_url(url)
                        or not matches(query, item["title"]) or item["attribution"] in excluded
                        or 0 < item["width"] < 960 or 0 < item["height"] < 540):
                    continue
                attempts += 1
                try:
                    try:
                        raw = await _download(url)
                    except httpx.HTTPError:
                        # Public preview from Openverse, not an arbitrary redirect target.
                        preview = item.get("thumbnail", "")
                        if not re.fullmatch(r"https://api\.openverse\.org/v1/images/[a-f0-9-]{36}/thumb/", preview):
                            raise
                        raw = await _download(preview)
                    await asyncio.to_thread(import_image, raw, dst, ratio)
                    cache.mkdir(parents=True, exist_ok=True)
                    record = cache / hashlib.sha256(raw).hexdigest()
                    record.with_suffix(".bin").write_bytes(raw)
                    tmp = cache / uuid.uuid4().hex
                    tmp.write_text(json.dumps({"credit": item["attribution"], "url": url}))
                    tmp.replace(record.with_suffix(".json"))
                    return "openverse", item["attribution"]
                except (ValueError, httpx.HTTPError):
                    if attempts >= 3:
                        break
            if attempts:
                raise ValueError(f"Không tải được ảnh đạt yêu cầu cho “{query}”. Thử lại hoặc chọn ảnh từ máy.")
    raise ValueError(f'Chưa có ảnh khớp “{query}”. Đổi từ khóa hoặc chọn ảnh từ máy.')


def artwork_key(ratio: str, provider: str, details: list) -> str:
    digest = hashlib.sha256(json.dumps([provider, *details], ensure_ascii=False).encode()).hexdigest()
    return f"art_v2_{ratio.replace(':', 'x')}_{digest[:24]}"
