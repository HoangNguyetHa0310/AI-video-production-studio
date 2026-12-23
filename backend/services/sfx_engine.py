from __future__ import annotations

import math
import subprocess
import wave
from pathlib import Path
import numpy as np
from scipy import signal
from backend.config import FFMPEG_BIN, MUSIC_LIBRARY_DIR

SAMPLE_RATE = 44100
_AUDIO_SUFFIXES = {".mp3", ".wav", ".m4a", ".ogg", ".flac"}


def pick_licensed_music_track(mood: str = "dark_documentary") -> Path | None:
    """Pick a licensed local music track from `music_library/<mood>/` or `music_library/`."""
    candidates: list[Path] = []
    mood_dir = MUSIC_LIBRARY_DIR / mood
    if mood_dir.is_dir():
        candidates.extend(sorted(p for p in mood_dir.iterdir() if p.is_file() and p.suffix.lower() in _AUDIO_SUFFIXES))
    if not candidates and MUSIC_LIBRARY_DIR.is_dir():
        candidates.extend(sorted(p for p in MUSIC_LIBRARY_DIR.iterdir() if p.is_file() and p.suffix.lower() in _AUDIO_SUFFIXES))
    return candidates[0] if candidates else None


def _prepare_licensed_music(src: Path, total_duration_sec: float, out_path: Path) -> Path:
    """Loop/trim a licensed track to exact duration with smooth fade-in/out."""
    fade_out_start = max(0.0, total_duration_sec - 2.0)
    subprocess.run(
        [
            FFMPEG_BIN, "-y",
            "-stream_loop", "-1",
            "-i", str(src),
            "-t", f"{total_duration_sec:.2f}",
            "-af", f"afade=t=in:st=0:d=1.2,afade=t=out:st={fade_out_start:.2f}:d=2.0",
            "-ar", str(SAMPLE_RATE),
            "-ac", "2",
            "-c:a", "pcm_s16le",
            str(out_path),
        ],
        check=True,
        capture_output=True,
    )
    return out_path


def trim_voice_silences(input_path: Path, output_path: Path, min_silence_sec: float = 0.35) -> Path:
    """Trim dead silence gaps longer than `min_silence_sec` from voiceover audio."""
    subprocess.run(
        [
            FFMPEG_BIN, "-y",
            "-i", str(input_path),
            "-af", f"silenceremove=stop_periods=-1:stop_duration={min_silence_sec:.2f}:stop_threshold=-42dB",
            str(output_path),
        ],
        check=True,
        capture_output=True,
    )
    return output_path


def _butter_filter(data: np.ndarray, cutoff: float | tuple[float, float], btype: str, order: int = 4) -> np.ndarray:
    nyq = 0.5 * SAMPLE_RATE
    if isinstance(cutoff, tuple):
        norm_cutoff = (max(20.0, cutoff[0]) / nyq, min(nyq * 0.98, cutoff[1]) / nyq)
    else:
        norm_cutoff = min(nyq * 0.98, max(20.0, cutoff)) / nyq
    b, a = signal.butter(order, norm_cutoff, btype=btype)
    return signal.lfilter(b, a, data)


