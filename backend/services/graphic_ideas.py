"""Compact direction for locked graphic presets. Keep supplied scores out of generated JSON."""
from __future__ import annotations

import json
import re
from math import ceil

from backend.services.llm_client import Progress, call_llm
from backend.services.race_table import RaceTable, read_score_sheet
from backend.services.storyboard_table import SEO, TEXT, array, obj

_COLORS = ("#38BDF8", "#F59E0B", "#10B981", "#E879F9", "#F43F5E", "#A78BFA", "#FDE047", "#22D3EE",
           "#F97316", "#D946EF", "#A3E635", "#FB7185", "#6366F1", "#FACC15", "#14B8A6", "#E2E8F0")


def _score_summary(table: RaceTable, names: dict[str, str], dates: list[str], lang: str) -> str:
    """Speak the supplied results in order, including both ends of each chart."""
    lines = []
    for date in (dates if len(dates) <= 4 else [dates[0], dates[-1]]):
        entries = sorted(table[date].items(), key=lambda pair: -pair[1][0])
        ranks = []
        for key, (score, unit, _) in entries[:3]:
            amount = str(int(score)) if score.is_integer() else str(score)
            if lang == "vi":
                unit = "điểm" if unit.casefold() == "points" else unit
                ranks.append(f"{names[key]} đạt {amount} {unit}")
            else:
                ranks.append(f"{names[key]} scored {amount} {unit}")
        prefix = "Tại mốc" if lang == "vi" else "At"
        lines.append(f"{prefix} {date}, {', '.join(ranks)}.")
    return " ".join(lines)


async def direct_graphic_idea(raw: str, brief: str, mode: str, lang: str, persona: str,
                              words: int, low: int, high: int, progress: Progress | None) -> dict:
    race = mode == "data_race"
    table, names = read_score_sheet(raw) if race else ({}, {})
    fields = dict(headline=TEXT, narration=TEXT)
    if lang != "vi":
        fields["narration_vi"] = TEXT
    if table:
        # At least two dates per shot, up to the renderer's limit of 60.
        low = high = max(ceil(len(table) / 60), min(low, len(table) // 2))
        dates = list(table)
        groups = [dates[i*len(dates)//low:(i+1)*len(dates)//low] for i in range(low)]
        instruction = (f"One short introduction per date group in order: {groups}. "
                       "Use one engaging question in the narration, without numbers, rankings or dates. "
                       "The program appends the exact results after each question.")
    elif race:
        score = obj(name=TEXT, score={"type": "number", "minimum": 0, "maximum": 100})
        fields["frames"] = array(obj(date=TEXT, standings=array(score, 2, 6)), 2, 6)
        instruction = ("Show a chronological race with 2–6 competitors, consistent names and distinct dates. "
                       "Use only supported scores. Identify any unsourced scores as illustrative in the narration.")
    else:
        fields.update(subheadline=TEXT, telemetry_label=TEXT, labels=array(TEXT, 1, 4))
        instruction = "Explain one idea per card. Copy short labels from its narration."
    language = "Vietnamese" if lang == "vi" else "English"
    text = await call_llm(
        system_prompt=f"Write JSON in {language}. {persona} {instruction} "
                      f"Use {low} to {high} shots, about {words} spoken words TOTAL. "
                      "narration_vi is a faithful Vietnamese translation. Never invent citations. "
                      "Use reference material only for pacing. Do not copy its text or imagery.",
        user_prompt=json.dumps({"idea": raw, "pacing": brief}, ensure_ascii=False),
        schema=obj(title=TEXT, shots=array(obj(**fields), low, high), seo=SEO),
        max_tokens=10000, temperature=.25, progress=progress)
    board = json.loads(text)
    if not low <= len(board["shots"]) <= high:
        raise ValueError("Số cảnh Ollama tạo chưa khớp yêu cầu.")
    for index, item in enumerate(board["shots"]):
        line = item.pop("narration")
        vi = item.pop("narration_vi", line)
        if race:
            frames = []
            if table:
                def with_results(intro: str, language: str) -> str:
                    question = intro.strip() if not re.search(r"\d", intro) and intro.endswith("?") else ""
                    return (question + " " + _score_summary(table, names, groups[index], language)).strip()

                line, vi = with_results(line, lang), with_results(vi, "vi")
                for date in groups[index]:
                    frames.append((date, {name: row[0] for name, row in table[date].items()}))
            else:
                for frame in item.pop("frames"):
                    scores = {}
                    for entry in frame["standings"]:
                        name = entry["name"].strip()
                        key = name.casefold()
                        if not key or key in scores:
                            raise ValueError("Cần tên đối thủ khác nhau trong từng mốc đua.")
                        names.setdefault(key, name)
                        scores[key] = entry["score"]
                    frames.append((frame["date"], scores))
            if len(names) > len(_COLORS):
                raise ValueError("Mẫu đua hỗ trợ tối đa 16 đối thủ.")
            entities = {name: dict(id=f"e{i}", name=display, color=_COLORS[i])
                        for i, (name, display) in enumerate(names.items())}
            keys = [dict(at_sec=i, date_label=date, scores={entities[k]["id"]: v for k, v in scores.items()})
                    for i, (date, scores) in enumerate(frames)]
            data = dict(title=item["headline"], entities=list(entities.values()), keyframes=keys)
            if not table:
                data["metric_label"] = "ĐIỂM MINH HỌA" if lang == "vi" else "ILLUSTRATIVE SCORES"
            item.update(template="star_trail_race", data_race=data)
        else:
            item["template"] = "explainer_card"
        board["shots"][index] = dict(shot_id=f"1.{index+1}", narration_en=line, narration_vi=vi,
                                     visual_description_vi=item["headline"], shot_type="motion_graphic",
                                     motion_graphic=item)
    return board
