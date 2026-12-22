// Coordinates are in the SVG plane before the camera zoom and drift.
// Reserve the full range of the animation so seeking needs no prior frame.
export type Rect = { x: number; y: number; w: number; h: number };
type Anchor = { id: string; x: number; y: number; leader: boolean; width: number };

export const overlaps = (a: Rect, b: Rect, gap = 0) =>
  a.x < b.x + b.w + gap && b.x < a.x + a.w + gap &&
  a.y < b.y + b.h + gap && b.y < a.y + a.h + gap;

export function raceRegions(width: number, height: number, chart: boolean) {
  const vertical = height > width;
  const safe: Rect = vertical ? {x: 72, y: 210, w: width - 220, h: height - 760}
    : {x: 102, y: 100, w: width - 204, h: height - 360};
  const reserved: Rect[] = [{x: 0, y: 0, w: vertical ? 940 : 760, h: vertical ? 472 : 362}];
  if (chart) reserved.push({
    x: width * (vertical ? .12 : .045) - 20, y: height * (vertical ? .44 : .54) - 22,
    w: 440, h: 220,
  });
  return {safe, reserved};
}

export function placeRaceLabels(anchors: Anchor[], width: number, height: number, chart: boolean) {
  const {safe, reserved} = raceRegions(width, height, chart);
  const heads = anchors.map(a => ({x: a.x - 12, y: a.y - 12, w: 24, h: 24}));
  const labels = new Map<string, Rect>();
  const priority = [...anchors].sort((a,b) => Number(b.leader) - Number(a.leader) || a.y - b.y);
  for (const a of priority) {
    const w = Math.min(safe.w, a.width);
    const h = a.leader ? 86 : 70;
    let best: Rect | undefined;
    let cost = Infinity;
    for (let step = 0; step <= Math.ceil(safe.h / 20); step++) {
      for (const dy of step ? [step * 20, -step * 20] : [0]) {
        const y = Math.max(safe.y, Math.min(a.y + dy - h/2, safe.y + safe.h - h));
        for (const desired of [a.x + 24, a.x - 24 - w, safe.x, safe.x + safe.w - w]) {
          const x = Math.max(safe.x, Math.min(desired, safe.x + safe.w - w));
          const box = {x,y,w,h};
          const distance = Math.hypot(Math.max(x - a.x, a.x - x - w, 0), y + h/2 - a.y);
          if (distance >= cost || reserved.some(b => overlaps(box, b, 8))) continue;
          const score = distance + (heads.some(b => overlaps(box, b, 3)) ? 500 : 0);
          if (score < cost) {
            best = box;
            cost = score;
          }
        }
      }
      if (cost < step * 20) break;
    }
    if (best) {
      labels.set(a.id, best);
      reserved.push(best);
    }
  }
  return labels;
}

export function splitRaceName(text: string, width: number, measure: (s:string) => number) {
  if (measure(text) <= width) return [text];
  const letters = Array.from(text);
  const middle = Math.ceil(letters.length / 2);
  let at = middle;
  for (let i=1; i<letters.length; i++) {
    if (letters[i] === ' ' && Math.abs(i-middle) <= letters.length / 8 &&
        (at === middle || Math.abs(at-middle) > Math.abs(i-middle))) at = i;
  }
  return [letters.slice(0, at).join('').trim(), letters.slice(at).join('').trim()];
}
