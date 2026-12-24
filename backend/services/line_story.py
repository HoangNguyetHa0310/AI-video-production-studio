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


_SCENE_HEADER_RE = re.compile(
    r"^\s*(?:#{1,4}\s*|\*{1,2})?(?:Cảnh|Canh|Scene|Phần|Phan)\s+(\d+(?:\.\d+)?)\s*[:.\-–—]?\s*(.*)$",
    re.I,
)
_FIELD_LABEL_RE = re.compile(
    r"^\s*(?:[-*•]\s*)?(?:\*{1,2})?"
    r"(Hình ảnh|Hinh anh|Visual|Minh họa|Lời dẫn|Loi dan|Lời bình|Loi binh|Thoại|Narration|Voiceover|"
    r"Chữ trên màn hình|Chu tren man hinh|On-screen text|Text on screen|Tiêu đề màn hình|"
    r"Âm thanh|Am thanh|SFX|Nhạc nền|Góc máy|Camera)"
    r"(?:\*{1,2})?\s*:\s*(.*)$",
    re.I,
)


def _strip_quotes(text: str) -> str:
    s = text.strip()
    if len(s) >= 2 and s[0] in '"\'“‘' and s[-1] in '"\'”’':
        return s[1:-1].strip()
    return s


def _parse_prose_storyboard(raw: str) -> tuple[str, list[dict]] | None:
    """Parse prose scripts formatted with `Cảnh N:` + `Hình ảnh:` / `Lời dẫn:` / `Chữ trên màn hình:`."""
    lines = raw.splitlines()
    scene_indices = [i for i, line in enumerate(lines) if _SCENE_HEADER_RE.match(line)]
    if not scene_indices:
        return None

    # Extract title from header lines before the first scene, skipping date/@author/duration notes.
    title = ""
    for line in lines[:scene_indices[0]]:
        clean = re.sub(r"^[#*\s]+|[*]+$", "", line).strip()
        if not clean:
            continue
        if re.search(r"@\S+|thời lượng|duration|giọng dẫn|ước tính", clean, re.I):
            continue
        clean = re.sub(r"^(?:Kịch bản video|Script)\s*:\s*", "", clean, flags=re.I).strip()
        if clean:
            title = clean
            break

    parsed: list[dict] = []
    for idx, start_line in enumerate(scene_indices):
        end_line = scene_indices[idx + 1] if idx + 1 < len(scene_indices) else len(lines)
        header_m = _SCENE_HEADER_RE.match(lines[start_line])
        if not header_m:
            continue
        scene_num = header_m.group(1)
        header_rest = re.sub(r"\*{1,2}", "", header_m.group(2)).strip()
        timing_m = re.search(r"\(([^)]*\d+:\d+[^)]*)\)", header_rest)
        timing_hint = timing_m.group(1).strip() if timing_m else ""
        scene_title = re.sub(r"\s*\([^)]*\d+:\d+[^)]*\)\s*", "", header_rest).strip(" :-–—")

        buckets: dict[str, list[str]] = {"visual": [], "narration": [], "on_screen": [], "sfx": [], "camera": []}
        current_key: str | None = None
        for line in lines[start_line + 1:end_line]:
            stripped = line.strip()
            if not stripped:
                continue
            fm = _FIELD_LABEL_RE.match(stripped)
            if fm:
                label = fm.group(1).lower()
                val = fm.group(2).strip()
                if any(k in label for k in ("hình ảnh", "hinh anh", "visual", "minh họa")):
                    current_key = "visual"
                elif any(k in label for k in ("lời dẫn", "loi dan", "lời bình", "loi binh", "thoại", "narration", "voiceover")):
                    current_key = "narration"
                elif any(k in label for k in ("chữ trên màn hình", "chu tren man hinh", "on-screen", "text on screen", "tiêu đề")):
                    current_key = "on_screen"
                elif any(k in label for k in ("âm thanh", "am thanh", "sfx", "nhạc")):
                    current_key = "sfx"
                else:
                    current_key = "camera"
                if val:
                    buckets[current_key].append(val)
            elif current_key:
                buckets[current_key].append(stripped)

        narration = _strip_quotes(" ".join(buckets["narration"]))
        if not narration:
            continue
        visual = " ".join(buckets["visual"]).strip() or scene_title or narration
        on_screen = _strip_quotes(" ".join(buckets["on_screen"]))
        sfx = " ".join(buckets["sfx"]).strip()
        camera = " ".join(buckets["camera"]).strip()
        sid = scene_num if "." in scene_num else f"1.{scene_num}"
        parsed.append(dict(
            shot_id=sid,
            timing_hint=timing_hint,
            scene_title=scene_title,
            narration=narration,
            visual=visual,
            on_screen=on_screen,
            sfx=sfx,
            camera=camera,
        ))
    if not parsed:
        return None
    return (title or parsed[0]["scene_title"] or parsed[0]["narration"][:86], parsed)


