import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import { lineAt } from '../lineTiming';
import type { LineBeat, ShotProps } from '../types';
import { clamp } from './LineActor';

const INK = '#111416';
const PAPER = '#f2f4f3';
const ACCENT = '#c93b2b';
const FONT = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';

const SHIRT_COLORS = ['#7c6e4b', '#4d6578', '#5e4949', '#526356', '#464d56'];
const HAIR_COLORS = ['#4b392c', '#2c3338', '#3e3a37', '#5a4636'];

function hashStr(s: string): number {
  let h = 0;
  for (let i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
  return Math.abs(h);
}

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

const BouzuuBackdrop: React.FC<{ world: LineBeat['world']; t: number; p: number }> = ({ world, t, p }) => {
  const drift = p * 26;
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
  if (world === 'sea' || world === 'deep') {
    return (
      <g>
        <rect width="1600" height="900" fill="url(#bz-sky-dark)" />
        <path d="M-40 540 H1640 V900 H-40 Z" fill="#2e3d45" stroke={INK} strokeWidth="7" />
        {[0, 1, 2].map((row) => (
          <path
            key={row}
            d={`M-80 ${580 + row * 95} Q${240 + Math.sin(t * 2 + row) * 35} ${545 + row * 95} 560 ${580 + row * 95} T1200 ${580 + row * 95} T1700 ${580 + row * 95}`}
            fill="none" stroke={INK} strokeWidth="6" opacity={0.75}
          />
        ))}
      </g>
    );
  }
  if (world === 'city') {
    return (
      <g>
        <rect width="1600" height="900" fill="url(#bz-sky-cold)" />
        {[
          [60, 220, 210, 520], [290, 300, 190, 440], [510, 180, 240, 560],
          [820, 260, 220, 480], [1080, 200, 210, 540], [1320, 290, 220, 450],
        ].map(([x, y, w, h], i) => (
          <g key={i} transform={`translate(${-drift * 0.5} 0)`}>
            <rect x={x} y={y} width={w} height={h} fill={i % 2 ? '#596368' : '#4a5358'} stroke={INK} strokeWidth="7" />
            <rect x={x + 28} y={y + 42} width={w - 56} height={36} fill="#79858a" stroke={INK} strokeWidth="4" />
            <rect x={x + 28} y={y + 108} width={w - 56} height={36} fill="#79858a" stroke={INK} strokeWidth="4" />
          </g>
        ))}
        <rect x="-20" y="720" width="1640" height="200" fill="#3a4145" stroke={INK} strokeWidth="8" />
      </g>
    );
  }
  // Default Bouzuu indoor/story room backdrop (matching the template video!)
  return (
    <g>
      <rect width="1600" height="900" fill="#4f595c" />
      {/* Glass doorway & exterior daylight on left */}
      <rect x="85" y="40" width="660" height="730" fill="#9ea8a9" stroke={INK} strokeWidth="9" />
      <line x1="415" y1="40" x2="415" y2="770" stroke={INK} strokeWidth="9" />
      <line x1="85" y1="430" x2="745" y2="430" stroke={INK} strokeWidth="7" />
      {/* Subtle exterior silhouette trees/building */}
      <rect x="130" y="120" width="220" height="310" fill="#7c8789" stroke={INK} strokeWidth="4" opacity="0.7" />
      <circle cx="240" cy="180" r="76" fill="#636e70" stroke={INK} strokeWidth="4" opacity="0.65" />
      {/* Framed wall posters on right */}
      <rect x="1080" y="70" width="190" height="250" fill="#7c8587" stroke={INK} strokeWidth="7" />
      <path d="M1115 260 L1160 150 L1205 215 L1235 170 L1255 260 Z" fill="#4e575a" stroke={INK} strokeWidth="4" />
      <rect x="1320" y="95" width="170" height="210" fill="#6f787a" stroke={INK} strokeWidth="7" />
      {/* Desk/counter on bottom right */}
      <rect x="1140" y="610" width="470" height="290" fill="#2c3336" stroke={INK} strokeWidth="8" />
      <rect x="1125" y="595" width="490" height="30" fill="#3b4347" stroke={INK} strokeWidth="7" />
      {/* Floor line */}
      <line x1="0" y1="770" x2="1600" y2="770" stroke={INK} strokeWidth="8" />
    </g>
  );
};

interface ActorProps {
  x: number;
  y: number;
  scale?: number;
  t: number;
  emotion?: LineBeat['emotion'];
  action?: LineBeat['action'];
  shirtColor: string;
  hairColor: string;
  facingBack?: boolean;
  hat?: 'none' | 'bicorne' | 'crown';
  talking?: boolean;
}

const BouzuuActor: React.FC<ActorProps> = ({
  x,
  y,
  scale = 1,
  t,
  emotion = 'neutral',
  action = 'wonder',
  shirtColor,
  hairColor,
  facingBack = false,
  hat = 'none',
  talking = false,
}) => {
  const bob = Math.sin(t * (action === 'walk' || action === 'run' ? 8 : 2.6)) * (action === 'run' ? 10 : 4);
  const headTilt = Math.sin(t * 2.1) * 2.2;
  const blink = Math.abs(((t + 0.6) % 3.4) - 1.7) < 0.08 ? 0.12 : 1;
  const mouthOpen = talking ? Math.abs(Math.sin(t * 14)) * 9 : 0;
  const armWave = action === 'wave' ? -55 + Math.sin(t * 10) * 22 : action === 'point' ? -45 : action === 'celebrate' ? -130 : 22 + Math.sin(t * 2.4) * 5;

  return (
    <g transform={`translate(${x} ${y + bob}) scale(${scale})`}>
      {/* Stick arms */}
      <g stroke={INK} strokeWidth="13" strokeLinecap="round">
        <path d={`M-62 72 L${facingBack ? -125 : -120} ${230 + Math.sin(t * 3) * 8}`} />
        <g transform={`translate(62 72) rotate(${facingBack ? 0 : armWave})`}>
          <path d="M0 0 L52 156" />
        </g>
      </g>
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
            {/* Optional historical bicorne hat */}
            {hat === 'bicorne' && (
              <path
                d="M-118 -46 Q-55 -138 0 -132 Q55 -138 118 -46 Q52 -66 0 -64 Q-52 -66 -118 -46 Z"
                fill="#222831"
                stroke={INK}
                strokeWidth="8"
                strokeLinejoin="round"
              />
            )}
            {/* Subtle under-eye dramatic shading */}
            {emotion === 'worried' && (
              <>
                <ellipse cx="-34" cy="4" rx="18" ry="12" fill="#8e9699" opacity="0.5" />
                <ellipse cx="32" cy="4" rx="18" ry="12" fill="#8e9699" opacity="0.5" />
              </>
            )}
            {/* Eyes */}
            <g transform={`translate(-34 -4) scale(1 ${blink})`}>
              <ellipse rx="8.5" ry="11.5" fill={INK} />
            </g>
            <g transform={`translate(32 -4) scale(1 ${blink})`}>
              <ellipse rx="8.5" ry="11.5" fill={INK} />
            </g>
            {/* Eyebrows */}
            {emotion === 'determined' ? (
              <path d="M-54 -28 L-16 -18 M52 -28 L14 -18" stroke={INK} strokeWidth="7" strokeLinecap="round" />
            ) : emotion === 'worried' ? (
              <path d="M-54 -18 Q-34 -32 -16 -24 M14 -24 Q34 -32 52 -18" fill="none" stroke={INK} strokeWidth="7" strokeLinecap="round" />
            ) : (
              <path d="M-52 -26 Q-34 -34 -18 -26 M16 -26 Q34 -34 50 -26" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            )}
            {/* Signature Bouzuu L-nose */}
            <path d="M-2 2 L-8 24 L6 24" fill="none" stroke={INK} strokeWidth="6" strokeLinecap="round" strokeLinejoin="round" />
            {/* Mouth */}
            {mouthOpen > 2 ? (
              <ellipse cx="0" cy="46" rx="14" ry={mouthOpen} fill={INK} />
            ) : emotion === 'happy' ? (
              <path d="M-20 42 Q0 58 20 42" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            ) : emotion === 'worried' ? (
              <path d="M-18 48 Q0 38 18 48" fill="none" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            ) : (
              <path d="M-16 46 L16 44" stroke={INK} strokeWidth="6.5" strokeLinecap="round" />
            )}
          </>
        )}
      </g>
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
    layout: 'dialogue',
  };
  const p = active ? active.p : Math.min(1, sec / Math.max(0.1, shot.duration_sec));
  const t = active ? active.t : sec;
  const index = active ? Math.max(0, beats.indexOf(active.beat)) : 0;
  const seed = hashStr(`${shot.shot_id}-${index}`);
  const shirt1 = SHIRT_COLORS[seed % SHIRT_COLORS.length];
  const shirt2 = SHIRT_COLORS[(seed + 2) % SHIRT_COLORS.length];
  const hair1 = HAIR_COLORS[seed % HAIR_COLORS.length];
  const hair2 = HAIR_COLORS[(seed + 1) % HAIR_COLORS.length];
  const textBlob = `${shot.narration_en || ''} ${beat.headline || ''}`.toLowerCase();
  const hat: 'none' | 'bicorne' = /napoleon|đại quân|hoàng đế|emperor|bonaparte/.test(textBlob) ? 'bicorne' : 'none';
  const zoom = 1 + p * 0.045;
  const layout = beat.layout || 'minimal_stage';
  const headline = (beat.headline || '').trim();
  const portrait = height > width;

  return (
    <svg
      viewBox={portrait ? '547 0 506 900' : '0 0 1600 900'}
      preserveAspectRatio="xMidYMid slice"
      style={{ width: '100%', height: '100%', display: 'block', background: '#262d30' }}
    >
      <defs>
        <linearGradient id="bz-sky-cold" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#353f44" />
          <stop offset="100%" stopColor="#69757a" />
        </linearGradient>
        <linearGradient id="bz-sky-dark" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="#1b2328" />
          <stop offset="100%" stopColor="#3b4952" />
        </linearGradient>
        <radialGradient id="bz-head-grad" cx="46%" cy="38%" r="60%">
          <stop offset="0%" stopColor="#ffffff" />
          <stop offset="72%" stopColor="#e3e7e6" />
          <stop offset="100%" stopColor="#b9c0c2" />
        </radialGradient>
        <radialGradient id="bz-vignette" cx="50%" cy="50%" r="68%">
          <stop offset="55%" stopColor="rgba(0,0,0,0)" />
          <stop offset="100%" stopColor="rgba(5,9,11,0.58)" />
        </radialGradient>
      </defs>

      <g transform={`translate(800 450) scale(${zoom}) translate(-800 -450)`}>
        <BouzuuBackdrop world={beat.world} t={t} p={p} />

        {/* Dialogue / Pair composition (signature Bouzuu over-the-shoulder shot) */}
        {(layout === 'dialogue' || beat.subject === 'pair') ? (
          <g>
            <BouzuuActor
              x={portrait ? 895 : 990} y={portrait ? 530 : 535} scale={portrait ? 0.88 : 1.12} t={t}
              emotion={beat.emotion || 'worried'} action={beat.action}
              shirtColor={shirt1} hairColor={hair1} hat={hat} talking
            />
            <BouzuuActor
              x={portrait ? 690 : 475} y={portrait ? 600 : 605} scale={portrait ? 1.04 : 1.48} t={t + 0.4}
              shirtColor={shirt2} hairColor={hair2} facingBack
            />
          </g>
        ) : (
          <BouzuuActor
            x={portrait ? 800 : (layout === 'stat_callout' || layout === 'timeline' ? 520 : 800)}
            y={portrait ? 565 : 560}
            scale={portrait ? 0.96 : 1.18}
            t={t}
            emotion={beat.emotion || 'determined'}
            action={beat.action}
            shirtColor={shirt1}
            hairColor={hair1}
            hat={hat}
            talking
          />
        )}

        {/* Comic info card for stat / timeline / comparison / title_card */}
        {(layout === 'stat_callout' || layout === 'timeline' || layout === 'title_card' || headline) && (() => {
          const cardLines = wrapLines(headline || beat.stat_label || '', portrait ? 20 : 26);
          const isSide = !portrait && (layout === 'stat_callout' || layout === 'timeline');
          const cardW = portrait ? 454 : (isSide ? 620 : 760);
          const cardX = portrait ? 800 - cardW / 2 : (isSide ? 840 : 420);
          const cardY = portrait ? 78 : (layout === 'title_card' ? 96 : 64);
          const lineH = portrait ? 34 : 44;
          const fontSize = portrait ? 24 : 32;
          const statSize = portrait ? 46 : 62;
          const boxH = beat.stat_value
            ? (portrait ? 96 : 140) + cardLines.length * lineH
            : Math.max(portrait ? 78 : 96, (portrait ? 44 : 52) + cardLines.length * lineH);
          const centerX = cardX + cardW / 2;
          return (
            <g opacity={clamp(p * 4.5)}>
              <rect
                x={cardX}
                y={cardY}
                width={cardW}
                height={boxH}
                rx="14"
                fill="rgba(242, 244, 243, 0.94)"
                stroke={INK}
                strokeWidth={portrait ? '5.5' : '7'}
              />
              {beat.stat_value && (
                <text
                  x={centerX}
                  y={cardY + (portrait ? 58 : 84)}
                  textAnchor="middle"
                  fill={ACCENT}
                  fontFamily={FONT}
                  fontSize={statSize}
                  fontWeight="900"
                >
                  {beat.stat_value}
                </text>
              )}
              {cardLines.map((line, i) => (
                <text
                  key={i}
                  x={centerX}
                  y={cardY + (beat.stat_value ? (portrait ? 102 : 138) : (portrait ? 46 : 54)) + i * lineH}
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

      {/* Moody Bouzuu vignette */}
      <rect width="1600" height="900" fill="url(#bz-vignette)" pointerEvents="none" />
    </svg>
  );
};
