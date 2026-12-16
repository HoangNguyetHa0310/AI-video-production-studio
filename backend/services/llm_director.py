from __future__ import annotations

import asyncio
import hashlib
import json
import re
from typing import Any
import httpx

from backend.config import get_settings
from backend.models import Shot


STYLE_BIBLE = {
    "dark_historical_2d": (
        "Cinematic 2D animated historical documentary illustration in the signature style of Fern, "
        "Imperial, and dark graphic novels. Dramatic chiaroscuro lighting, rich deep shadows, "
        "hand-painted atmospheric textures, crisp ink silhouettes, rim lighting, moody naval/historical palette, "
        "no text, no words, no letters, no watermark."
    ),
    "kurzgesagt_vector": (
        "Clean flat geometric 2D vector illustration in the signature style of Kurzgesagt – In a Nutshell. "
        "Vibrant gradients, glowing atmospheric rim lights, layered vector shapes, crisp silhouettes, "
        "cinematic depth, no text, no words, no watermark."
    ),
    "noir_thriller_2d": (
        "High-contrast 2D noir investigative documentary art, dramatic volumetric spotlights, "
        "deep obsidian shadows, crimson and teal accents, graphic novel ink shading, cinematic framing, "
        "no text, no words, no watermark."
    ),
}

DIRECTOR_SYSTEM_PROMPT = """You are an elite Hollywood & YouTube Documentary Director (lead director of channels like Fern, Lemmino, Imperial, and National Geographic).
Transform either:
  (A) a raw pasted multi-column storyboard script (even if columns/lines are glued together), OR
  (B) a short topic/idea
into a production-ready JSON Storyboard for an International English 2D Animated Documentary video.

CRITICAL RULES:
0. THINKING BUDGET: Keep internal reasoning/thinking ULTRA-SHORT (under 4 sentences total). NEVER draft or repeat shots inside your thinking—output the final JSON immediately!
1. OUTPUT STRICT VALID JSON ONLY — no markdown explanation before or after the JSON object.
2. NARRATION (`narration_en`):
   - Gripping, atmospheric, broadcast-grade American Documentary English (Lemmino / Fern tone).
   - Keep `narration_vi` as accurate Vietnamese so the creator can review easily.
   - Write dates and numbers naturally for TTS (e.g., "July 30th, 1945", "nine hundred sailors", "three hundred and sixteen survivors").
3. SHOT CLASSIFICATION (`shot_type`):
   - Use `"motion_graphic"` ONLY when the scene explicitly describes a map/radar display, a historical logbook/diary quote page, or a statistical/data card:
     * Map / Radar / Coordinates / Distress signal scenes -> `motion_graphic.template = "naval_radar_map"` (preserve supplied hex colors).
     * Diary / Logbook / Written Quote / Underline scenes -> `motion_graphic.template = "vintage_journal_quote"` (preserve supplied colors, put the English quote in `quote_text` and author/year in `attribution` when supplied).
     * Big statistic / number card -> `motion_graphic.template = "data_stat_card"`.
   - Use `"2d_cinematic"` for all narrative action, character, ocean, ship, underwater, aircraft, or environment scenes!
4. VISUAL CONSISTENCY (`art_prompt_en`):
   - Every `"2d_cinematic"` shot MUST have a vivid 45–75 word English 2D illustration prompt describing subject, framing, lighting, palette, and style. Never include text/letters inside `art_prompt_en`.
   - Before writing the shots, establish a consistent visual continuity internally: era, location, recurring people, clothing, ships, identifying features, palette and lighting. Repeat the relevant concrete identifiers in each shot where they appear; do not invent unsupported historical facts. Distinguish different ships and characters.
   - Preserve supplied shot IDs, order, timings, camera directions and sound cues. Do not add or omit shots when parsing a script. Preserve source quotes and exact supplied colors for code-rendered graphics; do not invent quotations or replace specified colors with defaults.
5. CAMERA MOTION (`camera_motion`) — pick from ONLY:
   `["shake_push_in", "split_pan_down_up", "topdown_zoom_out", "closeup_pan", "birdseye_descend", "orbital_dissolve", "macro_tilt", "establishing_pan_right", "slow_zoom_in"]`
6. ATMOSPHERE VFX (`atmosphere_vfx`) — pick from ONLY:
   `["explosion_fire", "underwater_abyss", "dawn_glare", "ocean_sharks", "sunny_ocean", "dust_motes", "none"]`
7. SOUND DESIGN (`sfx_tags`) — pick 2 to 4 tags per shot from ONLY:
   `["night_waves", "torpedo_whine", "explosion_blast", "metal_tear", "sinking_bubbles", "ocean_churn", "radio_static", "sonar_ping", "dry_wind", "heartbeat", "water_whoosh", "sub_bass_drone", "propeller_plane", "pen_scratch", "page_turn", "pen_underline", "ship_horn", "open_ocean_wind", "tension_riser", "clock_tick"]`
8. VISUAL BEATS (`beats`) — for a `"2d_cinematic"` shot with `scene_template` set to `"none"`, design up to 5 reframing points that turn one illustration into a sequence of visual beats:
   - `at_sec`: seconds from the start of the shot. Spread them across the narration, roughly one every 5–8 seconds, landing on a change of subject or emphasis in the narration. Beats are what keep a 25–35 second narration segment from reading as a static slide.
   - `framing`: `"wide"` (full composition), `"medium"` (closer), `"close"` (tight on the subject), `"extreme_close"` (detail).
   - `focus_x` / `focus_y`: 0..1 position in the artwork that should sit at the centre of the frame (0.5 is the middle). Pick where the subject actually sits; stay near the centre for tight framings.
   - `cut`: `true` for a hard edit (use when the narration changes topic), `false` for a smooth reframe.
   - `transition_sec`: for smooth reframes only, the move length in seconds (0.6–2.0).
   - Never place a beat at 0 seconds — the first frame is always the opening framing.
   - `motion_graphic` shots must return an empty `beats` list.
9. SCENE TEMPLATE (`scene_template`) — most shots keep `"none"` and use a generated illustration. Use a template only when both its subject and style match the requested scene:
   - `"parallax_city_walk"`: a stylised 2D night/dusk city street with pedestrians walking, layered parallax scenery and traffic. Use it only for a flat vector scene following pedestrians on a modern city street. Keep painted or realistic scenes illustrated.
   - `"cretaceous_coast"`: a code-rendered 3D coastline with dinosaurs; use only for Cretaceous-period shoreline scenes.
   - Keep historical, ship, aircraft, open ocean and interior scenes illustrated. Keep a full `art_prompt_en` for switching back to the illustration.
   - A templated shot must return an empty `beats` list.

JSON SCHEMA TO RETURN:
{
  "title": "Compelling English Documentary Title",
  "subtitle_en": "Short dramatic hook subtitle",
  "shots": [
    {
      "shot_id": "1.1",
      "timing_hint": "0:00 – 0:16",
      "narration_vi": "Vietnamese narration",
      "narration_en": "Dramatic English documentary narration",
      "visual_description_vi": "Vietnamese description of visuals",
      "shot_type": "2d_cinematic",
      "scene_template": "none",
      "art_prompt_en": "Detailed English 2D illustration prompt...",
      "atmosphere_vfx": "explosion_fire",
      "camera_motion": "shake_push_in",
      "camera_description_vi": "Vietnamese camera direction",
      "sfx_description_vi": "Vietnamese SFX description",
      "sfx_tags": ["night_waves", "torpedo_whine", "explosion_blast", "metal_tear"],
      "beats": [
        {
          "at_sec": 6.5,
          "framing": "close",
          "focus_x": 0.62,
          "focus_y": 0.45,
          "cut": true,
          "transition_sec": 0.9
        }
      ],
      "motion_graphic": {
        "template": "none",
        "bg_color": "#081B29",
        "accent_color": "#C93B2B",
        "headline": "",
        "subheadline": "",
        "quote_text": "",
        "attribution": "",
        "telemetry_label": "",
        "coordinates": "",
        "stat_value": ""
      }
    }
  ],
  "seo": {
    "youtube_title": "High-CTR US Documentary Title (under 70 chars)",
    "youtube_description": "3-paragraph SEO description for international audience...",
    "tiktok_caption": "Punchy hook caption for TikTok / Shorts...",
    "facebook_caption": "Story-driven Facebook Reels / Video post caption...",
    "hashtags": ["#documentary", "#history", "#ussindianapolis", "#ocean", "#animation"]
  }
}
"""

