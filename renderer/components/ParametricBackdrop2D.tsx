import React from 'react';
import { staticFile } from 'remotion';
import { detectStageEnvironment, type StageEnvironment } from '../stageGrammar';
import type { CharacterProfile, CompositionStyle } from '../types';
import { clamp } from './LineActor';

export { detectStageEnvironment, type StageEnvironment };

const resolveMedia = (path: string) => (path.startsWith('/media/') ? path : staticFile(path));

export const RainOverlay: React.FC<{
  t: number;
  intensity?: number;
  opacity?: number;
  centered?: boolean;
}> = ({ t, intensity = 24, opacity = 0.44, centered = false }) => (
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

export interface ParametricBackdropProps {
  env: StageEnvironment;
  style?: CompositionStyle | null;
  t: number;
  p: number;
  sec: number;
  durationSec: number;
  textBlob: string;
  peepholeChar?: CharacterProfile;
  assetRelPath?: string;
}

export const ParametricBackdrop2D: React.FC<ParametricBackdropProps> = ({
  env,
  style,
  t,
  p,
  sec,
  durationSec,
  textBlob,
  peepholeChar,
  assetRelPath,
}) => {
  const dna = style?.style_dna;
  const ink = dna?.ink_color || '#111416';
  const sw = dna?.stroke_width ?? 8.5;
  const swThin = Math.max(4, sw * 0.72);
  const accent = style?.accent_color || '#c93b2b';
  const baseBg = style?.bg_color || '#3c464b';
  const drift = p * 26;
  const hasRain = /mưa|ướt|bão|rain|storm/.test(textBlob);

  // Hybrid 2.5D mode: if an AI/uploaded backdrop image is attached to this shot, render it with parallax!
  if (assetRelPath && env !== 'peephole' && env !== 'door_knock') {
    return (
      <g>
        <rect width="1600" height="900" fill={baseBg} />
        <image
          href={resolveMedia(assetRelPath)}
          x={-30 - drift * 0.8}
          y={-20}
          width={1660}
          height={940}
          preserveAspectRatio="xMidYMid slice"
          opacity="0.88"
        />
        <rect width="1600" height="900" fill="rgba(10, 15, 22, 0.24)" />
        {hasRain && <RainOverlay t={sec} intensity={20} opacity={0.38} />}
      </g>
    );
  }

  if (env === 'door_knock') {
    const frantic = /đập dồn dập|đập cửa|liên hồi|banging/.test(textBlob);
    const total = Math.max(1.5, durationSec);
    // Finite event-driven knocks (never continuous high-frequency sine flicker)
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
        <rect x="520" y="70" width="560" height="830" fill="#3a2f2a" stroke={ink} strokeWidth={sw + 1.5} />
        <rect x="575" y="135" width="450" height="270" fill="#302622" stroke={ink} strokeWidth={swThin} />
        <rect x="575" y="455" width="450" height="310" fill="#302622" stroke={ink} strokeWidth={swThin} />
        <circle cx="800" cy="310" r="16" fill="#14181b" stroke="#8c969b" strokeWidth="5" />
        <circle cx="995" cy="525" r="36" fill="#d4b86a" opacity="0.14" />
        <circle cx="995" cy="525" r="24" fill="#b49a5a" stroke={ink} strokeWidth={swThin} />
        <circle cx="988" cy="518" r="6" fill="#f3e5b5" opacity="0.65" />
        {ringAlpha > 0.02 && (
          <g stroke="#e2e8f0" fill="none" opacity={ringAlpha}>
            <circle cx="800" cy="390" r={ringRadius} strokeWidth="4.5" />
          </g>
        )}
      </g>
    );
  }

  if (env === 'peephole') {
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
          <rect x="460" y="100" width="680" height="690" fill="#232c33" />
          <rect x="460" y="100" width="680" height="310" fill="#2d3942" opacity="0.55" />
          <line x1="480" y1="675" x2="1120" y2="675" stroke={ink} strokeWidth={swThin} />
          <RainOverlay t={sec} intensity={16} opacity={0.32} centered />

          <g transform={`translate(${800 + trembleX} ${515 + swayY})`}>
            <g stroke={ink} strokeWidth="13" strokeLinecap="round">
              <path d="M-56 36 L-108 192" />
              <path d="M56 36 L108 192" />
            </g>
            <circle cx="-110" cy="196" r="10" fill={ink} />
            <circle cx="110" cy="196" r="10" fill={ink} />

            <path
              d="M-58 24 Q-54 2 0 2 Q54 2 58 24 L78 245 H-78 Z"
              fill={coatColor}
              stroke={ink}
              strokeWidth={sw}
              strokeLinejoin="round"
            />
            <line x1="0" y1="18" x2="0" y2="242" stroke={ink} strokeWidth="5.5" />
            <circle cx="16" cy="64" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />
            <circle cx="16" cy="112" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />
            <circle cx="16" cy="160" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />
            <circle cx="16" cy="208" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />

            <g transform="translate(0 -76)">
              <ellipse cx="0" cy="-6" rx="116" ry="104" fill={coatColor} stroke={ink} strokeWidth={sw} />
              <ellipse cx="0" cy="6" rx="84" ry="76" fill="#263342" stroke={ink} strokeWidth="6" />
              <clipPath id="bz-peep-face-clip">
                <ellipse cx="0" cy="12" rx="76" ry="70" />
              </clipPath>
              <ellipse cx="0" cy="12" rx="76" ry="70" fill="url(#bz-head-grad)" />

              <g clipPath="url(#bz-peep-face-clip)">
                <path
                  d="M-78 -48 Q-44 -70 -10 -62 Q-14 -30 -36 -26 Q-56 -24 -78 -30 Z"
                  fill={hairColor}
                  stroke={ink}
                  strokeWidth="6.5"
                  strokeLinejoin="round"
                />
                <path
                  d="M78 -48 Q44 -70 10 -62 Q14 -30 36 -26 Q56 -24 78 -30 Z"
                  fill={hairColor}
                  stroke={ink}
                  strokeWidth="6.5"
                  strokeLinejoin="round"
                />
                {isFemale && (
                  <g fill={hairColor} stroke={ink} strokeWidth="5.5" strokeLinejoin="round">
                    <path d="M-78 -28 Q-62 12 -64 66 L-82 66 Z" />
                    <path d="M78 -28 Q62 12 64 66 L82 66 Z" />
                  </g>
                )}
              </g>
              <ellipse cx="0" cy="12" rx="76" ry="70" fill="none" stroke={ink} strokeWidth={sw} />
              <ellipse cx="0" cy="6" rx="46" ry="18" fill="#5e6b7d" opacity="0.62" />
              <ellipse cx="-30" cy="6" rx="12" ry="15" fill="#ffffff" stroke={ink} strokeWidth="5.5" />
              <ellipse cx="30" cy="6" rx="12" ry="15" fill="#ffffff" stroke={ink} strokeWidth="5.5" />
              <circle cx="-28" cy="10" r="3.5" fill={ink} />
              <circle cx="28" cy="10" r="3.5" fill={ink} />
              <path d="M-2 10 L-7 32 L7 32" fill="none" stroke={ink} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
              <path d="M-16 52 L16 50" stroke={ink} strokeWidth="6" strokeLinecap="round" />
            </g>

            <path
              d="M-132 -78 Q-140 -64 -130 -52 Q-122 -40 -132 -26"
              fill="none"
              stroke="#dbe4ea"
              strokeWidth="3.5"
              strokeLinecap="round"
              opacity={0.65}
            />
          </g>

          <RainOverlay t={sec + 0.5} intensity={18} opacity={0.55} centered />
        </g>
        <circle cx="800" cy="445" r="318" fill="none" stroke="#475569" strokeWidth="14" />
        <circle cx="800" cy="445" r="330" fill="none" stroke={ink} strokeWidth="10" />
      </g>
    );
  }

  if (env === 'closet_ajar') {
    const gap = 36 + clamp(p * 1.4) * 38;
    return (
      <g>
        <rect width="1600" height="900" fill="#1c2125" />
        <rect x="920" y="95" width="490" height="760" fill="#2c2623" stroke={ink} strokeWidth={sw} />
        <rect x={920 + 245 - gap / 2} y="110" width={gap} height="730" fill="#040507" />
        <circle cx={920 + 245 - 8} cy="330" r="4.5" fill="#e2e8f0" opacity={0.35 + 0.55 * clamp((p - 0.25) * 3)} />
        <circle cx={920 + 245 + 10} cy="330" r="4.5" fill="#e2e8f0" opacity={0.35 + 0.55 * clamp((p - 0.25) * 3)} />
        <line x1="0" y1="790" x2="1600" y2="790" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'hand_shoulder') {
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

  if (env === 'rain_room') {
    return (
      <g>
        <rect width="1600" height="900" fill="#1e262b" />
        <rect x="110" y="80" width="460" height="440" fill="#2e3f4d" stroke={ink} strokeWidth={sw} />
        <line x1="340" y1="80" x2="340" y2="520" stroke={ink} strokeWidth={swThin} />
        <line x1="110" y1="300" x2="570" y2="300" stroke={ink} strokeWidth={swThin} />
        <RainOverlay t={sec} intensity={20} />
        <rect x="980" y="540" width="540" height="360" rx="14" fill="#283036" stroke={ink} strokeWidth={swThin} />
        <line x1="0" y1="780" x2="1600" y2="780" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'hallway') {
    return (
      <g>
        <rect width="1600" height="900" fill="#1f252a" />
        {/* Perspective corridor walls & ceiling lamp */}
        <polygon points="0,0 440,180 440,740 0,900" fill="#2a3238" stroke={ink} strokeWidth={swThin} />
        <polygon points="1600,0 1160,180 1160,740 1600,900" fill="#2a3238" stroke={ink} strokeWidth={swThin} />
        <rect x="440" y="180" width="720" height="560" fill="#181e22" stroke={ink} strokeWidth={swThin} />
        {/* Side apartment doors */}
        <rect x="140" y="230" width="160" height="560" fill="#3b302a" stroke={ink} strokeWidth={swThin} />
        <rect x="1300" y="230" width="160" height="560" fill="#3b302a" stroke={ink} strokeWidth={swThin} />
        {/* Warm overhead corridor light cone */}
        <ellipse cx="800" cy="110" rx="68" ry="22" fill="#fde68a" stroke={ink} strokeWidth="5" />
        <polygon points="735,120 865,120 1120,760 480,760" fill="#fde68a" opacity="0.07" />
      </g>
    );
  }

  if (env === 'hospital') {
    const ecgShift = (sec * 110) % 220;
    return (
      <g>
        <rect width="1600" height="900" fill="#2c3a40" />
        <rect x="0" y="540" width="1600" height="360" fill="#232f34" stroke={ink} strokeWidth={swThin} />
        {/* ECG heart monitor on left wall */}
        <rect x="120" y="150" width="340" height="230" rx="14" fill="#141c20" stroke={ink} strokeWidth={sw} />
        <rect x="144" y="174" width="292" height="162" rx="8" fill="#0b1416" />
        <clipPath id="bz-ecg-clip"><rect x="144" y="174" width="292" height="162" /></clipPath>
        <g clipPath="url(#bz-ecg-clip)">
          <path
            d={`M${120 - ecgShift} 260 H${200 - ecgShift} L${218 - ecgShift} 205 L${236 - ecgShift} 312 L${254 - ecgShift} 238 L${270 - ecgShift} 260 H${420 - ecgShift} L${438 - ecgShift} 205 L${456 - ecgShift} 312 L${474 - ecgShift} 238 L${490 - ecgShift} 260 H680`}
            fill="none"
            stroke="#22c55e"
            strokeWidth="5"
            strokeLinejoin="round"
          />
        </g>
        {/* IV stand & medical cross */}
        <line x1="1330" y1="150" x2="1330" y2="760" stroke="#cbd5e1" strokeWidth="8" />
        <rect x="1296" y="170" width="68" height="105" rx="16" fill="#93c5fd" opacity="0.7" stroke={ink} strokeWidth="5" />
        <g transform="translate(1120 190)">
          <circle r="48" fill="#e2e8f0" stroke={ink} strokeWidth="6" />
          <path d="M-22 0 H22 M0 -22 V22" stroke="#c93b2b" strokeWidth="13" strokeLinecap="round" />
        </g>
        {/* Hospital bed frame */}
        <rect x="930" y="590" width="520" height="190" rx="12" fill="#cbd5e1" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'laboratory') {
    return (
      <g>
        <rect width="1600" height="900" fill="#222d34" />
        {/* Lab shelves & glass beakers */}
        <rect x="110" y="160" width="440" height="22" fill="#475569" stroke={ink} strokeWidth="6" />
        <path d="M180 160 L205 86 H235 L260 160 Z" fill="#38bdf8" opacity="0.75" stroke={ink} strokeWidth="5" />
        <rect x="310" y="76" width="52" height="84" rx="8" fill="#34d399" opacity="0.75" stroke={ink} strokeWidth="5" />
        {/* Analysis monitor on right */}
        <rect x="1080" y="140" width="380" height="240" rx="12" fill="#0f172a" stroke={ink} strokeWidth={sw} />
        <path d="M1130 310 L1200 245 L1275 280 L1350 195 L1410 220" fill="none" stroke={accent} strokeWidth="6" strokeLinecap="round" />
        {/* Stainless lab bench */}
        <rect x="80" y="650" width="1440" height="250" fill="#3b4852" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'police_board') {
    return (
      <g>
        <rect width="1600" height="900" fill="#1d2126" />
        {/* Cork investigation clue board */}
        <rect x="140" y="95" width="660" height="440" rx="8" fill="#5c4938" stroke={ink} strokeWidth={sw} />
        <rect x="210" y="165" width="130" height="150" fill="#e2e8f0" stroke={ink} strokeWidth="5" />
        <rect x="440" y="150" width="150" height="120" fill="#fef08a" stroke={ink} strokeWidth="5" />
        <rect x="560" y="330" width="140" height="140" fill="#e2e8f0" stroke={ink} strokeWidth="5" />
        <rect x="260" y="360" width="140" height="110" fill="#cbd5e1" stroke={ink} strokeWidth="5" />
        {/* Red yarn connecting clues */}
        <path d="M275 180 L515 170 L630 350 L330 380 Z" fill="none" stroke="#c93b2b" strokeWidth="5" />
        {/* Hanging interrogation lamp & spotlight cone */}
        <line x1="1140" y1="0" x2="1140" y2="145" stroke={ink} strokeWidth="8" />
        <path d="M1065 180 Q1140 120 1215 180 Z" fill="#334155" stroke={ink} strokeWidth="7" />
        <polygon points="1070,182 1210,182 1460,780 860,780" fill="#fef3c7" opacity="0.09" />
        <line x1="0" y1="775" x2="1600" y2="775" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'cafe_diner') {
    return (
      <g>
        <rect width="1600" height="900" fill="#2b2623" />
        {/* Cafe window looking out onto rainy/night street */}
        <rect x="110" y="85" width="580" height="460" rx="8" fill="#1e2d3b" stroke={ink} strokeWidth={sw} />
        <circle cx="240" cy="240" r="28" fill="#fbbf24" opacity="0.35" />
        <circle cx="490" cy="290" r="22" fill="#38bdf8" opacity="0.28" />
        {hasRain && <RainOverlay t={sec} intensity={16} opacity={0.35} />}
        {/* Warm pendant lamps */}
        {[460, 1120].map((lx, idx) => (
          <g key={idx}>
            <line x1={lx} y1="0" x2={lx} y2="170" stroke={ink} strokeWidth="6" />
            <path d={`M${lx - 58} 210 Q${lx} 148 ${lx + 58} 210 Z`} fill="#b45309" stroke={ink} strokeWidth="6" />
            <ellipse cx={lx} cy="214" rx="36" ry="10" fill="#fde68a" opacity="0.8" />
          </g>
        ))}
        {/* Wooden cafe table & steaming cup in foreground */}
        <rect x="360" y="695" width="880" height="205" rx="10" fill="#4a3728" stroke={ink} strokeWidth={sw} />
        <g transform="translate(800 665)">
          <path d="M-28 0 H28 L22 32 H-22 Z" fill="#f1f5f9" stroke={ink} strokeWidth="5" />
          <path
            d={`M-8 -14 Q${-16 + Math.sin(sec * 3) * 6} -34 -4 -52 M10 -12 Q${18 - Math.sin(sec * 3) * 6} -32 6 -48`}
            fill="none"
            stroke="#cbd5e1"
            strokeWidth="3.5"
            opacity="0.6"
            strokeLinecap="round"
          />
        </g>
      </g>
    );
  }

  if (env === 'office') {
    return (
      <g>
        <rect width="1600" height="900" fill="#2b343d" />
        {/* Panoramic city skyline window */}
        <rect x="95" y="75" width="760" height="480" fill="#1d2b3a" stroke={ink} strokeWidth={sw} />
        <rect x="160" y="250" width="110" height="305" fill="#2c3e50" />
        <rect x="310" y="180" width="145" height="375" fill="#34495e" />
        <rect x="510" y="220" width="130" height="335" fill="#283747" />
        <line x1="475" y1="75" x2="475" y2="555" stroke={ink} strokeWidth={swThin} />
        {/* Presentation analytics screen on right */}
        <rect x="960" y="115" width="510" height="310" rx="12" fill="#f1f5f9" stroke={ink} strokeWidth={sw} />
        <rect x="1020" y="295" width="56" height="85" fill="#64748b" />
        <rect x="1110" y="245" width="56" height="135" fill="#3b82f6" />
        <rect x="1200" y="195" width="56" height="185" fill={accent} />
        <rect x="1290" y="160" width="56" height="220" fill="#10b981" />
        <rect x="0" y="745" width="1600" height="155" fill="#20272e" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'classroom') {
    return (
      <g>
        <rect width="1600" height="900" fill="#353d3c" />
        {/* Chalkboard */}
        <rect x="130" y="95" width="840" height="450" rx="8" fill="#1e352f" stroke="#5c4433" strokeWidth="16" />
        <line x1="210" y1="210" x2="540" y2="210" stroke="#cbd5e1" strokeWidth="6" opacity="0.55" strokeLinecap="round" />
        <line x1="210" y1="280" x2="460" y2="280" stroke="#cbd5e1" strokeWidth="6" opacity="0.4" strokeLinecap="round" />
        {/* Tall bookshelf */}
        <rect x="1080" y="95" width="390" height="670" fill="#46362b" stroke={ink} strokeWidth={sw} />
        {[240, 400, 560].map((sy) => (
          <line key={sy} x1="1080" y1={sy} x2="1470" y2={sy} stroke={ink} strokeWidth="8" />
        ))}
        <line x1="0" y1="765" x2="1600" y2="765" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'street_night') {
    return (
      <g>
        <rect width="1600" height="900" fill="#161d24" />
        {/* City buildings silhouette */}
        <rect x={70 - drift * 0.3} y="230" width="220" height="530" fill="#232e38" stroke={ink} strokeWidth={swThin} />
        <rect x={310 - drift * 0.3} y="145" width="270" height="615" fill="#2b3844" stroke={ink} strokeWidth={swThin} />
        <rect x={950 - drift * 0.3} y="175" width="290" height="585" fill="#26323d" stroke={ink} strokeWidth={swThin} />
        <rect x={1270 - drift * 0.3} y="250" width="260" height="510" fill="#202a33" stroke={ink} strokeWidth={swThin} />
        {/* Streetlamp & warm golden cone */}
        <path d="M1180 760 V210 Q1180 150 1110 150" fill="none" stroke={ink} strokeWidth="12" />
        <ellipse cx="1098" cy="156" rx="28" ry="12" fill="#fde68a" stroke={ink} strokeWidth="5" />
        <polygon points="1075,164 1122,164 1340,760 860,760" fill="#fbbf24" opacity="0.11" />
        <rect x="0" y="760" width="1600" height="140" fill="#11161b" stroke={ink} strokeWidth={sw} />
        {hasRain && <RainOverlay t={sec} intensity={22} opacity={0.42} />}
      </g>
    );
  }

  if (env === 'ocean_deck') {
    const waveShift = Math.sin(sec * 2.2) * 18;
    return (
      <g>
        <rect width="1600" height="900" fill="#11212e" />
        <circle cx="1220" cy="190" r="68" fill="#cbd5e1" opacity="0.22" />
        <path
          d={`M-60 610 Q${360 + waveShift} 570 800 610 T1660 610 V900 H-60 Z`}
          fill="#1b3548"
          stroke={ink}
          strokeWidth={swThin}
        />
        <path
          d={`M-60 695 Q${420 - waveShift} 655 840 695 T1660 695 V900 H-60 Z`}
          fill="#24465e"
          stroke={ink}
          strokeWidth={sw}
        />
        {/* Ship deck railing */}
        <line x1="0" y1="650" x2="1600" y2="650" stroke={ink} strokeWidth="10" />
        {[200, 500, 1100, 1400].map((rx) => (
          <line key={rx} x1={rx} y1="650" x2={rx} y2="900" stroke={ink} strokeWidth="10" />
        ))}
      </g>
    );
  }

  if (env === 'snow_mountain') {
    return (
      <g>
        <rect width="1600" height="900" fill="url(#bz-sky-cold)" />
        <path
          d={`M-40 620 L${220 - drift * 0.4} 420 L${540 - drift * 0.4} 570 L${940 - drift * 0.4} 380 L${1320 - drift * 0.4} 550 L1660 440 V900 H-40 Z`}
          fill="#636e73"
          stroke={ink}
          strokeWidth={swThin}
        />
        <path
          d={`M-40 700 Q${400 - drift} 640 ${820 - drift} 690 T1660 680 V900 H-40 Z`}
          fill="#aeb8ba"
          stroke={ink}
          strokeWidth={sw}
        />
        {Array.from({ length: 28 }, (_, i) => {
          const sx = ((i * 73 + sec * (90 + (i % 4) * 24)) % 1680) - 40;
          const sy = ((i * 59 + sec * (120 + (i % 3) * 35)) % 940) - 20;
          return <circle key={i} cx={sx} cy={sy} r={3 + (i % 3) * 1.5} fill="#eef3f5" opacity={0.65} />;
        })}
      </g>
    );
  }

  if (env === 'forest_mist') {
    return (
      <g>
        <rect width="1600" height="900" fill="#23302e" />
        {[140, 390, 1180, 1440].map((tx, idx) => (
          <g key={idx} transform={`translate(${tx - drift * 0.3} 0)`}>
            <rect x="-26" y="420" width="52" height="360" fill="#3a332e" stroke={ink} strokeWidth={swThin} />
            <ellipse cx="0" cy="360" rx="135" ry="160" fill="#324740" stroke={ink} strokeWidth={sw} />
          </g>
        ))}
        <rect x="0" y="640" width="1600" height="130" fill="#94a3b8" opacity="0.11" />
        <rect x="0" y="765" width="1600" height="135" fill="#1e2926" stroke={ink} strokeWidth={sw} />
      </g>
    );
  }

  if (env === 'strategy_map') {
    return (
      <g>
        <rect width="1600" height="900" fill="#464d4b" />
        <rect x="90" y="70" width="1420" height="760" rx="12" fill="#8b8779" stroke={ink} strokeWidth={sw} />
        <path
          d="M190 260 Q320 200 480 250 T780 230 T1090 290 T1370 250 L1420 560 Q1180 650 920 580 T460 630 L210 540 Z"
          fill="#a49f8e"
          stroke={ink}
          strokeWidth={swThin}
        />
        <path d="M260 440 Q620 350 960 410 T1320 350" fill="none" stroke={accent} strokeWidth="8" strokeDasharray="18 12" />
        <circle cx="420" cy="410" r="14" fill={accent} stroke={ink} strokeWidth="5" />
        <circle cx="1180" cy="370" r="16" fill={accent} stroke={ink} strokeWidth="5" />
      </g>
    );
  }

  // Default adaptable living/story room parameterized by StyleDNA bg_color
  return (
    <g>
      <rect width="1600" height="900" fill={baseBg === '#081B29' ? '#444e52' : baseBg} />
      <rect x="85" y="40" width="660" height="730" fill="#8a9496" opacity="0.72" stroke={ink} strokeWidth={sw} />
      <line x1="415" y1="40" x2="415" y2="770" stroke={ink} strokeWidth={sw} />
      <line x1="85" y1="430" x2="745" y2="430" stroke={ink} strokeWidth={swThin} />
      <rect x="1080" y="70" width="190" height="250" fill="#6f787a" opacity="0.75" stroke={ink} strokeWidth={swThin} />
      <rect x="1320" y="95" width="170" height="210" fill="#636c6e" opacity="0.75" stroke={ink} strokeWidth={swThin} />
      <rect x="1140" y="610" width="470" height="290" fill="#282f32" stroke={ink} strokeWidth={sw} />
      <line x1="0" y1="770" x2="1600" y2="770" stroke={ink} strokeWidth={sw} />
      {hasRain && <RainOverlay t={sec} intensity={16} opacity={0.32} />}
    </g>
  );
};