def script_board(raw: str, lang: str) -> dict | None:
    """Preserve camera, sound and visual columns without reading them out loud.

    Translation, non-standard tables and advanced graphics stay on the full director path.
    """
    prose = _parse_prose_storyboard(raw)
    if prose:
        prose_title, prose_scenes = prose
        if detect_language(" ".join(s["narration"] for s in prose_scenes)) != lang:
            return None
        shots = []
        for s in prose_scenes:
            data = dict(
                shot_id=s["shot_id"],
                timing_hint=s["timing_hint"],
                narration_en=s["narration"],
                narration_vi=s["narration"] if lang == "vi" else "",
                visual_description_vi=s["visual"],
                camera_description_vi=s["camera"],
                sfx_description_vi=s["sfx"],
                art_prompt_en=s["visual"],
                shot_type="2d_cinematic",
                sfx_tags=[],
            )
            if s["on_screen"]:
                data["motion_graphic"] = {"template": "none", "headline": s["on_screen"]}
            elif s["scene_title"]:
                data["motion_graphic"] = {"template": "none", "headline": s["scene_title"]}
            shots.append(data)
        return dict(title=prose_title, shots=shots)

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
                if quote:
                    spec.update(quote_text=quote[1], headline="Nhật ký" if lang == "vi" else "Journal")
                    data["sfx_tags"] = ["page_turn", "pen_scratch", "pen_underline"]
                    data.update(shot_type="motion_graphic", motion_graphic=spec)
            if data["shot_type"] != "motion_graphic" and kind == "naval_radar_map":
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
    "snow": "tuyết|băng giá|mùa đông|giá rét|lạnh cóng|đóng băng|snow|winter|blizzard|frost",
    "map": "bản đồ|châu âu|lục địa|biên giới|phong tỏa|tiến quân|vượt sông|nội địa|chiến dịch|map|europe|continent|border|invasion",
    "deep": "dưới nước|dưới biển|đáy biển|underwater|submerged",
    "sea": "tàu chiến|đại dương|thủy thủ|sóng biển|ocean|waves?|sailors?|ship|cruiser",
    "forest": "rừng|cây thông|forest|trees?|woods?|hạt giống|seed",
    "city": "thành phố|đô thị|cao ốc|city|downtown|skyline",
    "room": "căn phòng|văn phòng|bàn làm việc|thư viện|room|office|desk|library",
    "space": "hành tinh|vũ trụ|mặt trăng|quỹ đạo|planet|space|moon|orbit|galaxy",
    "peak": "đỉnh núi|ngôi sao|vị thần|mountain|summit|peak|star",
}
SUBJECT = {
    "plane": "máy bay|thủy phi cơ|plane|aircraft|seaplane",
    "shark": "cá mập|vây lưng|sharks?|fins?",
    "wreck": "chìm tàu|đắm tàu|sank|sinking|sinks",
    "ship": "con tàu|tàu cứu hộ|tàu chiến|thân tàu|tàu tuần dương|cruiser|ships?|boats?|vessel",
    "rocket": "tên lửa|rockets?",
    "planet": "trái đất|hành tinh|earth|planets?",
    "tree": "nảy mầm|mọc lên|sprout|grows?|seedling",
    "pair": "hai người|đôi bạn|gặp người lạ|người đối diện|cộng sự|together|friends|stranger",
    "sun": "bình minh|mặt trời|sunrise|dawn|sun",
}
ACTIONS = {
    "run": "chạy|xung phong|rút lui|ran|running|runs?|charge|retreat",
    "walk": "bước|đi bộ|lê bước|tiến vào|vượt sông|walks?|walked|walking|march",
    "swim": "bơi|thủy thủ|swim|swimming|sailors",
    "wave": "vẫy|giơ tay chào|mở lời|waved|greet",
    "sad": "buồn|khóc|cô đơn|thất bại|thiệt hại|ngại|quê|bỏ lỡ|thương vong|chết|sad|cry|alone|fail|loss",
    "reach": "vươn|với tay|đẩy thử|reach|touch|push",
    "sit": "ngồi|sat|sits?|sitting",
    "celebrate": "mừng|thành công|thắng|may mắn|win|won|happy|success",
    "point": "chỉ tay|giải thích|points?|pointing|explain",
    "wonder": "tự hỏi|tại sao|vì sao|chuyện gì|đoán xem|why|wonder|guess",
}
PROPS = {
    "heart": "yêu|trái tim|love|heart",
    "brain": "bộ não|tâm lý|trí nhớ|brain|psychology|memory",
    "clock": "thời gian|đồng hồ|clock",
    "book-open": "cuốn sách|đọc sách|sách thư viện|sách dùng chung|book",
    "lightbulb": "ý tưởng|bí quyết|idea|secret",
    "smartphone": "điện thoại|tin nhắn|phone|smartphone",
    "mail": "gửi thư|email|letter|mail",
    "door-open": "cánh cửa|mở cửa|door",
    "calendar": "lịch|calendar",
    "swords": "chiến tranh|trận đánh|kỵ binh|đại bác|đại quân|quân đội|war|battle|army",
    "flame": "cháy|lửa|thiêu rụi|fire|burn|flames",
    "compass": "dẫn đường|hướng|compass|navigate",
}
EMOTIONS = {
    "worried": "thất bại|thiệt hại|ngại|quê|từ chối|bỏ lỡ|hiểm nguy|giá rét|thương vong|chết|đói|rút lui|lê bước|fail|worried|loss|reject|cold",
    "curious": "tự hỏi|bất ngờ|ngạc nhiên|tại sao|vì sao|chuyện gì|đoán xem|wonder|surprise|why|what happened",
    "happy": "thành công|thắng|may mắn|vô hạn|lợi ích|đồng ý|nhận lời|success|win|lucky|agree",
    "determined": "thách thức|chủ động|mở lời|tiến vào|canh bạc|quyết tâm|đánh nhanh|vượt sông|challenge|bold|advance",
}