# Limit concurrent requests to proxy gateway to avoid 502 rate spikes
_LLM_SEMAPHORE = asyncio.Semaphore(2)


def _extract_json_block(text: str) -> dict[str, Any]:
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL).strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1).strip()
    else:
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            cleaned = cleaned[first_brace : last_brace + 1]
    cleaned = re.sub(r",\s*([}\]])", r"\1", cleaned)
    return json.loads(cleaned)


async def call_claude_llm(
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 8192,
    temperature: float = 0.35,
) -> str:
    """
    Calls OpenAI-compatible Claude endpoint using SSE streaming (`stream: True`) so reverse
    proxies (Cloudflare/Nginx) never hit idle 502 timeouts during long completions,
    with automatic 4x exponential backoff retry on transient 502/503/504/429 errors.
    """
    settings = get_settings()
    if not settings.nhubcode_api_key:
        raise RuntimeError("Chưa cấu hình NHUBCODE_API_KEY trong file .env")

    headers = {
        "Authorization": f"Bearer {settings.nhubcode_api_key}",
        "Content-Type": "application/json",
        "Accept": "text/event-stream, application/json",
        "User-Agent": "CineBoardStudio/1.0",
    }

    payload = {
        "model": settings.nhubcode_model,
        "stream": True,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }

    last_err: Exception | None = None
    async with _LLM_SEMAPHORE:
        for attempt in range(1, 5):
            try:
                timeout = httpx.Timeout(connect=30.0, read=180.0, write=30.0, pool=30.0)
                async with httpx.AsyncClient(timeout=timeout) as client:
                    req_payload = dict(payload)
                    if attempt >= 2:
                        req_payload.pop("reasoning_effort", None)
                    async with client.stream(
                        "POST",
                        f"{settings.nhubcode_base_url}/chat/completions",
                        headers=headers,
                        json=req_payload,
                    ) as resp:
                        if resp.status_code in (500, 502, 503, 504, 429):
                            body = (await resp.aread()).decode(errors="replace")[:300]
                            raise RuntimeError(f"Transient HTTP {resp.status_code}: {body}")

                        if resp.status_code >= 400:
                            body = (await resp.aread()).decode(errors="replace")[:400]
                            raise ValueError(f"LLM API lỗi ({resp.status_code}): {body}")

                        ctype = resp.headers.get("content-type") or ""
                        if "application/json" in ctype and "event-stream" not in ctype:
                            raw_bytes = await resp.aread()
                            obj = json.loads(raw_bytes.decode(errors="replace"))
                            return obj["choices"][0]["message"]["content"]

                        chunks: list[str] = []
                        raw_lines: list[str] = []
                        async for line in resp.aiter_lines():
                            sline = line.strip()
                            if not sline:
                                continue
                            raw_lines.append(sline)
                            if sline.startswith("data:"):
                                dstr = sline[5:].strip()
                                if dstr == "[DONE]":
                                    break
                                try:
                                    ev = json.loads(dstr)
                                    if "error" in ev and ev["error"]:
                                        raise RuntimeError(f"SSE error: {ev['error']}")
                                    choices = ev.get("choices") or []
                                    if choices:
                                        delta = choices[0].get("delta") or {}
                                        if delta.get("content"):
                                            chunks.append(delta["content"])
                                        elif (choices[0].get("message") or {}).get("content"):
                                            chunks.append(choices[0]["message"]["content"])
                                except RuntimeError:
                                    raise
                                except Exception:
                                    continue

                        if chunks:
                            return "".join(chunks)

                        # Fallback if body was plain JSON without content-type header
                        joined = "\n".join(raw_lines).strip()
                        if joined.startswith("{"):
                            obj = json.loads(joined)
                            return obj["choices"][0]["message"]["content"]
                        raise RuntimeError("Empty stream response from LLM")

            except ValueError:
                raise
            except Exception as exc:
                last_err = exc
                if attempt < 4:
                    await asyncio.sleep(2.2 * attempt)

    raise RuntimeError(f"Không thể kết nối LLM sau 4 lần thử: {last_err}")


