from __future__ import annotations

import asyncio
import importlib.util
import json
import os
import subprocess
from pathlib import Path
import edge_tts

from backend.services.speech_timing import clean_script, match_transcript, phrase_words, speech_ranges
from backend.models import Shot, WordTimestamp
from backend.config import ROOT_DIR, FFMPEG_BIN, FFPROBE_BIN, RENDERER_DIR

SUPPORTED_LANGUAGES = [
    {"code": "vi", "label": "Tiếng Việt (Vietnamese)", "default_voice": "vi-VN-NamMinhNeural"},
    {"code": "en", "label": "English (US/UK)", "default_voice": "en-US-ChristopherNeural"},
]


def _is_vieneu_available() -> bool:
    return importlib.util.find_spec("vieneu") is not None


AVAILABLE_VOICES = [
    {
        "id": "vieneu:default",
        "label": "VieNeu-TTS (VI · Local 0 USD, 48kHz, không lỗi 1006)",
        "language": "vi",
        "provider": "vieneu",
        "rate": "+0%",
        "pitch": "+0Hz",
    },
    {
        "id": "vi-VN-NamMinhNeural",
        "label": "Nam Minh (VI · Edge-TTS) — Giọng Nam Trầm Ấm",
        "language": "vi",
        "provider": "edge",
        "rate": "+0%",
        "pitch": "-2Hz",
    },
    {
        "id": "vi-VN-HoaiMyNeural",
        "label": "Hoài My (VI · Edge-TTS) — Giọng Nữ Tự Nhiên",
        "language": "vi",
        "provider": "edge",
        "rate": "+0%",
        "pitch": "+0Hz",
    },
    {
        "id": "en-US-ChristopherNeural",
        "label": "Christopher (US) — Giọng Nam Trầm Điện Ảnh (Khuyên dùng)",
        "language": "en",
        "provider": "edge",
        "rate": "-4%",
        "pitch": "-3Hz",
    },
    {
        "id": "en-US-GuyNeural",
        "label": "Guy (US) — Giọng Nam Phóng Sự Kịch Tính",
        "language": "en",
        "provider": "edge",
        "rate": "-3%",
        "pitch": "-2Hz",
    },
    {
        "id": "en-GB-RyanNeural",
        "label": "Ryan (UK) — Giọng Nam Anh Quốc Kiểu BBC Documentary",
        "language": "en",
        "provider": "edge",
        "rate": "-3%",
        "pitch": "-2Hz",
    },
    {
        "id": "en-US-EricNeural",
        "label": "Eric (US) — Giọng Kể Chuyện Sâu Lắng",
        "language": "en",
        "provider": "edge",
        "rate": "-4%",
        "pitch": "-2Hz",
    },
    {
        "id": "en-US-AriaNeural",
        "label": "Aria (US) — Giọng Nữ Thuyết Minh Hiện Đại",
        "language": "en",
        "provider": "edge",
        "rate": "-2%",
        "pitch": "+0Hz",
    },
]


_KOKORO = ROOT_DIR / "output" / "kokoro"
_KOKORO_PYTHON = _KOKORO / "venv" / "bin" / "python"
_KOKORO_LOCK = asyncio.Lock()
AVAILABLE_VOICES.extend([
    {"id": "kokoro:am_michael", "label": "Michael (US · Kokoro offline)", "language": "en", "provider": "kokoro"},
    {"id": "kokoro:bm_george", "label": "George (UK · Kokoro offline)", "language": "en", "provider": "kokoro"},
])


def _kokoro_ready() -> bool:
    return all(p.is_file() for p in (_KOKORO_PYTHON, _KOKORO / "kokoro-v1.0.int8.onnx", _KOKORO / "voices-v1.0.bin"))


def _synthesize_kokoro(text: str, output: Path, voice: str) -> tuple[float, list[WordTimestamp]]:
    if not _kokoro_ready():
        raise RuntimeError("Thiếu môi trường Kokoro hoặc tệp giọng. Xem hướng dẫn Kokoro trong README.")
    wav = output.with_suffix(".kokoro.wav")
    try:
        subprocess.run([str(_KOKORO_PYTHON), str(Path(__file__).with_name("kokoro_local.py")),
                        voice.split(":")[1], str(wav)], input=text, text=True,
                       capture_output=True, check=True, timeout=180)
        subprocess.run([FFMPEG_BIN, "-y", "-i", str(wav), "-q:a", "2", str(output)],
                       capture_output=True, check=True, timeout=60)
    finally:
        wav.unlink(missing_ok=True)
    length = get_audio_duration_sec(output)
    words = align_recording(output, text, length, "en")
    return length, words


