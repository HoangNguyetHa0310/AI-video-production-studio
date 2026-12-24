import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { lineAt } from '../lineTiming';
import type { LineBeat, ShotProps } from '../types';
import { clamp } from './LineActor';

const INK = '#111416';
const ACCENT = '#c93b2b';
const FONT = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';

type StoryCue =
  | 'phone_listen'
  | 'phone_ring'
  | 'door_knock'
  | 'peephole'
  | 'closet_ajar'
  | 'hand_shoulder'
  | 'rain_room'
  | 'default';

type BouzuuEmotion = 'neutral' | 'worried' | 'determined' | 'happy' | 'terrified' | 'shocked';
type BouzuuPose = 'stand' | 'walk' | 'phone_ear' | 'phone_hand' | 'cover_mouth' | 'look_back' | 'wave' | 'point';

function wrapLines(text: string, maxChars: number): string[] {
  const words = (text || '').trim().split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    if (cur && (cur + ' ' + w).length > maxChars) {
      lines.push(cur);
      cur = w;
    } else {
      cur = cur ? cur + ' ' + w : w;
    }
  }
  if (cur) lines.push(cur);
  return lines.slice(0, 3);
}

function detectStoryCue(blob: string): StoryCue {
  if (/bàn tay|đặt lên vai|sát tai|đừng quay lại|hand.*shoulder/.test(blob)) return 'hand_shoulder';
  if (/tủ quần áo|tủ kín|hé mở|quay đầu lại|wardrobe|closet/.test(blob)) return 'closet_ajar';
  if (/mắt thần|hành lang|áo mưa|ướt sũng|peephole/.test(blob)) return 'peephole';
  if (/cánh cửa|tay nắm cửa|gõ cửa|tiếng gõ|tiếng đập|cốc\.|đập dồn dập|door|knock/.test(blob)) return 'door_knock';
  if (/áp điện thoại|vào tai|nghe máy|giọng.*thì thào|tin nhắn thoại/.test(blob)) return 'phone_listen';
  if (/điện thoại rung|cuộc gọi đến|mẹ đang gọi|màn hình điện thoại|điện thoại|gọi đến/.test(blob)) return 'phone_ring';
  if (/phòng trọ|đêm mưa|giường|nửa đêm|ba giờ sáng|03:00/.test(blob)) return 'rain_room';
  return 'default';
}

function detectEmotion(blob: string, fallback?: LineBeat['emotion']): BouzuuEmotion {
  if (/tái đi|run rẩy|bịt.*miệng|lùi lại|đập dồn dập|bàn tay trắng|khẽ cười|kinh dị|hoảng|terrified/.test(blob)) return 'terrified';
  if (/hé mở|chợt nhận ra|sốc|giật mình|mẹ gọi đến|shock/.test(blob)) return 'shocked';
  if (/lo lắng|nặng trĩu|thảm họa|lạnh|worried/.test(blob)) return 'worried';
  if (/tuyên bố|quyết|chiến|determined/.test(blob)) return 'determined';
  if (fallback === 'happy' || fallback === 'worried' || fallback === 'determined') return fallback;
  return 'worried';
}

const RainOverlay: React.FC<{ t: number; intensity?: number }> = ({ t, intensity = 26 }) => (
  <g stroke="#a5b8c2" strokeWidth="2.5" opacity="0.42" strokeLinecap="round">
    {Array.from({ length: intensity }, (_, i) => {
      const rx = ((i * 89 + t * 140) % 1680) - 40;
      const ry = ((i * 71 + t * 520) % 960) - 40;
      return <line key={i} x1={rx} y1={ry} x2={rx - 14} y2={ry + 44} />;
    })}
  </g>
);

