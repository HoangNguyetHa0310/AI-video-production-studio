import {overlaps, placeRaceLabels, raceRegions, splitRaceName} from '../renderer/raceLayout.ts';
import test from 'node:test';
import assert from 'node:assert/strict';
import { activeCaption, alignWords, groupCaptions } from '../renderer/captions.ts';
import {
  buildCameraPath, cityCamera, coverScale, handheldDrift, impactShake, sampleCamera,
} from '../renderer/camera.ts';

const words = text => text.split(' ').map((word, i) => ({
  word, start_ms: 250 + i * 400, end_ms: 600 + i * 400,
}));
const textOf = cue => cue.lines.flat().map(w => w.text).join(' ');

test('1.5 restores punctuation and keeps the next sentence on a new page', () => {
  const text = 'In the streets, the transformation was quiet. Traffic lights held drivers on routes chosen by the system.';
  const timed = words(text.replace(/[,.]/g, ''));
  const cues = groupCaptions(timed, text);
  assert.equal(textOf(cues[0]), 'In the streets, the transformation was quiet.');
  assert.equal(textOf(cues[1]), 'Traffic lights held drivers');
  assert.equal(cues.map(textOf).join(' '), text);
  assert.equal(activeCaption(cues, 249), null);
  assert.equal(activeCaption(cues, 650).active.text, 'the');
  assert.equal(activeCaption(cues, timed[7].start_ms).active.text, 'Traffic');
  assert.equal(activeCaption(cues, cues.at(-1).endMs), null);
});

test('resync after missing words, preserve contractions, dashes and quotes', () => {
  const timed = words('We didn t see it then Stop Now');
  const aligned = alignWords(timed, 'We didn’t see it—then. “Stop!” Now.');
  assert.deepEqual(aligned.map(w => w.text), ['We', 'didn’t', 'see', 'it—then.', '“Stop!”', 'Now.']);
  assert.equal(aligned[1].endMs, timed[2].end_ms);
  assert.deepEqual(groupCaptions(timed, 'We didn’t see it—then. “Stop!” Now.').map(textOf),
    ['We didn’t see it—then.', '“Stop!”', 'Now.']);
  assert.deepEqual(groupCaptions(words('Hello world Then go'), 'Hello, dear world. Then go.').map(textOf),
    ['Hello, world.', 'Then go.']);
  assert.deepEqual(groupCaptions([], ''), []);
});

test('bounded two-line pages and silent gaps', () => {
  for (let count = 1; count <= 90; count++) {
    const speech = Array(count).fill('transformation').join(' ');
    const cues = groupCaptions(words(speech), speech);
    assert.equal(cues.map(textOf).join(' '), speech);
    assert(cues.every(c => c.lines.length <= 2 && c.lines.flat().length <= 7));
  }
  const timed = words('Start here');
  timed[1].start_ms += 950;
  timed[1].end_ms += 950;
  const cues = groupCaptions(timed, 'Start here.');
  assert.equal(activeCaption(cues, 1000), null);
  assert.equal(cues.length, 2);
});

test('zoom presets are monotonic and clamp time, hard cuts and easing preserve base movement', () => {
  for (const [motion, sign] of [['slow_zoom_in', 1], ['topdown_zoom_out', -1]]) {
    const path = buildCameraPath(motion, [], 20);
    const zoom = t => sampleCamera(path, t).scale;
    assert.equal(zoom(-1), zoom(0));
    assert.equal(zoom(2), zoom(1));
    for (let i = 1; i <= 600; i++) assert(sign * (zoom(i / 600) - zoom((i - 1) / 600)) >= 0);
  }
  const beats = [
    { at_sec: 10, framing: 'wide', cut: false, transition_sec: 2 },
    { at_sec: 5, framing: 'extreme_close', cut: true },
  ];
  const zoom = (s, limited = false) =>
    sampleCamera(buildCameraPath('slow_zoom_in', beats, 20, limited), s / 20).scale;
  assert(zoom(5) > zoom(4.999) * 1.47);
  assert(zoom(5, true) < zoom(4.999) * 1.15);
  assert(zoom(8) > zoom(5));
  assert(zoom(10) > zoom(11) && zoom(11) > zoom(12));
});

test('city dolly is reproducible, seeded and bounded', () => {
  assert.equal(cityCamera(0, 30, 900, '1.1').scale, 1.02);
  assert.equal(cityCamera(899, 30, 900, '1.1').scale, 1.10);
  assert.deepEqual(cityCamera(205, 30, 900, '1.1'), cityCamera(205, 30, 900, '1.1'));
  assert.notEqual(cityCamera(205, 30, 900, '1.1').x, cityCamera(205, 30, 900, '1.2').x);
});

