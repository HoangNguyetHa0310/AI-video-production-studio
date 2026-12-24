from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any, get_args

from backend.config import get_settings
from backend.services.storyboard_table import illustration_fields, DIRECTION_RULES
from backend.services.speech_timing import event_times
from backend.services.llm_client import call_llm, Progress
from backend.models import SceneTemplate, Shot, ShotCamera, ShotAtmosphere
from backend.services.graphic_ideas import direct_graphic_idea
from backend.services.storyboard_table import SEO, TEXT, array, direct_table, obj, read_table


STYLE_BIBLE = {
    "bouzuu_comic_2d": (
        "2D indie storytelling comic animation style (Bouzuu Gấu Review aesthetic), "
        "expressive round-head cartoon characters with pale white faces, simple dark hair, "
        "bold clean black ink outlines, flat muted clothing colors (slate blue, olive brown, charcoal), "
        "detailed hand-drawn 2D background in desaturated dark teal-grey and moody shadow tones, "
        "strong dark vignette framing, cinematic comic storyboard shot, zero text, zero speech bubbles, zero watermarks"
    ),
    "dark_historical_2d": (
        "Cinematic 2D animated documentary illustration in the signature style of Fern, "
        "Imperial, and dark graphic novels. Dramatic chiaroscuro lighting, rich deep shadows, "
        "hand-painted atmospheric textures, crisp ink silhouettes, rim lighting, cinematic palette matching the subject, "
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

NARRATOR_PERSONAS = {
    "dark_documentary": (
        "Investigative Documentary Narrator (Lemmino / Fern style): calm authority, suspenseful pauses, "
        "concrete sensory details, short punchy sentences alternating with atmospheric builds."
    ),
    "tech_explainer": (
        "Crisp Modern Explainer Narrator (Kurzgesagt / Vox style): clear curiosity, sharp contrasts, "
        "accessible analogies, brisk rhythm that hooks within the first 5 seconds."
    ),
    "data_race": (
        "High-Energy Tech & Data Race Commentator: urgent momentum, dramatic turning points on overtakes "
        "and market shocks, concise high-impact phrasing timed to rapid visual beats."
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
   - Write dates and numbers naturally for TTS. Do not invent numbers or quotes.
3. SHOT CLASSIFICATION (`shot_type`):
   - Use "2d_cinematic" for scenes, action, people and environments. Leave motion_graphic.template="none".
   - Only use "motion_graphic" when a specific graphic explains this shot. Supply all displayed English content from the script or this shot's narration. Never invent labels, citations, dates, statistics or locations. Preserve supplied quotes, coordinates and colors exactly.
   - Choose "map_focus" for a location (headline and coordinates or decimal latitude + longitude), "timeline" for chronology (headline and 2–6 events with date and label), "network" for relationships (headline and 2–6 labels), "data_stat_card" for supported numbers (headline and stat_value), "quote_card" for a direct quote (quote_text and supplied attribution). If evidence is missing use an illustration.
4. VISUAL CONSISTENCY & CINEMATOGRAPHY (`art_prompt_en`):
   - Every `"2d_cinematic"` shot MUST have a vivid 50–80 word English 2D illustration prompt structured across 5 cinematic layers:
     (1) Subject & concrete action, (2) Shot size & lens angle (alternate ELS/WS, MS, CU/ECU, Top-Down — never repeat the same shot size on consecutive shots),
     (3) Three depth layers (foreground silhouette/element, midground focal subject, atmospheric background) so 2.5D parallax & camera moves feel alive,
     (4) Directional lighting & color palette (chiaroscuro, rim light, volumetric fog), (5) Visual style. Never include text/letters inside `art_prompt_en`.
   - Before writing the shots, establish a LOCKED `characters` Character Bible for every recurring person in the story (distinguishing female vs male, age, hairstyle, hair color, outfit colors, accessories, and a fixed English `visual_anchor_en`). Populate `character_ids` on every shot where those characters appear and repeat their exact visual identifiers in `art_prompt_en` so a female character NEVER turns male or changes hair/outfit between scenes. Distinguish every character clearly when multiple characters appear together.
   - Preserve supplied shot IDs, order, timings, camera directions and sound cues. Do not add or omit shots when parsing a script. Preserve source quotes and exact supplied colors for code-rendered graphics; do not invent quotations or replace specified colors with defaults.
5. CAMERA MOTION (`camera_motion`) — pick from ONLY:
   `["shake_push_in", "split_pan_down_up", "topdown_zoom_out", "closeup_pan", "birdseye_descend", "orbital_dissolve", "macro_tilt", "establishing_pan_right", "slow_zoom_in"]`
6. ATMOSPHERE VFX (`atmosphere_vfx`) — pick from ONLY:
   `["explosion_fire", "dawn_glare", "dust_motes", "none"]`
7. SOUND DESIGN (`sfx_tags`) — use only relevant cues, or [] for silence. Available tags:
   `["explosion_blast", "metal_tear", "radio_static", "dry_wind", "heartbeat", "water_whoosh", "sub_bass_drone", "propeller_plane", "pen_scratch", "page_turn", "pen_underline", "tension_riser", "clock_tick"]`
8. VISUAL BEATS (`beats`) — for a `"2d_cinematic"` shot with `scene_template` set to `"none"`, design up to 5 reframing points that turn one illustration into a sequence of visual beats:
   - `at_sec`: seconds from the start of the shot. Spread them across the narration, roughly one every 5–8 seconds, landing on a change of subject or emphasis in the narration. Beats are what keep a 25–35 second narration segment from reading as a static slide.
   - `framing`: `"wide"` (full composition), `"medium"` (closer), `"close"` (tight on the subject), `"extreme_close"` (detail).
   - `focus_x` / `focus_y`: 0..1 position in the artwork that should sit at the centre of the frame (0.5 is the middle). Pick where the subject actually sits; stay near the centre for tight framings.
   - `cut`: `true` for a hard edit (use when the narration changes topic), `false` for a smooth reframe.
   - `transition_sec`: for smooth reframes only, the move length in seconds (0.6–2.0).
   - Never place a beat at 0 seconds — the first frame is always the opening framing.
   - `motion_graphic` shots must return an empty `beats` list.
9. SCENE TEMPLATE (`scene_template`) — most shots keep `"none"` and use a generated illustration. Use a template only when both its subject and style match the requested scene:
   - `"parallax_city_walk"`: a stylised 2D night/dusk city street with pedestrians walking, layered parallax scenery and traffic. Use it only for a flat vector scene following pedestrians on a modern city street. Use action="steady" for street level or action="closing" for an observer watching the city through a window. Keep painted or realistic scenes illustrated.
   - `"cretaceous_coast"`: a code-rendered 3D coastline with dinosaurs; use only for Cretaceous-period shoreline scenes.
   - "control_room": people and live monitors in a control center. count is 1–6 operators, action is opening/closing/steady for doors.
   - "signal_network": animated flows connecting systems. Use 2–6 short English labels taken directly from the narration.
   - "orbital_system": a stylized planet with 1–6 orbiting bodies. Only use for orbital motion, never imply measured orbital data.
   - Select a template for each compatible scene when it conveys the requested action. Specify scene_content with accent hex, lighting (day/dusk/night), speed (0.5–2), action and labels. Keep a full art_prompt_en to allow switching to an illustration.
   - Include scene_content.count only for "control_room" (operators) and "orbital_system" (orbiting bodies). Use an integer from 1 to 6. Omit count for all other templates.
   - A templated shot must return an empty `beats` list.

JSON SCHEMA TO RETURN:
{
  "title": "Compelling English Documentary Title",
  "subtitle_en": "Short dramatic hook subtitle",
  "characters": [
    {
      "id": "linh",
      "name": "Linh",
      "aliases": ["Linh", "cô gái"],
      "role": "protagonist",
      "gender": "female",
      "age_group": "young_adult",
      "hair_style": "long_straight",
      "outfit_summary": "muted slate-blue long-sleeve top",
      "accessory": "none",
      "visual_anchor_en": "Linh (young woman in her early 20s, long straight dark hair, wearing a muted slate-blue long-sleeve top)"
    }
  ],
  "shots": [
    {
      "shot_id": "1.1",
      "character_ids": ["linh"],
      "timing_hint": "0:00 – 0:16",
      "narration_vi": "Vietnamese narration",
      "narration_en": "Dramatic English documentary narration",
      "visual_description_vi": "Vietnamese description of visuals",
      "shot_type": "2d_cinematic",
      "scene_template": "none",
      "scene_content": {"accent":"#67D4CB","lighting":"night","speed":1,"action":"steady","labels":[]},
      "art_prompt_en": "Detailed English 2D illustration prompt...",
      "atmosphere_vfx": "none",
      "camera_motion": "slow_zoom_in",
      "camera_description_vi": "Vietnamese camera direction",
      "sfx_description_vi": "Vietnamese SFX description",
      "sfx_tags": [],
      "image_queries": [],
      "cut_phrases": [],
      "sound_cues": [],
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
        "events": [], "labels": [], "latitude": null, "longitude": null,
        "stat_value": ""
      }
    }
  ],
  "seo": {
    "youtube_title": "High-CTR US Documentary Title (under 70 chars)",
    "youtube_description": "3-paragraph SEO description for international audience...",
    "tiktok_caption": "Punchy hook caption for TikTok / Shorts...",
    "facebook_caption": "Story-driven Facebook Reels / Video post caption...",
    "hashtags": ["#documentary", "#animation"]
  }
}
"""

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


def infer_target_duration_sec(raw_input: str, explicit_sec: int | None = None) -> int:
    """Infer target runtime in seconds from explicit setting or user prompt text."""
    if explicit_sec and explicit_sec > 0:
        return max(30, min(1800, int(explicit_sec)))
    text = raw_input or ""
    min_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:phút|phut|minutes?|mins?)\b", text, re.I)
    if min_match:
        return max(30, min(1800, int(round(float(min_match.group(1)) * 60))))
    sec_match = re.search(r"(\d+)\s*(?:giây|giay|seconds?|secs?)\b", text, re.I)
    if sec_match:
        return max(30, min(1800, int(sec_match.group(1))))
    return 120


def recommended_shot_count(target_duration_sec: int) -> tuple[int, int]:
    """Return recommended (min_shots, max_shots) for a target runtime."""
    if target_duration_sec <= 40:
        return (2, 4)
    if target_duration_sec <= 75:
        return (4, 6)
    if target_duration_sec <= 210:
        return (8, 12)
    if target_duration_sec <= 360:
        return (10, 16)
    return (18, 30)


def schedule_sub_shots(
    shot: Any,
    min_cut_sec: float = 2.0,
    max_cut_sec: float = 8.0,
) -> list[dict[str, Any]]:
    """Split a shot into timed SubShot beats aligned to word_timestamps.

    Guarantees no visual holds longer than max_cut_sec and cuts land on word
    boundaries whenever word_timestamps are available.
    """
    duration = max(1.0, float(getattr(shot, "duration_sec", 0.0) or 0.0))
    shot_id = str(getattr(shot, "shot_id", "1.1"))
    existing = list(getattr(shot, "sub_shots", None) or [])
    words = list(getattr(shot, "word_timestamps", None) or [])
    min_cut = max(1.5, float(min_cut_sec))
    max_cut = min(8.0, max(min_cut + 0.5, float(max_cut_sec)))

    requested = len(getattr(shot, "image_queries", []))
    if duration <= max_cut and max(len(existing), requested) <= 1:
        base = existing[0] if existing else None
        return [{
            "sub_shot_id": getattr(base, "sub_shot_id", f"{shot_id}a"),
            "start_sec": 0.0,
            "end_sec": round(duration, 2),
            "visual_focus": getattr(base, "visual_focus", "") or getattr(shot, "visual_description_vi", ""),
            "art_prompt_en": getattr(base, "art_prompt_en", "") or getattr(shot, "art_prompt_en", ""),
            "camera_motion": getattr(base, "camera_motion", "") or getattr(shot, "camera_motion", "slow_zoom_in"),
            "shot_type": getattr(base, "shot_type", getattr(shot, "shot_type", "2d_cinematic")),
        }]

    count = max(len(existing), requested, math.ceil(duration / max_cut))
    # Keep every authored beat, even for a very short take.
    min_cut = min(min_cut, duration / count)

    # Pick cut points aligned to word boundaries when available.
    boundaries: list[float] = [0.0]
    word_ends = sorted({
        round(float(getattr(w, "end_ms", w.get("end_ms", 0) if isinstance(w, dict) else 0)) / 1000.0, 2)
        for w in words
        if (getattr(w, "end_ms", w.get("end_ms", 0) if isinstance(w, dict) else 0)) > 0
    })

    cues = event_times(shot) if hasattr(shot, "sfx_tags") else {}
    # Keep every authored image in order. Prefer a verbatim speech anchor to an even split.
    anchors = {i: cues[f"cut_{i}"] for i in range(1, count) if f"cut_{i}" in cues}
    for idx in range(1, count):
        ideal = duration * idx / count
        remaining = count - idx
        lower = max(boundaries[-1] + min_cut, duration - remaining * max_cut)
        upper = min(boundaries[-1] + max_cut, duration - remaining * min_cut)
        candidates = [t for t in word_ends if lower <= t <= upper]
        chosen = min(candidates, key=lambda t: abs(t - ideal)) if candidates else min(upper, max(lower, ideal))
        anchor = anchors.get(idx)
        if anchor is not None and lower <= anchor <= upper:
            chosen = anchor
        elif words:
            starts = [w.start_ms/1000 for prev, w in zip(words, words[1:])
                      if hasattr(w, "start_ms") and w.start_ms - prev.end_ms >= 160
                      and lower <= w.start_ms/1000 <= upper]
            if starts:
                chosen = min(starts, key=lambda t: abs(t - ideal))
        boundaries.append(round(chosen, 2))
    boundaries.append(round(duration, 2))

    camera_cycle = [
        getattr(shot, "camera_motion", "slow_zoom_in"),
        "closeup_pan",
        "establishing_pan_right",
        "slow_zoom_in",
        "topdown_zoom_out",
    ]
    result: list[dict[str, Any]] = []
    for i in range(len(boundaries) - 1):
        suffix = chr(ord("a") + i) if i < 26 else f"_{i+1}"
        while any(s.sub_shot_id == shot_id + suffix for s in existing):
            suffix += "_"
        src = existing[i] if i < len(existing) else None
        result.append({
            "sub_shot_id": getattr(src, "sub_shot_id", f"{shot_id}{suffix}"),
            "start_sec": round(boundaries[i], 2),
            "end_sec": round(boundaries[i + 1], 2),
            "visual_focus": getattr(src, "visual_focus", "") or f"Diễn biến {i + 1}: {getattr(shot, 'visual_description_vi', '')}".strip(),
            "art_prompt_en": getattr(src, "art_prompt_en", "") or getattr(shot, "art_prompt_en", ""),
            "camera_motion": getattr(src, "camera_motion", "") or camera_cycle[i % len(camera_cycle)],
            "shot_type": getattr(src, "shot_type", getattr(shot, "shot_type", "2d_cinematic")),
        })
    return result


LANGUAGE_RULES: dict[str, dict[str, str]] = {
    "vi": {
        "name": "Vietnamese (Tiếng Việt)",
        "system_header": (
            "for a cinematic Vietnamese 2D Animated Documentary video. "
            "Write `title`, `subtitle_en`, `narration_vi`, `narration_en` (the spoken field), "
            "and ALL displayed motion_graphic labels in natural, gripping Vietnamese documentary style. "
            "NEVER translate Vietnamese narration into English. Keep `art_prompt_en` in English."
        ),
        "narration_rule": (
            "Natural, cinematic Vietnamese documentary narration. "
            "Populate BOTH `narration_vi` and `narration_en` with the exact Vietnamese spoken narration so TTS and subtitles match."
        ),
    },
    "en": {
        "name": "English (US/UK)",
        "system_header": "for an International English 2D Animated Documentary video.",
        "narration_rule": (
            "Gripping, atmospheric, broadcast-grade American Documentary English (Lemmino / Fern tone). "
            "Keep `narration_vi` as accurate Vietnamese so the creator can review easily."
        ),
    },
}


def build_director_system_prompt(language: str = "en") -> str:
    lang_key = (language or "en").lower().split("-")[0]
    cfg = LANGUAGE_RULES.get(lang_key, LANGUAGE_RULES["en"])
    return (
        DIRECTOR_SYSTEM_PROMPT
        .replace("for an International English 2D Animated Documentary video.", cfg["system_header"])
        .replace(
            "- Gripping, atmospheric, broadcast-grade American Documentary English (Lemmino / Fern tone).\n"
            "   - Keep `narration_vi` as accurate Vietnamese so the creator can review easily.",
            f"- {cfg['narration_rule']}",
        )
    )


def _idea_schema(low: int, high: int) -> dict:
    common = dict(narration_en=TEXT, narration_vi=TEXT, visual_description_vi=TEXT,
                  camera_motion={"enum": list(get_args(ShotCamera))}, sfx_tags=array(TEXT))
    art = obj(shot_type={"const": "2d_cinematic"}, **common, **illustration_fields(), art_prompt_en=TEXT,
              atmosphere_vfx={"enum": list(get_args(ShotAtmosphere))},
              scene_template={"enum": list(get_args(SceneTemplate))},
              scene_content=obj(lighting={"enum": ["day", "night", "dusk"]},
                                action={"enum": ["steady", "opening", "closing"]}, labels=array(TEXT, 0, 6)),
              sub_shots=array(obj(art_prompt_en=TEXT, visual_focus=TEXT)))
    graphic = obj(shot_type={"const": "motion_graphic"}, **common, motion_graphic=obj(
        template={"enum": ["timeline", "network", "data_stat_card", "quote_card", "map_focus"]},
        headline=TEXT, coordinates=TEXT, stat_value=TEXT, quote_text=TEXT, attribution=TEXT,
        events=array(obj(date=TEXT, label=TEXT), 0, 6), labels=array(TEXT, 0, 6)))
    return obj(title=TEXT, continuity=TEXT, shots=array({"anyOf": [art, graphic]}, low, high), seo=SEO)


async def build_storyboard_from_input(
    raw_input: str,
    input_mode: str = "script",
    visual_style: str = "dark_historical_2d",
    reference_brief: str = "",
    target_duration_sec: int | None = None,
    style_preset: dict[str, Any] | None = None,
    voice_id: str = "",
    language: str = "",
    progress: Progress | None = None,
) -> dict[str, Any]:
    resolved_lang = (language or "").lower().split("-")[0]
    if not resolved_lang:
        resolved_lang = "vi" if voice_id.lower().startswith(("vi-", "vieneu:")) else "en"
    style_desc = STYLE_BIBLE.get(visual_style, STYLE_BIBLE["dark_historical_2d"])
    if style_preset and style_preset.get("style_bible_suffix"):
        style_desc = f"{style_desc}. {style_preset['style_bible_suffix']}"

    if (get_settings().llm_provider == "ollama" and input_mode == "script" and
            (style_preset or {}).get("visual_mode") not in ("motion_graphic_ui", "data_race")):
        source, rows = read_table(raw_input)
        if rows:
            intro = re.split(r"(?m)^\s*\||^.*?\t", raw_input, maxsplit=1)[0]
            return await direct_table(source, rows, resolved_lang, style_desc, intro + reference_brief, progress)

    persona_key = "dark_documentary"
    if style_preset and style_preset.get("visual_mode") == "data_race":
        persona_key = "data_race"
    elif (style_preset and style_preset.get("visual_mode") == "motion_graphic_ui") or visual_style == "kurzgesagt_vector":
        persona_key = "tech_explainer"
    persona_desc = NARRATOR_PERSONAS[persona_key]

    resolved_duration = infer_target_duration_sec(raw_input, target_duration_sec)
    min_shots, max_shots = recommended_shot_count(resolved_duration)
    min_cut = float((style_preset or {}).get("min_cut_sec", 2.0))
    max_cut = float((style_preset or {}).get("max_cut_sec", 7.5))

    if input_mode == "idea":
        rate = 3.6 if resolved_lang == "vi" else 2.35
        if resolved_lang == "en" and voice_id.startswith("kokoro:"):
            rate = 2.7
        word_budget = round((resolved_duration - (min_shots + max_shots) * 0.35) * rate)
        mode = (style_preset or {}).get("visual_mode")
        if get_settings().llm_provider == "ollama" and mode in {"motion_graphic_ui", "data_race"}:
            return await direct_graphic_idea(raw_input, reference_brief, mode, resolved_lang, persona_desc,
                                             word_budget, min_shots, max_shots, progress)
        user_msg = (
            f"TASK: Create a {min_shots}-to-{max_shots}-shot Cinematic Storyboard "
            f"Use about {word_budget} whitespace-delimited spoken words TOTAL across all shots "
            f"(target runtime around {resolved_duration} seconds total) from this topic/idea.\n"
            f"NARRATOR PERSONA: {persona_desc}\n"
            f"PACING RULE: Keep visual rhythm tight ({min_cut:.1f}s to {max_cut:.1f}s per visual beat). "
            "For any shot longer than 8 seconds, include a `sub_shots` array (`1.1a`, `1.1b`, ...) "
            "where each sub-shot changes visual subject/action as the narration progresses.\n"
            "Use motion_graphic only if the shot needs it. Derive its content from the narration. No minimum quota.\n"
            f"VISUAL STYLE BIBLE TO APPEND TO EVERY `art_prompt_en`: {style_desc}\n\n"
            f"USER TOPIC / IDEA:\n{raw_input}"
        )
    else:
        user_msg = (
            f"TASK: Parse the user's raw storyboard script below into the exact JSON schema. Preserve EVERY shot in sequence (`1.1`, `1.2`, etc.).\n"
            f"NARRATOR PERSONA: {persona_desc}\n"
            "Keep verbatim narration when supplied in the requested language. Otherwise translate it once.\n"
            "Use vintage_journal_quote only for a journal with a supplied quote_text. "
            f"Use the appropriate motion graphic template for maps and journals. Preserve any supplied hex colors and quoted text exactly; use template defaults only when no color is specified.\n"
            f"VISUAL STYLE BIBLE TO APPEND TO EVERY `art_prompt_en`: {style_desc}\n\n"
            f"RAW STORYBOARD INPUT:\n{raw_input}"
        )

    if input_mode == "script":
        if re.search(r"\b(radar|ra[- ]?đa|sonar)\b", raw_input, re.I):
            user_msg += (
                "\nUse naval_radar_map only for a radar display explicitly requested in this shot "
                "(headline and telemetry_label or coordinates)."
            )
        if re.search(r"\b(ocean|sea|underwater|ship|sharks?|biển|đại dương|tàu|cá mập|dưới nước)\b", raw_input, re.I):
            user_msg += (
                "\nFor matching scenes only, additional atmosphere options are underwater_abyss, ocean_sharks, "
                "sunny_ocean. Additional sound tags are night_waves, torpedo_whine, sinking_bubbles, "
                "ocean_churn, sonar_ping, ship_horn, open_ocean_wind."
            )

    user_msg += DIRECTION_RULES
    user_msg += (
        "\nAdd top-level continuity (short English visual identifiers to repeat for recurring subjects). "
        "For each illustrated shot longer than 8s include sub_shots of 2-8s, each with sub_shot_id "
        "(e.g. 1.1a), visual_focus, distinct art_prompt_en and camera_motion. Show each new action "
        "in sequence. Preserve specified positions, props and match cuts.\n"
    )
    if style_preset and style_preset.get("visual_mode") == "data_race":
        user_msg += (
            "\n\nDATA-DRIVEN STAR-TRAIL RACE MODE ACTIVE (LOCKED 100%):\n"
            "EVERY SINGLE SHOT in this video MUST use `shot_type: \"motion_graphic\"` with "
            "`motion_graphic.template: \"star_trail_race\"` (DO NOT emit `timeline`, `2d_cinematic`, or SVG faces!). "
            "Populate `motion_graphic.data_race` with real entities (id, name, org, hex color) and chronological "
            "keyframes (at_sec, date_label, period_label, scores 0-100, leader_id, lead_changes, "
            "event_type in [intro, none, overtake, stock_drop, red_alert, outro], event_label) synchronized with the narration.\n"
            "STRICT QUALITY RULES FOR `data_race`:\n"
            "- NEVER duplicate the organization name as the entity name (bad: name='OpenAI', org='OpenAI'; good: name='GPT-4o', org='OpenAI').\n"
            "- Use specific chronological `date_label` values like '26.03.2025' or '05.2024', never bare years alone.\n"
            "- Use only supported scores. Do not force overtakes. Include source on each keyframe only when provided by the user. Mark unsourced scores as illustrative with empty source.\n"
            "- Shot 1 should open with `mode: \"intro\"` (or `event_type: \"intro\"`) and the final shot should close with `mode: \"outro\"`.\n"
            "- Keep `lead_changes` monotonically increasing across shots (do NOT reset to 0 on every shot).\n"
            "- When the input ends with date,entity,score,unit,source CSV or TSV, keep the exact date_label "
            "and name strings. Use each date once, in table order, with at least two dates per shot. "
            "These dates override the recommended shot count. Do not invent additional events or scores. "
            "Otherwise prefer concise pacing (6–12 keyframes per race shot)."
        )
    elif style_preset and style_preset.get("visual_mode") == "motion_graphic_ui":
        user_msg += (
            "\n\nCLEAN EXPLAINER UI MODE ACTIVE:\n"
            "Every shot must use `shot_type: \"motion_graphic\"` with `motion_graphic.template: \"explainer_card\"` "
            "(headline, subheadline, telemetry_label, labels[]) using the preset palette."
        )

    if resolved_lang == "vi":
        user_msg += (
            "\n\nOUTPUT LANGUAGE — VIETNAMESE (TIẾNG VIỆT):\n"
            "Write `title`, `subtitle_en`, `narration_vi`, `narration_en` (the spoken narration), "
            "and ALL displayed `motion_graphic` labels (`metric_label`, `change_label`, `period_label`, `event_label`) "
            "in natural, gripping Vietnamese documentary style. Do NOT translate the narration into English.\n"
            "Keep `art_prompt_en` in English so image generation models understand it accurately."
        )
    else:
        user_msg += (
            "\n\nOUTPUT LANGUAGE — ENGLISH (US/UK):\n"
            "Write `title`, `subtitle_en`, `narration_en` (the spoken narration), and displayed `motion_graphic` labels in English. "
            "Keep `narration_vi` as an accurate Vietnamese translation for review."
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

    system_prompt = build_director_system_prompt(resolved_lang)
    local_idea = input_mode == "idea" and get_settings().llm_provider == "ollama"
    if local_idea:
        system_prompt = system_prompt.split("JSON SCHEMA TO RETURN:")[0]
    raw_reply = await call_llm(
        system_prompt=system_prompt,
        schema=_idea_schema(min_shots, max_shots) if local_idea else "json",
        user_prompt=user_msg,
        max_tokens=16000,
        temperature=0.3, progress=progress,
    )
    parsed = _extract_json_block(raw_reply)
    if local_idea:
        for i, shot in enumerate(parsed["shots"], 1):
            shot["shot_id"] = f"1.{i}"
    return parsed


async def shorten_narration(shots: list[Shot], language: str, ratio: float) -> dict[str, tuple[str, str]]:
    """One bounded rewrite for a generated idea, never touch the supplied script."""
    field = "narration_vi" if language == "vi" else "narration_en"
    texts = {s.shot_id: getattr(s, field) or s.narration_en for s in shots}
    request = {sid: {"text": line, "word_limit": max(3, round(len(line.split()) * ratio))}
               for sid, line in texts.items()}
    result = _extract_json_block(await call_llm(
        system_prompt="Shorten each line in its original language to the word limit, preserving facts, dates, "
                      "names, numbers, order and quotes. Return one JSON object mapping each shot ID to an object "
                      "with text (shortened line in the same language) and vi (Vietnamese translation).",
        user_prompt=json.dumps(request, ensure_ascii=False), max_tokens=8000, temperature=0.15,
        schema=obj(**{sid: obj(text=TEXT, vi=TEXT) for sid in texts})))
    revised = {}
    for sid, original in texts.items():
        entry = result.get(sid)
        if not isinstance(entry, dict):
            continue
        line, vi = entry.get("text"), entry.get("vi")
        if not isinstance(line, str) or not line.strip() or len(line.split()) >= len(original.split()):
            continue
        if language == "vi":
            vi = line
        if not isinstance(vi, str) or not vi.strip():
            continue
        if re.findall(r"\d+", line) == re.findall(r"\d+", original):
            revised[sid] = (line, vi)
    return revised


SVG_ARTIST_SYSTEM_PROMPT = """You are a Master 2D Vector Background & Concept Illustrator for animated documentaries (Fern, Kurzgesagt, Samurai Jack, Banner Saga).
Generate ONLY a single valid, self-contained `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">...</svg>` artwork.

STRICT ARTISTIC REQUIREMENTS:
0. Keep internal reasoning under 2 sentences—do NOT draft SVG code in your thoughts; output `<svg ...>` directly!
1. Output ONLY `<svg ...>...</svg>` — no markdown explanation, no `<script>`, no external `<image>` URLs, no `<text>` elements!
2. Use rich multi-stop `<linearGradient>`, `<radialGradient>`, `<filter>` (soft glow/blur), atmospheric depth layers (background, midground, foreground highlights and rim lighting).
3. Draw only the scene described. Keep silhouettes readable, match the requested setting, subjects, era, lighting and style.
4. Fill the entire `{W}x{H}` canvas richly with 25–55 SVG paths/shapes/gradients so it looks like a polished graphic-novel painting.
"""


def _procedural_fallback_svg(shot: Shot, width: int, height: int) -> str:
    """Non-representational placeholder. Never substitute an unrelated subject."""
    h = int(hashlib.sha256(shot.shot_id.encode()).hexdigest()[:8], 16)
    accent = {
        "explosion_fire": "#E36139", "dawn_glare": "#FFBD76", "dust_motes": "#C7A466",
        "underwater_abyss": "#0B778D", "sunny_ocean": "#84DAEA", "ocean_sharks": "#227088",
    }.get(shot.atmosphere_vfx, "#719EC0")
    rings = "".join(
        f'<circle cx="{width * (0.25 + h % 51 / 100)}" cy="{height * 0.46}" '
        f'r="{min(width, height) * (0.09 + i * 0.082)}" fill="none" '
        f'stroke="{accent}" stroke-width="{1 + i % 3}" opacity="0.22"/>'
        for i in range(9)
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">
    <defs><radialGradient id="light"><stop stop-color="{accent}" stop-opacity="0.55"/>
    <stop offset="1" stop-color="#09131F" stop-opacity="0"/></radialGradient></defs>
    <rect width="100%" height="100%" fill="#09131F"/>
    <rect width="100%" height="100%" fill="url(#light)"/>{rings}</svg>"""


async def _local_vector(shot: Shot, width: int, height: int, style: str) -> str:
    """Constrain small models to drawing commands. Python owns the XML and canvas."""
    w, h = (320, 180) if width >= height else (180, 320)
    color = {"type": "string", "pattern": "^#[0-9A-Fa-f]{6}$"}
    path = {"type": "string", "pattern": "^M[0-9MLCQHVZmlcqhvz., -]{8,150}$"}
    schema = obj(top=color, bottom=color, layers=array(obj(subject={"type": "string"}, fill=color, d=path), 10, 16))
    reply = await call_llm(
        system_prompt=(
            f"Illustrate the scene as SVG paths on a {w} by {h} canvas, origin top left, Y down. "
            "Output a JSON object with top and bottom background gradient colors and 10-16 filled layers. "
            "The gradient already covers the entire sky. NEVER draw canvas-size rectangles. "
            "For every layer first name a specific physical part of the scene and its location, "
            "then choose a hex fill and d, a short closed SVG path that traces that part precisely. "
            "Use different coordinates for every object. Use C or Q for curves. "
            "Draw in painter order: environment, large recognizable subject silhouette, individual features, "
            "highlights, shadows, foreground. Respect scale and use contrast. No text."
        ),
        user_prompt=f"Draw: {shot.art_prompt_en or shot.visual_description_vi}. Style: {style}.",
        schema=schema, max_tokens=2400, temperature=.25)
    drawing = json.loads(reply)
    fills = [drawing["top"], drawing["bottom"], *(item["fill"] for item in drawing["layers"])]
    if not all(re.fullmatch(color["pattern"], value) for value in fills):
        raise ValueError("Màu SVG không hợp lệ.")
    if not all(re.fullmatch(path["pattern"], layer["d"]) for layer in drawing["layers"]):
        raise ValueError("Đường vẽ SVG không hợp lệ.")
    paths = "".join(f'<path fill="{layer["fill"]}" d="{layer["d"]}"/>'
                    for layer in drawing["layers"])
    if not paths or len({layer["d"] for layer in drawing["layers"]}) < 5:
        raise ValueError("Thiếu đường vẽ riêng biệt.")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {w} {h}">'
            '<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
            f'<stop stop-color="{fills[0]}"/><stop offset="1" stop-color="{fills[1]}"/>'
            f'</linearGradient></defs><rect width="{w}" height="{h}" fill="url(#sky)"/>{paths}</svg>')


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
        if get_settings().llm_provider == "ollama":
            return await _local_vector(shot, width, height, visual_style), False
        reply = await call_llm(
            system_prompt=sys_prompt,
            user_prompt=user_prompt,
            schema=None, max_tokens=12000,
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