def get_available_voices() -> list[dict]:
    """Return voices with live local-provider availability flags."""
    vieneu_ok = _is_vieneu_available()
    result = []
    for v in AVAILABLE_VOICES:
        item = dict(v)
        item["available"] = {"vieneu": vieneu_ok, "kokoro": _kokoro_ready()}.get(v.get("provider"), True)
        result.append(item)
    return result


def get_spoken_narration(shot: Shot, language: str = "en") -> str:
    """Resolve the narration text matching the project's active language."""
    lang = (language or "en").lower().split("-")[0]
    if lang == "vi":
        return (shot.narration_vi or "").strip() or (shot.narration_en or "").strip()
    return (shot.narration_en or "").strip() or (shot.narration_vi or "").strip()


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
    usable_ms = max(len(words), round(duration_sec * 1000))
    chars = 0
    cur = offset_ms
    result: list[WordTimestamp] = []
    for w in words:
        chars += len(w) + 1
        end = offset_ms + round(usable_ms * chars / total_chars)
        result.append(WordTimestamp(word=w, start_ms=cur, end_ms=end, source="estimated"))
        cur = end
    return result


def _try_mlx_whisper_words(audio_path: Path, language: str = "en") -> list[WordTimestamp]:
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
            language=language,
        )
        words: list[WordTimestamp] = []
        for segment in result.get("segments", []):
            for item in segment.get("words", []) or []:
                word = str(item.get("word", "")).strip()
                if word:
                    words.append(
                        WordTimestamp(
                            word=word, source="mlx_whisper",
                            start_ms=int(float(item.get("start", 0.0)) * 1000) + 250,
                            end_ms=int(float(item.get("end", 0.0)) * 1000) + 250,
                        )
                    )
        return words
    except Exception:
        return []


def align_recording(path: Path, text: str, duration: float, language: str) -> list[WordTimestamp]:
    text = clean_script(text)
    exact = match_transcript(text, _try_mlx_whisper_words(path, language), duration)
    if exact:
        return exact
    try:
        phrases = phrase_words(text, speech_ranges(path), language)
        if phrases:
            return phrases
    except (OSError, subprocess.SubprocessError):
        pass
    return _fallback_proportional_words(text, duration)


_TTS_SEMAPHORE = asyncio.Semaphore(1)


def _normalize_tts_text(text: str) -> str:
    """Clean punctuation that frequently triggers edge-tts WebSocket drops."""
    cleaned = clean_script(text or "").replace("—", ", ").replace("–", ", ").replace("…", ".")
    cleaned = cleaned.replace("“", '"').replace("”", '"').replace("’", "'")
    return " ".join(cleaned.split())


_VIENEU_INSTANCE = None
_VIENEU_LOCK = asyncio.Lock()


def _get_vieneu_tts():
    global _VIENEU_INSTANCE
    if _VIENEU_INSTANCE is None:
        from vieneu import Vieneu  # type: ignore[import-not-found]
        _VIENEU_INSTANCE = Vieneu()
    return _VIENEU_INSTANCE


def _synthesize_with_vieneu(text: str, out_audio_path: Path, voice_id: str = "vieneu:default") -> tuple[float, list[WordTimestamp]]:
    """Synthesize Vietnamese speech locally via pnnbao97/VieNeu-TTS (48 kHz, zero rate limits)."""
    tts = _get_vieneu_tts()
    wav_path = out_audio_path.with_suffix(".vieneu.wav")
    audio = tts.infer(text=text)
    tts.save(audio, str(wav_path))
    subprocess.run(
        [FFMPEG_BIN, "-y", "-i", str(wav_path), "-q:a", "2", str(out_audio_path)],
        check=True,
        capture_output=True,
        timeout=60,
    )
    wav_path.unlink(missing_ok=True)
    vo_dur = get_audio_duration_sec(out_audio_path)
    words = align_recording(out_audio_path, text, vo_dur, "vi")
    return vo_dur, words