test('canvas stays covered at extreme focus, including drift, rotation and impact', () => {
  const motions = ['slow_zoom_in', 'shake_push_in', 'split_pan_down_up', 'topdown_zoom_out',
    'closeup_pan', 'birdseye_descend', 'orbital_dissolve', 'macro_tilt', 'establishing_pan_right'];
  for (const motion of motions) {
    const path = buildCameraPath(motion, [{ at_sec: 1, focus_x: 0, focus_y: 1, framing: 'close' }], 10);
    for (let f = 0; f < 300; f++) {
      const key = sampleCamera(path, f / 299);
      const d = handheldDrift(f, 30, 0.25);
      const shake = motion === 'shake_push_in' ? impactShake(f, 300) : { x: 0, y: 0, rot: 0 };
      for (const [w, h] of [[1920, 1080], [1080, 1920]]) {
        const rig = { scale: key.scale * d.scale, x: key.x * w + d.x + shake.x,
          y: key.y * h + d.y + shake.y, rot: key.rot + d.rot + shake.rot };
        const r = rig.rot * Math.PI / 180;
        const scale = coverScale(rig, w, h);
        assert(scale >= 1.02 && scale < 2);
        for (const x of [-w / 2 - rig.x, w / 2 - rig.x]) {
          for (const y of [-h / 2 - rig.y, h / 2 - rig.y]) {
            assert(Math.abs(x * Math.cos(r) + y * Math.sin(r)) <= scale * w / 2);
            assert(Math.abs(-x * Math.sin(r) + y * Math.cos(r)) <= scale * h / 2);
          }
        }
      }
    }
  }
});

test('portrait captions use up to five words, including restored punctuation', () => {
  const speech = 'In the streets, the transformation was quiet. Traffic lights held drivers on routes chosen by the system.';
  const timed = words(speech.replace(/[,.]/g, ''));
  const cues = groupCaptions(timed, speech, '9:16');
  assert.equal(cues.map(textOf).join(' '), speech);
  assert.ok(cues.every(cue => cue.lines.length <= 2 && cue.lines.flat().length <= 5));
  assert.ok(cues.some(cue => textOf(cue).endsWith('quiet.')));
  assert.equal(groupCaptions(timed, speech, '16:9')[0].lines.flat().length, 7);
});

test('orphan punctuation never starts a subtitle page or duplicates the transcript', () => {
  const spoken = words('Trong đêm ấy , cả thành phố bỗng tối đen .');
  const copy = 'Trong đêm ấy, cả thành phố bỗng tối đen.';
  const cues = groupCaptions(spoken, copy, '9:16');
  assert.equal(cues.map(textOf).join(' '), copy);
  assert.ok(cues.every(cue => !/^[,.;:!?]/.test(textOf(cue))));
});

test('race labels at the event and six frames either side are stable, bounded, chart-free', () => {
  for (const [w,h] of [[1080,1920],[1920,1080]]) {
    for (const count of [2,6,16]) {
      for (const frame of [-6,0,6]) {
        const anchors = Array.from({length:count}, (_,i) => ({
          id: String(i), leader:i===count-1, width:i%3===0 ? 440 : 220,
          x:w*.79 - (i%4)*w*.16 + frame, y:h*(.42 + i*.015) - frame,
        }));
        const result = placeRaceLabels(anchors,w,h,true);
        const {safe,reserved} = raceRegions(w,h,true);
        assert.deepEqual(result, placeRaceLabels([...anchors].reverse(),w,h,true));
        assert.ok(result.has(String(count-1)));
        assert.ok(result.size >= Math.min(count,6));
        for (const box of result.values()) {
          assert.ok(box.x >= safe.x && box.x + box.w <= safe.x+safe.w);
          assert.ok(box.y >= safe.y && box.y + box.h <= safe.y+safe.h);
          assert.ok(!reserved.some(r => overlaps(box,r)));
          reserved.push(box);
        }
      }
    }
  }
});

test('long race labels keep both halves of English and Vietnamese names', () => {
  for (const text of ['A'.repeat(48), 'Đội nghiên cứu đại dương và khí hậu Thái Bình Dương']) {
    const lines = splitRaceName(text, 408, s => s.length * 18);
    assert.equal(lines.length, 2);
    assert.equal(lines.join('').replaceAll(' ', ''), text.replaceAll(' ', ''));
  }
});

test('phrase estimates preserve pauses and strip Markdown in both display and SRT', () => {
  const line = 'It looks like *fresh snow* on the hill.';
  const timed = words(line.replaceAll('*', '')).map((w, i) => ({
    ...w, source: 'phrase_estimate', start_ms: w.start_ms + (i >= 3 ? 400 : 0), end_ms: w.end_ms + (i >= 3 ? 400 : 0),
  }));
  const cues = groupCaptions(timed, line);
  assert.equal(textOf(cues[0]), 'It looks like');
  assert.equal(textOf(cues[1]), 'fresh snow on the hill.');
  assert.equal(cues[1].startMs, timed[3].start_ms);
});

