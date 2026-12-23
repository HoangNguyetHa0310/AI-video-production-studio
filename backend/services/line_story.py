"""Turn narration into timed drawing instructions. No image files or generated code."""
from __future__ import annotations

import asyncio
import json
import re
from functools import lru_cache
from typing import get_args

from backend.config import ROOT_DIR, get_settings
from backend.models import LineBeat, SceneTemplate, Shot
from backend.services.llm_client import call_llm
from backend.services.storyboard_table import read_table, obj, TEXT, _graphic
from backend.services.voice_engine import get_available_voices, get_spoken_narration


def detect_language(raw: str) -> str:
    language, rows = read_table(raw)
    if language:
        return language
    sample = " ".join(row[2] for row in rows) if rows else raw
    return "vi" if re.search(r"[ăâđêôơưạ-ỹàáảãèéìíòóùúỳý]", sample.casefold()) else "en"


def default_voice(language: str) -> str:
    voices = [v for v in get_available_voices() if v["language"] == language and v["available"]]
    if not voices:
        raise ValueError(f"Chưa có giọng đọc cho ngôn ngữ {language}.")
    return next((v["id"] for v in voices if v["provider"] in {"kokoro", "vieneu"}), voices[0]["id"])


def _sentences(raw: str) -> list[str]:
    # A title on its own Markdown heading is metadata. Preserve punctuation in the spoken text.
    parts = []
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("# "):
            continue
        units = re.split(r'(?<=[.!?…])\s+(?=\S)', line)
        for unit in units:
            if parts and re.search(r"\b(?:Dr|Mr|Mrs|Ms|St|Prof|ThS|TS)\.$", parts[-1]):
                parts[-1] += " " + unit
                continue
            words = unit.split()
            while len(words) > 44:
                split = next((n for n in range(35, 15, -1) if words[n-1].endswith((",", ";", ":"))), 32)
                parts.append(" ".join(words[:split]))
                words = words[split:]
            parts.append(" ".join(words))
    return parts or [raw.strip()]


def script_board(raw: str, lang: str) -> dict | None:
    """Preserve camera, sound and visual columns without reading them out loud.

    Translation, non-standard tables and advanced graphics stay on the full director path.
    """
    source, rows = read_table(raw)
    if (source or detect_language(raw)) != lang or (not rows and re.search(r"(?m)^\s*\|.*\||\t.*\t", raw)):
        return None
    if any(name in row[3] for row in rows for name in get_args(SceneTemplate) if name != "none"):
        return None
    title = re.search(r"(?m)^#\s+(.+)$", raw)
    if not rows:
        rows = [(f"1.{i}", "", text, text, "", "") for i, text in enumerate(_sentences(raw), 1)]
    shots = []
    for sid, hint, text, visual, camera, sfx in rows:
        if not text.strip():
            continue
        data = dict(shot_id=sid, timing_hint=hint, narration_en=text,
                    narration_vi=text if lang == "vi" else "", visual_description_vi=visual,
                    camera_description_vi=camera, sfx_description_vi=sfx, art_prompt_en=visual,
                    shot_type="2d_cinematic", sfx_tags=[])
        kind = _graphic(visual) if visual != text else ""
        if kind:
            colors = re.findall(r"#[a-fA-F0-9]{6}\b", visual)
            spec = dict(template=kind, **dict(zip(("bg_color", "accent_color"), colors)))
            if kind == "naval_radar_map":
                sentences = _sentences(text)
                spec.update(headline=sentences[0], telemetry_label=sentences[-1] if len(sentences) > 1 else "RADAR")
                data["sfx_tags"] = ["sonar_ping"]
            elif kind == "vintage_journal_quote":
                quote = re.search(r"""(?<!\w)['"‘“](.+?)['"’”](?!\w)""", text)
                if not quote:
                    return None
                spec.update(quote_text=quote[1], headline="Nhật ký" if lang == "vi" else "Journal")
                data["sfx_tags"] = ["page_turn", "pen_scratch", "pen_underline"]
            else:
                return None
            data.update(shot_type="motion_graphic", motion_graphic=spec)
        shots.append(data)
    if not shots:
        return None
    return dict(title=title[1] if title else shots[0]["narration_en"][:86], shots=shots)


@lru_cache(maxsize=1)
def symbols() -> dict:
    # Only send trusted drawing primitives for the selected props to the browser.
    path = ROOT_DIR / "node_modules/lucide-static/icon-nodes.json"
    return json.loads(path.read_text()) if path.exists() else {}


def _beats(text: str) -> list[tuple[int, str]]:
    words = text.split()
    result = []
    start = 0
    while start < len(words):
        end = min(len(words), start + 16)
        for n in range(start+5, end+1):
            if len(words)-n >= 4 and words[n-1].endswith((",", ".", "!", "?", ":", ";", "…")):
                end = n
                break
        if len(words)-end < 4:
            end = len(words)
        result.append((start, " ".join(words[start:end])))
        start = end
    return result


