"""Bounded, source-independent features shared by both local reference paths."""
from __future__ import annotations

import math
from pathlib import Path
import subprocess
from statistics import median

import cv2
import numpy as np

from backend.config import FFMPEG_BIN


def inspect_reference(path: Path, duration: float, width: int, height: int) -> dict[str, float]:
    # Cap both dimensions and sample count, including long uploads.
    scale = min(360 / width, 640 / height)
    w, h = max(16, round(width * scale)), max(16, round(height * scale))
    interval = max(0.5, duration / 300)
    cmd = [FFMPEG_BIN, "-nostdin", "-v", "error", "-i", str(path), "-an",
           "-vf", f"fps=1/{interval}:round=up,scale={w}:{h}", "-frames:v", "300",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"]
    frames = np.frombuffer(subprocess.run(cmd, check=True, capture_output=True, timeout=150).stdout,
                           np.uint8).reshape(-1, h, w, 3)
    if not len(frames):
        raise ValueError("Không đọc được khung hình mẫu.")
    prev = None
    measures = []
    for img in frames:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 30, 80)
        lines = cv2.HoughLinesP(edges, 1, np.pi / 180, threshold=22, minLineLength=54, maxLineGap=6)
        diagonals = [] if lines is None else [
            (x, y) for x0, y0, x, y in lines.reshape(-1, 4)
            if -75 <= math.degrees(math.atan2(y - y0, x - x0)) <= -25]
        zones = len({(x // 36, y // 36) for x, y in diagonals})
        hud = gray[:h // 4, :w // 2]
        light = gray.mean() >= 145
        contrast = gray < 130 if light else gray > 92
        motion = 0 if prev is None else np.mean(cv2.absdiff(prev, gray) > 22)
        measures.append((light, gray.mean(), bool(diagonals), zones >= 2,
                         np.mean(hud > 92), np.mean(contrast[h // 4:3 * h // 4]),
                         np.mean(contrast[:h // 4]), motion))
        prev = gray
    data = np.array(measures, dtype=float)
    changes = data[:, -1]
    peaks = [i * interval for i in range(1, len(changes) - 1)
             if changes[i] > max(0.015, np.median(changes) * 1.6)
             and changes[i-1] < changes[i] >= changes[i+1]]
    return dict(samples=len(frames), light=round(data[:, 0].mean(), 4), brightness=round(data[:, 1].mean(), 2),
                diagonal=round(data[:, 2].mean(), 4), multiple=round(data[:, 3].mean(), 4),
                hud=round(np.mean((data[:, 4] >= .01) & (data[:, 4] < .24)), 4),
                middle=round(data[:, 5].mean(), 4), top=round(data[:, 6].mean(), 4),
                movement=round(np.mean(changes > .004), 4),
                beat_sec=round(float(median(np.diff(peaks))), 2) if len(peaks) >= 3 else 0.0)


def classify_reference(metrics: dict[str, float]) -> tuple[str, bool]:
    """Conservative hints, not probabilities. A diagonal alone can be a radar sweep."""
    if metrics["samples"] >= 8 and metrics["movement"] >= .35:
        if (metrics["light"] < .2 and metrics["multiple"] >= .70 and metrics["hud"] >= .60):
            return "data_race", True
        if (metrics["light"] >= .85 and .008 <= metrics["middle"] <= .22
                and .003 <= metrics["top"] <= .18 and metrics["multiple"] < .15):
            return "motion_graphic_ui", True
    return "hybrid", False
