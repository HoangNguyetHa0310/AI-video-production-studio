"""Import optional date,entity,score,unit,source rows pasted below the brief."""
from __future__ import annotations

import csv
import math
from io import StringIO

from backend.models import DataRaceSpec

HEADER = "date,entity,score,unit,source"
RaceTable = dict[str, dict[str, tuple[float, str, str]]]


def read_scores(text: str) -> RaceTable:
    return read_score_sheet(text)[0]


def read_score_sheet(text: str) -> tuple[RaceTable, dict[str, str]]:
    """Keep original spelling separately from case-insensitive lookup keys."""
    names = {}
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines)
                  if line.strip().lower().replace("\t", ",") == HEADER), None)
    if start is None:
        return {}, names
    delimiter = "\t" if "\t" in lines[start] else ","
    table: RaceTable = {}
    units = set()
    for i, row in enumerate(csv.reader(StringIO("\n".join(lines[start + 1:])), delimiter=delimiter), start + 2):
        if not row:
            continue
        if len(row) != 5:
            raise ValueError(f"Dòng {i} cần 5 cột ngày, tên, điểm, đơn vị, nguồn.")
        date, name, raw, unit, source = [value.strip() for value in row]
        try:
            score = float(raw)
        except ValueError as exc:
            raise ValueError(f"Điểm không hợp lệ ở dòng {i}.") from exc
        if not date or not name or not unit or not math.isfinite(score) or not 0 <= score <= 100:
            raise ValueError(f"Dòng {i} cần ngày, tên, điểm 0–100 và đơn vị.")
        units.add(unit.casefold())
        entries = table.setdefault(date, {})
        if name.casefold() in entries:
            raise ValueError(f"Lặp điểm của {name} tại {date}.")
        names.setdefault(name.casefold(), name)
        entries[name.casefold()] = score, unit, source
    if len(units) != 1 or len(table) < 2 or any(len(items) < 2 for items in table.values()):
        raise ValueError("Cần một đơn vị thống nhất và ít nhất hai ngày, mỗi ngày từ hai đối thủ.")
    return table, names


def apply_scores(races: list[DataRaceSpec], table: RaceTable) -> None:
    """Use exact source values. Reject extra, omitted or reordered dates before TTS."""
    if not table:
        return
    if [k.date_label for race in races for k in race.keyframes] != list(table):
        raise ValueError("Các mốc dựng phải trùng ngày và thứ tự trong bảng điểm.")
    for race in races:
        ids = {entity.name.casefold(): entity.id for entity in race.entities}
        if len(ids) != len(race.entities):
            raise ValueError("Tên đối thủ trong một cảnh phải khác nhau.")
        for key in race.keyframes:
            entries = table[key.date_label]
            if not entries.keys() <= ids.keys():
                raise ValueError(f"Tên đối thủ tại {key.date_label} không khớp bảng điểm.")
            key.scores = {ids[name]: value[0] for name, value in entries.items()}
            key.unit = next(iter(entries.values()))[1]
            key.sources = {ids[name]: value[2] for name, value in entries.items()}
            key.source = ""