const BouzuuBackdrop: React.FC<{ world: LineBeat['world']; cue: StoryCue; t: number; p: number }> = ({
  world,
  cue,
  t,
  p,
}) => {
  const drift = p * 24;

  if (cue === 'door_knock') {
    const knockPulse = Math.sin(t * 14) > 0.72 ? 1 : 0;
    const shakeX = knockPulse * Math.sin(t * 95) * 6;
    return (
      <g transform={`translate(${shakeX} 0)`}>
        <rect width="1600" height="900" fill="#1d2226" />
        {/* Wooden door in center-right */}
        <rect x="520" y="70" width="560" height="830" fill="#3a2f2a" stroke={INK} strokeWidth="10" />
        <rect x="575" y="135" width="450" height="270" fill="#302622" stroke={INK} strokeWidth="7" />
        <rect x="575" y="455" width="450" height="310" fill="#302622" stroke={INK} strokeWidth="7" />
        {/* Peephole & brass doorknob */}
        <circle cx="800" cy="310" r="16" fill="#14181b" stroke="#8c969b" strokeWidth="5" />
        <circle cx="995" cy="525" r="24" fill="#b49a5a" stroke={INK} strokeWidth="6" />
        {/* Knock impact waves */}
        {knockPulse > 0 && (
          <g stroke="#f8fafc" strokeWidth="6" fill="none" opacity="0.85">
            <circle cx="800" cy="390" r="54" />
            <circle cx="800" cy="390" r="98" strokeDasharray="16 14" />
          </g>
        )}
      </g>
    );
  }

  if (cue === 'peephole') {
    return (
      <g>
        <rect width="1600" height="900" fill="#090c0e" />
        {/* Hallway seen through circular peephole */}
        <clipPath id="bz-peep-clip">
          <circle cx="800" cy="445" r="320" />
        </clipPath>
        <g clipPath="url(#bz-peep-clip)">
          <rect x="460" y="100" width="680" height="690" fill="#2c353a" />
          <line x1="520" y1="680" x2="1080" y2="680" stroke={INK} strokeWidth="7" />
          {/* Rain-soaked shadowy woman in raincoat outside */}
          <g transform={`translate(800 ${490 + Math.sin(t * 2.2) * 4})`}>
            <path d="M-95 60 Q-95 10 0 10 Q95 10 95 60 L118 290 H-118 Z" fill="#2d4454" stroke={INK} strokeWidth="9" />
            <ellipse cx="0" cy="-64" rx="76" ry="72" fill="#bfc7c9" stroke={INK} strokeWidth="8" />
            {/* Long wet hair covering face */}
            <path d="M-82 -76 Q-75 -150 0 -150 Q75 -150 82 -76 L92 38 Q48 16 0 30 Q-48 16 -92 38 Z" fill="#181c1f" stroke={INK} strokeWidth="7" />
          </g>
          <RainOverlay t={t} intensity={16} />
        </g>
        <circle cx="800" cy="445" r="320" fill="none" stroke="#475569" strokeWidth="16" />
        <circle cx="800" cy="445" r="332" fill="none" stroke={INK} strokeWidth="10" />
      </g>
    );
  }

  if (cue === 'closet_ajar') {
    const gap = 36 + clamp(p * 1.4) * 38;
    return (
      <g>
        <rect width="1600" height="900" fill="#1c2125" />
        {/* Wardrobe on the right behind character */}
        <rect x="920" y="95" width="490" height="760" fill="#2c2623" stroke={INK} strokeWidth="9" />
        {/* Pitch-black gap inside ajar door */}
        <rect x={920 + 245 - gap / 2} y="110" width={gap} height="730" fill="#040507" />
        {/* Two faint glowing eyes inside the dark closet */}
        <circle cx={920 + 245 - 8} cy="330" r="4.5" fill="#e2e8f0" opacity={0.35 + 0.55 * clamp((p - 0.25) * 3)} />
        <circle cx={920 + 245 + 10} cy="330" r="4.5" fill="#e2e8f0" opacity={0.35 + 0.55 * clamp((p - 0.25) * 3)} />
        <line x1="0" y1="790" x2="1600" y2="790" stroke={INK} strokeWidth="8" />
      </g>
    );
  }

  if (cue === 'hand_shoulder') {
    return (
      <g>
        <rect width="1600" height="900" fill="#0b0e11" />
        <radialGradient id="bz-spot-dark" cx="50%" cy="46%" r="48%">
          <stop offset="0%" stopColor="#262e34" />
          <stop offset="100%" stopColor="#050709" />
        </radialGradient>
        <rect width="1600" height="900" fill="url(#bz-spot-dark)" />
      </g>
    );
  }

  if (cue === 'rain_room') {
    return (
      <g>
        <rect width="1600" height="900" fill="#1e262b" />
        {/* Rainy window on left */}
        <rect x="110" y="80" width="460" height="440" fill="#2e3f4d" stroke={INK} strokeWidth="9" />
        <line x1="340" y1="80" x2="340" y2="520" stroke={INK} strokeWidth="8" />
        <line x1="110" y1="300" x2="570" y2="300" stroke={INK} strokeWidth="8" />
        <RainOverlay t={t} intensity={20} />
        {/* Bed headboard silhouette */}
        <rect x="980" y="540" width="540" height="360" rx="14" fill="#283036" stroke={INK} strokeWidth="8" />
        <line x1="0" y1="780" x2="1600" y2="780" stroke={INK} strokeWidth="8" />
      </g>
    );
  }

  if (world === 'snow') {
    return (
      <g>
        <rect width="1600" height="900" fill="url(#bz-sky-cold)" />
        <path
          d={`M-40 620 L${220 - drift * 0.4} 420 L${540 - drift * 0.4} 570 L${940 - drift * 0.4} 380 L${1320 - drift * 0.4} 550 L1660 440 V900 H-40 Z`}
          fill="#636e73" stroke={INK} strokeWidth="6"
        />
        <path
          d={`M-40 700 Q${400 - drift} 640 ${820 - drift} 690 T1660 680 V900 H-40 Z`}
          fill="#aeb8ba" stroke={INK} strokeWidth="7"
        />
        {Array.from({ length: 28 }, (_, i) => {
          const sx = ((i * 73 + t * (90 + (i % 4) * 24)) % 1680) - 40;
          const sy = ((i * 59 + t * (120 + (i % 3) * 35)) % 940) - 20;
          return <circle key={i} cx={sx} cy={sy} r={3 + (i % 3) * 1.5} fill="#eef3f5" opacity={0.65} />;
        })}
      </g>
    );
  }

  if (world === 'map') {
    return (
      <g>
        <rect width="1600" height="900" fill="#464d4b" />
        <rect x="90" y="70" width="1420" height="760" rx="12" fill="#8b8779" stroke={INK} strokeWidth="8" />
        <path
          d="M190 260 Q320 200 480 250 T780 230 T1090 290 T1370 250 L1420 560 Q1180 650 920 580 T460 630 L210 540 Z"
          fill="#a49f8e" stroke={INK} strokeWidth="6"
        />
        <path d="M260 440 Q620 350 960 410 T1320 350" fill="none" stroke={ACCENT} strokeWidth="8" strokeDasharray="18 12" />
        <circle cx="420" cy="410" r="14" fill={ACCENT} stroke={INK} strokeWidth="5" />
        <circle cx="1180" cy="370" r="16" fill={ACCENT} stroke={INK} strokeWidth="5" />
      </g>
    );
  }

  // Default Bouzuu indoor room backdrop
  return (
    <g>
      <rect width="1600" height="900" fill="#444e52" />
      <rect x="85" y="40" width="660" height="730" fill="#8a9496" stroke={INK} strokeWidth="9" />
      <line x1="415" y1="40" x2="415" y2="770" stroke={INK} strokeWidth="9" />
      <line x1="85" y1="430" x2="745" y2="430" stroke={INK} strokeWidth="7" />
      <rect x="1080" y="70" width="190" height="250" fill="#6f787a" stroke={INK} strokeWidth="7" />
      <rect x="1320" y="95" width="170" height="210" fill="#636c6e" stroke={INK} strokeWidth="7" />
      <rect x="1140" y="610" width="470" height="290" fill="#282f32" stroke={INK} strokeWidth="8" />
      <line x1="0" y1="770" x2="1600" y2="770" stroke={INK} strokeWidth="8" />
    </g>
  );
};

