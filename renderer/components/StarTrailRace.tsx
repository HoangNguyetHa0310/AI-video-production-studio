import React, { useMemo } from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { DataRaceEntity, DataRaceKeyframe, DataRaceSpec } from '../types';

export const DEMO_AI_RACE_SPEC: DataRaceSpec = {
  title: '4 YEARS OF AI COMPETITION',
  subtitle: '16 times the #1 crown changed hands',
  metric_label: 'NO.1 · LMARENA TEXT',
  change_label: 'Lead changes',
  entities: [
    { id: 'openai', name: 'GPT-4o', org: 'OpenAI', color: '#10B981' },
    { id: 'anthropic', name: 'Claude 3.5 Sonnet', org: 'Anthropic', color: '#F97316' },
    { id: 'google', name: 'Gemini 2.5 Pro', org: 'Google', color: '#3B82F6' },
    { id: 'deepseek', name: 'DeepSeek-R1', org: 'DeepSeek', color: '#06B6D4' },
    { id: 'xai', name: 'Grok 3', org: 'xAI', color: '#E2E8F0' },
    { id: 'meta', name: 'Llama 3', org: 'Meta', color: '#A855F7' },
  ],
  keyframes: [
    {
      at_sec: 0,
      date_label: '30.11.2022',
      period_label: 'NOV · 2022',
      scores: { openai: 76, google: 38, anthropic: 28 },
      leader_id: 'openai',
      lead_changes: 0,
      event_type: 'overtake',
    },
    {
      at_sec: 3,
      date_label: '19.04.2024',
      period_label: 'APR · 2024',
      scores: { openai: 78, anthropic: 84, google: 66, meta: 52 },
      leader_id: 'anthropic',
      lead_changes: 1,
      event_type: 'overtake',
    },
    {
      at_sec: 6,
      date_label: '29.01.2025',
      period_label: 'JAN · 2025',
      scores: { openai: 82, anthropic: 81, google: 88, deepseek: 85, meta: 62 },
      leader_id: 'google',
      lead_changes: 7,
      event_type: 'stock_drop',
      event_label: 'NVIDIA -17% (-$590B)',
    },
    {
      at_sec: 9,
      date_label: '27.03.2025',
      period_label: 'MAR · 2025',
      scores: { openai: 84, anthropic: 85, google: 95, deepseek: 83, xai: 89, meta: 60 },
      leader_id: 'google',
      lead_changes: 10,
      event_type: 'overtake',
    },
    {
      at_sec: 12,
      date_label: '01.12.2025',
      period_label: 'DEC · 2025',
      scores: { openai: 88, anthropic: 91, google: 96, deepseek: 86, xai: 84, meta: 68 },
      leader_id: 'google',
      lead_changes: 14,
      event_type: 'red_alert',
      event_label: 'CODE RED',
    },
  ],
};

function smoothstep(t: number): number {
  const c = Math.max(0, Math.min(1, t));
  return c * c * (3 - 2 * c);
}

function seededStar(index: number) {
  const s1 = Math.sin(index * 12.9898) * 43758.5453;
  const s2 = Math.sin(index * 78.233 + 1.3) * 29713.1731;
  const s3 = Math.sin(index * 45.164 + 7.1) * 19381.9123;
  return {
    x: s1 - Math.floor(s1),
    y: s2 - Math.floor(s2),
    r: 0.8 + (s3 - Math.floor(s3)) * 2.1,
    speed: 0.3 + (s3 - Math.floor(s3)) * 1.1,
    phase: (s1 - Math.floor(s1)) * Math.PI * 2,
  };
}

