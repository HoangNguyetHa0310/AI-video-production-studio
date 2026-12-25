import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { resolveActiveCharacters, resolveSecondaryCharacter } from '../characterCast';
import { lineAt } from '../lineTiming';
import type { CharacterProfile, LineBeat, ShotProps } from '../types';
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

function detectStoryCue(visualBlob: string, fullBlob: string): StoryCue {
  if (/bàn tay|đặt lên vai|sát tai|đừng quay lại|hand.*shoulder/.test(fullBlob)) return 'hand_shoulder';
  if (/tủ quần áo|tủ kín|hé mở|quay đầu lại|wardrobe|closet/.test(fullBlob)) return 'closet_ajar';
  if (/mắt thần|ngoài hành lang|peephole/.test(visualBlob)) return 'peephole';
  // If visual explicitly puts the protagonist retreating / covering mouth, keep them in frame instead of empty door.
  if (/lùi lại|bịt.*miệng|khuôn mặt/.test(visualBlob)) {
    if (/áp điện thoại|vào tai/.test(visualBlob)) return 'phone_listen';
    return 'rain_room';
  }
  if (/cánh cửa|tay nắm cửa|gõ cửa|tiếng gõ|door|knock/.test(visualBlob) && !/điện thoại|tủ/.test(visualBlob)) {
    return 'door_knock';
  }
  if (/áp điện thoại|vào tai|nghe máy|giọng.*thì thào/.test(fullBlob)) return 'phone_listen';
  if (/phòng trọ|giường|đêm mưa|cửa sổ mưa/.test(visualBlob)) return 'rain_room';
  if (/điện thoại rung|cuộc gọi đến|mẹ đang gọi|màn hình điện thoại|phone ring/.test(fullBlob)) return 'phone_ring';
  if (/cánh cửa|tay nắm cửa|tiếng gõ|tiếng đập|cốc\.|đập dồn dập/.test(fullBlob)) return 'door_knock';
  return 'default';
}

function detectEmotion(blob: string, fallback?: LineBeat['emotion']): BouzuuEmotion {
  if (/tái đi|run rẩy|bịt.*miệng|lùi lại|đập dồn dập|bàn tay trắng|khẽ cười|kinh dị|hoảng|sợ hãi|terrified/.test(blob)) {
    return 'terrified';
  }
  if (/hé mở|chợt nhận ra|sốc|giật mình|bất ngờ|shock/.test(blob)) return 'shocked';
  if (/lo lắng|nặng trĩu|thảm họa|lạnh|buồn|worried/.test(blob)) return 'worried';
  if (/tuyên bố|quyết|chiến|cãi|tranh luận|determined/.test(blob)) return 'determined';
  if (/mỉm cười|vui vẻ|hạnh phúc|thành công|happy|smile/.test(blob)) return 'happy';
  if (fallback === 'happy' || fallback === 'worried' || fallback === 'determined') return fallback;
  return 'neutral';
}

const RainOverlay: React.FC<{ t: number; intensity?: number; opacity?: number; centered?: boolean }> = ({
  t,
  intensity = 26,
  opacity = 0.45,
  centered = false,
}) => (
  <g stroke="#d5e1e8" strokeWidth="3.2" opacity={opacity} strokeLinecap="round">
    {Array.from({ length: intensity }, (_, i) => {
      const spanX = centered ? 680 : 1680;
      const offsetX = centered ? 460 : -40;
      const rx = ((i * 89 + t * 140) % spanX) + offsetX;
      const ry = ((i * 71 + t * 520) % 960) - 40;
      return <line key={i} x1={rx} y1={ry} x2={rx - 18} y2={ry + 62} />;
    })}
  </g>
);