async def synthesize_voiceover_for_shot(
    text: str,
    voice_id: str,
    out_audio_path: Path,
) -> tuple[float, list[WordTimestamp]]:
    """
    Synthesizes broadcast-grade narration MP3 via VieNeu-TTS (local VI) or edge-tts
    with exact WordBoundary timestamps (250ms intro padding offset accounted for).
    Serializes edge-tts requests via a semaphore and retries up to 3 times on 1006 drops.
    """
    out_audio_path.parent.mkdir(parents=True, exist_ok=True)
    voice_cfg = next((v for v in AVAILABLE_VOICES if v["id"] == voice_id), AVAILABLE_VOICES[0])
    if voice_id.startswith("kokoro:") and voice_cfg["id"] != voice_id:
        raise ValueError("Giọng Kokoro không hợp lệ.")
    tts_text = _normalize_tts_text(text)

    if voice_cfg.get("provider") == "kokoro":
        async with _KOKORO_LOCK:
            return await asyncio.to_thread(_synthesize_kokoro, tts_text, out_audio_path, voice_id)
    if voice_cfg.get("provider") == "vieneu":
        if _is_vieneu_available():
            try:
                async with _VIENEU_LOCK:
                    return await asyncio.to_thread(_synthesize_with_vieneu, tts_text, out_audio_path, voice_id)
            except Exception as exc:
                # Fall back cleanly to edge-tts Vietnamese voice if VieNeu runtime fails.
                print(f"[voice_engine] VieNeu-TTS lỗi ({exc}), tự chuyển sang edge-tts NamMinh.")
        voice_cfg = next(v for v in AVAILABLE_VOICES if v["id"] == "vi-VN-NamMinhNeural")

    last_exc: Exception | None = None
    max_attempts = 3
    async with _TTS_SEMAPHORE:
        for attempt in range(max_attempts):
            words = []
            try:
                communicate = edge_tts.Communicate(
                    text=tts_text,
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
                                    word=word_txt, source="edge",
                                    start_ms=start_ms,
                                    end_ms=start_ms + dur_ms,
                                )
                            )

                if len(audio_bytes) < 500:
                    raise RuntimeError("Empty audio buffer from edge-tts")

                out_audio_path.write_bytes(bytes(audio_bytes))
                vo_dur = get_audio_duration_sec(out_audio_path)
                if not words:
                    words = await asyncio.to_thread(align_recording, out_audio_path, text, vo_dur, voice_cfg["language"])
                # Polite pause between shots to avoid Microsoft edge-tts rate limiting (close code 1006).
                await asyncio.sleep(0.8)
                return vo_dur, words

            except Exception as exc:
                last_exc = exc
                if attempt < max_attempts - 1:
                    await asyncio.sleep(min(8.0, 1.5 + attempt * 0.8))

    # Final safety net: if Microsoft edge-tts dropped a Vietnamese shot (e.g. close code 1006),
    # seamlessly fall back to local VieNeu-TTS when installed so the pipeline finishes with 0 errors.
    if voice_cfg.get("language") == "vi" and _is_vieneu_available():
        try:
            print(f"[voice_engine] edge-tts lỗi 3 lần ({last_exc}), tự chuyển sang VieNeu-TTS local.")
            async with _VIENEU_LOCK:
                return await asyncio.to_thread(_synthesize_with_vieneu, tts_text, out_audio_path, "vieneu:default")
        except Exception as fallback_exc:
            last_exc = fallback_exc

    if voice_cfg.get("language") == "en" and _kokoro_ready():
        fallback = "kokoro:bm_george" if voice_cfg["id"].startswith("en-GB") else "kokoro:am_michael"
        async with _KOKORO_LOCK:
            return await asyncio.to_thread(_synthesize_kokoro, tts_text, out_audio_path, fallback)

    raise RuntimeError(
        f"Đã tự động thử lại {max_attempts} lần nhưng edge-tts vẫn lỗi ({last_exc}). "
        "Bạn có thể bấm Thử lại hoặc kiểm tra kết nối mạng / provider TTS local."
    ) from last_exc


def export_srt_subtitles(
    shots: list[Shot],
    srt_path: Path,
    aspect_ratio: str = "16:9",
    language: str = "en",
) -> Path:
    """Use the overlay's sentence boundaries, spelling and word timings for SRT."""
    srt_path.parent.mkdir(parents=True, exist_ok=True)
    payload = [
        {
            "start_sec": shot.start_sec,
            "narration_en": get_spoken_narration(shot, language),
            "word_timestamps": [w.model_dump() for w in shot.word_timestamps],
        }
        for shot in shots if shot.word_timestamps
    ]
    text = ""
    if payload:
        result = subprocess.run(
            ["node", "--experimental-strip-types", str(RENDERER_DIR / "export-srt.mjs"), aspect_ratio],
            input=json.dumps(payload), capture_output=True, encoding="utf-8", timeout=30,
        )
        if result.returncode:
            raise RuntimeError(f"Không tạo được phụ đề SRT: {result.stderr[-500:]}")
        text = result.stdout
    srt_path.write_text(text, encoding="utf-8")
    return srt_path
