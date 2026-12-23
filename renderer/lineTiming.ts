import type { LineBeat } from './types';

// Beat timestamps and narration are relative to the beginning of this shot.
export function lineAt(beats: LineBeat[], sec: number, duration: number) {
  if (!beats.length) return null;
  const next = beats.findIndex(beat => beat.at_sec > sec);
  const beat = beats[Math.max(0, (next < 0 ? beats.length : next) - 1)];
  const t = Math.max(0, sec - beat.at_sec);
  const end = beats[next]?.at_sec ?? duration;
  const p = Math.min(1, t / Math.max(.001, end - beat.at_sec));
  return {beat, t, p};
}
