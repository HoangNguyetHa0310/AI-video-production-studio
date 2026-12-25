import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { resolveActiveCharacters, resolveSecondaryCharacter } from '../characterCast';
import { lineAt } from '../lineTiming';
import type { CharacterProfile, CompositionStyle, LineBeat, ShotProps } from '../types';
import { clamp } from './LineActor';
import { detectStageEnvironment, ParametricBackdrop2D, type StageEnvironment } from './ParametricBackdrop2D';

const FONT = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';

type BouzuuEmotion = 'neutral' | 'worried' | 'determined' | 'happy' | 'terrified' | 'shocked';
type BouzuuPose =
  | 'stand'
  | 'walk'
  | 'run'
  | 'sit_desk'
  | 'lie_bed'
  | 'phone_ear'
  | 'phone_hand'
  | 'hold_document'
  | 'point_explain'
  | 'cover_mouth'
  | 'look_back'
  | 'wave';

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

function detectEmotion(blob: string, fallback?: LineBeat['emotion']): BouzuuEmotion {
  if (/tái đi|run rẩy|bịt.*miệng|lùi lại|đập dồn dập|bàn tay trắng|khẽ cười|kinh dị|hoảng|sợ hãi|terrified/.test(blob)) {
    return 'terrified';
  }
  if (/hé mở|chợt nhận ra|sốc|giật mình|bất ngờ|bại lộ|shock/.test(blob)) return 'shocked';
  if (/lo lắng|nặng trĩu|thảm họa|lạnh|buồn|căng thẳng|worried/.test(blob)) return 'worried';
  if (/tuyên bố|quyết|chiến|cãi|tranh luận|kiểm tra|điều tra|determined/.test(blob)) return 'determined';
  if (/mỉm cười|vui vẻ|hạnh phúc|thành công|happy|smile/.test(blob)) return 'happy';
  if (fallback === 'happy' || fallback === 'worried' || fallback === 'determined') return fallback;
  return 'neutral';
}

function detectPose(
  env: StageEnvironment,
  visualBlob: string,
  textBlob: string,
  action: LineBeat['action'],
): BouzuuPose {
  if (/bịt.*miệng|lùi lại/.test(textBlob)) return 'cover_mouth';
  if (/nằm trên giường|nằm ngủ|lying on.*bed/.test(visualBlob)) return 'lie_bed';
  if (env === 'phone_listen') return 'phone_ear';
  if (env === 'phone_ring' || (/điện thoại/.test(visualBlob) && env === 'rain_room')) {
    return 'phone_hand';
  }
  if (env === 'closet_ajar') return 'look_back';
  if (/hồ sơ|tài liệu|cuốn sách|tờ giấy|bệnh án|mẫu vật|document|folder|file|book/.test(textBlob)) {
    return 'hold_document';
  }
  if (/ngồi|bàn góc|bàn họp|ngồi đối diện|sat|sitting/.test(visualBlob) || env === 'cafe_diner') {
    return 'sit_desk';
  }
  if (action === 'run' || /vội vã|lao đi|chạy/.test(visualBlob)) return 'run';
  if (action === 'walk' || /bước vào|tiến vào|đi dọc/.test(visualBlob)) return 'walk';
  if (action === 'wave') return 'wave';
  if (action === 'point' || /giải thích|chỉ vào|trình bày/.test(visualBlob)) return 'point_explain';
  if (/điện thoại/.test(visualBlob)) return 'phone_hand';
  return 'stand';
}