interface ActorProps {
  x: number;
  y: number;
  scale?: number;
  t: number;
  emotion?: BouzuuEmotion;
  pose?: BouzuuPose;
  shirtColor: string;
  hairColor: string;
  longHair?: boolean;
  facingBack?: boolean;
  hat?: 'none' | 'bicorne';
  talking?: boolean;
}

const BouzuuActor: React.FC<ActorProps> = ({
  x,
  y,
  scale = 1,
  t,
  emotion = 'neutral',
  pose = 'stand',
  shirtColor,
  hairColor,
  longHair = false,
  facingBack = false,
  hat = 'none',
  talking = false,
}) => {
  const walking = pose === 'walk';
  const tremble = emotion === 'terrified' ? Math.sin(t * 42) * 2.2 : 0;
  const bob = walking ? Math.abs(Math.sin(t * 8)) * -12 : Math.sin(t * 2.6) * 4;
  const headTilt = pose === 'look_back' ? -12 : Math.sin(t * 2.1) * 2.2;
  const blink = Math.abs(((t + 0.6) % 3.4) - 1.7) < 0.08 ? 0.12 : 1;
  const mouthOpen = talking ? Math.abs(Math.sin(t * 14)) * 8 : 0;

  return (
    <g transform={`translate(${x + tremble} ${y + bob}) scale(${scale})`}>
      {/* Animated walking legs */}
      {walking && (
        <g stroke={INK} strokeWidth="14" strokeLinecap="round">
          <path d={`M-28 240 L${-28 + Math.sin(t * 8) * 34} 335`} />
          <path d={`M28 240 L${28 - Math.sin(t * 8) * 34} 335`} />
        </g>
      )}

      {/* Back layer of long hair */}
      {longHair && !facingBack && (
        <path
          d="M-96 -95 Q-112 20 -88 125 L88 125 Q112 20 96 -95 Z"
          fill={hairColor}
          stroke={INK}
          strokeWidth="8"
          strokeLinejoin="round"
        />
      )}

      {/* Capsule torso */}
      <path
        d="M-66 56 Q-66 18 0 18 Q66 18 66 56 L78 265 H-78 Z"
        fill={shirtColor}
        stroke={INK}
        strokeWidth="9"
        strokeLinejoin="round"
      />

      {/* Head group */}
      <g transform={`translate(0 -76) rotate(${headTilt})`}>
        <ellipse cx="0" cy="0" rx="92" ry="86" fill="url(#bz-head-grad)" stroke={INK} strokeWidth="9" />
        {facingBack ? (
          <path
            d="M-94 -10 Q-102 -88 -25 -96 Q15 -104 64 -86 Q104 -68 94 -6 Q78 24 44 12 Q8 28 -36 16 Q-76 26 -94 -10 Z"
            fill={hairColor}
            stroke={INK}
            strokeWidth="9"
            strokeLinejoin="round"
          />
        ) : (
          <>
            {/* Hair cap */}
            <path
              d="M-86 -26 Q-76 -92 0 -92 Q76 -92 86 -26 Q54 -44 26 -30 Q0 -48 -28 -32 Q-56 -44 -86 -26 Z"
              fill={hairColor}
              stroke={INK}
              strokeWidth="8"
              strokeLinejoin="round"
            />
            {hat === 'bicorne' && (
              <path
                d="M-118 -46 Q-55 -138 0 -132 Q55 -138 118 -46 Q52 -66 0 -64 Q-52 -66 -118 -46 Z"
                fill="#222831"
                stroke={INK}
                strokeWidth="8"
                strokeLinejoin="round"
              />
            )}
            {/* Under-eye dramatic shadow */}
            {(emotion === 'worried' || emotion === 'terrified') && (
              <>
                <ellipse cx="-34" cy="6" rx="20" ry="13" fill="#7c878c" opacity="0.55" />
                <ellipse cx="32" cy="6" rx="20" ry="13" fill="#7c878c" opacity="0.55" />
              </>
            )}
            {/* Eyes */}
            {emotion === 'terrified' || emotion === 'shocked' ? (
              <>
                <circle cx="-34" cy="-4" r="17" fill="#ffffff" stroke={INK} strokeWidth="5.5" />
                <circle cx="32" cy="-4" r="17" fill="#ffffff" stroke={INK} strokeWidth="5.5" />
                <circle cx={pose === 'look_back' ? -28 : -34} cy="-4" r="5" fill={INK} />
                <circle cx={pose === 'look_back' ? 38 : 32} cy="-4" r="5" fill={INK} />
              </>
            ) : (
              <>
                <g transform={`translate(-34 -4) scale(1 ${blink})`}>
                  <ellipse rx="8.5" ry="11.5" fill={INK} />
                </g>
                <g transform={`translate(32 -4) scale(1 ${blink})`}>
                  <ellipse rx="8.5" ry="11.5" fill={INK} />
                </g>
              </>
            )}
            {/* Eyebrows */}
            {emotion === 'determined' ? (
              <path d="M-54 -28 L-16 -18 M52 -28 L14 -18" stroke={INK} strokeWidth="7" strokeLinecap="round" />
            ) : emotion === 'terrified' || emotion === 'worried' ? (
              <path d="M-56 -16 Q-34 -34 -14 -24 M14 -24 Q34 -34 56 -16" fill="none" stroke={INK} strokeWidth="7" strokeLinecap="round" />
            ) : (
              <path d="M-52 -26 Q-34 -34 -18 -26 M16 -26 Q34 -34 50 -26" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            )}
            {/* Sweat drop when terrified */}
            {emotion === 'terrified' && (
              <path d="M62 -36 Q72 -18 62 -10 Q52 -18 62 -36 Z" fill="#93c5fd" stroke={INK} strokeWidth="3.5" />
            )}
            {/* Signature Bouzuu L-nose */}
            <path d="M-2 2 L-8 24 L6 24" fill="none" stroke={INK} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
            {/* Mouth */}
            {emotion === 'terrified' ? (
              <path d="M-20 48 Q-10 38 0 48 Q10 38 20 48" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            ) : emotion === 'shocked' ? (
              <ellipse cx="0" cy="48" rx="13" ry="16" fill={INK} />
            ) : mouthOpen > 2 ? (
              <ellipse cx="0" cy="46" rx="14" ry={mouthOpen} fill={INK} />
            ) : emotion === 'happy' ? (
              <path d="M-20 42 Q0 58 20 42" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            ) : (
              <path d="M-16 46 L16 44" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            )}
          </>
        )}
      </g>

      {/* Arms + Story Props (rendered in front of torso/head!) */}
      {pose === 'phone_ear' ? (
        <g stroke={INK} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-110 218" />
          {/* Right arm bent holding smartphone up to ear */}
          <path d="M62 72 L134 38 L104 -56" />
          {/* Smartphone prop */}
          <g transform="translate(102 -64) rotate(-14)">
            <rect x="-15" y="-32" width="30" height="58" rx="6" fill="#1e293b" stroke={INK} strokeWidth="5" />
            <rect x="-10" y="-24" width="20" height="40" rx="3" fill="#60a5fa" stroke="none" opacity="0.85" />
          </g>
        </g>
      ) : pose === 'phone_hand' ? (
        <g stroke={INK} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-105 210" />
          {/* Right arm holding vibrating glowing phone in front */}
          <path d="M62 72 L135 128 L168 42" />
          <g transform={`translate(${174 + Math.sin(t * 48) * 3} 24) rotate(8)`}>
            <rect x="-24" y="-44" width="48" height="86" rx="8" fill="#0f172a" stroke={INK} strokeWidth="6" />
            <rect x="-18" y="-34" width="36" height="64" rx="4" fill="#38bdf8" stroke="none" opacity="0.92" />
            <circle cx="0" cy="-6" r="9" fill="#22c55e" stroke="none" />
            {/* Vibration arcs */}
            <path d="M-36 -22 Q-46 0 -36 22 M36 -22 Q46 0 36 22" stroke="#38bdf8" strokeWidth="4.5" opacity={0.5 + 0.5 * Math.sin(t * 24)} />
          </g>
        </g>
      ) : pose === 'cover_mouth' ? (
        <g stroke={INK} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-102 10 L-16 -24" />
          <path d="M62 72 L102 10 L16 -24" />
        </g>
      ) : (
        <g stroke={INK} strokeWidth="13" strokeLinecap="round">
          <path d={`M-62 72 L${facingBack ? -125 : -118} ${225 + (walking ? Math.sin(t * 8) * 28 : Math.sin(t * 3) * 8)}`} />
          <path d={`M62 72 L${facingBack ? 125 : 118} ${225 - (walking ? Math.sin(t * 8) * 28 : Math.sin(t * 3) * 8)}`} />
        </g>
      )}
    </g>
  );
};