import {lineAt} from '../renderer/lineTiming.ts';
import {inferProjectFallbackCast, resolveActiveCharacters, resolveSecondaryCharacter} from '../renderer/characterCast.ts';
import {detectStageEnvironment} from '../renderer/stageGrammar.ts';

test('line art changes gesture on the speech boundary and clamps overlap frames', () => {
  const beats = [{at_sec: 0, action: 'walk'}, {at_sec: 1.9, action: 'wave'}];
  assert.equal(lineAt(beats, 1.89, 4).beat.action, 'walk');
  assert.deepEqual(lineAt(beats, 1.9, 4), {beat: beats[1], t: 0, p: 0});
  assert.equal(lineAt(beats, 4.3, 4).p, 1);
  assert.equal(lineAt([], 0, 4), null);
});

test('character cast locks female and male identities consistently across all scenes', () => {
  const cast = [
    {id: 'lan', name: 'Lan', role: 'protagonist', gender: 'female', hair_style: 'ponytail', hair_color: '#20252b', shirt_color: '#8a3636'},
    {id: 'nam', name: 'Nam', role: 'supporting', gender: 'male', hair_style: 'short_neat', hair_color: '#23262b', shirt_color: '#282e33'},
  ];
  const silentShot = {shot_id: '1.6', narration_en: 'Tiếng đập cửa dồn dập!', character_ids: ['lan']};
  const pairShot = {shot_id: '1.3', narration_en: 'Hai người đối diện nhau.', character_ids: ['lan', 'nam']};
  const soloMaleBeat = {word_index: 0, at_sec: 0, world: 'room', subject: 'person', action: 'walk', symbol: '', nodes: [], character_ids: ['nam']};

  const r1 = resolveActiveCharacters(cast, silentShot);
  assert.equal(r1[0].id, 'lan');
  assert.equal(r1[0].gender, 'female');
  assert.equal(r1[0].hair_style, 'ponytail');
  assert.equal(r1[0].shirt_color, '#8a3636');

  const r2 = resolveActiveCharacters(cast, pairShot);
  assert.deepEqual(r2.map(c => c.id), ['lan', 'nam']);
  assert.notEqual(r2[0].gender, r2[1].gender);
  assert.notEqual(r2[0].shirt_color, r2[1].shirt_color);

  const r3 = resolveActiveCharacters(cast, silentShot, soloMaleBeat);
  assert.equal(r3[0].id, 'nam');
  assert.equal(r3[0].gender, 'male');

  assert.equal(resolveSecondaryCharacter(cast, cast[0]).id, 'nam');

  const fallback = inferProjectFallbackCast([
    {shot_id: '1.1', narration_en: 'Linh thức dậy lúc 3 giờ sáng.', visual_description_vi: 'Linh nằm trên giường'},
    {shot_id: '1.6', narration_en: 'Tiếng đập cửa vang lên.', visual_description_vi: 'Cận cảnh khuôn mặt tái đi'},
  ]);
  assert.equal(fallback[0].gender, 'female');
  assert.equal(fallback[0].hair_style, 'long_straight');
});

test('multi-genre stage detector maps diverse script topics and respects safe_stage heal override', () => {
  assert.equal(detectStageEnvironment('phòng cấp cứu bệnh viện', 'phòng cấp cứu bệnh viện nhịp tim', 'room'), 'hospital');
  assert.equal(detectStageEnvironment('bác sĩ trong phòng xét nghiệm', 'phòng xét nghiệm mẫu vật', 'room'), 'laboratory');
  assert.equal(detectStageEnvironment('bảng manh mối đồn cảnh sát', 'đồn cảnh sát hồ sơ vụ án', 'room'), 'police_board');
  assert.equal(detectStageEnvironment('quán cà phê tối đèn', 'lan ngồi ở quán cà phê', 'room'), 'cafe_diner');
  assert.equal(detectStageEnvironment('phòng họp công ty', 'màn hình máy tính văn phòng', 'room'), 'office');
  assert.equal(detectStageEnvironment('thư viện kệ sách', 'đọc sách trong thư viện', 'room'), 'classroom');
  assert.equal(detectStageEnvironment('dưới ánh đèn đường', 'bước đi trên con phố đêm', 'city'), 'street_night');
  assert.equal(detectStageEnvironment('boong tàu giữa sóng biển', 'con tàu ngoài đại dương', 'sea'), 'ocean_deck');
  assert.equal(detectStageEnvironment('linh nhìn qua mắt thần, ngoài hành lang ướt sũng', 'mắt thần', 'room', false), 'peephole');
  // When Pre-Render Auto-Heal enables safeOverride, occluded door/peephole views open into a clear character room stage
  assert.equal(detectStageEnvironment('linh nhìn qua mắt thần, ngoài hành lang ướt sũng', 'mắt thần', 'room', true), 'hallway');
});