const HairBackLayer: React.FC<{
  style: CharacterProfile['hair_style'];
  color: string;
  ink: string;
  sw: number;
  facingBack: boolean;
}> = ({ style, color, ink, sw, facingBack }) => {
  if (facingBack) return null;
  if (style === 'long_straight') {
    return (
      <path
        d="M-98 -102 Q-116 14 -92 146 L92 146 Q116 14 98 -102 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'long_wavy') {
    return (
      <path
        d="M-98 -98 Q-122 -24 -100 32 Q-124 88 -94 148 L94 148 Q124 88 100 32 Q122 -24 98 -98 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'bob') {
    return (
      <path
        d="M-96 -96 Q-112 -18 -96 42 Q-68 58 -52 44 L52 44 Q68 58 96 42 Q112 -18 96 -96 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'ponytail') {
    return (
      <path
        d="M66 -126 Q138 -110 132 -16 Q128 54 102 104 Q78 58 84 -18 Q84 -78 46 -104 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'bun') {
    return <circle cx="0" cy="-168" r="38" fill={color} stroke={ink} strokeWidth={sw} />;
  }
  return null;
};

const HairFrontLayer: React.FC<{
  style: CharacterProfile['hair_style'];
  color: string;
  ink: string;
  sw: number;
}> = ({ style, color, ink, sw }) => {
  if (style === 'bald') {
    return <path d="M-36 -60 Q-10 -76 22 -64" fill="none" stroke="#ffffff" strokeWidth="6" opacity="0.55" strokeLinecap="round" />;
  }
  if (style === 'long_straight' || style === 'long_wavy') {
    return (
      <path
        d="M-92 -18 Q-88 -94 0 -94 Q88 -94 92 -18 Q62 -46 28 -28 Q-8 -60 -52 -24 Q-72 -36 -92 -18 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'bob') {
    return (
      <path
        d="M-92 -14 Q-84 -92 0 -92 Q84 -92 92 -14 Q62 -32 32 -32 L-32 -32 Q-62 -32 -92 -14 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'ponytail' || style === 'bun') {
    return (
      <path
        d="M-88 -24 Q-80 -92 0 -92 Q80 -92 88 -24 Q42 -50 0 -42 Q-42 -50 -88 -24 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'side_part') {
    return (
      <path
        d="M-88 -26 Q-80 -94 -8 -94 Q78 -94 88 -26 Q56 -48 18 -34 L-26 -58 Q-58 -46 -88 -26 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  if (style === 'short_spiky') {
    return (
      <path
        d="M-86 -26 L-74 -84 L-44 -70 L-22 -106 L8 -78 L38 -104 L62 -72 L86 -26 Q50 -46 0 -40 Q-50 -46 -86 -26 Z"
        fill={color}
        stroke={ink}
        strokeWidth={sw}
        strokeLinejoin="round"
      />
    );
  }
  return (
    <path
      d="M-86 -28 Q-76 -92 0 -92 Q76 -92 86 -28 Q54 -46 24 -34 Q0 -50 -26 -34 Q-54 -46 -86 -28 Z"
      fill={color}
      stroke={ink}
      strokeWidth={sw}
      strokeLinejoin="round"
    />
  );
};

interface ActorProps {
  character: CharacterProfile;
  styleDna?: CompositionStyle['style_dna'];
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

const ParametricCharacterRig: React.FC<ActorProps> = ({
  character,
  styleDna,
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
  const ink = styleDna?.ink_color || '#111416';
  const sw = styleDna?.stroke_width ?? 8.5;
  const headScale = styleDna?.character_head_scale ?? 1.0;

  const moving = pose === 'walk' || pose === 'run';
  const speed = pose === 'run' ? 12 : 8;
  const isFemale = character.gender === 'female';
  const isMale = character.gender === 'male';
  const shirtColor = character.shirt_color || '#4d6578';
  const hairColor = character.hair_color || '#23282d';
  const accentColor = character.accent_color || '#cbd5e1';
  const accessory = character.accessory || 'none';

  const tremble = emotion === 'terrified' ? Math.sin(t * 42) * 2.2 : 0;
  const bob = moving ? Math.abs(Math.sin(t * speed)) * (pose === 'run' ? -18 : -12) : Math.sin(t * 2.6) * 4;
  const headTilt = pose === 'look_back' ? -12 : pose === 'run' ? 8 : Math.sin(t * 2.1) * 2.2;
  const blink = Math.abs(((t + 0.6) % 3.4) - 1.7) < 0.08 ? 0.12 : 1;
  const mouthOpen = talking ? Math.abs(Math.sin(t * 14)) * 8 : 0;
  const sx = flipX ? -scale : scale;

  const torsoPath = isFemale
    ? 'M-58 58 Q-56 20 0 20 Q56 20 58 58 L74 265 H-74 Z'
    : 'M-70 54 Q-70 16 0 16 Q70 16 70 54 L80 265 H-80 Z';

  if (pose === 'lie_bed') {
    return (
      <g transform={`translate(${x} ${y + 95}) scale(${sx} ${scale})`}>
        {/* Bed frame & pillow (sized to fit both 16:9 and 9:16 portrait safe zone cleanly) */}
        <rect x="-210" y="36" width="420" height="150" rx="14" fill="#2c353d" stroke={ink} strokeWidth={sw} />
        <rect x="-194" y="-12" width="132" height="62" rx="22" fill="#dce3e8" stroke={ink} strokeWidth={sw * 0.85} />
        {/* Character head resting on pillow */}
        <g transform={`translate(-118 -10) scale(${headScale * 0.86}) rotate(-14)`}>
          <HairBackLayer style={character.hair_style} color={hairColor} ink={ink} sw={sw} facingBack={false} />
          <ellipse cx="0" cy="0" rx="92" ry="86" fill="url(#bz-head-grad)" stroke={ink} strokeWidth={sw} />
          <HairFrontLayer style={character.hair_style} color={hairColor} ink={ink} sw={sw * 0.92} />
          <ellipse cx="-26" cy="-2" rx="8" ry={10 * blink} fill={ink} />
          <ellipse cx="32" cy="-2" rx="8" ry={10 * blink} fill={ink} />
          <path d="M-2 4 L-7 24 L6 24" fill="none" stroke={ink} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M-14 44 L14 44" stroke={ink} strokeWidth="6" strokeLinecap="round" />
        </g>
        {/* Blanket covering torso */}
        <path d="M-58 22 Q70 -10 196 32 L202 176 H-72 Z" fill={shirtColor} stroke={ink} strokeWidth={sw} strokeLinejoin="round" />
        {/* Arm holding glowing smartphone above blanket */}
        <path d="M-26 48 L22 -36" stroke={ink} strokeWidth="13" strokeLinecap="round" />
        <g transform="translate(28 -54) rotate(-22)">
          <rect x="-16" y="-30" width="32" height="58" rx="6" fill="#0f172a" stroke={ink} strokeWidth="5" />
          <rect x="-11" y="-22" width="22" height="42" rx="3" fill="#60a5fa" opacity="0.92" />
          <circle cx="0" cy="0" r="46" fill="#60a5fa" opacity="0.16" />
        </g>
      </g>
    );
  }

  return (
    <g transform={`translate(${x + tremble} ${y + bob}) scale(${sx} ${scale})`}>
      {moving && (
        <g stroke={ink} strokeWidth={sw * 1.6} strokeLinecap="round">
          <path d={`M-28 240 L${-28 + Math.sin(t * speed) * (pose === 'run' ? 48 : 34)} 335`} />
          <path d={`M28 240 L${28 - Math.sin(t * speed) * (pose === 'run' ? 48 : 34)} 335`} />
        </g>
      )}

      {accessory === 'raincoat' && (
        <ellipse cx="0" cy="-80" rx={124 * headScale} ry={112 * headScale} fill={shirtColor} stroke={ink} strokeWidth={sw} />
      )}

      <g transform={`scale(${headScale})`}>
        <HairBackLayer style={character.hair_style} color={hairColor} ink={ink} sw={sw} facingBack={facingBack} />
      </g>

      <path d={torsoPath} fill={shirtColor} stroke={ink} strokeWidth={sw} strokeLinejoin="round" />

      {!facingBack && accessory === 'raincoat' && (
        <g>
          <line x1="0" y1="22" x2="0" y2="262" stroke={ink} strokeWidth="6" />
          <circle cx="16" cy="70" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />
          <circle cx="16" cy="122" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />
          <circle cx="16" cy="174" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />
          <circle cx="16" cy="226" r="6.5" fill="#182026" stroke={ink} strokeWidth="2.5" />
        </g>
      )}

      {!facingBack && accessory !== 'raincoat' && (
        isFemale ? (
          <path d="M-28 22 Q0 58 28 22" fill={accentColor} stroke={ink} strokeWidth={sw * 0.7} strokeLinejoin="round" />
        ) : (
          <g>
            <path d="M-32 18 L0 48 L32 18" fill={accentColor} stroke={ink} strokeWidth={sw * 0.7} strokeLinejoin="round" />
            {accessory === 'tie' && (
              <path d="M-9 44 L9 44 L13 134 L0 154 L-13 134 Z" fill="#8f2d2d" stroke={ink} strokeWidth="5" strokeLinejoin="round" />
            )}
          </g>
        )
      )}

      {accessory === 'scarf' && (
        <g>
          <path d="M-56 18 Q0 42 56 18 L52 52 Q0 72 -52 52 Z" fill={accentColor} stroke={ink} strokeWidth="6" />
          <path d="M18 46 L46 44 L54 136 L22 142 Z" fill={accentColor} stroke={ink} strokeWidth="6" strokeLinejoin="round" />
        </g>
      )}

      {/* Parametric Head Group */}
      <g transform={`translate(0 -76) scale(${headScale}) rotate(${headTilt})`}>
        <ellipse cx="0" cy="0" rx="92" ry="86" fill="url(#bz-head-grad)" stroke={ink} strokeWidth={sw} />
        {facingBack ? (
          <path
            d="M-94 -10 Q-102 -88 -25 -96 Q15 -104 64 -86 Q104 -68 94 -6 Q78 24 44 12 Q8 28 -36 16 Q-76 26 -94 -10 Z"
            fill={hairColor}
            stroke={ink}
            strokeWidth={sw}
            strokeLinejoin="round"
          />
        ) : (
          <>
            <HairFrontLayer style={character.hair_style} color={hairColor} ink={ink} sw={sw * 0.92} />

            {accessory === 'earrings' && (
              <g fill={accentColor} stroke={ink} strokeWidth="4">
                <circle cx="-90" cy="20" r="8" />
                <circle cx="90" cy="20" r="8" />
              </g>
            )}

            {accessory === 'bicorne' && (
              <path
                d="M-118 -46 Q-55 -138 0 -132 Q55 -138 118 -46 Q52 -66 0 -64 Q-52 -66 -118 -46 Z"
                fill="#222831"
                stroke={ink}
                strokeWidth={sw}
                strokeLinejoin="round"
              />
            )}
            {accessory === 'hat' && (
              <g>
                <ellipse cx="0" cy="-64" rx="112" ry="18" fill="#252c33" stroke={ink} strokeWidth="7" />
                <path d="M-74 -66 Q-68 -134 0 -134 Q68 -134 74 -66 Z" fill="#2f3840" stroke={ink} strokeWidth="7" />
              </g>
            )}

            {(emotion === 'worried' || emotion === 'terrified') && (
              <>
                <ellipse cx="-34" cy="6" rx="20" ry="13" fill="#7c878c" opacity="0.55" />
                <ellipse cx="32" cy="6" rx="20" ry="13" fill="#7c878c" opacity="0.55" />
              </>
            )}

            {emotion === 'terrified' || emotion === 'shocked' ? (
              <>
                <circle cx="-34" cy="-4" r="17" fill="#ffffff" stroke={ink} strokeWidth="5.5" />
                <circle cx="32" cy="-4" r="17" fill="#ffffff" stroke={ink} strokeWidth="5.5" />
                <circle cx={pose === 'look_back' ? -28 : -34} cy="-4" r="5" fill={ink} />
                <circle cx={pose === 'look_back' ? 38 : 32} cy="-4" r="5" fill={ink} />
              </>
            ) : (
              <>
                <g transform={`translate(-34 -4) scale(1 ${blink})`}>
                  <ellipse rx="8.5" ry="11.5" fill={ink} />
                  {isFemale && <path d="M-9 -8 L-17 -14 M-5 -11 L-12 -18" stroke={ink} strokeWidth="3.8" strokeLinecap="round" />}
                </g>
                <g transform={`translate(32 -4) scale(1 ${blink})`}>
                  <ellipse rx="8.5" ry="11.5" fill={ink} />
                  {isFemale && <path d="M9 -8 L17 -14 M5 -11 L12 -18" stroke={ink} strokeWidth="3.8" strokeLinecap="round" />}
                </g>
              </>
            )}

            {accessory === 'glasses' && (
              <g fill="rgba(186, 230, 253, 0.22)" stroke={ink} strokeWidth="5.5">
                <rect x="-60" y="-24" width="48" height="36" rx="10" />
                <rect x="10" y="-24" width="48" height="36" rx="10" />
                <line x1="-12" y1="-6" x2="10" y2="-6" />
              </g>
            )}

            {(() => {
              const browW = isMale ? 8 : 5.5;
              if (emotion === 'determined') {
                return <path d="M-54 -28 L-16 -18 M52 -28 L14 -18" stroke={ink} strokeWidth={browW} strokeLinecap="round" />;
              }
              if (emotion === 'terrified' || emotion === 'worried') {
                return <path d="M-56 -16 Q-34 -34 -14 -24 M14 -24 Q34 -34 56 -16" fill="none" stroke={ink} strokeWidth={browW} strokeLinecap="round" />;
              }
              return <path d="M-52 -26 Q-34 -34 -18 -26 M16 -26 Q34 -34 50 -26" fill="none" stroke={ink} strokeWidth={browW} strokeLinecap="round" />;
            })()}

            {emotion === 'terrified' && (
              <path d="M62 -36 Q72 -18 62 -10 Q52 -18 62 -36 Z" fill="#93c5fd" stroke={ink} strokeWidth="3.5" />
            )}

            <path d="M-2 2 L-8 24 L6 24" fill="none" stroke={ink} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />

            {emotion === 'terrified' ? (
              <path d="M-20 48 Q-10 38 0 48 Q10 38 20 48" fill="none" stroke={ink} strokeWidth="6.5" strokeLinecap="round" />
            ) : emotion === 'shocked' ? (
              <ellipse cx="0" cy="48" rx="13" ry="16" fill={ink} />
            ) : mouthOpen > 2 ? (
              <ellipse cx="0" cy="46" rx="14" ry={mouthOpen} fill={ink} />
            ) : emotion === 'happy' ? (
              <path d="M-20 42 Q0 58 20 42" fill="none" stroke={ink} strokeWidth="6.5" strokeLinecap="round" />
            ) : (
              <path d="M-16 46 L16 44" stroke={ink} strokeWidth="6.5" strokeLinecap="round" />
            )}
          </>
        )}
      </g>

      {/* 12 Mechanical Arm & Prop Poses */}
      {pose === 'phone_ear' ? (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-110 218" />
          <path d="M62 72 L134 38 L104 -56" />
          <g transform="translate(102 -64) rotate(-14)">
            <rect x="-15" y="-32" width="30" height="58" rx="6" fill="#1e293b" stroke={ink} strokeWidth="5" />
            <rect x="-10" y="-24" width="20" height="40" rx="3" fill="#60a5fa" stroke="none" opacity="0.85" />
          </g>
        </g>
      ) : pose === 'phone_hand' ? (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-105 210" />
          <path d="M62 72 L135 128 L168 42" />
          <g transform={`translate(${174 + Math.sin(t * 24) * 2} 24) rotate(8)`}>
            <rect x="-24" y="-44" width="48" height="86" rx="8" fill="#0f172a" stroke={ink} strokeWidth="6" />
            <rect x="-18" y="-34" width="36" height="64" rx="4" fill="#38bdf8" stroke="none" opacity="0.92" />
            <circle cx="0" cy="-6" r="9" fill="#22c55e" stroke="none" />
          </g>
        </g>
      ) : pose === 'hold_document' ? (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-102 155 L-38 142" />
          <path d="M62 72 L122 146 L72 132" />
          {/* Folder / document prop */}
          <g transform="translate(24 128) rotate(-6)">
            <rect x="-54" y="-42" width="108" height="84" rx="6" fill="#f1e9d2" stroke={ink} strokeWidth="6" />
            <line x1="-34" y1="-16" x2="34" y2="-16" stroke="#475569" strokeWidth="5" />
            <line x1="-34" y1="6" x2="22" y2="6" stroke="#475569" strokeWidth="5" />
          </g>
        </g>
      ) : pose === 'point_explain' ? (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-112 215" />
          <path d={`M62 72 L136 92 L${184 + Math.sin(t * 4) * 8} 22`} />
        </g>
      ) : pose === 'wave' ? (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-112 215" />
          <path d={`M62 72 L136 18 L${152 + Math.sin(t * 9) * 22} -64`} />
        </g>
      ) : pose === 'sit_desk' ? (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-105 168 L-36 178" />
          <path d="M62 72 L108 168 L42 178" />
        </g>
      ) : pose === 'cover_mouth' ? (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round" strokeLinejoin="round" fill="none">
          <path d="M-62 72 L-102 10 L-16 -24" />
          <path d="M62 72 L102 10 L16 -24" />
        </g>
      ) : (
        <g stroke={ink} strokeWidth="13" strokeLinecap="round">
          <path d={`M-62 72 L${facingBack ? -125 : -118} ${225 + (moving ? Math.sin(t * speed) * 32 : Math.sin(t * 3) * 8)}`} />
          <path d={`M62 72 L${facingBack ? 125 : 118} ${225 - (moving ? Math.sin(t * speed) * 32 : Math.sin(t * 3) * 8)}`} />
        </g>
      )}
    </g>
  );
};

export const BouzuuComicShot: React.FC<{
  shot: ShotProps;
  characters?: CharacterProfile[];
  style?: CompositionStyle | null;
}> = ({ shot, characters, style }) => {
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

  const dna = style?.style_dna;
  const ink = dna?.ink_color || '#111416';
  const faceFill = dna?.face_fill || '#ECEFED';
  const vignetteStrength = dna?.vignette_strength ?? 0.68;

  const visualBlob = (shot.visual_description_vi || '').toLowerCase();
  const textBlob = `${visualBlob} ${shot.narration_en || ''} ${beat.headline || ''}`.toLowerCase();
  const safeOverride = (shot.scene_content?.labels || []).includes('safe_stage');

  const env = detectStageEnvironment(visualBlob, textBlob, beat.world, safeOverride);
  const emotion = detectEmotion(textBlob, beat.emotion);

  const activeChars = resolveActiveCharacters(characters, shot, beat);
  const primaryChar = activeChars[0];
  const secondaryChar = activeChars[1] ?? resolveSecondaryCharacter(characters, primaryChar);

  const pose = detectPose(env, visualBlob, textBlob, beat.action);
  const portrait = height > width;
  const closeUp = env === 'phone_listen' || env === 'hand_shoulder' || /cận cảnh/.test(visualBlob);
  const zoom = (closeUp ? 1.12 : 1.0) + p * 0.055;
  const layout = beat.layout || 'minimal_stage';
  const headline = (beat.headline || '').trim();
  const walkShift = (pose === 'walk' || pose === 'run') ? (p - 0.5) * (portrait ? 75 : 190) : 0;

  const outsideSeparation = /ngoài\s+(?:cửa|hành\s+lang)|outside\s+the\s+door/.test(visualBlob);
  const showTwoCharacters =
    env !== 'peephole' &&
    env !== 'door_knock' &&
    env !== 'closet_ajar' &&
    env !== 'hand_shoulder' &&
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
          <stop offset="72%" stopColor={faceFill} />
          <stop offset="100%" stopColor="#b9c0c2" />
        </radialGradient>
        <radialGradient id="bz-vignette" cx="50%" cy="50%" r="68%">
          <stop offset="52%" stopColor="rgba(0,0,0,0)" />
          <stop offset="100%" stopColor={`rgba(3,6,9,${vignetteStrength})`} />
        </radialGradient>
      </defs>

      <g transform={`translate(800 450) scale(${zoom}) translate(-800 -450)`}>
        <ParametricBackdrop2D
          env={env}
          style={style}
          t={t}
          p={p}
          sec={sec}
          durationSec={shot.duration_sec}
          textBlob={textBlob}
          peepholeChar={activeChars[1] ?? secondaryChar}
          assetRelPath={shot.asset_rel_path}
        />

        {env !== 'peephole' && env !== 'door_knock' && (
          showTwoCharacters ? (
            <g>
              <ParametricCharacterRig
                character={primaryChar}
                styleDna={dna}
                x={portrait ? 695 : 570}
                y={portrait ? 560 : 555}
                scale={portrait ? 0.78 : 1.06}
                t={t}
                emotion={emotion}
                pose={pose}
                talking
              />
              <ParametricCharacterRig
                character={secondaryChar}
                styleDna={dna}
                x={portrait ? 915 : 1030}
                y={portrait ? 565 : 560}
                scale={portrait ? 0.78 : 1.06}
                flipX
                t={t + 0.4}
                emotion={emotion === 'terrified' ? 'neutral' : emotion}
                pose={pose === 'sit_desk' ? 'sit_desk' : 'stand'}
                talking={false}
              />
            </g>
          ) : (
            <ParametricCharacterRig
              character={primaryChar}
              styleDna={dna}
              x={(portrait ? 800 : (env === 'closet_ajar' ? 620 : 800)) + walkShift}
              y={portrait ? 565 : 560}
              scale={portrait ? 0.96 : 1.18}
              t={t}
              emotion={emotion}
              pose={pose}
              talking={env !== 'hand_shoulder'}
            />
          )
        )}

        {env === 'hand_shoulder' && (
          <g
            transform={`translate(${(portrait ? 865 : 885) + (1 - clamp(p * 1.8)) * 90} ${portrait ? 585 : 580})`}
            opacity={clamp(p * 2.4)}
          >
            <path
              d="M110 20 L30 12 Q0 8 -14 26 Q-20 38 -4 44 L22 38 Q-12 52 -4 62 Q4 70 28 56 Q2 72 12 80 Q24 84 44 68 L115 62 Z"
              fill="#e2e8f0"
              stroke={ink}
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
                stroke={ink}
                strokeWidth={portrait ? '5.5' : '7'}
              />
              {cardLines.map((line, i) => (
                <text
                  key={i}
                  x={800}
                  y={cardY + (portrait ? 44 : 52) + i * lineH}
                  textAnchor="middle"
                  fill={ink}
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
