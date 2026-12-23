"""Keep the user's six columns authoritative. Ask the model only for missing direction."""
from __future__ import annotations

import json
import re
from typing import get_args

from backend.models import SceneTemplate, ShotAtmosphere, ShotCamera
from backend.services.llm_client import Progress, call_llm


def read_table(raw: str) -> tuple[str, list[list[str]]]:
    rows = []
    lang = ""
    for line in raw.splitlines():
        line = line.strip(" \r")
        if not line.startswith("|") and "\t" not in line:
            continue
        fields = line[1:].removesuffix("|").split("|") if line.startswith("|") else line.split("\t")
        fields = [x.strip().strip("`") for x in fields]
        sid = fields[0].strip("*")
        if not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", sid) or not any(c.isdigit() for c in sid):
            if len(fields) == 6:
                label = fields[2].casefold()
                if "tiếng anh" in label or "english" in label:
                    lang = "en"
                if "tiếng việt" in label or "vietnamese" in label:
                    lang = "vi"
            continue
        if len(fields) != 6 or not fields[2] or not fields[3]:
            return "", []  # Let the general parser deal with irregular or merged columns.
        if any(row[0] == sid for row in rows):
            raise ValueError(f"Mã cảnh bị trùng: {sid}")
        fields[0] = sid
        if fields[2].startswith('"') and fields[2].endswith('"'):
            fields[2] = fields[2][1:-1].strip()
        rows.append(fields)
    return lang, rows


TEXT = {"type": "string"}


def obj(**props) -> dict:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def array(items, low=0, high=4) -> dict:
    return {"type": "array", "items": items, "minItems": low, "maxItems": high}


SEO = obj(youtube_description=TEXT, tiktok_caption=TEXT, facebook_caption=TEXT, hashtags=array(TEXT))


def _graphic(visual: str) -> str:
    if not re.search(r"motion[ _]graphic|đồ họa chuyển động", visual, re.I):
        return ""
    if re.search(r"radar|sonar|ra đa", visual, re.I):
        return "naval_radar_map"
    if re.search(r"nhật ký|journal", visual, re.I):
        return "vintage_journal_quote"
    if "timeline" in visual.casefold():
        return "timeline"
    return "other"


def illustration_fields() -> dict:
    return dict(image_queries=array(TEXT), cut_phrases=array(TEXT),
                sound_cues=array(obj(tag=TEXT, phrase=TEXT)))


DIRECTION_RULES = (
    "For illustrations give image_queries, one concrete 2-5 word English visual search per image, "
    "subject plus action, no style, no camera instructions. cut_phrases: for each picture AFTER the first copy its first "
    "2-6 spoken words VERBATIM in the requested narration language, in order. "
    "sound_cues: for timed effects pair the exact sfx tag with its verbatim spoken trigger. "
    "Use empty arrays when none. Never include timestamps in these fields. "
)


def _direction(row: list[str], source: str, lang: str) -> dict:
    fields = {}
    for code in sorted({lang, "vi"} - {source}):
        fields["narration_" + code] = TEXT
    kind = _graphic(row[3])
    if kind:
        if kind != "vintage_journal_quote":
            fields["headline"] = TEXT
        if kind == "naval_radar_map":
            fields["telemetry_label"] = TEXT
        elif kind == "vintage_journal_quote":
            fields.update(quote_text=TEXT, attribution=TEXT)
        elif kind == "timeline":
            fields["events"] = array(obj(date=TEXT, label=TEXT), 2, 6)
        else:
            fields.update(template={"enum": ["explainer_card", "quote_card", "network", "data_stat_card", "map_focus"]},
                          quote_text=TEXT, labels=array(TEXT), stat_value=TEXT, coordinates=TEXT)
    else:
        transition = re.search(r"chuyển cảnh sang|cắt sang cảnh|cut to|dissolve to", row[3], re.I)
        fields.update(illustration_fields())
        fields["art_prompts_en"] = array(TEXT, 2 if transition else 1, 3)
        if "signal_network" in row[3]:
            fields["labels"] = array(TEXT, 2, 6)
        fields["atmosphere_vfx"] = {"enum": list(get_args(ShotAtmosphere))}
    fields["camera_motion"] = {"enum": list(get_args(ShotCamera))}
    fields["sfx_tags"] = array(TEXT)
    return obj(**fields)