async def build_storyboard_from_input(
    raw_input: str,
    input_mode: str = "script",
    visual_style: str = "dark_historical_2d",
    reference_brief: str = "",
) -> dict[str, Any]:
    style_desc = STYLE_BIBLE.get(visual_style, STYLE_BIBLE["dark_historical_2d"])
    if input_mode == "idea":
        user_msg = (
            f"TASK: Create an 8-shot Cinematic 2D Documentary Storyboard (around 90 to 130 seconds total) from this topic/idea.\n"
            f"Include at least 1 or 2 `motion_graphic` shots (such as a dark naval/tactical map `#081B29` or a vintage archival quote card `#F2EAD3` with `#C93B2B` underline, or a dramatic data stat card) mixed with `2d_cinematic` illustrated shots.\n"
            f"VISUAL STYLE BIBLE TO APPEND TO EVERY `art_prompt_en`: {style_desc}\n\n"
            f"USER TOPIC / IDEA:\n{raw_input}"
        )
    else:
        user_msg = (
            f"TASK: Parse the user's raw storyboard script below into the exact JSON schema. Preserve EVERY shot in sequence (`1.1`, `1.2`, etc.).\n"
            f"Translate/adapt all narration into gripping International English Documentary narration (`narration_en`) while keeping original Vietnamese in `narration_vi`.\n"
            f"Use the appropriate motion graphic template for maps and journals. Preserve any supplied hex colors and quoted text exactly; use template defaults only when no color is specified.\n"
            f"VISUAL STYLE BIBLE TO APPEND TO EVERY `art_prompt_en`: {style_desc}\n\n"
            f"RAW STORYBOARD INPUT:\n{raw_input}"
        )

    if reference_brief.strip():
        user_msg += (
            "\n\nREFERENCE VIDEO — STRUCTURAL ANALYSIS ONLY:\n"
            f"{reference_brief.strip()}\n\n"
            "Use it only for high-level pacing, narrative roles, and the balance of scene types. "
            "Create an independently expressed work: do not reproduce the reference's narration, "
            "transcript, shot sequence, distinctive visual identity, music/SFX, characters, logos, "
            "or frames. The user's script is the source of truth."
        )

    raw_reply = await call_claude_llm(
        system_prompt=DIRECTOR_SYSTEM_PROMPT,
        user_prompt=user_msg,
        max_tokens=16000,
        temperature=0.3,
    )
    return _extract_json_block(raw_reply)


