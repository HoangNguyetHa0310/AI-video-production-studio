"""Offline music BPM & beat grid analyzer for rhythm-aligned video cuts.

Uses `librosa` when installed in the environment, with a fast zero-extra-dependency
fallback powered by `numpy` + `scipy.signal` (and FFmpeg decoding for MP3/M4A/OGG).
"""
from __future__ import annotations

import subprocess
import tempfile
import wave
from pathlib import Path
from typing import Any

import numpy as np
from scipy import signal

from backend.config import FFMPEG_BIN


def _load_mono_pcm(audio_path: Path, target_sr: int = 22050) -> tuple[np.ndarray, int]:
    """Load any audio file into float32 mono samples in [-1, 1]."""
    if audio_path.suffix.lower() == ".wav":
        try:
            with wave.open(str(audio_path), "rb") as wf:
                sr = wf.getframerate()
                n_ch = wf.getnchannels()
                sw = wf.getsampwidth()
                raw = wf.readframes(wf.getnframes())
            if sw == 2:
                arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
                if n_ch > 1:
                    arr = arr.reshape(-1, n_ch).mean(axis=1)
                if sr != target_sr and arr.size > 0:
                    ratio = target_sr / float(sr)
                    new_len = max(1, int(round(arr.size * ratio)))
                    arr = signal.resample(arr, new_len).astype(np.float32)
                    sr = target_sr
                return arr, sr
        except Exception:
            pass

    with tempfile.TemporaryDirectory(prefix="beat-decode-") as tmp:
        wav_out = Path(tmp) / "mono.wav"
        subprocess.run(
            [
                FFMPEG_BIN, "-y", "-i", str(audio_path),
                "-ac", "1", "-ar", str(target_sr), "-c:a", "pcm_s16le",
                str(wav_out),
            ],
            check=True,
            capture_output=True,
            timeout=30,
        )
        with wave.open(str(wav_out), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
        return arr, target_sr


def _analyze_with_scipy(audio_path: Path) -> dict[str, Any]:
    samples, sr = _load_mono_pcm(audio_path, target_sr=22050)
    duration_sec = round(samples.size / float(sr), 2) if sr > 0 else 0.0
    if samples.size < sr // 2:
        return {
            "bpm": 0.0,
            "beats_sec": [],
            "strong_peaks_sec": [],
            "duration_sec": duration_sec,
            "engine": "scipy_onset",
        }

    hop = 512
    frame_len = 1024
    n_frames = max(1, (samples.size - frame_len) // hop + 1)
    # Short-time energy & positive first-order onset strength envelope.
    energies = np.empty(n_frames, dtype=np.float32)
    for i in range(n_frames):
        chunk = samples[i * hop : i * hop + frame_len]
        energies[i] = float(np.sqrt(np.mean(chunk * chunk) + 1e-12))

    onset = np.maximum(0.0, np.diff(energies, prepend=energies[0]))
    if float(np.max(onset)) > 0:
        onset = onset / float(np.max(onset))

    frame_rate = sr / float(hop)
    min_dist = max(1, int(round(0.28 * frame_rate)))  # <= ~214 BPM
    peaks, props = signal.find_peaks(onset, distance=min_dist, prominence=0.14)
    beat_times = [round(float(p) / frame_rate, 3) for p in peaks]

    # Estimate BPM from median inter-beat interval (fallback 100 BPM if sparse).
    bpm = 0.0
    if len(beat_times) >= 2:
        diffs = np.diff(np.array(beat_times, dtype=np.float32))
        valid = diffs[(diffs >= 0.28) & (diffs <= 1.25)]
        if valid.size > 0:
            median_ibi = float(np.median(valid))
            bpm = round(60.0 / median_ibi, 1)
            while bpm < 70.0:
                bpm *= 2.0
            while bpm > 175.0:
                bpm /= 2.0
            bpm = round(bpm, 1)

    prominences = props.get("prominences", np.zeros(len(peaks)))
    strong_threshold = float(np.percentile(prominences, 75)) if len(prominences) >= 4 else 0.25
    strong_peaks = [
        round(float(p) / frame_rate, 3)
        for p, prom in zip(peaks, prominences)
        if float(prom) >= strong_threshold
    ]

    return {
        "bpm": bpm,
        "beats_sec": beat_times,
        "strong_peaks_sec": strong_peaks,
        "duration_sec": duration_sec,
        "engine": "scipy_onset",
    }


def analyze_audio_beats(audio_path: Path) -> dict[str, Any]:
    """Extract BPM and beat timestamps from a music track.

    Prefers `librosa` if installed; falls back cleanly to `scipy_onset`.
    """
    if not audio_path.exists():
        raise FileNotFoundError(f"Không tìm thấy tệp âm thanh để phân tích nhịp: {audio_path}")

    try:
        import librosa  # type: ignore[import-not-found]

        y, sr = librosa.load(str(audio_path), sr=22050, mono=True)
        duration_sec = round(float(len(y)) / float(sr), 2) if sr else 0.0
        tempo, beat_frames = librosa.beat.beat_track(y=y, sr=sr)
        bpm_val = float(tempo[0]) if hasattr(tempo, "__len__") else float(tempo)
        beats_sec = [round(float(t), 3) for t in librosa.frames_to_time(beat_frames, sr=sr)]
        onset_env = librosa.onset.onset_strength(y=y, sr=sr)
        strong_frames = librosa.util.peak_pick(
            onset_env, pre_max=6, post_max=6, pre_avg=10, post_avg=10, delta=0.5, wait=12
        )
        strong_peaks = [round(float(t), 3) for t in librosa.frames_to_time(strong_frames, sr=sr)]
        return {
            "bpm": round(bpm_val, 1),
            "beats_sec": beats_sec,
            "strong_peaks_sec": strong_peaks,
            "duration_sec": duration_sec,
            "engine": "librosa",
        }
    except Exception:
        return _analyze_with_scipy(audio_path)


def snap_timestamp_to_beat(
    target_sec: float,
    beats_sec: list[float],
    tolerance_sec: float = 0.18,
) -> float:
    """Snap a cut timestamp onto the nearest musical beat if within `tolerance_sec`."""
    if not beats_sec:
        return round(target_sec, 2)
    nearest = min(beats_sec, key=lambda b: abs(b - target_sec))
    if abs(nearest - target_sec) <= tolerance_sec:
        return round(nearest, 2)
    return round(target_sec, 2)


def align_shot_cuts_to_music(
    shots: list[Any],
    beats_sec: list[float],
    tolerance_sec: float = 0.18,
) -> int:
    """Gently align internal `VisualBeat` and `SubShot` cut points to music beats.

    Never moves shot start/end boundaries (which stay locked to voiceover duration),
    and respects a minimum segment duration of 1.2s. Returns count of snapped cuts.
    """
    if not beats_sec:
        return 0

    snapped_count = 0
    for shot in shots:
        if getattr(shot, "review_status", "") == "locked":
            continue
        shot_start = float(getattr(shot, "start_sec", 0.0) or 0.0)
        duration = float(getattr(shot, "duration_sec", 0.0) or 0.0)
        if duration <= 2.5:
            continue

        # 1. Snap VisualBeats inside 2d_cinematic shots
        prev_local = 0.8
        for beat in getattr(shot, "beats", None) or []:
            global_t = shot_start + float(beat.at_sec)
            snapped_global = snap_timestamp_to_beat(global_t, beats_sec, tolerance_sec)
            snapped_local = round(snapped_global - shot_start, 2)
            if (
                snapped_local != round(float(beat.at_sec), 2)
                and snapped_local > prev_local + 0.5
                and snapped_local < duration - 0.6
            ):
                beat.at_sec = snapped_local
                snapped_count += 1
            prev_local = max(prev_local, float(beat.at_sec))

        # 2. Snap internal SubShot boundaries (keeping sub_shots contiguous)
        sub_shots = getattr(shot, "sub_shots", None) or []
        if len(sub_shots) >= 2 and not getattr(shot, "cut_phrases", []):
            for idx in range(len(sub_shots) - 1):
                cur = sub_shots[idx]
                nxt = sub_shots[idx + 1]
                boundary = float(cur.end_sec)
                global_t = shot_start + boundary
                snapped_global = snap_timestamp_to_beat(global_t, beats_sec, tolerance_sec)
                snapped_local = round(snapped_global - shot_start, 2)
                if (
                    snapped_local != round(boundary, 2)
                    and 1.2 <= snapped_local - float(cur.start_sec) <= 8
                    and 1.2 <= float(nxt.end_sec) - snapped_local <= 8
                ):
                    cur.end_sec = snapped_local
                    nxt.start_sec = snapped_local
                    snapped_count += 1

    return snapped_count
