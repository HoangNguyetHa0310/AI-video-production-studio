from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
import edge_tts

from backend.models import Shot, WordTimestamp
from backend.config import FFMPEG_BIN, FFPROBE_BIN

AVAILABLE_VOICES = [
    {
        "id": "en-US-ChristopherNeural",
        "label": "Christopher (US) — Giọng Nam Trầm Điện Ảnh (Khuyên dùng)",
        "rate": "-4%",
        "pitch": "-3Hz",
    },
    {
        "id": "en-US-GuyNeural",
        "label": "Guy (US) — Giọng Nam Phóng Sự Kịch Tính",
        "rate": "-3%",
        "pitch": "-2Hz",
    },
    {
        "id": "en-GB-RyanNeural",
        "label": "Ryan (UK) — Giọng Nam Anh Quốc Kiểu BBC Documentary",
        "rate": "-3%",
        "pitch": "-2Hz",
    },
    {
        "id": "en-US-EricNeural",
        "label": "Eric (US) — Giọng Kể Chuyện Sâu Lắng",
        "rate": "-4%",
        "pitch": "-2Hz",
    },
    {
        "id": "en-US-AriaNeural",
        "label": "Aria (US) — Giọng Nữ Thuyết Minh Hiện Đại",
        "rate": "-2%",
        "pitch": "+0Hz",
    },
]


def get_audio_duration_sec(audio_path: Path) -> float:
    res = subprocess.run(
        [
            FFPROBE_BIN,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "json",
            str(audio_path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    data = json.loads(res.stdout)
    return float(data["format"]["duration"])


def _fallback_proportional_words(text: str, duration_sec: float, offset_ms: int = 250) -> list[WordTimestamp]:
    words = [w for w in text.strip().split() if w]
    if not words:
        return []
    total_chars = sum(len(w) + 1 for w in words)
    usable_ms = max(400, int(duration_sec * 1000))
    cur = offset_ms
    result: list[WordTimestamp] = []
    for w in words:
        span = max(80, int(usable_ms * ((len(w) + 1) / total_chars)))
        result.append(WordTimestamp(word=w, start_ms=cur, end_ms=cur + span))
        cur += span
    return result


def _try_mlx_whisper_words(audio_path: Path) -> list[WordTimestamp]:
    """Optionally refine timing with mlx-whisper when installed on Apple Silicon.

    This is deliberately optional: the existing Edge WordBoundary path remains
    fast and does not force users to download a multi-GB ASR model.
    """
    if os.getenv("ENABLE_WHISPER_ALIGNMENT", "0").lower() not in {"1", "true", "yes"}:
        return []
    try:
        import mlx_whisper  # type: ignore[import-not-found]

        model = os.getenv("MLX_WHISPER_MODEL", "mlx-community/whisper-small-mlx")
        result = mlx_whisper.transcribe(
            str(audio_path),
            path_or_hf_repo=model,
            word_timestamps=True,
            language="en",
        )
        words: list[WordTimestamp] = []
        for segment in result.get("segments", []):
            for item in segment.get("words", []) or []:
                word = str(item.get("word", "")).strip()
                if word:
                    words.append(
                        WordTimestamp(
                            word=word,
                            start_ms=int(float(item.get("start", 0.0)) * 1000) + 250,
                            end_ms=int(float(item.get("end", 0.0)) * 1000) + 250,
                        )
                    )
        return words
    except Exception:
        return []


async def synthesize_voiceover_for_shot(
    text: str,
    voice_id: str,
    out_audio_path: Path,
) -> tuple[float, list[WordTimestamp]]:
    """
    Synthesizes broadcast-grade English narration MP3 via edge-tts with exact WordBoundary
    timestamps (with 250ms intro padding offset accounted for in shot timeline).
    Falls back cleanly to macOS offline TTS if network is unreachable.
    """
    out_audio_path.parent.mkdir(parents=True, exist_ok=True)
    voice_cfg = next((v for v in AVAILABLE_VOICES if v["id"] == voice_id), AVAILABLE_VOICES[0])

    words: list[WordTimestamp] = []
    try:
        communicate = edge_tts.Communicate(
            text=text,
            voice=voice_cfg["id"],
            rate=voice_cfg["rate"],
            pitch=voice_cfg["pitch"],
            boundary="WordBoundary",
        )
        audio_bytes = bytearray()
        async for chunk in communicate.stream():
            ctype = chunk.get("type")
            if ctype == "audio":
                audio_bytes.extend(chunk["data"])
            elif ctype == "WordBoundary":
                # edge-tts offset & duration are in 100-nanosecond ticks (divide by 10_000 for ms)
                # Add +250ms because master audio delays VO by 0.25s at start of each shot
                start_ms = int(chunk["offset"] / 10_000) + 250
                dur_ms = max(60, int(chunk["duration"] / 10_000))
                word_txt = str(chunk.get("text", "")).strip()
                if word_txt:
                    words.append(
                        WordTimestamp(
                            word=word_txt,
                            start_ms=start_ms,
                            end_ms=start_ms + dur_ms,
                        )
                    )

        if len(audio_bytes) < 500:
            raise RuntimeError("Empty audio buffer from edge-tts")

        out_audio_path.write_bytes(bytes(audio_bytes))
        vo_dur = get_audio_duration_sec(out_audio_path)
        refined = _try_mlx_whisper_words(out_audio_path)
        if refined:
            words = refined
        if not words:
            words = _fallback_proportional_words(text, vo_dur, offset_ms=250)
        return vo_dur, words

    except Exception:
        # Offline fallback using macOS built-in voice + FFmpeg conversion
        aiff_tmp = out_audio_path.with_suffix(".aiff")
        subprocess.run(["/usr/bin/say", "-v", "Daniel", "-r", "168", "-o", str(aiff_tmp), text], check=True)
        subprocess.run(
            [FFMPEG_BIN, "-y", "-i", str(aiff_tmp), "-codec:a", "libmp3lame", "-qscale:a", "2", str(out_audio_path)],
            check=True,
            capture_output=True,
        )
        aiff_tmp.unlink(missing_ok=True)
        vo_dur = get_audio_duration_sec(out_audio_path)
        refined = _try_mlx_whisper_words(out_audio_path)
        if refined:
            words = refined
        words = _fallback_proportional_words(text, vo_dur, offset_ms=250)
        if refined:
            words = refined
        return vo_dur, words


def _fmt_srt_time(seconds: float) -> str:
    ms = int(round((seconds % 1) * 1000))
    total_sec = int(seconds)
    s = total_sec % 60
    m = (total_sec // 60) % 60
    h = total_sec // 3600
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def export_srt_subtitles(shots: list[Shot], srt_path: Path) -> Path:
    """Exports clean international .srt file grouped into 6-8 word readable phrases."""
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    blocks: list[str] = []
    idx = 1

    for shot in shots:
        wts = shot.word_timestamps
        if not wts:
            continue
        chunk_size = 7
        for i in range(0, len(wts), chunk_size):
            group = wts[i : i + chunk_size]
            start_s = shot.start_sec + group[0].start_ms / 1000.0
            end_s = shot.start_sec + group[-1].end_ms / 1000.0
            line_txt = " ".join(w.word for w in group)
            blocks.append(f"{idx}\n{_fmt_srt_time(start_s)} --> {_fmt_srt_time(end_s)}\n{line_txt}\n")
            idx += 1

    srt_path.write_text("\n".join(blocks), encoding="utf-8")
    return srt_path