_VI_STAT_WORDS = [
    (r"\bsáu trăm nghìn\b", "600,000"),
    (r"\bnăm trăm nghìn\b", "500,000"),
    (r"\bmột trăm nghìn\b", "100,000"),
    (r"\bsáu trên mười\b", "6 / 10"),
    (r"\bsáu,\s*bảy người\b", "6–7 / 10"),
    (r"\bchưa đến ba người\b", "< 3 / 10"),
    (r"\bhơn mười năm\b", "> 10 năm"),
    (r"\bsáu tháng\b", "6 tháng"),
    (r"\bmười năm\b", "10 năm"),
]


def _match(text: str, mapping: dict) -> str:
    return next((key for key, pattern in mapping.items()
                 if re.search(r"\b(?:"+pattern+r")\b", text, re.I)), "")


def _extract_date_milestone(phrase: str) -> tuple[str, str]:
    """Detect Vietnamese/English calendar dates before stat extraction so 'Tháng 12 năm 1812' is never misread as '12 năm'."""
    m_full = re.search(r"\bngày\s+(\d{1,2})\s+tháng\s+(\d{1,2})(?:\s+năm\s+(\d{4}))?", phrase, re.I)
    if m_full:
        d, mo, y = m_full.group(1), m_full.group(2), m_full.group(3)
        date_str = f"{d}/{mo}/{y}" if y else f"{d}/{mo}"
        rest = (phrase[:m_full.start()] + " " + phrase[m_full.end():]).strip(" ,.;:–—-")
        return date_str, _short_headline(rest, 6)
    m_my = re.search(r"\btháng\s+(\d{1,2})\s+năm\s+(\d{4})\b", phrase, re.I)
    if m_my:
        date_str = f"Tháng {m_my.group(1)}/{m_my.group(2)}"
        rest = (phrase[:m_my.start()] + " " + phrase[m_my.end():]).strip(" ,.;:–—-")
        return date_str, _short_headline(rest, 6)
    return "", ""


