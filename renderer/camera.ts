import { Easing, interpolate } from 'remotion';
import type { ShotProps, VisualBeat } from './types';

/**
 * Camera rig for 2D shots.
 *
 * Every position is stored as a *fraction* of the canvas (x of width, y of height)
 * so the same path works for 16:9 and 9:16 without retuning amplitudes.
 *
 * Two layers compose here:
 *   1. A base move per `camera_motion` preset (eased keyframes, not a linear ramp).
 *   2. Optional `beats` that reframe the artwork inside the shot — the visual
 *      rhythm that a single still image otherwise has no way to produce.
 */

type CameraMotion = ShotProps['camera_motion'];
type BeatFraming = NonNullable<VisualBeat['framing']>;

export interface CamKey {
  at: number;
  scale: number;
  x: number;
  y: number;
  rot: number;
}

/** Zoom multiplier applied on top of wherever the base move has reached. */
const FRAMING_ZOOM: Record<BeatFraming, number> = {
  wide: 1,
  medium: 1.14,
  close: 1.3,
  extreme_close: 1.48,
};

// Ease-out cubic-ish: the move starts with real speed and settles, instead of
// crawling at a constant rate that the eye reads as a still frame.
const MOVE_EASE = Easing.bezier(0.33, 0, 0.2, 1);

const MIN_SCALE = 1.02;

const BASE: Record<CameraMotion, CamKey[]> = {
  slow_zoom_in: [
    { at: 0, scale: 1.035, x: 0, y: 0, rot: 0 },
    { at: 0.8, scale: 1.135, x: 0, y: 0, rot: 0 },
    { at: 1, scale: 1.155, x: 0.004, y: -0.003, rot: 0 },
  ],
  establishing_pan_right: [
    { at: 0, scale: 1.2, x: -0.062, y: 0, rot: 0 },
    { at: 0.78, scale: 1.215, x: 0.058, y: 0, rot: 0 },
    { at: 1, scale: 1.225, x: 0.062, y: 0, rot: 0 },
  ],
  closeup_pan: [
    { at: 0, scale: 1.22, x: -0.052, y: 0, rot: 0 },
    { at: 0.8, scale: 1.29, x: 0.05, y: 0, rot: 0 },
    { at: 1, scale: 1.3, x: 0.055, y: 0, rot: 0 },
  ],
  split_pan_down_up: [
    { at: 0, scale: 1.26, x: 0, y: 0.05, rot: 0 },
    { at: 0.55, scale: 1.28, x: 0, y: -0.058, rot: 0 },
    { at: 1, scale: 1.3, x: 0, y: 0.032, rot: 0 },
  ],
  topdown_zoom_out: [
    { at: 0, scale: 1.3, x: 0, y: 0, rot: 0 },
    { at: 0.85, scale: 1.06, x: 0, y: 0, rot: 0 },
    { at: 1, scale: 1.045, x: 0, y: 0, rot: 0 },
  ],
  birdseye_descend: [
    { at: 0, scale: 1.03, x: 0, y: -0.02, rot: -1.8 },
    { at: 0.85, scale: 1.2, x: 0, y: 0.02, rot: 0.3 },
    { at: 1, scale: 1.22, x: 0, y: 0.024, rot: 0.4 },
  ],
  orbital_dissolve: [
    { at: 0, scale: 1.18, x: -0.062, y: 0, rot: -1.3 },
    { at: 0.85, scale: 1.21, x: 0.062, y: 0, rot: 1.2 },
    { at: 1, scale: 1.22, x: 0.066, y: 0, rot: 1.3 },
  ],
  macro_tilt: [
    { at: 0, scale: 1.1, x: 0, y: 0.012, rot: -1.6 },
    { at: 0.85, scale: 1.22, x: 0, y: -0.01, rot: 0.8 },
    { at: 1, scale: 1.235, x: 0, y: -0.012, rot: 0.95 },
  ],
  shake_push_in: [
    { at: 0, scale: 1.05, x: 0, y: 0, rot: 0 },
    { at: 0.7, scale: 1.19, x: 0, y: 0, rot: 0 },
    { at: 1, scale: 1.21, x: 0, y: 0, rot: 0 },
  ],
};

export function basePathFor(motion: CameraMotion | string): CamKey[] {
  return Object.hasOwn(BASE, motion) ? BASE[motion as CameraMotion] : BASE.slow_zoom_in;
}

/** Keeps the artwork covering the canvas: no exposed edges at any zoom level. */
function clampToCanvas(key: CamKey): CamKey {
  const scale = Math.max(MIN_SCALE, key.scale);
  const room = Math.max(0, (scale - 1) / 2 - 0.002);
  return {
    at: key.at,
    scale,
    x: Math.min(room, Math.max(-room, key.x)),
    y: Math.min(room, Math.max(-room, key.y)),
    rot: key.rot,
  };
}

function sampleKeys(keys: CamKey[], p: number): CamKey {
  const input = keys.map((k) => k.at);
  const options = {
    easing: MOVE_EASE,
    extrapolateLeft: 'clamp' as const,
    extrapolateRight: 'clamp' as const,
  };
  return {
    at: p,
    scale: interpolate(p, input, keys.map((k) => k.scale), options),
    x: interpolate(p, input, keys.map((k) => k.x), options),
    y: interpolate(p, input, keys.map((k) => k.y), options),
    rot: interpolate(p, input, keys.map((k) => k.rot), options),
  };
}