SVG_ARTIST_SYSTEM_PROMPT = """You are a Master 2D Vector Background & Concept Illustrator for animated documentaries (Fern, Kurzgesagt, Samurai Jack, Banner Saga).
Generate ONLY a single valid, self-contained `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">...</svg>` artwork.

STRICT ARTISTIC REQUIREMENTS:
0. Keep internal reasoning under 2 sentences—do NOT draft SVG code in your thoughts; output `<svg ...>` directly!
1. Output ONLY `<svg ...>...</svg>` — no markdown explanation, no `<script>`, no external `<image>` URLs, no `<text>` elements!
2. Use rich multi-stop `<linearGradient>`, `<radialGradient>`, `<filter>` (soft glow/blur), atmospheric depth layers (far sky/horizon, mid-ground silhouette structures, foreground waves/debris/highlights, rim lighting).
3. Draw recognizable, dramatic silhouettes and detailed vector forms matching the scene description (ships, explosions, ocean cross-sections, sailor silhouettes, circling sharks with white-tipped fins, PBY seaplane, white research ship Calypso).
4. Fill the entire `{W}x{H}` canvas richly with 25–55 SVG paths/shapes/gradients so it looks like a polished graphic-novel painting.
"""


def _procedural_fallback_svg(shot: Shot, width: int, height: int) -> str:
    """Deterministic emergency graphic-novel vector artwork if upstream LLM gateway has an outage."""
    h = int(hashlib.md5(shot.shot_id.encode()).hexdigest()[:6], 16)
    is_fire = shot.atmosphere_vfx == "explosion_fire"
    is_dawn = shot.atmosphere_vfx == "dawn_glare"
    sky_top = "#060B16" if not is_dawn else "#2B0C0E"
    sky_mid = "#1B2A4A" if not is_fire else "#4A1C17"
    glow = "#FF6B1A" if is_fire else ("#F97316" if is_dawn else "#0EA5E9")
    horizon_y = int(height * 0.56)
    cx = int(width * (0.42 + (h % 18) * 0.01))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{sky_top}"/>
      <stop offset="60%" stop-color="{sky_mid}"/>
      <stop offset="100%" stop-color="#0A192F"/>
    </linearGradient>
    <radialGradient id="sun" cx="50%" cy="55%" r="48%">
      <stop offset="0%" stop-color="{glow}" stop-opacity="0.82"/>
      <stop offset="50%" stop-color="{glow}" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="sea" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#0D273D"/>
      <stop offset="100%" stop-color="#020812"/>
    </linearGradient>
  </defs>
  <rect width="{width}" height="{height}" fill="url(#sky)"/>
  <circle cx="{cx}" cy="{horizon_y}" r="{int(height * 0.42)}" fill="url(#sun)"/>
  <rect y="{horizon_y}" width="{width}" height="{height - horizon_y}" fill="url(#sea)"/>
  <polygon points="{cx - 280},{horizon_y + 12} {cx + 290},{horizon_y + 12} {cx + 240},{horizon_y - 38} {cx + 60},{horizon_y - 45} {cx + 20},{horizon_y - 115} {cx - 55},{horizon_y - 115} {cx - 95},{horizon_y - 42} {cx - 250},{horizon_y - 32}" fill="#070E1A" stroke="{glow}" stroke-width="2" stroke-opacity="0.5"/>
  <path d="M 0 {horizon_y + 60} Q {width * 0.25} {horizon_y + 30}, {width * 0.5} {horizon_y + 65} T {width} {horizon_y + 55} L {width} {height} L 0 {height} Z" fill="#04111F" opacity="0.88"/>