# Independent layers, usable offline when the optional director is unavailable.
WORLD = {
    "deep": "dưới nước|dưới biển|đáy|underwater|submerged",
    "sea": "tàu|biển|sóng|đại dương|thủy thủ|ocean|waves?|sea|sailors?|ship",
    "forest": "rừng|cây|forest|trees?|woods?|hạt giống|seed",
    "city": "thành phố|đường phố|đô thị|tòa nhà|city|streets?|building",
    "room": "căn phòng|bàn|máy tính|computer|room|office|desk",
    "space": "hành tinh|vũ trụ|mặt trăng|quỹ đạo|planet|space|moon|orbit|galaxy",
    "peak": "núi|đỉnh|ngôi sao|mountain|summit|peak|star",
}
SUBJECT = {
    "plane": "máy bay|thủy phi cơ|plane|aircraft|seaplane",
    "shark": "cá mập|vây lưng|sharks?|fins?",
    "wreck": "chìm|đắm tàu|sank|sinking|sinks",
    "ship": "con tàu|tàu cứu hộ|tàu chiến|thân tàu|tàu tuần dương|cruiser|ships?|boats?|vessel",
    "rocket": "tên lửa|rockets?",
    "planet": "trái đất|hành tinh|earth|planets?",
    "tree": "nảy mầm|mọc lên|sprout|grows?|seedling",
    "pair": "hai người|đôi bạn|together|friends|gặp nhau",
    "sun": "bình minh|mặt trời|sunrise|dawn|sun",
}
ACTIONS = {
    "run": "chạy|ran|running|runs?", "walk": "bước|đi bộ|walks?|walked|walking",
    "swim": "bơi|thủy thủ|swim|swimming|sailors", "wave": "vẫy|giơ tay chào|waved",
    "sad": "buồn|khóc|cô đơn|sad|cry|alone", "reach": "vươn|với tay|reach|touch",
    "sit": "ngồi|sat|sits?|sitting", "celebrate": "mừng|thành công|win|won|happy",
    "point": "chỉ tay|points?|pointing", "wonder": "tự hỏi|tại sao|vì sao|why|wonder",
}
PROPS = {"heart": "yêu|trái tim|love|heart", "brain": "bộ não|trí nhớ|brain|memory",
         "clock": "thời gian|đồng hồ|time|clock", "book-open": "cuốn sách|đọc sách|book",
         "lightbulb": "ý tưởng|idea|light bulb", "smartphone": "điện thoại|phone|smartphone",
         "cpu": "trí tuệ nhân tạo|artificial intelligence|chip", "sun": "ánh nắng|sunlight"}


def _match(text: str, mapping: dict) -> str:
    return next((key for key, pattern in mapping.items()
                 if re.search(r"\b(?:"+pattern+r")\b", text, re.I)), "")


def _resolve(phrase: str, index: int, guess: dict, previous: str, ordinal: int) -> LineBeat:
    valid = {key: guess.get(key) for key in ("world", "subject", "action")
             if guess.get(key) in get_args(LineBeat.model_fields[key].annotation)}
    world = _match(phrase, WORLD) or valid.get("world") or previous
    subject = _match(phrase, SUBJECT) or valid.get("subject") or "person"
    action = _match(phrase, ACTIONS) or valid.get("action") or ("wonder", "point", "walk")[ordinal % 3]
    symbol = str(guess.get("symbol") or "").strip().lower().replace(" ", "-")
    if symbol not in symbols():
        symbol = _match(phrase, PROPS)
        if not symbol:
            # Allow new subjects in English scripts even with the director offline.
            nouns = re.findall(r"[a-z]{4,}", phrase.lower())
            symbol = next((noun for noun in nouns if noun in symbols() and
                           noun not in {"move", "check", "send", "list", "play", "star", "cloud"}), "")
    if "?" in phrase or _match(phrase, {"q": ACTIONS["wonder"]}):
        symbol = "question"
        action = "wonder"
        if not _match(phrase, SUBJECT):
            subject = "person"
    if subject in ("planet", "rocket"):
        world = "space"
    if subject == "sun":
        symbol = ""
    if subject == "person" and action == "swim" and world not in ("sea", "deep"):
        world = "sea"
    if subject in ("ship", "wreck", "shark"):
        world = "deep" if subject == "wreck" or world == "deep" else "sea"
    if subject == "person" and not symbol:
        symbol = "question" if action == "wonder" else ""
    return LineBeat(word_index=index, world=world, action=action, subject=subject, symbol=symbol)


