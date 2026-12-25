"""Bounded, source-independent visual grammar features shared by local reference paths."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path
from statistics import median

import cv2
import numpy as np

from backend.config import FFMPEG_BIN


def inspect_reference(path: Path, duration: float, width: int, height: int) -> dict[str, float]:
    # Cap both dimensions and sample count, including long uploads.
    scale = min(360 / width, 640 / height)
    w, h = max(16, round(width * scale)), max(16, round(height * scale))
    interval = max(0.5, duration / 300)
    cmd = [
        FFMPEG_BIN, "-nostdin", "-v", "error", "-i", str(path), "-an",
        "-vf", f"fps=1/{interval}:round=up,scale={w}:{h}", "-frames:v", "300",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1",
    ]
    frames = np.frombuffer(
        subprocess.run(cmd, check=True, capture_output=True, timeout=150).stdout,
        np.uint8,
    ).reshape(-1, h, w, 3)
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
            if -75 <= math.degrees(math.atan2(y - y0, x - x0)) <= -25
        ]
        zones = len({(x // 36, y // 36) for x, y in diagonals})
        hud = gray[: h // 4, : w // 2]
        light = gray.mean() >= 145
        contrast = gray < 130 if light else gray > 92
        motion = 0 if prev is None else np.mean(cv2.absdiff(prev, gray) > 22)

        # Deep StyleDNA features: flat 2D cel fills, ink outlines, dark minimal stage, and white caption box.
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        flat_mask = np.abs(gray.astype(np.int16) - blurred.astype(np.int16)) <= 4
        flat_ratio = float(np.mean(flat_mask))
        ink_mask = (gray < 44) & (edges > 0)
        ink_ratio = float(np.mean(ink_mask))
        pure_dark_ratio = float(np.mean(gray < 24))

        # Detect Bouzuu/Storytime white subtitle box near bottom center over a darker background.
        sub_band = gray[int(h * 0.72) : int(h * 0.96), int(w * 0.14) : int(w * 0.86)]
        bright_box_ratio = float(np.mean(sub_band >= 212)) if sub_band.size else 0.0
        has_white_sub_box = float((not light) and (0.025 <= bright_box_ratio <= 0.42))

        measures.append(
            (
                light,
                gray.mean(),
                bool(diagonals),
                zones >= 2,
                np.mean(hud > 92),
                np.mean(contrast[h // 4 : 3 * h // 4]),
                np.mean(contrast[: h // 4]),
                motion,
                flat_ratio,
                ink_ratio,
                pure_dark_ratio,
                has_white_sub_box,
            )
        )
        prev = gray

    data = np.array(measures, dtype=float)
    changes = data[:, 7]
    peaks = [
        i * interval
        for i in range(1, len(changes) - 1)
        if changes[i] > max(0.015, np.median(changes) * 1.6)
        and changes[i - 1] < changes[i] >= changes[i + 1]
    ]
    return dict(
        samples=len(frames),
        light=round(data[:, 0].mean(), 4),
        brightness=round(data[:, 1].mean(), 2),
        diagonal=round(data[:, 2].mean(), 4),
        multiple=round(data[:, 3].mean(), 4),
        hud=round(np.mean((data[:, 4] >= 0.01) & (data[:, 4] < 0.24)), 4),
        middle=round(data[:, 5].mean(), 4),
        top=round(data[:, 6].mean(), 4),
        movement=round(np.mean(changes > 0.004), 4),
        beat_sec=round(float(median(np.diff(peaks))), 2) if len(peaks) >= 3 else 0.0,
        flat_cartoon=round(data[:, 8].mean(), 4),
        ink_outline=round(data[:, 9].mean(), 4),
        pure_dark_bg=round(data[:, 10].mean(), 4),
        white_sub_box=round(data[:, 11].mean(), 4),
    )


def classify_reference(metrics: dict[str, float]) -> tuple[str, bool]:
    """Conservative hints, not probabilities. A diagonal alone can be a radar sweep."""
    if metrics.get("samples", 0) >= 8 and metrics.get("movement", 0) >= 0.35:
        if metrics.get("light", 0) < 0.2 and metrics.get("multiple", 0) >= 0.70 and metrics.get("hud", 0) >= 0.60:
            return "data_race", True
        if (
            metrics.get("light", 0) >= 0.85
            and 0.008 <= metrics.get("middle", 0) <= 0.22
            and 0.003 <= metrics.get("top", 0) <= 0.18
            and metrics.get("multiple", 0) < 0.15
        ):
            return "motion_graphic_ui", True
    return "hybrid", False