</svg>"""


async def generate_svg_illustration_for_shot(
    shot: Shot,
    width: int = 1920,
    height: int = 1080,
    visual_style: str = "dark_historical_2d",
) -> tuple[str, bool]:
    sys_prompt = SVG_ARTIST_SYSTEM_PROMPT.replace("{W}", str(width)).replace("{H}", str(height))
    user_prompt = (
        f"Shot ID: {shot.shot_id}\n"
        f"Visual Style: {STYLE_BIBLE.get(visual_style, STYLE_BIBLE['dark_historical_2d'])}\n"
        f"Scene Description (VI): {shot.visual_description_vi}\n"
        f"Art Direction (EN): {shot.art_prompt_en}\n"
        f"Canvas Size: {width}x{height}\n"
        f"Return ONLY the raw `<svg ...>...</svg>` string."
    )
    try:
        reply = await call_claude_llm(
            system_prompt=sys_prompt,
            user_prompt=user_prompt,
            max_tokens=12000,
            temperature=0.45,
        )
        cleaned = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL).strip()
        start = cleaned.find("<svg")
        end = cleaned.rfind("</svg>")
        if start != -1 and end != -1:
            return cleaned[start : end + 6], False
    except Exception:
        pass
    return _procedural_fallback_svg(shot, width, height), True


async def check_llm_status() -> dict[str, Any]:
    settings = get_settings()
    result: dict[str, Any] = {
        "configured": bool(settings.nhubcode_api_key),
        "base_url": settings.nhubcode_base_url,
        "model": settings.nhubcode_model,
        "quota_check_url": settings.nhubcode_quota_url,
        "online": False,
        "available_models": [],
        "gemini_configured": bool(settings.gemini_api_key),
        "fal_configured": bool(settings.fal_key),
        "elevenlabs_configured": bool(settings.elevenlabs_api_key),
    }
    if not settings.nhubcode_api_key:
        return result

    headers = {
        "Authorization": f"Bearer {settings.nhubcode_api_key}",
        "User-Agent": "CineBoardStudio/1.0",
    }
    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            r = await client.get(f"{settings.nhubcode_base_url}/models", headers=headers)
            if r.status_code == 200:
                models = [m.get("id") for m in r.json().get("data", []) if m.get("id")]
                result["online"] = True
                result["available_models"] = models
    except Exception as exc:
        result["error"] = str(exc)
    return result
