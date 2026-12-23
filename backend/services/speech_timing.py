"""Shot-local speech timing. All public timestamps already include the voice lead-in."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import numpy as np

from backend.config import FFMPEG_BIN
from backend.models import Shot, WordTimestamp


def clean_script(text: str) -> str:
    return re.sub(r"\*{1,2}([^*\n]+?)\*{1,2}", r"\1", text).strip()


def _token(text: str) -> str:
    return re.sub(r"[^\w]", "", text.casefold())


def match_transcript(text: str, words: list[WordTimestamp], duration: float) -> list[WordTimestamp]:
    """Reject an uncertain transcript rather than substituting ASR text for a quotation."""
    tokens = clean_script(text).split()
    if len(words) != len(tokens):
        return []
    result = []
    end = 250
    for token, word in zip(tokens, words):
        if (_token(token) != _token(word.word) or word.start_ms < end
                or not word.start_ms < word.end_ms <= round(duration * 1000) + 250):
            return []
        result.append(word.model_copy(update={"word": token}))
        end = word.end_ms
    return result


def speech_ranges(path: Path) -> list[tuple[int, int]]:
    """Detect voiced phrases at 10 ms resolution on the unmixed voice track."""
    pcm = subprocess.run([FFMPEG_BIN, "-v", "error", "-i", str(path), "-vn", "-ac", "1",
                          "-ar", "16000", "-f", "f32le", "-"], capture_output=True,
                         check=True, timeout=30).stdout
    samples = np.frombuffer(pcm, dtype="<f4")
    if len(samples) < 160:
        return []
    rms = np.sqrt(np.mean(samples[:len(samples)//160*160].reshape(-1, 160)**2, axis=1))
    active = np.flatnonzero(rms > max(0.001, np.percentile(rms, 95) * .13))
    return [(int(part[0])*10+250, int(part[-1])*10+260)
            for part in np.split(active, np.where(np.diff(active) > 16)[0]+1) if len(part) >= 4]


def phrase_words(text: str, spans: list[tuple[int, int]], language: str) -> list[WordTimestamp]:
    """Place script boundaries in measured pauses. Interior word times remain estimates."""
    tokens = clean_script(text).split()
    if not spans or len(spans) > min(len(tokens), 80) or len(tokens) > 250:
        return []
    vi = language.startswith("vi")
    def weight(token: str) -> float:
        key = _token(token)
        if vi and key.isdigit():
            return {1: 1, 2: 2, 3: 5, 4: 8}.get(len(key), len(key))
        return max(1, len(key)/4.5) if vi else max(1, len(key)/3)
    mass = np.cumsum([0.] + [weight(t) for t in tokens])
    lengths = [b-a for a, b in spans]
    # Dynamic programming chooses one nonempty group of words per speech interval.
    # Prefer punctuation over arbitrary breaks without assuming a constant speech rate.
    rate = mass[-1]/sum(lengths)
    costs = {0: (0., [])}
    for i, length in enumerate(lengths):
        next_costs = {}
        expected = length * rate
        stops = [len(tokens)] if i == len(spans)-1 else range(i+1, len(tokens)-len(spans)+i+2)
        for stop in stops:
            punct = tokens[stop-1].rstrip('"”’\'')
            penalty = 0 if punct.endswith((".", "!", "?", ":")) else .65 if punct.endswith((",", "—")) else 1.7
            choices = [(cost + (mass[stop]-mass[start]-expected)**2/max(1,expected)
                        + penalty, history + [stop])
                       for start, (cost, history) in costs.items() if start < stop]
            if choices:
                next_costs[stop] = min(choices)
        costs = next_costs
    result = []
    start = 0
    for (a, b), stop in zip(spans, costs[len(tokens)][1]):
        times = [a + round((b-a)*(mass[k]-mass[start])/(mass[stop]-mass[start]))
                 for k in range(start, stop+1)]
        for token, left, right in zip(tokens[start:stop], times, times[1:]):
            result.append(WordTimestamp(word=token, start_ms=left, end_ms=right, source="phrase_estimate"))
        start = stop
    return result


def event_times(shot: Shot) -> dict[str, float]:
    """Shared local seconds for audio, camera, cuts and handwriting."""
    words = shot.word_timestamps
    keys = [_token(w.word) for w in words]
    events = {}
    def find(name: str, *phrases: str) -> None:
        for phrase in phrases:
            target = [_token(w) for w in phrase.split()]
            for i in range(len(keys)-len(target)+1):
                if keys[i:i+len(target)] == target:
                    events[name] = words[i].start_ms / 1000
                    if name == "quote":
                        events["underline"] = words[i+len(target)-1].end_ms / 1000
                    return
    for index, phrase in enumerate(shot.cut_phrases):
        if phrase.strip():
            find(f"cut_{index+1}", phrase)
    for tag, phrase in shot.cue_phrases.items():
        if tag in shot.sfx_tags and phrase.strip():
            find(tag, phrase)
    if "explosion_blast" in events:
        events["impact"] = events["explosion_blast"]
    if "torpedo_whine" in events:
        events["approach"] = events["torpedo_whine"]
    if shot.motion_graphic.template == "vintage_journal_quote" and (shot.motion_graphic.quote_text or "").strip():
        find("quote", shot.motion_graphic.quote_text)
    return {k: v for k, v in events.items() if 0 <= v < shot.duration_sec}
