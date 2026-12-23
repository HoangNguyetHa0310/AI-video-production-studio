"""Openverse Public REST API client for Creative Commons licensed music, SFX, and imagery.

Uses `https://api.openverse.org/v1/` without requiring self-hosting, filters for
commercial-safe open licenses (CC0, PDM, CC-BY, CC-BY-SA), downloads selected tracks
into `music_library/<mood>/`, and automatically logs attribution into `credits.txt`.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import httpx

from backend.config import MUSIC_LIBRARY_DIR

OPENVERSE_API_BASE = "https://api.openverse.org/v1"
COMMERCIAL_SAFE_LICENSES = "cc0,pdm,by,by-sa"
_VALID_MOODS = {"tech_explainer", "dark_documentary", "dramatic", "upbeat"}
_USER_AGENT = "CineBoardStudio/1.0 (+https://github.com/video-ai-studio)"


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", (value or "").strip().lower()).strip("_")
    return slug[:56] or "openverse_track"


def _normalize_audio_item(raw: dict[str, Any]) -> dict[str, Any]:
    title = str(raw.get("title") or "Untitled Track").strip()
    creator = str(raw.get("creator") or "Unknown Creator").strip()
    lic = str(raw.get("license") or "cc0").upper()
    lic_ver = str(raw.get("license_version") or "").strip()
    license_label = f"CC-{lic} {lic_ver}".strip() if lic not in ("CC0", "PDM") else lic
    landing = str(raw.get("foreign_landing_url") or raw.get("url") or "").strip()
    duration_ms = raw.get("duration") or 0
    duration_sec = round(float(duration_ms) / 1000.0, 1) if duration_ms else 0.0
    attribution = str(raw.get("attribution") or f'"{title}" by {creator} ({license_label}) — {landing}').strip()
    return {
        "id": str(raw.get("id") or ""),
        "title": title,
        "creator": creator,
        "license": license_label,
        "duration_sec": duration_sec,
        "url": str(raw.get("url") or "").strip(),
        "foreign_landing_url": landing,
        "source": str(raw.get("source") or "openverse"),
        "filetype": str(raw.get("filetype") or "mp3").lower().lstrip("."),
        "attribution": attribution,
    }


def _normalize_image_item(raw: dict[str, Any]) -> dict[str, Any]:
    title = str(raw.get("title") or "Untitled Image").strip()
    creator = str(raw.get("creator") or "Unknown Creator").strip()
    lic = str(raw.get("license") or "cc0").upper()
    lic_ver = str(raw.get("license_version") or "").strip()
    license_label = f"CC-{lic} {lic_ver}".strip() if lic not in ("CC0", "PDM") else lic
    landing = str(raw.get("foreign_landing_url") or raw.get("url") or "").strip()
    return {
        "id": str(raw.get("id") or ""),
        "title": title,
        "creator": creator,
        "license": license_label,
        "width": int(raw.get("width") or 0),
        "height": int(raw.get("height") or 0),
        "url": str(raw.get("url") or "").strip(),
        "thumbnail": str(raw.get("thumbnail") or raw.get("url") or "").strip(),
        "foreign_landing_url": landing,
        "attribution": str(raw.get("attribution") or f'"{title}" by {creator} ({license_label}) — {landing}').strip(),
    }


async def search_openverse_audio(
    query: str,
    limit: int = 8,
    licenses: str = COMMERCIAL_SAFE_LICENSES,
) -> list[dict[str, Any]]:
    """Search commercial-safe open-licensed audio tracks on Openverse."""
    clean_q = (query or "").strip()
    if not clean_q:
        return []
    params = {
        "q": clean_q,
        "page_size": max(1, min(20, int(limit))),
        "license": licenses,
    }
    headers = {"User-Agent": _USER_AGENT, "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(f"{OPENVERSE_API_BASE}/audio/", params=params, headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"Openverse Audio API trả về HTTP {resp.status_code}")
        results = resp.json().get("results") or []
    return [_normalize_audio_item(r) for r in results if r.get("url")]


async def search_openverse_images(
    query: str,
    limit: int = 8,
    licenses: str = COMMERCIAL_SAFE_LICENSES,
) -> list[dict[str, Any]]:
    """Search commercial-safe open-licensed reference/archival images on Openverse."""
    clean_q = (query or "").strip()
    if not clean_q:
        return []
    params = {
        "q": clean_q,
        "page_size": max(1, min(20, int(limit))),
        "license": licenses,
    }
    headers = {"User-Agent": _USER_AGENT, "Accept": "application/json"}
    async with httpx.AsyncClient(timeout=20.0) as client:
        resp = await client.get(f"{OPENVERSE_API_BASE}/images/", params=params, headers=headers)
        if resp.status_code != 200:
            raise RuntimeError(f"Openverse Images API trả về HTTP {resp.status_code}")
        results = resp.json().get("results") or []
    return [_normalize_image_item(r) for r in results if r.get("url") and r.get("license")]


async def import_openverse_audio_to_library(
    url: str,
    title: str,
    mood: str = "dark_documentary",
    attribution: str = "",
    filetype: str = "mp3",
) -> dict[str, Any]:
    """Download an Openverse audio track into `music_library/<mood>/` and append attribution."""
    clean_url = (url or "").strip()
    if not clean_url.startswith(("http://", "https://")):
        raise ValueError("URL âm thanh Openverse không hợp lệ.")

    target_mood = mood if mood in _VALID_MOODS else "dark_documentary"
    target_dir = MUSIC_LIBRARY_DIR / target_mood
    target_dir.mkdir(parents=True, exist_ok=True)

    ext = re.sub(r"[^a-z0-9]", "", (filetype or "mp3").lower()) or "mp3"
    if ext not in {"mp3", "wav", "ogg", "flac", "m4a"}:
        ext = "mp3"
    filename = f"openverse_{_slugify(title)}.{ext}"
    dest = target_dir / filename

    headers = {"User-Agent": _USER_AGENT}
    async with httpx.AsyncClient(timeout=45.0, follow_redirects=True) as client:
        resp = await client.get(clean_url, headers=headers)
        if resp.status_code != 200 or len(resp.content) < 2048:
            raise RuntimeError(f"Không thể tải file âm thanh từ Openverse (HTTP {resp.status_code}).")
        dest.write_bytes(resp.content)

    # Record copyright attribution in credits.txt inside the mood directory.
    credit_line = (attribution or f'"{title}" — {clean_url}').strip()
    credits_file = target_dir / "credits.txt"
    existing = credits_file.read_text(encoding="utf-8") if credits_file.exists() else ""
    entry = f"[{filename}] {credit_line}"
    if entry not in existing:
        credits_file.write_text((existing.rstrip() + "\n" + entry + "\n").lstrip(), encoding="utf-8")

    return {
        "filename": filename,
        "mood": target_mood,
        "path": str(dest),
        "size_kb": round(dest.stat().st_size / 1024.0, 1),
        "credit": entry,
    }