def _extract_stat(phrase: str) -> tuple[str, str]:
    # Strip date expressions first so '12 năm 1812' or '24 tháng 6' is never misparsed as a quantity.
    cleaned = re.sub(r"\b(?:ngày\s+\d{1,2}\s+)?tháng\s+\d{1,2}(?:\s+năm\s+\d{4})?\b", "", phrase, flags=re.I)
    m = re.search(r"(\d[\d.,]*\s*(?:%|/\s*\d+|\s*(?:nghìn|triệu|tỷ|người|quân|k|M|B)\b))", cleaned, re.I)
    if m:
        val = re.sub(r"\s+", " ", m.group(1)).strip()
        rest = (cleaned[:m.start()] + " " + cleaned[m.end():]).strip(" ,.;:–—-")
        words = rest.split()
        label = " ".join(words[:6]) if words else ""
        return val, label
    for pattern, pretty in _VI_STAT_WORDS:
        m2 = re.search(pattern, cleaned, re.I)
        if m2:
            rest = (cleaned[:m2.start()] + " " + cleaned[m2.end():]).strip(" ,.;:–—-")
            words = rest.split()
            return pretty, " ".join(words[:6])
    return "", ""


def _short_headline(phrase: str, max_words: int = 6) -> str:
    clean = re.sub(r'[“”"\'()]', "", phrase).strip(" ,.;:!?…–—-")
    words = clean.split()
    if len(words) <= max_words:
        return clean
    return " ".join(words[:max_words])


def _extract_list_items(phrase: str) -> list[str]:
    clean = re.sub(r"[.!?…]+$", "", phrase).strip()
    parts = [p.strip(" ,;:") for p in re.split(r",\s*|\s+và\s+|\s+hay\s+|\s+and\s+", clean) if p.strip()]
    short_parts = [p for p in parts if 1 <= len(p.split()) <= 4]
    if len(short_parts) >= 3:
        return short_parts[:3]
    return []


def _infer_story_fields(
    phrase: str,
    visual_ctx: str,
    on_screen_text: str,
    is_first: bool,
    guess: dict,
) -> dict:
    emotion = guess.get("emotion") if guess.get("emotion") in get_args(LineBeat.model_fields["emotion"].annotation) else (
        _match(phrase, EMOTIONS) or "neutral"
    )
    if is_first and on_screen_text:
        return dict(
            layout="title_card",
            headline=on_screen_text[:120],
            accent_word=on_screen_text.split()[-1] if on_screen_text.split() else "",
            stat_value="",
            stat_label="",
            speech_text="",
            emotion=emotion,
            items=[],
        )

    date_val, date_label = _extract_date_milestone(phrase)
    if date_val:
        return dict(
            layout="timeline",
            headline=date_label or _short_headline(phrase, 6),
            accent_word=date_val,
            stat_value=date_val[:40],
            stat_label=date_label[:80],
            speech_text="",
            emotion=emotion,
            items=[date_val],
        )

    stat_val, stat_label = _extract_stat(phrase)
    if stat_val:
        return dict(
            layout="stat_callout",
            headline=stat_label or _short_headline(phrase, 5),
            accent_word=stat_val,
            stat_value=stat_val[:40],
            stat_label=stat_label[:80],
            speech_text="",
            emotion=emotion,
            items=[],
        )

    if "?" in phrase:
        return dict(
            layout="dialogue",
            headline="",
            accent_word="",
            stat_value="",
            stat_label="",
            speech_text=_short_headline(phrase, 9) + ("?" if not phrase.strip().endswith("?") else ""),
            emotion="curious",
            items=[],
        )

    if re.search(r"\b(?:nhưng|so với|gấp đôi|ngược lại|từ chối|thất bại|chỉ một phần nhỏ|however|but|versus|twice)\b", phrase, re.I):
        clauses = [c.strip(" ,.;:") for c in re.split(r"\b(?:nhưng|còn nếu|so với|ngược lại|but|however|versus)\b", phrase, maxsplit=1, flags=re.I) if c.strip()]
        if len(clauses) == 2:
            items = [_short_headline(clauses[0], 4), _short_headline(clauses[1], 4)]
        else:
            items = ["Kỳ vọng", "Thực tế"]
        return dict(
            layout="comparison",
            headline=_short_headline(phrase, 5),
            accent_word=items[-1],
            stat_value="",
            stat_label="",
            speech_text="",
            emotion=emotion,
            items=items,
        )

    list_items = _extract_list_items(phrase)
    if list_items:
        return dict(
            layout="icon_strip",
            headline=_short_headline(phrase, 5),
            accent_word="",
            stat_value="",
            stat_label="",
            speech_text="",
            emotion=emotion,
            items=list_items,
        )

    # Default minimalist explainer beat (video-mau2 style: dark stage + punchy headline)
    g_layout = guess.get("layout") if guess.get("layout") in get_args(LineBeat.model_fields["layout"].annotation) else "minimal_stage"
    g_head = str(guess.get("headline") or "").strip()[:120] or _short_headline(phrase, 6)
    return dict(
        layout=g_layout,
        headline=g_head,
        accent_word="",
        stat_value="",
        stat_label="",
        speech_text="",
        emotion=emotion,
        items=[],
    )


