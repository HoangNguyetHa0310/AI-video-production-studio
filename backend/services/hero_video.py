"""Explicit, single-shot image-to-video. The automatic pipeline never calls fal here."""
from __future__ import annotations

import asyncio
import base64
import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from backend.config import FFPROBE_BIN

WAN_ENDPOINT = "https://fal.run/fal-ai/wan/v2.7/image-to-video"


def _verify_clip(path: Path) -> None:
    result = subprocess.run(
        [FFPROBE_BIN, "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height,duration", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=20, check=True,
    )
    streams = json.loads(result.stdout).get("streams", [])
    if not streams or float(streams[0].get("duration", 0)) < 4.9:
        raise ValueError("Clip không đủ 5 giây.")


async def generate_hero_video(image: Path, output: Path, direction: str, key: str) -> None:
    if not key or not image.is_file() or image.stat().st_size > 20_000_000:
        raise ValueError("Cần FAL_KEY và ảnh nguồn PNG dưới 20 MB.")
    encoded = base64.b64encode(image.read_bytes()).decode("ascii")
    payload = {
        "image_url": "data:image/png;base64," + encoded,
        "prompt": ("Animate the subject naturally. Preserve the composition, identity, "
                   "palette and illustrated style. No text. " + direction)[:5000],
        "resolution": "1080p", "duration": 5, "enable_prompt_expansion": False,
    }
    partial = output.with_suffix(".part.mp4")
    try:
        async with httpx.AsyncClient(timeout=600) as client:
            # Never repeat a potentially billable POST on timeout.
            response = await client.post(WAN_ENDPOINT, headers={"Authorization": f"Key {key}"}, json=payload)
            response.raise_for_status()
            url = response.json()["video"]["url"]
            parsed = urlsplit(url)
            host = parsed.hostname or ""
            if parsed.scheme != "https" or not (host == "fal.media" or host.endswith(".fal.media")):
                raise ValueError("Địa chỉ clip không hợp lệ.")
            async with client.stream("GET", url) as download:
                download.raise_for_status()
                with partial.open("wb") as handle:
                    async for block in download.aiter_bytes():
                        if handle.tell() + len(block) > 100_000_000:
                            raise ValueError("Clip quá lớn.")
                        handle.write(block)
        await asyncio.to_thread(_verify_clip, partial)
        partial.replace(output)
    finally:
        partial.unlink(missing_ok=True)