export const BouzuuComicShot: React.FC<{ shot: ShotProps }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const sec = frame / fps;
  const beats = shot.line_beats ?? [];
  const active = beats.length ? lineAt(beats, sec, shot.duration_sec) : null;
  const beat: LineBeat = active?.beat ?? {
    word_index: 0,
    at_sec: 0,
    world: 'room',
    subject: 'person',
    action: 'wonder',
    symbol: 'none',
    nodes: [],
    layout: 'minimal_stage',
  };
  const p = active ? active.p : Math.min(1, sec / Math.max(0.1, shot.duration_sec));
  const t = active ? active.t : sec;
  const textBlob = `${shot.narration_en || ''} ${beat.headline || ''}`.toLowerCase();

  const cue = detectStoryCue(textBlob);
  const emotion = detectEmotion(textBlob, beat.emotion);
  const longHair = /\b(linh|cô|chị|mẹ|em gái|nữ|she|her)\b/.test(textBlob);
  const hat: 'none' | 'bicorne' = /napoleon|đại quân|hoàng đế|emperor|bonaparte/.test(textBlob) ? 'bicorne' : 'none';

  // LOCKED protagonist identity across all shots (never randomly changes shirt/hair color!)
  const shirt1 = '#4d6578';
  const hair1 = '#23282d';
  const shirt2 = '#7c6e4b';
  const hair2 = '#4b392c';

  let pose: BouzuuPose = 'stand';
  if (cue === 'phone_listen') pose = 'phone_ear';
  else if (cue === 'phone_ring') pose = 'phone_hand';
  else if (/bịt.*miệng|lùi lại/.test(textBlob)) pose = 'cover_mouth';
  else if (cue === 'closet_ajar') pose = 'look_back';
  else if (beat.action === 'walk' || beat.action === 'run') pose = 'walk';

  const portrait = height > width;
  const closeUp = cue === 'phone_listen' || cue === 'hand_shoulder' || /cận cảnh/.test(textBlob);
  const zoom = (closeUp ? 1.12 : 1.0) + p * 0.055;
  const layout = beat.layout || 'minimal_stage';
  const headline = (beat.headline || '').trim();
  const walkShift = pose === 'walk' ? (p - 0.5) * (portrait ? 70 : 180) : 0;

  return (
    <svg
      viewBox={portrait ? '547 0 506 900' : '0 0 1600 900'}
      preserveAspectRatio="xMidYMid slice"
      style={{ width: '100%', height: '100%', display: 'block', background: '#14191d' }}
    >
      <defs>
        <linearGradient id="bz-sky-cold" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#353f44" />
          <stop offset="100%" stopColor="#69757a" />
        </linearGradient>
        <radialGradient id="bz-head-grad" cx="46%" cy="38%" r="60%">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="72%" stopColor="#e3e7e6" />
          <stop offset="100%" stopColor="#b9c0c2" />
        </radialGradient>
        <radialGradient id="bz-vignette" cx="50%" cy="50%" r="68%">
          <stop offset="52%" stopColor="rgba(0,0,0,0)" />
          <stop offset="100%" stopColor="rgba(3,6,9,0.68)" />
        </radialGradient>
      </defs>

      <g transform={`translate(800 450) scale(${zoom}) translate(-800 -450)`}>
        <BouzuuBackdrop world={beat.world} cue={cue} t={t} p={p} />

        {/* Do not draw protagonist blocking the peephole or empty door close-up */}
        {cue !== 'peephole' && cue !== 'door_knock' && (
          layout === 'dialogue' && cue === 'default' ? (
            <g>
              <BouzuuActor
                x={portrait ? 895 : 990} y={portrait ? 530 : 535} scale={portrait ? 0.88 : 1.12} t={t}
                emotion={emotion} pose={pose} shirtColor={shirt1} hairColor={hair1}
                longHair={longHair} hat={hat} talking
              />
              <BouzuuActor
                x={portrait ? 690 : 475} y={portrait ? 600 : 605} scale={portrait ? 1.04 : 1.48} t={t + 0.4}
                shirtColor={shirt2} hairColor={hair2} facingBack
              />
            </g>
          ) : (
            <BouzuuActor
              x={(portrait ? 800 : (cue === 'closet_ajar' ? 620 : 800)) + walkShift}
              y={portrait ? 565 : 560}
              scale={portrait ? 0.96 : 1.18}
              t={t}
              emotion={emotion}
              pose={pose}
              shirtColor={shirt1}
              hairColor={hair1}
              longHair={longHair}
              hat={hat}
              talking={cue !== 'hand_shoulder'}
            />
          )
        )}

        {/* Pale white hand slowly reaching onto protagonist's shoulder */}
        {cue === 'hand_shoulder' && (
          <g
            transform={`translate(${(portrait ? 865 : 885) + (1 - clamp(p * 1.8)) * 90} ${portrait ? 585 : 580})`}
            opacity={clamp(p * 2.4)}
          >
            <path
              d="M110 20 L30 12 Q0 8 -14 26 Q-20 38 -4 44 L22 38 Q-12 52 -4 62 Q4 70 28 56 Q2 72 12 80 Q24 84 44 68 L115 62 Z"
              fill="#e2e8f0"
              stroke={INK}
              strokeWidth="6"
              strokeLinejoin="round"
            />
          </g>
        )}

        {/* Comic info card */}
        {headline && (() => {
          const cardLines = wrapLines(headline, portrait ? 20 : 28);
          const cardW = portrait ? 454 : 740;
          const cardX = 800 - cardW / 2;
          const cardY = portrait ? 78 : 58;
          const lineH = portrait ? 34 : 42;
          const fontSize = portrait ? 24 : 30;
          const boxH = Math.max(portrait ? 74 : 88, (portrait ? 40 : 48) + cardLines.length * lineH);
          return (
            <g opacity={clamp(p * 4.5)}>
              <rect
                x={cardX}
                y={cardY}
                width={cardW}
                height={boxH}
                rx="12"
                fill="rgba(242, 244, 243, 0.94)"
                stroke={INK}
                strokeWidth={portrait ? '5.5' : '7'}
              />
              {cardLines.map((line, i) => (
                <text
                  key={i}
                  x={800}
                  y={cardY + (portrait ? 44 : 52) + i * lineH}
                  textAnchor="middle"
                  fill={INK}
                  fontFamily={FONT}
                  fontSize={fontSize}
                  fontWeight="800"
                >
                  {line}
                </text>
              ))}
            </g>
          );
        })()}
      </g>

      <rect width="1600" height="900" fill="url(#bz-vignette)" pointerEvents="none" />
    </svg>
  );
};