interface CameraPath {
  base: CamKey[];
  beats: VisualBeat[];
  durationSec: number;
  maxZoom: number;
}

export function buildCameraPath(
  motion: string,
  beats: VisualBeat[] | undefined,
  durationSec: number,
  limitZoom = false,
): CameraPath {
  return {
    base: basePathFor(motion),
    maxZoom: limitZoom ? 1.14 : FRAMING_ZOOM.extreme_close,
    beats: (beats ?? [])
      .filter((beat) => beat.at_sec > 0.08 && beat.at_sec < durationSec)
      .sort((a, b) => a.at_sec - b.at_sec),
    durationSec,
  };
}

/** Keep the underlying camera moving even while a framing is held. */
export function sampleCamera(path: CameraPath, p: number): CamKey {
  const base = sampleKeys(path.base, p);
  const seconds = p * path.durationSec;
  let zoom = 1;
  let x = 0;
  let y = 0;
  for (const beat of path.beats) {
    if (beat.at_sec > seconds) break;
    const duration = Math.max(0.15, Math.min(3, beat.transition_sec ?? 0.9));
    const mix = beat.cut === false
      ? MOVE_EASE(Math.min(1, (seconds - beat.at_sec) / duration))
      : 1;
    const target = Math.min(path.maxZoom, FRAMING_ZOOM[beat.framing ?? 'wide'] ?? 1);
    zoom += (target - zoom) * mix;
    x += (target * (0.5 - (beat.focus_x ?? 0.5)) - x) * mix;
    y += (target * (0.5 - (beat.focus_y ?? 0.5)) - y) * mix;
  }
  return clampToCanvas({
    ...base,
    scale: base.scale * zoom,
    x: base.x + x,
    y: base.y + y,
  });
}

export interface ResolvedFraming {
  scale: number;
  /** Screen pixels, already multiplied by canvas width / height. */
  x: number;
  y: number;
  rot: number;
}

// Project the four canvas corners back into the rotated image. Include drift
// and shake here because either can expose an edge after the initial clamp.
export function coverScale(rig: ResolvedFraming, width: number, height: number): number {
  const radians = rig.rot * Math.PI / 180;
  const cos = Math.cos(radians);
  const sin = Math.sin(radians);
  const w = width * Math.abs(cos) + height * Math.abs(sin);
  const h = height * Math.abs(cos) + width * Math.abs(sin);
  return Math.max(
    rig.scale,
    (w + 2 * Math.abs(rig.x * cos + rig.y * sin) + 2) / width,
    (h + 2 * Math.abs(rig.y * cos - rig.x * sin) + 2) / height,
  );
}

/**
 * Organic handheld micro-motion. This is the difference between "a camera that
 * finished its move" and "a camera someone is holding" — without it the last
 * third of a long shot looks like a JPEG.
 */
export function handheldDrift(
  frame: number,
  fps: number,
  seed: number,
): ResolvedFraming {
  const t = frame / Math.max(1, fps);
  return {
    scale: 1 + Math.sin(t * 0.27 + seed) * 0.0032,
    x: (Math.sin(t * 0.83 + seed) + Math.sin(t * 0.31 + seed * 1.7)) * 1.5,
    y: (Math.cos(t * 0.67 + seed * 0.6) + Math.sin(t * 0.23 + seed)) * 1.2,
    rot: Math.sin(t * 0.19 + seed * 2.1) * 0.06,
  };
}

/** Impact shake for explosion beats: strong, then decaying to nothing. */
export function impactShake(
  frame: number,
  durationInFrames: number,
  start = Math.floor(durationInFrames * 0.22),
): ResolvedFraming {
  const end = start + Math.min(32, Math.floor(durationInFrames * 0.3));
  if (frame < start || frame > end) {
    return { scale: 1, x: 0, y: 0, rot: 0 };
  }
  const decay = 1 - (frame - start) / Math.max(1, end - start);
  const fade = decay * decay;
  return {
    scale: 1,
    x: Math.sin(frame * 1.9) * 18 * fade,
    y: Math.cos(frame * 2.5) * 13 * fade,
    rot: Math.sin(frame * 1.3) * 1.1 * fade,
  };
}

export function seedFromString(value: string): number {
  let hash = 0;
  for (let i = 0; i < value.length; i += 1) {
    hash = (hash * 31 + value.charCodeAt(i)) % 100000;
  }
  return hash / 100000;
}

/** Gentle continuous dolly for the layered city. Captions sit outside this rig. */
export function cityCamera(frame: number, fps: number, total: number, seed: string): ResolvedFraming {
  const p = Math.min(1, Math.max(0, frame / Math.max(1, total - 1)));
  const drift = handheldDrift(frame, fps, seedFromString(seed) * 2 * Math.PI);
  return {
    scale: 1.02 + 0.08 * MOVE_EASE(p),
    x: drift.x * 0.85,
    y: drift.y * 0.85,
    rot: drift.rot * 0.6,
  };
}