def _resolve(
    phrase: str,
    index: int,
    guess: dict,
    previous: str,
    ordinal: int,
    visual_ctx: str = "",
    on_screen_text: str = "",
    is_first: bool = False,
) -> LineBeat:
    valid = {key: guess.get(key) for key in ("world", "subject", "action")
             if guess.get(key) in get_args(LineBeat.model_fields[key].annotation)}
    combined = f"{phrase} {visual_ctx}".strip()
    matched_world = _match(phrase, WORLD) or (_match(visual_ctx, WORLD) if is_first else "")
    world = matched_world or valid.get("world") or ("minimal" if previous in ("city", "room") else previous)
    # Never let LLM hallucinate 'sun' unless the narration explicitly mentions sun/dawn.
    if valid.get("subject") == "sun" and not _match(phrase, {"sun": SUBJECT["sun"]}):
        valid.pop("subject", None)
    subject = _match(phrase, SUBJECT) or valid.get("subject") or "person"
    action = _match(phrase, ACTIONS) or valid.get("action") or ("point", "wonder", "walk")[ordinal % 3]
    symbol = str(guess.get("symbol") or "").strip().lower().replace(" ", "-")
    if symbol not in symbols():
        symbol = _match(combined, PROPS)
        if not symbol:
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

    story = _infer_story_fields(phrase, visual_ctx, on_screen_text, is_first, guess)
    return LineBeat(
        word_index=index,
        world=world,
        action=action,
        subject=subject,
        symbol=symbol,
        **story,
    )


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
        if kept and all(getattr(kept[-1], k) == getattr(beat, k) for k in ("subject", "world", "action", "symbol", "layout", "headline", "stat_value")):
            continue
        kept.append(beat)
    shot.line_beats = kept


def _is_empty_motion_graphic(shot: Shot) -> bool:
    if shot.shot_type != "motion_graphic":
        return False
    mg = shot.motion_graphic
    if not mg or mg.template in ("none", ""):
        return True
    if mg.template == "star_trail_race":
        return not (mg.data_race and mg.data_race.keyframes)
    if mg.template == "vintage_journal_quote":
        return not mg.quote_text.strip()
    if mg.template == "naval_radar_map":
        return not (mg.headline.strip() or mg.telemetry_label.strip())
    # Generic motion graphics (map_focus, timeline, data_stat_card, etc.) need real data, not just an empty grid.
    has_data = bool(mg.events or mg.labels or mg.stat_value.strip() or mg.quote_text.strip())
    return not has_data


