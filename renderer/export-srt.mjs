import { readFileSync } from 'node:fs';
import { groupCaptions } from './captions.ts';

function time(ms) {
  const pad = n => String(Math.floor(n)).padStart(2, '0');
  return [pad(ms / 3600000), pad(ms / 60000 % 60), pad(ms / 1000 % 60)].join(':')
    + ',' + String(ms % 1000).padStart(3, '0');
}

const blocks = [];
for (const shot of JSON.parse(readFileSync(0, 'utf8'))) {
  const offset = Math.round(shot.start_sec * 1000);
  for (const cue of groupCaptions(shot.word_timestamps, shot.narration_en, process.argv[2])) {
    const lines = cue.lines.map(line => line.map(w => w.text).join(' '));
    blocks.push([blocks.length + 1, time(offset + cue.startMs) + ' --> ' + time(offset + cue.endMs), ...lines].join('\n'));
  }
}
process.stdout.write(blocks.join('\n\n') + '\n');