def _assemble(row: list[str], direction: dict, source: str, lang: str) -> dict:
    sid, timing, line, visual, camera, sound = row
    spoken = line if lang == source else direction.get("narration_" + lang, "")
    vi = line if source == "vi" else direction.get("narration_vi", "")
    kind = _graphic(visual)
    shot = dict(shot_id=sid, timing_hint=timing, narration_en=spoken, narration_vi=vi,
                visual_description_vi=visual, camera_description_vi=camera, sfx_description_vi=sound,
                camera_motion=direction["camera_motion"], sfx_tags=direction["sfx_tags"],
                shot_type="motion_graphic" if kind else "2d_cinematic")
    if kind:
        spec = {k: v for k, v in direction.items()
                if k not in ("camera_motion", "sfx_tags", "narration_en", "narration_vi")}
        if kind != "other":
            spec["template"] = kind
        for key, color in zip(("bg_color", "accent_color"), re.findall(r"#[a-fA-F0-9]{6}\b", visual)):
            spec[key] = color
        if kind == "timeline":
            pairs = re.findall(r'date\s+[“"]([^”"]+)[”"].*?label\s+[“"]([^”"]+)[”"]', visual)
            if pairs:
                spec["events"] = [dict(date=d, label=v) for d, v in pairs]
        for key, value in re.findall(r"(bg_color|accent_color)\s+(#[a-fA-F0-9]{6})", visual):
            spec[key] = value
        match = re.search(r'headline\s+[“"]([^”"]+)[”"]', visual)
        if match:
            spec["headline"] = match[1]
        elif kind == "vintage_journal_quote":
            spec["headline"] = "Nhật ký hải trình" if lang == "vi" else "Ship’s log"
        if "attribution" in spec:
            # A small model can append a plausible but unsupported year or citation.
            name = re.split(r"[,;(—]", spec["attribution"], 1)[0].strip()
            spec["attribution"] = name if name and name in f"{line} {visual}" else ""
        shot["motion_graphic"] = spec
    else:
        prompts = [p.strip() for p in direction["art_prompts_en"] if p.strip()]
        prompts = prompts or [visual]
        shot.update({k: direction.get(k, []) for k in illustration_fields()})
        template = next((t for t in get_args(SceneTemplate) if t != "none" and t in visual), "none")
        shot.update(art_prompt_en=prompts[0], scene_template=template, atmosphere_vfx=direction["atmosphere_vfx"])
        if template != "none":
            content = dict(re.findall(r"\b(lighting|speed|action|count|accent)\s+(#[0-9a-fA-F]{6}|\w+(?:\.\d+)?)", visual))
            if template == "signal_network":
                content["labels"] = direction.get("labels", [])
            shot["scene_content"] = content
        elif len(prompts) > 1:
            shot["sub_shots"] = [dict(sub_shot_id=f"{sid}_{i}", art_prompt_en=p, visual_focus=p,
                                      camera_motion=shot["camera_motion"]) for i, p in enumerate(prompts, 1)]
    return shot


async def direct_table(source: str, rows: list[list[str]], lang: str, style: str, brief: str,
                       progress: Progress | None) -> dict:
    board = {"shots": []}
    for start in range(0, len(rows), 4):
        batch = rows[start:start+4]
        layout = {row[0]: _direction(row, source, lang) for row in batch}
        if start == 0:
            layout.update(title=TEXT, continuity=TEXT, seo=SEO)
        label = f"Cảnh {start+1}–{start+len(batch)}/{len(rows)}"
        if progress:
            progress(label)
        language_rule = ("Tiêu đề, nhãn, lời bình, mô tả YouTube phải viết bằng tiếng Việt. "
                         "Giữ nguyên trích dẫn. Chỉ ghi tên tác giả có trong kịch bản, không thêm năm. "
                         if lang == "vi" else "Use English for captions, titles and all on-screen labels. ")
        prompt = (
            "Return JSON keyed by the exact shot IDs. Each row: ID, time, spoken text, image, camera, sound. "
            f"Write labels, title and SEO in {'Vietnamese' if lang == 'vi' else 'English'}. "
            "narration_vi and narration_en mean faithful Vietnamese and English versions of the spoken column. "
            "art_prompts_en: concise English illustration prompts, 25 words per image. One per distinct action, "
            "use two for a scene change. Keep the same characters, setting and era. No lettering. "
            "continuity: only recurring character and object identifiers, no time, lighting or setting. Never invent quotes or numbers. "
            "sfx_tags: choose only from night_waves, torpedo_whine, explosion_blast, metal_tear, sinking_bubbles, "
            "ocean_churn, sonar_ping, ship_horn, open_ocean_wind, radio_static, dry_wind, heartbeat, water_whoosh, "
            "sub_bass_drone, propeller_plane, pen_scratch, page_turn, pen_underline, tension_riser, clock_tick. "
            "Use [] for silence. " + DIRECTION_RULES + language_rule
        )
        text = await call_llm(system_prompt=prompt, user_prompt=json.dumps(
            dict(style=style, brief=brief, continuity=board.get("continuity", ""), rows=batch, language=language_rule), ensure_ascii=False),
            schema=obj(**layout), temperature=.15, max_tokens=4096,
            progress=(lambda msg: progress(f"{label} · {msg}")) if progress else None)
        data = json.loads(text)
        if not isinstance(data, dict) or not layout.keys() <= data.keys():
            raise ValueError(f"{label} thiếu dữ liệu từ Ollama. Hãy thử lại.")
        if not start:
            title = re.search(r"(?m)^#\s+(.+)$", brief)
            board.update(title=title[1] if title and source == lang else data["title"],
                         continuity=data["continuity"], seo=data["seo"])
        for row in batch:
            board["shots"].append(_assemble(row, data[row[0]], source, lang))
    return board