def _continuity(shot: Shot, language: str) -> None:
    # A named subject in the direction column also covers introductory time/place clauses.
    # Retain the framing across a cut until the narration introduces another subject.
    line = get_spoken_narration(shot, language)
    context = shot.visual_description_vi if shot.visual_description_vi != line else ""
    subjects = {k: v for k, v in SUBJECT.items() if k in {"ship", "rocket", "shark", "plane", "planet"}}
    anchor = _match(line, subjects) if context else ""
    if anchor and not _match(context, {anchor: subjects[anchor]}):
        anchor = ""
    elif context and not _match(line, SUBJECT):
        anchor = _match(context, subjects)
    kept = []
    for beat, (_, phrase) in zip(shot.line_beats, _beats(line)):
        if _match(phrase, SUBJECT):
            anchor = beat.subject if beat.subject in subjects else ""
        elif re.search(r"\b(?:người|thủy thủ|anh ấy|she|he|sailors?|people)\b", phrase, re.I):
            anchor = ""
        elif anchor and beat.subject in ("person", anchor):
            beat.subject = anchor
            beat.symbol = ""
        if beat.subject in {"ship", "shark"}:
            beat.world = "sea" if beat.subject == "ship" else "deep"
        if beat.subject not in {"person", "pair", "sun"}:
            beat.symbol = ""
            # No actor gesture applies to an autonomous subject.
            if kept and kept[-1].subject == beat.subject:
                beat.action = kept[-1].action
        if kept and all(getattr(kept[-1], k) == getattr(beat, k) for k in ("subject", "world", "action", "symbol")):
            continue
        kept.append(beat)
    shot.line_beats = kept


async def direct_lines(shots: list[Shot], language: str, progress) -> None:
    """The model selects objects and gestures only. It cannot rewrite narration or emit SVG."""
    entries = []
    for shot in shots:
        if shot.shot_type != "2d_cinematic" or shot.scene_template not in ("none", "line_art"):
            continue
        text = get_spoken_narration(shot, language)
        shot.scene_template = "line_art"
        shot.sub_shots.clear()
        shot.image_queries.clear()
        shot.line_beats.clear()
        for index, phrase in _beats(text):
            entries.append((shot, index, phrase))
    available = get_settings().llm_provider == "ollama"
    schema = obj(**{k: {"enum": list(get_args(LineBeat.model_fields[k].annotation))}
                    for k in ("world", "subject", "action")}, symbol=TEXT)
    previous = "peak"
    for start in range(0, len(entries), 10):
        batch = entries[start:start+10]
        guesses = {}
        progress(f"Chọn chuyển động {start+1}–{start+len(batch)}/{len(entries)}")
        if available:
            request = {str(i): [phrase, s.visual_description_vi[:320] if s.visual_description_vi !=
                       get_spoken_narration(s, language) else ""] for i, (s, _, phrase) in enumerate(batch)}
            try:
                async with asyncio.timeout(25):
                    reply = await call_llm(
                        system_prompt="Direct a continuous minimalist stick figure animation. Each numbered item "
                        "is [spoken beat, optional shot context]. Select world, primary subject, and gesture "
                        "for THIS beat, in order. Prefer a person for abstract statements. Use wreck only "
                        "for a sinking vessel. For a person choose one relevant English Lucide icon name "
                        "like heart, book-open, clock, wallet, brain, atom, or empty string for no prop. "
                        "No text, markdown or paths. Keep the setting coherent as events unfold.",
                        user_prompt=json.dumps(request, ensure_ascii=False), temperature=.1,
                        schema=obj(**{k: schema for k in request}), max_tokens=1100)
                    guesses = json.loads(reply)
            except (TimeoutError, RuntimeError, ValueError):
                available = False
        for i, (s, index, phrase) in enumerate(batch):
            guess = guesses.get(str(i)) if isinstance(guesses, dict) else None
            beat = _resolve(phrase, index, guess if isinstance(guess, dict) else {}, previous, start+i)
            previous = beat.world
            s.line_beats.append(beat)
    for shot in shots:
        if not shot.line_beats:
            continue
        _continuity(shot, language)
        line = get_spoken_narration(shot, language)
        if any(b.world in {"sea", "deep"} for b in shot.line_beats):
            shot.sfx_tags = list(dict.fromkeys([*shot.sfx_tags, "night_waves"]))
        for tag, pattern in (("torpedo_whine", r"ngư lôi|torpedoes?"),
                             ("explosion_blast", r"xé toạc|phát nổ|nổ tung|exploded|explosion|blast")):
            match = re.search(r"\b(?:"+pattern+r")\b", line, re.I)
            if match:
                if tag not in shot.sfx_tags:
                    shot.sfx_tags.append(tag)
                shot.cue_phrases[tag] = match[0]


def render_beats(shot: Shot, language: str) -> list[dict]:
    """Resolve after synthesis so captions and drawings use the same local clock."""
    result = []
    words = shot.word_timestamps
    total = max(1, len(get_spoken_narration(shot, language).split()))
    for beat in shot.line_beats:
        start = beat.word_index / total * shot.duration_sec
        if words and beat.word_index:
            start = words[min(len(words)-1, round(beat.word_index*len(words)/total))].start_ms / 1000
        result.append({**beat.model_dump(), "at_sec": start, "nodes": symbols().get(beat.symbol, [])})
    return result