export const StarTrailRace: React.FC<{
  spec?: DataRaceSpec | null;
  aspectRatio?: '16:9' | '9:16';
}> = ({ spec, aspectRatio = '16:9' }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const timeSec = frame / fps;
  const isVertical = aspectRatio === '9:16' || height > width;

  const race = spec && spec.entities?.length && spec.keyframes?.length ? spec : DEMO_AI_RACE_SPEC;
  const keyframes = useMemo(
    () => [...race.keyframes].sort((a, b) => a.at_sec - b.at_sec),
    [race.keyframes]
  );

  // Locate surrounding keyframes for smooth interpolation
  let prevKf: DataRaceKeyframe = keyframes[0];
  let nextKf: DataRaceKeyframe = keyframes[keyframes.length - 1];
  for (let i = 0; i < keyframes.length; i++) {
    if (keyframes[i].at_sec <= timeSec) {
      prevKf = keyframes[i];
      nextKf = keyframes[Math.min(i + 1, keyframes.length - 1)];
    }
  }
  const span = Math.max(0.001, nextKf.at_sec - prevKf.at_sec);
  const localT = prevKf === nextKf ? 1 : smoothstep((timeSec - prevKf.at_sec) / span);
  const sinceKfSec = Math.max(0, timeSec - prevKf.at_sec);

  // Interpolate entity scores & compute ranked coordinates
  const activeEntities = useMemo(() => {
    const items: Array<{ entity: DataRaceEntity; score: number; laneIndex: number }> = [];
    race.entities.forEach((entity, idx) => {
      const s0 = prevKf.scores[entity.id];
      const s1 = nextKf.scores[entity.id];
      if (s0 === undefined && s1 === undefined) return;
      const startScore = s0 ?? Math.max(10, (s1 ?? 20) - 25);
      const endScore = s1 ?? startScore;
      const score = startScore + (endScore - startScore) * localT;
      items.push({ entity, score, laneIndex: idx });
    });
    return items.sort((a, b) => a.score - b.score);
  }, [race.entities, prevKf, nextKf, localT]);

  const leaderEntity =
    race.entities.find((e) => e.id === prevKf.leader_id) ??
    activeEntities[activeEntities.length - 1]?.entity ??
    race.entities[0];

  const stars = useMemo(() => Array.from({ length: 110 }, (_, i) => seededStar(i + 1)), []);

  // Coordinate mapping for diagonal meteor race (bottom-left -> upper-right)
  const laneCount = Math.max(1, race.entities.length);
  const mapPoint = (score: number, laneIndex: number) => {
    const norm = Math.max(0, Math.min(1, score / 100));
    const laneOffset = (laneIndex - (laneCount - 1) / 2) / Math.max(1, laneCount);
    const xBase = isVertical
      ? width * (0.16 + norm * 0.58) + laneOffset * width * 0.54
      : width * (0.22 + norm * 0.54) + laneOffset * width * 0.44;
    const yBase = isVertical
      ? height * (0.76 - norm * 0.44) + laneOffset * height * 0.14
      : height * (0.78 - norm * 0.52) + laneOffset * height * 0.2;
    return {
      x: Math.max(width * 0.14, Math.min(width * 0.82, xBase)),
      y: Math.max(height * 0.18, Math.min(height * 0.76, yBase)),
    };
  };

  // Shockwave animation on overtake
  const shockProgress = prevKf.event_type === 'overtake' ? Math.min(1, sinceKfSec / 1.4) : 1;
  const showShockwave = prevKf.event_type === 'overtake' && shockProgress < 1;

  // Red alert pulse
  const redAlertOpacity =
    prevKf.event_type === 'red_alert'
      ? 0.28 + 0.22 * Math.sin(timeSec * Math.PI * 3.5)
      : 0;

  // Stock-drop mini-chart overlay
  const showStockDrop = prevKf.event_type === 'stock_drop';
  const stockDropProgress = showStockDrop ? Math.min(1, sinceKfSec / 1.1) : 0;

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 68% 28%, #0E1C36 0%, #050914 55%, #02040A 100%)',
        fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
        overflow: 'hidden',
      }}
    >
      {/* 1. Deep-space starfield & diagonal meteor trajectories */}
      <svg width={width} height={height} style={{ position: 'absolute', inset: 0 }}>
        <defs>
          <filter id="starGlow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          {race.entities.map((entity) => (
            <linearGradient
              key={`grad-${entity.id}`}
              id={`trail-${entity.id}`}
              x1="0%"
              y1="100%"
              x2="100%"
              y2="0%"
            >
              <stop offset="0%" stopColor={entity.color} stopOpacity={0} />
              <stop offset="45%" stopColor={entity.color} stopOpacity={0.35} />
              <stop offset="92%" stopColor={entity.color} stopOpacity={0.95} />
              <stop offset="100%" stopColor="#FFFFFF" stopOpacity={1} />
            </linearGradient>
          ))}
        </defs>

        {/* Parallax twinkling stars */}
        {stars.map((star, idx) => {
          const sx = ((star.x * width - timeSec * 18 * star.speed) % width + width) % width;
          const sy = ((star.y * height + timeSec * 12 * star.speed) % height + height) % height;
          const twinkle = 0.25 + 0.65 * (0.5 + 0.5 * Math.sin(timeSec * 3.2 + star.phase));
          return <circle key={idx} cx={sx} cy={sy} r={star.r} fill="#CBD5E1" opacity={twinkle} />;
        })}

        {/* Meteor trails + glowing star heads */}
        {activeEntities.map(({ entity, score, laneIndex }) => {
          const head = mapPoint(score, laneIndex);
          const isLeader = entity.id === leaderEntity?.id;
          const tailLen = isLeader ? (isVertical ? 760 : 900) : (isVertical ? 540 : 650);
          const tailX = head.x - tailLen * 0.52;
          const tailY = head.y + tailLen * 0.85;

          return (
            <g key={entity.id}>
              {/* Outer soft glow beam */}
              <line
                x1={tailX}
                y1={tailY}
                x2={head.x}
                y2={head.y}
                stroke={entity.color}
                strokeWidth={isLeader ? 11 : 6}
                strokeLinecap="round"
                opacity={isLeader ? 0.28 : 0.16}
                filter="url(#starGlow)"
              />
              {/* Crisp laser trail */}
              <line
                x1={tailX}
                y1={tailY}
                x2={head.x}
                y2={head.y}
                stroke={`url(#trail-${entity.id})`}
                strokeWidth={isLeader ? 4.2 : 2.6}
                strokeLinecap="round"
              />

              {/* Shockwave halo ring on overtake */}
              {isLeader && showShockwave ? (
                <ellipse
                  cx={head.x}
                  cy={head.y}
                  rx={interpolate(shockProgress, [0, 1], [18, isVertical ? 190 : 230])}
                  ry={interpolate(shockProgress, [0, 1], [10, isVertical ? 95 : 115])}
                  fill="none"
                  stroke={entity.color}
                  strokeWidth={interpolate(shockProgress, [0, 1], [4, 1])}
                  opacity={interpolate(shockProgress, [0, 1], [0.9, 0])}
                  transform={`rotate(-18 ${head.x} ${head.y})`}
                />
              ) : null}

              {/* Star core + 4-point flare for leader */}
              <circle
                cx={head.x}
                cy={head.y}
                r={isLeader ? 9 : 5.5}
                fill="#FFFFFF"
                filter="url(#starGlow)"
              />
              {isLeader ? (
                <g opacity={0.95}>
                  <line
                    x1={head.x - 38}
                    y1={head.y}
                    x2={head.x + 38}
                    y2={head.y}
                    stroke="#FFFFFF"
                    strokeWidth={2}
                  />
                  <line
                    x1={head.x}
                    y1={head.y - 38}
                    x2={head.x}
                    y2={head.y + 38}
                    stroke="#FFFFFF"
                    strokeWidth={2}
                  />
                </g>
              ) : null}

              {/* Entity floating badge */}
              <g transform={`translate(${head.x + 16}, ${head.y - 6})`}>
                {isLeader ? (
                  <text
                    x={0}
                    y={-22}
                    fill="#FDE047"
                    fontSize={isVertical ? 18 : 16}
                    fontWeight={800}
                    letterSpacing="0.08em"
                  >
                    NO.1
                  </text>
                ) : null}
                <text
                  x={0}
                  y={0}
                  fill="#F8FAFC"
                  fontSize={isLeader ? (isVertical ? 30 : 28) : (isVertical ? 22 : 20)}
                  fontWeight={isLeader ? 800 : 700}
                >
                  {entity.name}
                </text>
                <text
                  x={0}
                  y={22}
                  fill={entity.color}
                  fontSize={isVertical ? 18 : 16}
                  fontWeight={600}
                >
                  {entity.org}
                </text>
              </g>
            </g>
          );
        })}

        {/* Optional Stock-Drop Mini-Chart Micro-Event (placed in open lower-left quadrant) */}
        {showStockDrop ? (
          <g transform={`translate(${isVertical ? width * 0.12 : width * 0.045}, ${isVertical ? height * 0.44 : height * 0.54})`}>
            <rect
              x={-16}
              y={-18}
              width={430}
              height={210}
              rx={18}
              fill="rgba(2, 6, 23, 0.78)"
              stroke="rgba(239, 68, 68, 0.45)"
              strokeWidth={1.5}
              opacity={stockDropProgress}
            />
            <polyline
              points="10,64 62,48 114,56 166,24 218,36 270,14 322,126 382,112"
              fill="none"
              stroke="#EF4444"
              strokeWidth={4.5}
              strokeDasharray="600"
              strokeDashoffset={600 * (1 - stockDropProgress)}
              filter="url(#starGlow)"
            />
            <text
              x={14}
              y={170}
              fill="#F87171"
              fontSize={isVertical ? 32 : 30}
              fontWeight={900}
              opacity={stockDropProgress}
            >
              {prevKf.event_label || '-17%'}
            </text>
          </g>
        ) : null}
      </svg>

      {/* 2. Red Alert Emergency Vignette */}
      {redAlertOpacity > 0 ? (
        <div
          style={{
            position: 'absolute',
            inset: 0,
            background: `radial-gradient(circle at 50% 95%, rgba(239, 68, 68, ${redAlertOpacity}), transparent 55%)`,
            pointerEvents: 'none',
          }}
        />
      ) : null}

      {/* 3. Live Top-Left HUD (Date + NO.1 Crown + Lead Changes) */}
      <div
        style={{
          position: 'absolute',
          top: isVertical ? 84 : 52,
          left: isVertical ? 54 : 68,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
        }}
      >
        <div
          style={{
            fontSize: isVertical ? 54 : 48,
            fontWeight: 800,
            color: '#F8FAFC',
            fontVariantNumeric: 'tabular-nums',
            letterSpacing: '0.02em',
          }}
        >
          {prevKf.date_label}
        </div>
        <div
          style={{
            fontSize: isVertical ? 20 : 18,
            fontWeight: 700,
            letterSpacing: '0.1em',
            color: '#94A3B8',
            textTransform: 'uppercase',
          }}
        >
          {race.metric_label || 'NO.1 · LEADERBOARD'}
        </div>
        <div
          style={{
            fontSize: isVertical ? 46 : 42,
            fontWeight: 900,
            color: leaderEntity?.color || '#38BDF8',
            textShadow: `0 0 24px ${leaderEntity?.color || '#38BDF8'}88`,
          }}
        >
          {leaderEntity?.name}
        </div>
        <div style={{ fontSize: isVertical ? 22 : 20, color: '#CBD5E1', fontWeight: 500 }}>
          {leaderEntity?.org}
        </div>
        <div
          style={{
            marginTop: 8,
            fontSize: isVertical ? 24 : 22,
            color: '#94A3B8',
            fontWeight: 600,
          }}
        >
          {race.change_label || 'Lead changes'}{' '}
          <span style={{ color: '#F8FAFC', fontSize: isVertical ? 34 : 30, fontWeight: 800 }}>
            {prevKf.lead_changes}
          </span>
        </div>
      </div>

      {/* 4. Period Divider Ribbon (positioned safely above captions) */}
      {prevKf.period_label ? (
        <div
          style={{
            position: 'absolute',
            bottom: isVertical ? 360 : 165,
            left: 0,
            right: 0,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            gap: 20,
          }}
        >
          <div style={{ width: isVertical ? 110 : 180, height: 1, backgroundColor: 'rgba(148,163,184,0.35)' }} />
          <span
            style={{
              fontSize: isVertical ? 24 : 22,
              fontWeight: 700,
              letterSpacing: '0.18em',
              color: '#CBD5E1',
            }}
          >
            {prevKf.period_label}
          </span>
          <div style={{ width: isVertical ? 110 : 180, height: 1, backgroundColor: 'rgba(148,163,184,0.35)' }} />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