def _envelope(n: int, attack_s: float = 0.2, release_s: float = 0.4) -> np.ndarray:
    env = np.ones(n, dtype=np.float32)
    att = min(n // 2, int(attack_s * SAMPLE_RATE))
    rel = min(n // 2, int(release_s * SAMPLE_RATE))
    if att > 0:
        env[:att] = np.linspace(0.0, 1.0, att, dtype=np.float32)
    if rel > 0:
        env[-rel:] = np.linspace(1.0, 0.0, rel, dtype=np.float32)
    return env


def _write_stereo_wav(path: Path, left: np.ndarray, right: np.ndarray) -> None:
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    if peak > 0.95:
        scale = 0.92 / peak
        left = left * scale
        right = right * scale
    interleaved = np.empty((left.size * 2,), dtype=np.int16)
    interleaved[0::2] = np.clip(left * 32767.0, -32767, 32767).astype(np.int16)
    interleaved[1::2] = np.clip(right * 32767.0, -32767, 32767).astype(np.int16)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(interleaved.tobytes())


def synthesize_sfx_for_shot(
    sfx_tags: list[str],
    duration_sec: float,
    out_path: Path,
    seed: int = 42,
    race_keyframes: list[dict] | None = None,
    cues: dict[str, float] | None = None,
) -> Path:
    rng = np.random.default_rng(seed)
    n = max(SAMPLE_RATE, int(duration_sec * SAMPLE_RATE))
    t = np.linspace(0.0, duration_sec, n, endpoint=False, dtype=np.float32)

    left = np.zeros(n, dtype=np.float32)
    right = np.zeros(n, dtype=np.float32)

    tags = set(sfx_tags or [])
    cues = cues or {}
    impact = cues.get("impact", min(3.0, duration_sec * .25))

    # 1. Ocean Waves / Churning Sea
    if tags & {"night_waves", "ocean_churn", "open_ocean_wind"}:
        noise_l = rng.standard_normal(n).astype(np.float32)
        noise_r = rng.standard_normal(n).astype(np.float32)
        swell = 0.55 + 0.45 * np.sin(2 * math.pi * 0.16 * t) * np.sin(2 * math.pi * 0.07 * t + 0.6)
        intensity = 0.28 if "ocean_churn" in tags else 0.16
        waves_l = _butter_filter(noise_l, (80.0, 950.0), "bandpass", 2) * swell * intensity
        waves_r = _butter_filter(noise_r, (80.0, 950.0), "bandpass", 2) * np.roll(swell, 4500) * intensity
        left += waves_l
        right += waves_r

    # 2. Torpedo Underwater Whine -> Massive Explosion & Tearing Metal
    if "torpedo_whine" in tags:
        start = max(0, min(n-1, int(cues.get("approach", max(0, impact-3.2)) * SAMPLE_RATE)))
        stop = min(n, max(start + 1, int(impact * SAMPLE_RATE)))
        whine_end = stop - start
        tw = t[:whine_end]
        freq = np.linspace(210.0, 590.0, whine_end)
        phase = 2 * math.pi * np.cumsum(freq) / SAMPLE_RATE
        whine = np.sin(phase) * (1.0 + 0.35 * np.sin(2 * math.pi * 24.0 * tw)) * np.linspace(0.05, 0.35, whine_end)
        left[start:stop] += whine * 0.9
        right[start:stop] += whine * 0.6

    if "explosion_blast" in tags:
        hit_idx = min(n-1, int(impact * SAMPLE_RATE))
        blast_len = min(n - hit_idx, int(5.5 * SAMPLE_RATE))
        if blast_len > 1000:
            tb = np.linspace(0.0, blast_len / SAMPLE_RATE, blast_len, endpoint=False, dtype=np.float32)
            boom_sub = np.sin(2 * math.pi * (58.0 * np.exp(-1.4 * tb) + 28.0) * tb) * np.exp(-1.3 * tb) * 0.85
            roar_noise = _butter_filter(rng.standard_normal(blast_len).astype(np.float32), 1400.0, "lowpass", 3)
            roar = np.tanh(roar_noise * 2.6) * np.exp(-0.85 * tb) * 0.55
            blast = boom_sub + roar
            left[hit_idx : hit_idx + blast_len] += blast
            right[hit_idx : hit_idx + blast_len] += np.roll(blast, 180) * 0.95

    if "metal_tear" in tags:
        hit_idx = min(n-1, int(cues.get("metal_tear", impact + .08) * SAMPLE_RATE))
        m_len = min(n - hit_idx, int(3.0 * SAMPLE_RATE))
        if m_len > 500:
            tm = np.linspace(0.0, m_len / SAMPLE_RATE, m_len, endpoint=False, dtype=np.float32)
            groan = (
                np.sin(2 * math.pi * (195.0 - 35.0 * tm) * tm)
                + 0.6 * np.sin(2 * math.pi * (412.0 - 80.0 * tm) * tm)
            ) * np.exp(-1.1 * tm) * 0.22
            left[hit_idx : hit_idx + m_len] += groan
            right[hit_idx : hit_idx + m_len] += groan * 0.85

    # 3. Sinking Ship Underwater Bubbles
    if "sinking_bubbles" in tags:
        rumble = _butter_filter(rng.standard_normal(n).astype(np.float32), 220.0, "lowpass", 3) * 0.28
        left += rumble
        right += rumble
        num_bubbles = int(duration_sec * 9)
        for _ in range(num_bubbles):
            pos = int(rng.uniform(0, max(1, n - 8000)))
            blen = int(rng.uniform(0.06, 0.18) * SAMPLE_RATE)
            end_p = min(n, pos + blen)
            tb = np.linspace(0.0, (end_p - pos) / SAMPLE_RATE, end_p - pos, endpoint=False)
            f0 = rng.uniform(240.0, 760.0)
            chirp = np.sin(2 * math.pi * (f0 + 600.0 * tb) * tb) * np.exp(-16.0 * tb) * 0.18
            pan = rng.uniform(0.2, 0.8)
            left[pos:end_p] += chirp * pan
            right[pos:end_p] += chirp * (1.0 - pan)

    # 4. Radio Static & Naval Sonar Ping
    if "radio_static" in tags:
        raw = rng.standard_normal(n).astype(np.float32)
        crackle = _butter_filter(raw, (650.0, 3400.0), "bandpass", 3)
        gate = 0.4 + 0.6 * np.clip(np.sin(2 * math.pi * 1.7 * t + np.sin(2 * math.pi * 0.5 * t)), 0.0, 1.0)
        fade_out = np.linspace(1.0, 0.15, n, dtype=np.float32)
        st = crackle * gate * fade_out * 0.14
        left += st
        right += st

    if "sonar_ping" in tags:
        ping_interval = 3.4
        cur = cues.get("sonar_ping", .8)
        while cur < duration_sec - 0.8:
            idx = int(cur * SAMPLE_RATE)
            plen = min(n - idx, int(2.4 * SAMPLE_RATE))
            tp = np.linspace(0.0, plen / SAMPLE_RATE, plen, endpoint=False)
            ping = np.sin(2 * math.pi * 1340.0 * tp) * np.exp(-2.8 * tp) * 0.34
            echo = np.sin(2 * math.pi * 1335.0 * tp) * np.exp(-1.9 * tp) * 0.11
            left[idx : idx + plen] += ping
            echo_idx = min(n - plen, idx + int(0.35 * SAMPLE_RATE))
            right[echo_idx : echo_idx + plen] += ping * 0.85 + echo
            cur += ping_interval

    # 5. Wind & Tense Heartbeat
    if "dry_wind" in tags or "open_ocean_wind" in tags:
        wn = rng.standard_normal(n).astype(np.float32)
        gust = 0.5 + 0.5 * np.sin(2 * math.pi * 0.19 * t + 1.1)
        wind = _butter_filter(wn, (240.0, 1100.0), "bandpass", 2) * gust * 0.14
        left += wind
        right += np.roll(wind, 2200)

    if "heartbeat" in tags:
        beat_period = 1.08
        cur = 0.4
        while cur < duration_sec - 0.5:
            for offset, freq, amp in [(0.0, 54.0, 0.42), (0.24, 46.0, 0.28)]:
                idx = int((cur + offset) * SAMPLE_RATE)
                hlen = min(n - idx, int(0.22 * SAMPLE_RATE))
                if hlen > 100:
                    th = np.linspace(0.0, hlen / SAMPLE_RATE, hlen, endpoint=False)
                    thump = np.sin(2 * math.pi * freq * th) * np.exp(-14.0 * th) * amp
                    left[idx : idx + hlen] += thump
                    right[idx : idx + hlen] += thump
            cur += beat_period

    # 6. Shark Water Whoosh & Sub-Bass Abyssal Drone
    if "sub_bass_drone" in tags or "tension_riser" in tags:
        drone = (
            np.sin(2 * math.pi * 43.65 * t) * 0.32
            + np.sin(2 * math.pi * 65.41 * t + 0.4) * 0.18
            + np.sin(2 * math.pi * 87.31 * t) * 0.08
        )
        swell = 0.6 + 0.4 * np.sin(2 * math.pi * 0.12 * t)
        left += drone * swell
        right += drone * swell

    if "water_whoosh" in tags:
        for w_time in ([cues["water_whoosh"]] if "water_whoosh" in cues else [duration_sec * 0.28, duration_sec * 0.68]):
            idx = int(w_time * SAMPLE_RATE)
            wlen = min(n - idx, int(1.6 * SAMPLE_RATE))
            if wlen > 500:
                tw = np.linspace(0.0, wlen / SAMPLE_RATE, wlen, endpoint=False)
                env_w = np.sin(math.pi * tw / (wlen / SAMPLE_RATE)) ** 2
                whoosh = _butter_filter(rng.standard_normal(wlen).astype(np.float32), (160.0, 1400.0), "bandpass", 2) * env_w * 0.38
                pan = np.linspace(0.1, 0.9, wlen)
                left[idx : idx + wlen] += whoosh * (1.0 - pan)
                right[idx : idx + wlen] += whoosh * pan

    # 7. PBY Catalina Twin Propeller Aircraft Approach
    if "propeller_plane" in tags:
        start_idx = int(cues.get("propeller_plane", duration_sec / 3) * SAMPLE_RATE)
        plen = n - start_idx
        if plen > 1000:
            tp = np.linspace(0.0, plen / SAMPLE_RATE, plen, endpoint=False)
            fade_in = np.linspace(0.05, 1.0, plen)
            prop = (
                np.sin(2 * math.pi * 76.0 * tp) * 0.22
                + np.sin(2 * math.pi * 77.5 * tp) * 0.20
                + np.sin(2 * math.pi * 153.0 * tp) * 0.12
            ) * fade_in
            left[start_idx:] += prop
            right[start_idx:] += prop * 0.92

    # 8. Fountain Pen Scratching, Page Turn & Underline Stroke
    if "page_turn" in tags:
        plen = min(n, int(0.55 * SAMPLE_RATE))
        tp = np.linspace(0.0, plen / SAMPLE_RATE, plen, endpoint=False)
        rustle = _butter_filter(rng.standard_normal(plen).astype(np.float32), (1400.0, 6500.0), "bandpass", 2)
        rustle *= np.sin(math.pi * tp / (plen / SAMPLE_RATE)) * 0.22
        left[:plen] += rustle
        right[:plen] += rustle * 0.8

    if "pen_scratch" in tags:
        cur = cues.get("quote", .7)
        while cur < cues.get("underline", duration_sec - 2.2):
            slen = int(rng.uniform(0.12, 0.34) * SAMPLE_RATE)
            idx = int(cur * SAMPLE_RATE)
            end_s = min(n, idx + slen)
            if end_s > idx + 50:
                ts = np.linspace(0.0, (end_s - idx) / SAMPLE_RATE, end_s - idx, endpoint=False)
                scratch = _butter_filter(
                    rng.standard_normal(end_s - idx).astype(np.float32),
                    (2200.0, 7500.0),
                    "bandpass",
                    2,
                )
                scratch *= np.sin(math.pi * ts / ((end_s - idx) / SAMPLE_RATE)) * 0.16
                left[idx:end_s] += scratch
                right[idx:end_s] += scratch * 0.9
            cur += float(rng.uniform(0.18, 0.45))

    if "pen_underline" in tags:
        idx = max(0, int(cues.get("underline", duration_sec - 2.0) * SAMPLE_RATE))
        ulen = min(n - idx, int(0.85 * SAMPLE_RATE))
        if ulen > 200:
            tu = np.linspace(0.0, ulen / SAMPLE_RATE, ulen, endpoint=False)
            stroke = _butter_filter(rng.standard_normal(ulen).astype(np.float32), (1600.0, 5800.0), "bandpass", 2)
            stroke *= np.linspace(0.3, 1.0, ulen) * np.exp(-1.5 * tu) * 0.30
            left[idx : idx + ulen] += stroke * np.linspace(0.8, 0.2, ulen)
            right[idx : idx + ulen] += stroke * np.linspace(0.2, 0.8, ulen)

    # 9. Warm Research Ship Horn (Calypso)
    if "ship_horn" in tags:
        idx = int(cues.get("ship_horn", min(1.0, duration_sec * .1)) * SAMPLE_RATE)
        hlen = min(n - idx, int(2.8 * SAMPLE_RATE))
        if hlen > 500:
            th = np.linspace(0.0, hlen / SAMPLE_RATE, hlen, endpoint=False)
            env_h = _envelope(hlen, 0.35, 0.85)
            horn = (
                np.sin(2 * math.pi * 98.0 * th) * 0.30
                + np.sin(2 * math.pi * 147.0 * th) * 0.18
                + np.sin(2 * math.pi * 196.0 * th) * 0.10
            ) * env_h
            left[idx : idx + hlen] += horn
            right[idx : idx + hlen] += horn * 0.95

    # 10. StarTrailRace Micro-Event SFX (overtake whoosh/chime, stock_drop boom, shockwave)
    def _mix_overtake_whoosh(at_sec: float) -> None:
        idx = max(0, min(n - 1, int(at_sec * SAMPLE_RATE)))
        wlen = min(n - idx, int(1.1 * SAMPLE_RATE))
        if wlen > 400:
            tw = np.linspace(0.0, wlen / SAMPLE_RATE, wlen, endpoint=False, dtype=np.float32)
            env_w = np.exp(-tw * 3.8)
            chime = (
                np.sin(2 * math.pi * 880.0 * tw) * 0.20
                + np.sin(2 * math.pi * 1320.0 * tw) * 0.12
            ) * env_w
            whoosh = _butter_filter(
                rng.standard_normal(wlen).astype(np.float32), (600.0, 3800.0), "bandpass", 2
            ) * np.sin(math.pi * tw / (wlen / SAMPLE_RATE)) * 0.22
            pan_l = np.linspace(0.95, 0.35, wlen, dtype=np.float32)
            pan_r = np.linspace(0.35, 0.95, wlen, dtype=np.float32)
            left[idx : idx + wlen] += (whoosh * pan_l + chime)
            right[idx : idx + wlen] += (whoosh * pan_r + chime * 0.95)

    def _mix_stock_drop_boom(at_sec: float) -> None:
        idx = max(0, min(n - 1, int(at_sec * SAMPLE_RATE)))
        blen = min(n - idx, int(1.5 * SAMPLE_RATE))
        if blen > 400:
            tb = np.linspace(0.0, blen / SAMPLE_RATE, blen, endpoint=False, dtype=np.float32)
            env_b = np.exp(-tb * 2.5)
            freq_b = 115.0 * np.exp(-tb * 1.6) + 38.0
            boom = np.sin(2 * math.pi * freq_b * tb) * env_b * 0.38
            left[idx : idx + blen] += boom
            right[idx : idx + blen] += boom

    if "overtake_whoosh" in tags and not race_keyframes:
        _mix_overtake_whoosh(duration_sec * 0.45)
    if tags & {"stock_drop_boom", "shockwave_surge"} and not race_keyframes:
        _mix_stock_drop_boom(duration_sec * 0.35)
    if "star_intro_riser" in tags:
        rlen = min(n, int(min(1.8, duration_sec * 0.4) * SAMPLE_RATE))
        idx = max(0, n - rlen)
        if rlen > 400:
            tr = np.linspace(0.0, rlen / SAMPLE_RATE, rlen, endpoint=False, dtype=np.float32)
            u = tr / max(0.01, rlen / SAMPLE_RATE)
            riser = np.sin(2 * math.pi * (160.0 + 760.0 * u * u) * tr) * (u * 0.20)
            left[idx : idx + rlen] += riser
            right[idx : idx + rlen] += riser

    # These are final local seconds shared with Remotion. Never stretch them again.
    for kf in race_keyframes or []:
        at_s = float(kf["at_sec"])
        ev = kf.get("event_type")
        if ev == "overtake":
            _mix_overtake_whoosh(at_s)
        elif ev in ("stock_drop", "red_alert"):
            _mix_stock_drop_boom(at_s)

    env_master = _envelope(n, attack_s=0.25, release_s=0.35)
    _write_stereo_wav(out_path, left * env_master, right * env_master)
    return out_path


def synthesize_dark_documentary_score(total_duration_sec: float, out_path: Path) -> Path:
    """Generates a subtle, haunting minor-key documentary ambient underscore (Lemmino / Fern vibe)."""
    n = max(SAMPLE_RATE, int((total_duration_sec + 1.5) * SAMPLE_RATE))
    t = np.linspace(0.0, n / SAMPLE_RATE, n, endpoint=False, dtype=np.float32)

    # D minor / dark Dorian slow evolving pad: D2 (73.42), A2 (110.0), F3 (174.61), E3 (164.81)
    lfo1 = 0.5 + 0.5 * np.sin(2 * math.pi * 0.05 * t)
    lfo2 = 0.5 + 0.5 * np.sin(2 * math.pi * 0.037 * t + 1.7)

    pad_l = (
        np.sin(2 * math.pi * 73.42 * t) * 0.34
        + np.sin(2 * math.pi * 110.00 * t + 0.3) * 0.24 * lfo1
        + np.sin(2 * math.pi * 174.61 * t) * 0.13 * lfo2
        + np.sin(2 * math.pi * 220.00 * t + 1.1) * 0.09 * (1.0 - lfo1)
    )
    pad_r = (
        np.sin(2 * math.pi * 73.55 * t) * 0.34
        + np.sin(2 * math.pi * 110.18 * t + 0.9) * 0.24 * lfo2
        + np.sin(2 * math.pi * 164.81 * t) * 0.12 * lfo1
        + np.sin(2 * math.pi * 220.25 * t + 0.2) * 0.09 * (1.0 - lfo2)
    )

    env = _envelope(n, attack_s=1.8, release_s=2.5)
    _write_stereo_wav(out_path, pad_l * env * 0.45, pad_r * env * 0.45)
    return out_path


def build_master_soundtrack(
    shot_timings: list[dict],
    total_duration_sec: float,
    work_dir: Path,
    master_wav_path: Path,
    music_mood: str = "dark_documentary",
) -> Path:
    """
    Assembles exact-timed Voiceover stem + Foley SFX stem + Licensed Music (or fallback score),
    applies automatic sidechain Audio Ducking so SFX & Music dip smoothly under narration,
    and normalizes loudness to YouTube standard (-14 LUFS).
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    n_total = max(SAMPLE_RATE, int(math.ceil(total_duration_sec * SAMPLE_RATE)))

    vo_l = np.zeros(n_total, dtype=np.float32)
    vo_r = np.zeros(n_total, dtype=np.float32)
    bg_l = np.zeros(n_total, dtype=np.float32)
    bg_r = np.zeros(n_total, dtype=np.float32)

    def _load_wav_44k_stereo(src: Path) -> tuple[np.ndarray, np.ndarray]:
        conv_path = work_dir / f"_conv_{src.stem}.wav"
        subprocess.run(
            [
                FFMPEG_BIN,
                "-y",
                "-i",
                str(src),
                "-ar",
                str(SAMPLE_RATE),
                "-ac",
                "2",
                "-c:a",
                "pcm_s16le",
                str(conv_path),
            ],
            check=True,
            capture_output=True,
        )
        with wave.open(str(conv_path), "rb") as wf:
            frames = wf.readframes(wf.getnframes())
            arr = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
            return arr[0::2], arr[1::2]

    # 1. Place each shot's Voiceover and SFX on exact timeline samples
    for item in shot_timings:
        start_idx = int(item["start_sec"] * SAMPLE_RATE)
        vo_file: Path | None = item.get("voice_path")
        sfx_file: Path | None = item.get("sfx_path")

        if vo_file and vo_file.exists():
            # Offset voice slightly (0.25s into shot) for natural breathing room
            vo_offset = start_idx + int(0.25 * SAMPLE_RATE)
            vl, vr = _load_wav_44k_stereo(vo_file)
            end_vo = min(n_total, vo_offset + vl.size)
            if end_vo > vo_offset:
                vo_l[vo_offset:end_vo] += vl[: end_vo - vo_offset]
                vo_r[vo_offset:end_vo] += vr[: end_vo - vo_offset]

        if sfx_file and sfx_file.exists():
            sl, sr = _load_wav_44k_stereo(sfx_file)
            end_sfx = min(n_total, start_idx + sl.size)
            if end_sfx > start_idx:
                bg_l[start_idx:end_sfx] += sl[: end_sfx - start_idx] * 0.68
                bg_r[start_idx:end_sfx] += sr[: end_sfx - start_idx] * 0.68

    # 2. Layer Licensed Music Track (if available in music_library/) or fallback score
    score_path = work_dir / "_ambient_score.wav"
    licensed_track = pick_licensed_music_track(music_mood)
    if licensed_track:
        _prepare_licensed_music(licensed_track, total_duration_sec, score_path)
    else:
        synthesize_dark_documentary_score(total_duration_sec, score_path)
    scl, scr = _load_wav_44k_stereo(score_path)
    end_sc = min(n_total, scl.size)
    bg_l[:end_sc] += scl[:end_sc] * 0.34
    bg_r[:end_sc] += scr[:end_sc] * 0.34

    # 3. Smooth Envelope Audio Ducking: dip background SFX + Score to 38% when voiceover is active
    vo_energy = np.abs(vo_l) + np.abs(vo_r)
    win = int(0.18 * SAMPLE_RATE)
    kernel = np.ones(win, dtype=np.float32) / win
    smoothed = np.convolve(vo_energy, kernel, mode="same")
    speaking_mask = np.clip(smoothed * 14.0, 0.0, 1.0)
    # Smooth release so background swells gently in pauses
    rel_win = int(0.35 * SAMPLE_RATE)
    duck_curve = 1.0 - 0.62 * np.convolve(speaking_mask, np.ones(rel_win, dtype=np.float32) / rel_win, mode="same")

    raw_mix_path = work_dir / "_raw_master_mix.wav"
    mix_l = vo_l * 1.08 + bg_l * duck_curve
    mix_r = vo_r * 1.08 + bg_r * duck_curve
    _write_stereo_wav(raw_mix_path, mix_l, mix_r)

    # 4. YouTube Loudness Normalization (-14 LUFS) via FFmpeg
    subprocess.run(
        [
            FFMPEG_BIN,
            "-y",
            "-i",
            str(raw_mix_path),
            "-af",
            "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-ar",
            str(SAMPLE_RATE),
            "-ac",
            "2",
            str(master_wav_path),
        ],
        check=True,
        capture_output=True,
    )
    return master_wav_path