async def direct_lines(shots: list[Shot], language: str, progress) -> None:
    """The model selects objects, layouts and gestures only. It cannot rewrite narration or emit SVG."""
    entries = []
    for shot in shots:
        if _is_empty_motion_graphic(shot):
            shot.shot_type = "2d_cinematic"
            shot.scene_template = "line_art"
        if shot.shot_type != "2d_cinematic" or shot.scene_template not in ("none", "line_art"):
            continue
        text = get_spoken_narration(shot, language)
        shot.scene_template = "line_art"
        shot.sub_shots.clear()
        shot.image_queries.clear()
        shot.line_beats.clear()
        on_screen = shot.motion_graphic.headline.strip() if shot.motion_graphic else ""
        for beat_i, (index, phrase) in enumerate(_beats(text)):
            entries.append((shot, index, phrase, on_screen if beat_i == 0 else "", beat_i == 0))
    provider = get_settings().llm_provider
    available = provider in ("gemini", "ollama")
    batch_size = 40 if provider == "gemini" else 10
    schema = obj(
        **{k: {"enum": list(get_args(LineBeat.model_fields[k].annotation))}
           for k in ("world", "subject", "action", "layout", "emotion")},
        symbol=TEXT,
        headline=TEXT,
    )
    previous = "minimal"
    prev_layout = ""
    for start in range(0, len(entries), batch_size):
        batch = entries[start:start+batch_size]
        guesses = {}
        progress(f"Chọn chuyển động {start+1}–{start+len(batch)}/{len(entries)}")
        if available:
            request = {str(i): [phrase, s.visual_description_vi[:320] if s.visual_description_vi !=
                       get_spoken_narration(s, language) else ""] for i, (s, _, phrase, _, _) in enumerate(batch)}
            lang_name = "Vietnamese" if language == "vi" else "English"
            try:
                async with asyncio.timeout(45 if provider == "gemini" else 25):
                    reply = await call_llm(
                        system_prompt=f"Direct a minimalist stick-figure explainer animation on a pure black background. "
                        f"Return ONLY valid JSON mapping each string index to {{world, subject, action, layout, emotion, symbol, headline}}. "
                        f"IMPORTANT: headline MUST be in {lang_name} (2-6 words), NEVER English if the narration is Vietnamese. "
                        f"Never use subject='sun' unless the narration literally mentions sunrise/sun. "
                        f"Prefer world='minimal' unless the beat explicitly depicts snow, map, sea, forest, city, room, space or peak. "
                        f"Vary layouts across consecutive beats so the video never feels repetitive.",
                        user_prompt=json.dumps(request, ensure_ascii=False), temperature=.1,
                        schema=obj(**{k: schema for k in request}), max_tokens=2800 if provider == "gemini" else 1400)
                    cleaned_reply = re.sub(r"^```(?:json)?\s*|\s*```$", "", reply.strip(), flags=re.I)
                    guesses = json.loads(cleaned_reply)
            except (TimeoutError, RuntimeError, ValueError):
                available = False
        for i, (s, index, phrase, on_screen, is_first) in enumerate(batch):
            guess = guesses.get(str(i)) if isinstance(guesses, dict) else None
            if isinstance(guess, dict) and language == "vi":
                # Guard against English-only headlines hallucinated on Vietnamese narration.
                gh = str(guess.get("headline") or "").strip()
                if gh and not re.search(r"[ăâđêôơưạ-ỹàáảãèéìíòóùúỳý0-9]", gh.casefold()):
                    guess = {**guess, "headline": ""}
            visual_ctx = s.visual_description_vi if s.visual_description_vi != get_spoken_narration(s, language) else ""
            beat = _resolve(
                phrase,
                index,
                guess if isinstance(guess, dict) else {},
                previous,
                start + i,
                visual_ctx=visual_ctx,
                on_screen_text=on_screen,
                is_first=is_first,
            )
            # Anti-repetition: avoid identical minimal_stage + action back-to-back.
            if beat.layout == prev_layout == "minimal_stage":
                beat.action = ("point", "walk", "wonder", "reach")[(start + i) % 4]
            previous = beat.world
            prev_layout = beat.layout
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
