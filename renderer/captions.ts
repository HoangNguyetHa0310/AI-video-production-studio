import type { Caption } from '@remotion/captions';
import type { WordTimestamp } from './types';

export type Cue = {
  startMs: number;
  endMs: number;
  lines: Caption[][];
};

const normalize = (text: string) => text.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

// Use the original spelling only where the audio agrees. One written token
// ("don't", "well-known") may span several speech boundaries.
export function alignWords(words: WordTimestamp[], narration: string): Caption[] {
  const tokens = narration.replace(/\*{1,2}([^*\n]+?)\*{1,2}/g, '$1').trim().split(/\s+/).filter(Boolean);
  const result: Caption[] = [];
  let cursor = 0;
  for (let i = 0; i < words.length; i++) {
    const first = words[i];
    let text = first.word.trim();
    if (!text) continue;
    if (/^[,.;:!?…]+$/u.test(text)) {
      const previous = result[result.length - 1];
      if (previous) {
        if (!previous.text.endsWith(text)) previous.text += text;
        previous.endMs = Math.max(previous.endMs, first.end_ms);
      }
      if (tokens[cursor] === text) cursor++;
      continue;
    }
    let spoken = normalize(text);
    for (let j = i; j < Math.min(i + 5, words.length) && spoken; j++) {
      if (j > i) spoken += normalize(words[j].word);
      const expected = normalize(tokens[cursor] ?? '');
      if (spoken === expected) {
        text = tokens[cursor++];
        i = j;
        break;
      }
      if (expected.startsWith(spoken)) continue;
      // Recover after an omitted word without shifting every subsequent cue.
      const skip = tokens.slice(cursor + 1, cursor + 5).findIndex(t => normalize(t) === spoken);
      if (skip >= 0 && j === i) {
        cursor += skip + 1;
        text = tokens[cursor++];
      }
      break;
    }
    result.push({ text, startMs: first.start_ms, endMs: words[i].end_ms, timestampMs: null, confidence: null });
  }
  return result;
}

const sentenceEnd = (text: string) =>
  /[.!?…]["'”’)\]]*$/.test(text) && !/^(?:Mr|Mrs|Ms|Dr|Prof|St|(?:[A-Za-z]\.)+[A-Za-z])\.$/i.test(text);

const lengthOf = (words: Caption[]) => words.map(w => w.text).join(' ').length;

function splitLines(words: Caption[]): Caption[][] {
  if (lengthOf(words) <= 34 || words.length === 1) return [words];
  let best = 1;
  let cost = Infinity;
  for (let i = 1; i < words.length; i++) {
    const left = lengthOf(words.slice(0, i));
    const right = lengthOf(words.slice(i));
    const score = Math.abs(left - right) - (/[,;:]$/.test(words[i - 1].text) ? 6 : 0);
    if (score < cost) {
      cost = score;
      best = i;
    }
  }
  return [words.slice(0, best), words.slice(best)];
}

export function groupCaptions(words: WordTimestamp[], narration: string, ratio: '16:9' | '9:16' = '16:9'): Cue[] {
  const limit = ratio === '9:16' ? 5 : 7;
  const aligned = alignWords(words, narration);
  const cues: Cue[] = [];
  let start = 0;
  while (start < aligned.length) {
    let end = start + 1;
    while (end < aligned.length && !sentenceEnd(aligned[end - 1].text)) {
      const gap = aligned[end].startMs - aligned[end - 1].endMs;
      if (gap >= 650) break;
      const measuredPause = words[0]?.source === 'phrase_estimate' && gap >= 160;
      if (measuredPause && end - start >= 3 && aligned.length - end >= 2) break;
      end++;
    }
    while (start < end) {
      // Balance the tail instead of leaving a single word on the next page.
      const remaining = end - start;
      let size = Math.ceil(remaining / Math.ceil(remaining / limit));
      if (remaining > limit) {
        const nextPhrase = /^(to|for|because|when|and|but|that|before|after)$/i;
        if (size < limit && nextPhrase.test(aligned[start + size + 1].text)) size++;
        for (let n = 3; n <= Math.min(limit, remaining - 2); n++) {
          if (/[,;:—]["”’]?$/.test(aligned[start + n - 1].text)) {
            size = n;
            break;
          }
        }
      }
      // Keep short connective words with the phrase they introduce.
      while (size >= 4 && size < remaining &&
        /^(a|an|the|its|no|not|to|by|of|on|in|from|because|before|and|or|with|for|that)$/i.test(aligned[start + size - 1].text)) {
        size--;
      }
      while (size > 1 && lengthOf(aligned.slice(start, start + size)) > (limit === 5 ? 48 : 64)) size--;
      // Avoid breaking a proper name between two capitalised words.
      if (size > 2 && size < remaining && /^\p{Lu}/u.test(aligned[start+size-1].text)
          && /^\p{Lu}/u.test(aligned[start+size].text)) size--;
      const chunk = aligned.slice(start, start + size);
      start += size;
      const last = chunk[chunk.length - 1];
      cues.push({
        startMs: chunk[0].startMs,
        endMs: Math.min(last.endMs + 180, aligned[start]?.startMs ?? Infinity),
        lines: splitLines(chunk),
      });
    }
  }
  return cues;
}

export function activeCaption(cues: Cue[], ms: number) {
  const cue = cues.find(c => ms >= c.startMs && ms < c.endMs);
  if (!cue) return null;
  const active = cue.lines.flat().reverse().find(word => ms >= word.startMs);
  return { cue, active };
}