const BouzuuBackdrop: React.FC<{
  world: LineBeat['world'];
  cue: StoryCue;
  t: number;
  p: number;
  sec: number;
  durationSec: number;
  textBlob: string;
  peepholeChar?: CharacterProfile;
}> = ({ world, cue, t, p, sec, durationSec, textBlob, peepholeChar }) => {
  const drift = p * 24;

  if (cue === 'door_knock') {
    const frantic = /đập dồn dập|đập cửa|liên hồi|banging/.test(textBlob);
    const total = Math.max(1.5, durationSec);
    // Exactly 3 slow, measured knocks ("ba tiếng gõ chậm rãi") instead of rapid flickering every 0.4s.
    const knockTimes = frantic
      ? [total * 0.16, total * 0.34, total * 0.52, total * 0.70, total * 0.86]
      : [total * 0.24, total * 0.50, total * 0.76];
    const knockWindow = frantic ? 0.24 : 0.36;
    let activeElapsed = -1;
    for (const kt of knockTimes) {
      const dt = sec - kt;
      if (dt >= 0 && dt <= knockWindow) {
        activeElapsed = dt;
        break;
      }
    }
    const knockProgress = activeElapsed >= 0 ? activeElapsed / knockWindow : -1;
    const shakeDecay = knockProgress >= 0 && knockProgress < 0.45 ? 1 - knockProgress / 0.45 : 0;
    const shakeX = shakeDecay > 0 ? Math.sin(activeElapsed * 75) * (frantic ? 4.5 : 2.2) * shakeDecay : 0;
    const ringAlpha = knockProgress >= 0 ? Math.sin(knockProgress * Math.PI) * 0.72 : 0;
    const ringRadius = knockProgress >= 0 ? 28 + knockProgress * 58 : 28;
    return (
      <g transform={`translate(${shakeX} 0)`}>
        <rect width="1600" height="900" fill="#181d21" />
        {/* Wooden door with subtle streetlight glow on brass doorknob */}
        <rect x="520" y="70" width="560" height="830" fill="#3a2f2a" stroke={INK} strokeWidth="10" />
        <rect x="575" y="135" width="450" height="270" fill="#302622" stroke={INK} strokeWidth="7" />
        <rect x="575" y="455" width="450" height="310" fill="#302622" stroke={INK} strokeWidth="7" />
        {/* Peephole */}
        <circle cx="800" cy="310" r="16" fill="#14181b" stroke="#8c969b" strokeWidth="5" />
        {/* Brass doorknob with soft streetlight sheen */}
        <circle cx="995" cy="525" r="36" fill="#d4b86a" opacity="0.14" />
        <circle cx="995" cy="525" r="24" fill="#b49a5a" stroke={INK} strokeWidth="6" />
        <circle cx="988" cy="518" r="6" fill="#f3e5b5" opacity="0.65" />
        {/* Clean, single subtle impact ripple ONLY on the 3 actual knocks */}
        {ringAlpha > 0.02 && (
          <g stroke="#e2e8f0" fill="none" opacity={ringAlpha}>
            <circle cx="800" cy="390" r={ringRadius} strokeWidth="4.5" />
          </g>
        )}
      </g>
    );
  }

  if (cue === 'peephole') {
    const coatColor = peepholeChar?.accessory === 'raincoat' ? '#3d4f66' : (peepholeChar?.shirt_color || '#3d4f66');
    const hairColor = peepholeChar?.hair_color || '#1c2024';
    const isFemale = !peepholeChar || peepholeChar.gender !== 'male';
    const swayY = Math.sin(sec * 2.0) * 3.5;
    const trembleX = Math.sin(sec * 18) * 0.9;
    return (
      <g>
        <rect width="1600" height="900" fill="#070a0d" />
        <clipPath id="bz-peep-clip">
          <circle cx="800" cy="445" r="318" />
        </clipPath>
        <g clipPath="url(#bz-peep-clip)">
          {/* Moody rainy dark hallway / outdoor backdrop */}
          <rect x="460" y="100" width="680" height="690" fill="#232c33" />
          <rect x="460" y="100" width="680" height="310" fill="#2d3942" opacity="0.55" />
          {/* Background hallway railing / horizon */}
          <line x1="480" y1="675" x2="1120" y2="675" stroke={INK} strokeWidth="7" />
          {/* Rain behind character */}
          <RainOverlay t={sec} intensity={16} opacity={0.32} centered />

          {/* Bouzuu-style hooded raincoat figure (modeled after authentic Bouzuu Gấu Review art) */}
          <g transform={`translate(${800 + trembleX} ${515 + swayY})`}>
            {/* Two signature Bouzuu black ink stick arms hanging along sides with small round hands */}
            <g stroke={INK} strokeWidth="13" strokeLinecap="round">
              <path d="M-56 36 L-108 192" />
              <path d="M56 36 L108 192" />
            </g>
            <circle cx="-110" cy="196" r="10" fill={INK} />
            <circle cx="110" cy="196" r="10" fill={INK} />

            {/* Slimmer buttoned raincoat torso */}
            <path
              d="M-58 24 Q-54 2 0 2 Q54 2 58 24 L78 245 H-78 Z"
              fill={coatColor}
              stroke={INK}
              strokeWidth="9"
              strokeLinejoin="round"
            />
            {/* Center coat placket & 4 round buttons */}
            <line x1="0" y1="18" x2="0" y2="242" stroke={INK} strokeWidth="5.5" />
            <circle cx="16" cy="64" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />
            <circle cx="16" cy="112" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />
            <circle cx="16" cy="160" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />
            <circle cx="16" cy="208" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />

            {/* Large puffy raincoat hood framing the round white Bouzuu head */}
            <g transform="translate(0 -76)">
              <ellipse cx="0" cy="-6" rx="116" ry="104" fill={coatColor} stroke={INK} strokeWidth="9" />
              {/* Inner hood shadow rim */}
              <ellipse cx="0" cy="6" rx="84" ry="76" fill="#263342" stroke={INK} strokeWidth="6" />
              {/* Pale white Bouzuu face clearly visible inside hood */}
              <clipPath id="bz-peep-face-clip">
                <ellipse cx="0" cy="12" rx="76" ry="70" />
              </clipPath>
              <ellipse cx="0" cy="12" rx="76" ry="70" fill="url(#bz-head-grad)" />

              {/* Soft curved hair bangs clipped cleanly inside the round face contour */}
              <g clipPath="url(#bz-peep-face-clip)">
                <path
                  d="M-78 -48 Q-44 -70 -10 -62 Q-14 -30 -36 -26 Q-56 -24 -78 -30 Z"
                  fill={hairColor}
                  stroke={INK}
                  strokeWidth="6.5"
                  strokeLinejoin="round"
                />
                <path
                  d="M78 -48 Q44 -70 10 -62 Q14 -30 36 -26 Q56 -24 78 -30 Z"
                  fill={hairColor}
                  stroke={INK}
                  strokeWidth="6.5"
                  strokeLinejoin="round"
                />
                {isFemale && (
                  <g fill={hairColor} stroke={INK} strokeWidth="5.5" strokeLinejoin="round">
                    <path d="M-78 -28 Q-62 12 -64 66 L-82 66 Z" />
                    <path d="M78 -28 Q62 12 64 66 L82 66 Z" />
                  </g>
                )}
              </g>
              {/* Crisp black outline around the round face */}
              <ellipse cx="0" cy="12" rx="76" ry="70" fill="none" stroke={INK} strokeWidth="8.5" />

              {/* Iconic Bouzuu dark-blue/grey dread shadow across the eye bridge */}
              <ellipse cx="0" cy="6" rx="46" ry="18" fill="#5e6b7d" opacity="0.62" />

              {/* Expressive white Bouzuu eyes with thick black outline */}
              <ellipse cx="-30" cy="6" rx="12" ry="15" fill="#ffffff" stroke={INK} strokeWidth="5.5" />
              <ellipse cx="30" cy="6" rx="12" ry="15" fill="#ffffff" stroke={INK} strokeWidth="5.5" />
              <circle cx="-28" cy="10" r="3.5" fill={INK} />
              <circle cx="28" cy="10" r="3.5" fill={INK} />

              {/* Signature Bouzuu L-shaped nose */}
              <path d="M-2 10 L-7 32 L7 32" fill="none" stroke={INK} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />

              {/* Tense flat mouth */}
              <path d="M-16 52 L16 50" stroke={INK} strokeWidth="6" strokeLinecap="round" />
            </g>

            {/* Subtle Bouzuu shiver squiggle next to hood */}
            <path
              d="M-132 -78 Q-140 -64 -130 -52 Q-122 -40 -132 -26"
              fill="none"
              stroke="#dbe4ea"
              strokeWidth="3.5"
              strokeLinecap="round"
              opacity={0.65}
            />
          </g>

          {/* Diagonal rain streaks falling in foreground */}
          <RainOverlay t={sec + 0.5} intensity={18} opacity={0.55} centered />
        </g>
        {/* Dark peephole lens vignette & metal rim */}
        <circle cx="800" cy="445" r="318" fill="none" stroke="#475569" strokeWidth="14" />
        <circle cx="800" cy="445" r="330" fill="none" stroke={INK} strokeWidth="10" />
      </g>
    );
  }

  if (cue === 'closet_ajar') {
    const gap = 36 + clamp(p * 1.4) * 38;
    return (
      <g>
        <rect width="1600" height="900" fill="#1c2125" />
        <rect x="920" y="95" width="490" height="760" fill="#2c2623" stroke={INK} strokeWidth="9" />
        <rect x={920 + 245 - gap / 2} y="110" width={gap} height="730" fill="#040507" />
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
        <rect x="110" y="80" width="460" height="440" fill="#2e3f4d" stroke={INK} strokeWidth="9" />
        <line x1="340" y1="80" x2="340" y2="520" stroke={INK} strokeWidth="8" />
        <line x1="110" y1="300" x2="570" y2="300" stroke={INK} strokeWidth="8" />
        <RainOverlay t={t} intensity={20} />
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

  if (world === 'city') {
    return (
      <g>
        <rect width="1600" height="900" fill="#2c353b" />
        <rect x={80 - drift * 0.3} y="240" width="210" height="530" fill="#3a454d" stroke={INK} strokeWidth="7" />
        <rect x={320 - drift * 0.3} y="150" width="260" height="620" fill="#46535c" stroke={INK} strokeWidth="7" />
        <rect x={630 - drift * 0.3} y="290" width="220" height="480" fill="#364148" stroke={INK} strokeWidth="7" />
        <rect x={920 - drift * 0.3} y="180" width="280" height="590" fill="#435058" stroke={INK} strokeWidth="7" />
        <rect x={1260 - drift * 0.3} y="260" width="250" height="510" fill="#37424a" stroke={INK} strokeWidth="7" />
        <rect x="0" y="760" width="1600" height="140" fill="#20272c" stroke={INK} strokeWidth="8" />
      </g>
    );
  }

  if (world === 'forest') {
    return (
      <g>
        <rect width="1600" height="900" fill="#2a3533" />
        {[140, 390, 1180, 1440].map((tx, idx) => (
          <g key={idx} transform={`translate(${tx - drift * 0.3} 0)`}>
            <rect x="-26" y="420" width="52" height="360" fill="#3a332e" stroke={INK} strokeWidth="7" />
            <ellipse cx="0" cy="360" rx="135" ry="160" fill="#374b44" stroke={INK} strokeWidth="8" />
          </g>
        ))}
        <rect x="0" y="765" width="1600" height="135" fill="#24302c" stroke={INK} strokeWidth="8" />
      </g>
    );
  }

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

const HairBackLayer: React.FC<{ style: CharacterProfile['hair_style']; color: string; facingBack: boolean }> = ({
  style,
  color,
  facingBack,
}) => {
  if (facingBack) return null;
  if (style === 'long_straight') {
    return (
      <path
        d="M-98 -102 Q-116 14 -92 146 L92 146 Q116 14 98 -102 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'long_wavy') {
    return (
      <path
        d="M-98 -98 Q-122 -24 -100 32 Q-124 88 -94 148 L94 148 Q124 88 100 32 Q122 -24 98 -98 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'bob') {
    return (
      <path
        d="M-96 -96 Q-112 -18 -96 42 Q-68 58 -52 44 L52 44 Q68 58 96 42 Q112 -18 96 -96 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'ponytail') {
    return (
      <path
        d="M66 -126 Q138 -110 132 -16 Q128 54 102 104 Q78 58 84 -18 Q84 -78 46 -104 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'bun') {
    return <circle cx="0" cy="-168" r="38" fill={color} stroke={INK} strokeWidth="8" />;
  }
  return null;
};

const HairFrontLayer: React.FC<{ style: CharacterProfile['hair_style']; color: string }> = ({ style, color }) => {
  if (style === 'bald') {
    return <path d="M-36 -60 Q-10 -76 22 -64" fill="none" stroke="#ffffff" strokeWidth="6" opacity="0.55" strokeLinecap="round" />;
  }
  if (style === 'long_straight' || style === 'long_wavy') {
    return (
      <path
        d="M-92 -18 Q-88 -94 0 -94 Q88 -94 92 -18 Q62 -46 28 -28 Q-8 -60 -52 -24 Q-72 -36 -92 -18 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'bob') {
    return (
      <path
        d="M-92 -14 Q-84 -92 0 -92 Q84 -92 92 -14 Q62 -32 32 -32 L-32 -32 Q-62 -32 -92 -14 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'ponytail' || style === 'bun') {
    return (
      <path
        d="M-88 -24 Q-80 -92 0 -92 Q80 -92 88 -24 Q42 -50 0 -42 Q-42 -50 -88 -24 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'side_part') {
    return (
      <path
        d="M-88 -26 Q-80 -94 -8 -94 Q78 -94 88 -26 Q56 -48 18 -34 L-26 -58 Q-58 -46 -88 -26 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'short_spiky') {
    return (
      <path
        d="M-86 -26 L-74 -84 L-44 -70 L-22 -106 L8 -78 L38 -104 L62 -72 L86 -26 Q50 -46 0 -40 Q-50 -46 -86 -26 Z"
        fill={color}
        stroke={INK}
        strokeWidth="8"
        strokeLinejoin="round"
      />
    );
  }
  // short_neat
  return (
    <path
      d="M-86 -28 Q-76 -92 0 -92 Q76 -92 86 -28 Q54 -46 24 -34 Q0 -50 -26 -34 Q-54 -46 -86 -28 Z"
      fill={color}
      stroke={INK}
      strokeWidth="8"
      strokeLinejoin="round"
    />
  );
};

interface ActorProps {
  character: CharacterProfile;
  x: number;
  y: number;
  scale?: number;
  flipX?: boolean;
  t: number;
  emotion?: BouzuuEmotion;
  pose?: BouzuuPose;
  facingBack?: boolean;
  talking?: boolean;
}

const BouzuuActor: React.FC<ActorProps> = ({
  character,
  x,
  y,
  scale = 1,
  flipX = false,
  t,
  emotion = 'neutral',
  pose = 'stand',
  facingBack = false,
  talking = false,
}) => {
  const walking = pose === 'walk';
  const isFemale = character.gender === 'female';
  const isMale = character.gender === 'male';
  const shirtColor = character.shirt_color || '#4d6578';
  const hairColor = character.hair_color || '#23282d';
  const accentColor = character.accent_color || '#cbd5e1';
  const accessory = character.accessory || 'none';

  const tremble = emotion === 'terrified' ? Math.sin(t * 42) * 2.2 : 0;
  const bob = walking ? Math.abs(Math.sin(t * 8)) * -12 : Math.sin(t * 2.6) * 4;
  const headTilt = pose === 'look_back' ? -12 : Math.sin(t * 2.1) * 2.2;
  const blink = Math.abs(((t + 0.6) % 3.4) - 1.7) < 0.08 ? 0.12 : 1;
  const mouthOpen = talking ? Math.abs(Math.sin(t * 14)) * 8 : 0;
  const sx = flipX ? -scale : scale;

  // Slightly slimmer shoulders for female silhouette, broader shoulders for male silhouette
  const torsoPath = isFemale
    ? 'M-58 58 Q-56 20 0 20 Q56 20 58 58 L74 265 H-74 Z'
    : 'M-70 54 Q-70 16 0 16 Q70 16 70 54 L80 265 H-80 Z';

  return (
    <g transform={`translate(${x + tremble} ${y + bob}) scale(${sx} ${scale})`}>
      {walking && (
        <g stroke={INK} strokeWidth="14" strokeLinecap="round">
          <path d={`M-28 240 L${-28 + Math.sin(t * 8) * 34} 335`} />
          <path d={`M28 240 L${28 - Math.sin(t * 8) * 34} 335`} />
        </g>
      )}

      {/* Raincoat hood behind head (matches authentic Bouzuu raincoat hood) */}
      {accessory === 'raincoat' && (
        <ellipse cx="0" cy="-80" rx="124" ry="112" fill={shirtColor} stroke={INK} strokeWidth="9" />
      )}

      {/* Back hair layer (locked to character.hair_style) */}
      <HairBackLayer style={character.hair_style} color={hairColor} facingBack={facingBack} />

      {/* Capsule torso */}
      <path d={torsoPath} fill={shirtColor} stroke={INK} strokeWidth="9" strokeLinejoin="round" />

      {/* Raincoat front placket & buttons */}
      {!facingBack && accessory === 'raincoat' && (
        <g>
          <line x1="0" y1="22" x2="0" y2="262" stroke={INK} strokeWidth="6" />
          <circle cx="16" cy="70" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />
          <circle cx="16" cy="122" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />
          <circle cx="16" cy="174" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />
          <circle cx="16" cy="226" r="6.5" fill="#182026" stroke={INK} strokeWidth="2.5" />
        </g>
      )}

      {/* Gender-distinct collar / outfit details */}
      {!facingBack && (
        isFemale ? (
          <path
            d="M-28 22 Q0 58 28 22"
            fill={accentColor}
            stroke={INK}
            strokeWidth="6"
            strokeLinejoin="round"
          />
        ) : (
          <g>
            <path d="M-32 18 L0 48 L32 18" fill={accentColor} stroke={INK} strokeWidth="6" strokeLinejoin="round" />
            {accessory === 'tie' && (
              <path d="M-9 44 L9 44 L13 134 L0 154 L-13 134 Z" fill="#8f2d2d" stroke={INK} strokeWidth="5" strokeLinejoin="round" />
            )}
          </g>
        )
      )}

      {/* Scarf accessory */}
      {accessory === 'scarf' && (
        <g>
          <path d="M-56 18 Q0 42 56 18 L52 52 Q0 72 -52 52 Z" fill={accentColor} stroke={INK} strokeWidth="6" />
          <path d="M18 46 L46 44 L54 136 L22 142 Z" fill={accentColor} stroke={INK} strokeWidth="6" strokeLinejoin="round" />
        </g>
      )}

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
            <HairFrontLayer style={character.hair_style} color={hairColor} />

            {/* Earrings for female characters when specified */}
            {accessory === 'earrings' && (
              <g fill={accentColor} stroke={INK} strokeWidth="4">
                <circle cx="-90" cy="20" r="8" />
                <circle cx="90" cy="20" r="8" />
              </g>
            )}

            {/* Hats */}
            {accessory === 'bicorne' && (
              <path
                d="M-118 -46 Q-55 -138 0 -132 Q55 -138 118 -46 Q52 -66 0 -64 Q-52 -66 -118 -46 Z"
                fill="#222831"
                stroke={INK}
                strokeWidth="8"
                strokeLinejoin="round"
              />
            )}
            {accessory === 'hat' && (
              <g>
                <ellipse cx="0" cy="-64" rx="112" ry="18" fill="#252c33" stroke={INK} strokeWidth="7" />
                <path d="M-74 -66 Q-68 -134 0 -134 Q68 -134 74 -66 Z" fill="#2f3840" stroke={INK} strokeWidth="7" />
              </g>
            )}

            {/* Under-eye shadow */}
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
                  {isFemale && <path d="M-9 -8 L-17 -14 M-5 -11 L-12 -18" stroke={INK} strokeWidth="3.8" strokeLinecap="round" />}
                </g>
                <g transform={`translate(32 -4) scale(1 ${blink})`}>
                  <ellipse rx="8.5" ry="11.5" fill={INK} />
                  {isFemale && <path d="M9 -8 L17 -14 M5 -11 L12 -18" stroke={INK} strokeWidth="3.8" strokeLinecap="round" />}
                </g>
              </>
            )}

            {/* Glasses */}
            {accessory === 'glasses' && (
              <g fill="rgba(186, 230, 253, 0.22)" stroke={INK} strokeWidth="5.5">
                <rect x="-60" y="-24" width="48" height="36" rx="10" />
                <rect x="10" y="-24" width="48" height="36" rx="10" />
                <line x1="-12" y1="-6" x2="10" y2="-6" />
              </g>
            )}

            {/* Eyebrows (thicker for male, sleeker for female) */}
            {(() => {
              const browW = isMale ? 8 : 5.5;
              if (emotion === 'determined') {
                return <path d="M-54 -28 L-16 -18 M52 -28 L14 -18" stroke={INK} strokeWidth={browW} strokeLinecap="round" />;
              }
              if (emotion === 'terrified' || emotion === 'worried') {
                return <path d="M-56 -16 Q-34 -34 -14 -24 M14 -24 Q34 -34 56 -16" fill="none" stroke={INK} strokeWidth={browW} strokeLinecap="round" />;
              }
              return <path d="M-52 -26 Q-34 -34 -18 -26 M16 -26 Q34 -34 50 -26" fill="none" stroke={INK} strokeWidth={browW} strokeLinecap="round" />;
            })()}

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

      {/* Arms + Story Props */}
      {pose === 'phone_ear' ? (
        <g stroke={INK} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-110 218" />
          <path d="M62 72 L134 38 L104 -56" />
          <g transform="translate(102 -64) rotate(-14)">
            <rect x="-15" y="-32" width="30" height="58" rx="6" fill="#1e293b" stroke={INK} strokeWidth="5" />
            <rect x="-10" y="-24" width="20" height="40" rx="3" fill="#60a5fa" stroke="none" opacity="0.85" />
          </g>
        </g>
      ) : pose === 'phone_hand' ? (
        <g stroke={INK} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-105 210" />
          <path d="M62 72 L135 128 L168 42" />
          <g transform={`translate(${174 + Math.sin(t * 48) * 3} 24) rotate(8)`}>
            <rect x="-24" y="-44" width="48" height="86" rx="8" fill="#0f172a" stroke={INK} strokeWidth="6" />
            <rect x="-18" y="-34" width="36" height="64" rx="4" fill="#38bdf8" stroke="none" opacity="0.92" />
            <circle cx="0" cy="-6" r="9" fill="#22c55e" stroke="none" />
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

export const BouzuuComicShot: React.FC<{ shot: ShotProps; characters?: CharacterProfile[] }> = ({
  shot,
  characters,
}) => {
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

  const visualBlob = (shot.visual_description_vi || '').toLowerCase();
  const textBlob = `${visualBlob} ${shot.narration_en || ''} ${beat.headline || ''}`.toLowerCase();

  const cue = detectStoryCue(visualBlob, textBlob);
  const emotion = detectEmotion(textBlob, beat.emotion);

  // Resolve LOCKED character identity from the project-wide Character Bible (never re-guess per shot!)
  const activeChars = resolveActiveCharacters(characters, shot, beat);
  const primaryChar = activeChars[0];
  const secondaryChar = activeChars[1] ?? resolveSecondaryCharacter(characters, primaryChar);

  let pose: BouzuuPose = 'stand';
  if (/bịt.*miệng|lùi lại/.test(textBlob)) pose = 'cover_mouth';
  else if (cue === 'phone_listen') pose = 'phone_ear';
  else if (cue === 'phone_ring' || (/điện thoại/.test(visualBlob) && cue === 'rain_room')) pose = 'phone_hand';
  else if (cue === 'closet_ajar') pose = 'look_back';
  else if (beat.action === 'walk' || beat.action === 'run') pose = 'walk';

  const portrait = height > width;
  const closeUp = cue === 'phone_listen' || cue === 'hand_shoulder' || /cận cảnh/.test(visualBlob);
  const zoom = (closeUp ? 1.12 : 1.0) + p * 0.055;
  const layout = beat.layout || 'minimal_stage';
  const headline = (beat.headline || '').trim();
  const walkShift = pose === 'walk' ? (p - 0.5) * (portrait ? 70 : 180) : 0;

  const outsideSeparation = /ngoài\s+(?:cửa|hành\s+lang)|outside\s+the\s+door/.test(visualBlob);
  const showTwoCharacters =
    cue !== 'peephole' &&
    cue !== 'door_knock' &&
    cue !== 'closet_ajar' &&
    cue !== 'hand_shoulder' &&
    !outsideSeparation &&
    (activeChars.length >= 2 || layout === 'dialogue' || beat.subject === 'pair');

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
        <BouzuuBackdrop
          world={beat.world}
          cue={cue}
          t={t}
          p={p}
          sec={sec}
          durationSec={shot.duration_sec}
          textBlob={textBlob}
          peepholeChar={activeChars[1] ?? secondaryChar}
        />

        {cue !== 'peephole' && cue !== 'door_knock' && (
          showTwoCharacters ? (
            <g>
              {/* Left character (primary) & Right character (secondary) — both keep full locked face, hair, gender, outfit */}
              <BouzuuActor
                character={primaryChar}
                x={portrait ? 695 : 570}
                y={portrait ? 560 : 555}
                scale={portrait ? 0.78 : 1.06}
                t={t}
                emotion={emotion}
                pose={pose}
                talking
              />
              <BouzuuActor
                character={secondaryChar}
                x={portrait ? 915 : 1030}
                y={portrait ? 565 : 560}
                scale={portrait ? 0.78 : 1.06}
                flipX
                t={t + 0.4}
                emotion={emotion === 'terrified' ? 'neutral' : emotion}
                pose="stand"
                talking={false}
              />
            </g>
          ) : (
            <BouzuuActor
              character={primaryChar}
              x={(portrait ? 800 : (cue === 'closet_ajar' ? 620 : 800)) + walkShift}
              y={portrait ? 565 : 560}
              scale={portrait ? 0.96 : 1.18}
              t={t}
              emotion={emotion}
              pose={pose}
              talking={cue !== 'hand_shoulder'}
            />
          )
        )}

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
