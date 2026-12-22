import React, { useMemo } from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { placeRaceLabels, splitRaceName } from '../raceLayout';
import { CompositionStyle, DataRaceEntity, DataRaceKeyframe, DataRaceSpec } from '../types';
import { StarTrailBackdrop3D } from './StarTrailBackdrop3D';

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

function easeOutCubic(t: number): number {
  const c = Math.max(0, Math.min(1, t));
  return 1 - Math.pow(1 - c, 3);
}

function parseDateLabel(label: string): { ms: number; hasDay: boolean; hasMonth: boolean } | null {
  const s = (label || '').trim();
  const dmy = s.match(/^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$/);
  if (dmy) {
    return { ms: Date.UTC(Number(dmy[3]), Number(dmy[2]) - 1, Number(dmy[1])), hasDay: true, hasMonth: true };
  }
  const my = s.match(/^(\d{1,2})[./-](\d{4})$/);
  if (my) {
    return { ms: Date.UTC(Number(my[2]), Number(my[1]) - 1, 1), hasDay: false, hasMonth: true };
  }
  const y = s.match(/^(\d{4})$/);
  if (y) {
    return { ms: Date.UTC(Number(y[1]), 0, 1), hasDay: false, hasMonth: false };
  }
  return null;
}

function interpolateDateLabel(prevLabel: string, nextLabel: string, t: number): string {
  const p = parseDateLabel(prevLabel);
  const n = parseDateLabel(nextLabel);
  if (!p || !n || p.ms === n.ms) return prevLabel;
  const cur = new Date(p.ms + (n.ms - p.ms) * Math.max(0, Math.min(1, t)));
  const dd = String(cur.getUTCDate()).padStart(2, '0');
  const mm = String(cur.getUTCMonth() + 1).padStart(2, '0');
  const yyyy = String(cur.getUTCFullYear());
  if (p.hasDay || n.hasDay) return `${dd}.${mm}.${yyyy}`;
  if (p.hasMonth || n.hasMonth) return `${mm}.${yyyy}`;
  return yyyy;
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
  style?: CompositionStyle | null;
  spec?: DataRaceSpec | null;
  aspectRatio?: '16:9' | '9:16';
}> = ({ spec, style, aspectRatio = '16:9' }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const timeSec = frame / fps;
  const totalDurSec = Math.max(0.5, durationInFrames / fps);
  const isVertical = aspectRatio === '9:16' || height > width;

  const race = spec && spec.entities?.length && spec.keyframes?.length ? spec : DEMO_AI_RACE_SPEC;
  // Python has already aligned these local timestamps with narration and SFX.
  const keyframes = useMemo(() => [...race.keyframes].sort((a,b) => a.at_sec - b.at_sec), [race.keyframes]);
  const family = style?.font_family || 'Inter, -apple-system, BlinkMacSystemFont, sans-serif';
  const context = useMemo(() => document.createElement('canvas').getContext('2d'), []);
  const measure = (text: string, size: number, weight = 700) => {
    if (!context) return text.length * size;
    context.font = `${weight} ${size}px ${family}`;
    return Math.ceil(context.measureText(text).width);
  };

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

  // Interpolate entity scores, velocity & FRACTIONAL RANK coordinates (D3-ChartRace pattern)
  const activeEntities = useMemo(() => {
    const items: Array<{ entity: DataRaceEntity; score: number; velocity: number; laneIndex: number }> = [];
    race.entities.forEach((entity, idx) => {
      const s0 = prevKf.scores[entity.id];
      const s1 = nextKf.scores[entity.id];
      if (s0 === undefined && s1 === undefined) return;
      const startScore = s0 ?? Math.max(10, (s1 ?? 20) - 25);
      const endScore = s1 ?? startScore;
      const score = startScore + (endScore - startScore) * localT;
      const velocity = (endScore - startScore) / span;
      items.push({ entity, score, velocity, laneIndex: idx });
    });
    return items.sort((a, b) => a.score - b.score);
  }, [race.entities, prevKf, nextKf, localT, span]);

  const leaderEntity =
    race.entities.find((e) => e.id === prevKf.leader_id) ??
    activeEntities[activeEntities.length - 1]?.entity ??
    race.entities[0];

  const stars = useMemo(() => Array.from({ length: 120 }, (_, i) => seededStar(i + 1)), []);

  // Intro / Outro converging '?' burst (unified focal point, zero double-exposure)
  const introBlend =
    race.mode === 'intro' || prevKf.event_type === 'intro'
      ? interpolate(timeSec, [0, 2.0, 2.9], [1, 1, 0], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' })
      : 0;
  const outroBlend =
    race.mode === 'outro' || prevKf.event_type === 'outro'
      ? interpolate(timeSec, [Math.max(0, totalDurSec - 3.6), Math.max(0.1, totalDurSec - 2.6)], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        })
      : 0;
  const convergeBlend = Math.max(introBlend, outroBlend);
  const raceLayerOpacity = Math.max(0, 1 - convergeBlend * 1.35);

  // Continuous soft-rank (sigmoid) so overtaking trails glide & cross smoothly with zero discrete snapping
  const activeCount = Math.max(1, activeEntities.length);
  const softRankMap = useMemo(() => {
    const m = new Map<string, number>();
    for (const item of activeEntities) {
      let softRank = 0;
      for (const other of activeEntities) {
        if (other.entity.id === item.entity.id) continue;
        softRank += 1 / (1 + Math.exp(-(item.score - other.score) / 3.5));
      }
      m.set(item.entity.id, softRank);
    }
    return m;
  }, [activeEntities]);

  const mapPoint = (score: number, entityId: string, laneIndex: number) => {
    const norm = Math.max(0, Math.min(1, score / 100));
    const softRank = softRankMap.get(entityId) ?? laneIndex;
    const rankSpread = (softRank - (activeCount - 1) / 2) / Math.max(1, activeCount);
    // Gentle organic drift
    const weave = Math.sin(timeSec * 0.75 + laneIndex * 1.7) * 10;
    const xBase = isVertical
      ? width * (0.14 + norm * 0.58) + rankSpread * width * 0.34
      : width * (0.18 + norm * 0.56) + rankSpread * width * 0.32 + weave;
    const yBase = isVertical
      ? height * (0.76 - norm * 0.44) - rankSpread * height * 0.16
      : height * (0.78 - norm * 0.54) - rankSpread * height * 0.20 + Math.cos(timeSec * 0.6 + laneIndex) * 6;
    return {
      x: Math.max(width * 0.12, Math.min(width * 0.79, xBase)),
      y: Math.max(height * 0.16, Math.min(height * 0.78, yBase)),
    };
  };

  // Continuous date ticker (matches video-mau1.mp4 smooth day-by-day progression)
  const displayDate = interpolateDateLabel(prevKf.date_label, nextKf.date_label, localT);

  // Shockwave animation on overtake (eased cubic-out)
  const rawShock = prevKf.event_type === 'overtake' ? Math.min(1, sinceKfSec / 1.5) : 1;
  const shockProgress = easeOutCubic(rawShock);
  const showShockwave = prevKf.event_type === 'overtake' && rawShock < 1;

  // Red alert pulse
  const redAlertOpacity =
    prevKf.event_type === 'red_alert'
      ? 0.28 + 0.22 * Math.sin(timeSec * Math.PI * 3.5)
      : 0;

  // Smooth eased follow-cam zoom & subtle drift (no harsh linear snap)
  const overtakeZoomPulse =
    prevKf.event_type === 'overtake' && sinceKfSec < 2.2
      ? Math.sin(Math.pow(sinceKfSec / 2.2, 0.65) * Math.PI) * 0.055
      : 0;
  const camZoom = 1.0 + Math.sin(timeSec * 0.35) * 0.012 + overtakeZoomPulse;
  const camShiftX = Math.sin(timeSec * 0.24) * 12;
  const camShiftY = Math.cos(timeSec * 0.19) * 8;

  // Stock-drop mini-chart overlay
  const showStockDrop = prevKf.event_type === 'stock_drop';
  const stockDropProgress = showStockDrop ? Math.min(1, sinceKfSec / 1.1) : 0;

  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 68% 28%, #0E1C36 0%, ${style?.bg_color || '#050914'} 55%, #02040A 100%)`,
        fontFamily: family,
        overflow: 'hidden',
      }}
    >
      {/* 0. 3D WebGL Deep-Space Starfield, Perspective Grid & 3D Shockwave (Three.js) */}
      <StarTrailBackdrop3D
        width={width}
        height={height}
        timeSec={timeSec}
        accentColor={leaderEntity?.color || '#38BDF8'}
        eventType={prevKf.event_type}
        shockProgress={shockProgress}
        showShockwave={showShockwave}
      />

      {/* 1. Deep-space starfield & diagonal meteor trajectories */}
      <svg
        width={width}
        height={height}
        style={{
          position: 'absolute',
          inset: 0,
          transform: `translate(${camShiftX}px, ${camShiftY}px) scale(${camZoom})`,
          transformOrigin: '55% 45%',
        }}
      >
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

        {/* Meteor trails + curved Bezier trajectories (with Y-axis label collision avoidance) */}
        {(() => {
          const positioned = activeEntities.map(({ entity, score, velocity, laneIndex }) => ({
            entity,
            score,
            velocity,
            laneIndex,
            head: mapPoint(score, entity.id, laneIndex),
            isLeader: entity.id === leaderEntity?.id,
          }));
          const badges = positioned.map(({ entity, head, isLeader }) => {
            const size = isLeader ? 32 : 26;
            const lines = splitRaceName(entity.name, isVertical ? 408 : 498, text => measure(text, size, 800));
            const nameWidth = Math.max(...lines.map(line => measure(line, size, 800)));
            const orgWidth = measure(entity.org || '', 21);
            const width = Math.min(isVertical ? 440 : 530, 32 + Math.max(nameWidth, orgWidth, 74));
            return {id: entity.id, ...head, leader: isLeader, width, entity, size, lines, orgWidth};
          });
          const labels = placeRaceLabels(badges, width, height, showStockDrop);
          const trails = positioned.map(({ entity, head, velocity, laneIndex, isLeader }) => {
            const surgeBoost = Math.max(0.75, Math.min(1.5, 1 + velocity * 0.045));
            const tailLen = (isLeader ? (isVertical ? 780 : 940) : (isVertical ? 540 : 680)) * surgeBoost;
            const tailX = head.x - tailLen * 0.54;
            const tailY = head.y + tailLen * 0.82;
            const bend = (laneIndex % 2 === 0 ? 1 : -1) * (42 + Math.abs(velocity) * 2.5);
            const ctrlX = (tailX + head.x) / 2 + bend;
            const ctrlY = (tailY + head.y) / 2 - bend * 0.45;
            const pathD = `M ${tailX} ${tailY} Q ${ctrlX} ${ctrlY} ${head.x} ${head.y}`;

            return (
              <g key={entity.id} opacity={raceLayerOpacity}>
                {/* Outer soft glow beam */}
                <path
                  d={pathD}
                  fill="none"
                  stroke={entity.color}
                  strokeWidth={isLeader ? 12 : 6.5}
                  strokeLinecap="round"
                  opacity={isLeader ? 0.3 : 0.17}
                  filter="url(#starGlow)"
                />
                {/* Crisp laser Bezier trail */}
                <path
                  d={pathD}
                  fill="none"
                  stroke={`url(#trail-${entity.id})`}
                  strokeWidth={isLeader ? 4.4 : 2.8}
                  strokeLinecap="round"
                />

                {/* Crisp Minimalist Perspective Shockwave on overtake (matching video-mau1.mp4) */}
                {isLeader && showShockwave ? (
                  <g>
                    <ellipse
                      cx={head.x}
                      cy={head.y}
                      rx={interpolate(shockProgress, [0, 1], [16, isVertical ? 200 : 250])}
                      ry={interpolate(shockProgress, [0, 1], [8, isVertical ? 96 : 118])}
                      fill="none"
                      stroke={entity.color}
                      strokeWidth={interpolate(shockProgress, [0, 1], [2.8, 0.5])}
                      opacity={interpolate(shockProgress, [0, 1], [0.85, 0])}
                      transform={`rotate(-18 ${head.x} ${head.y})`}
                    />
                    <ellipse
                      cx={head.x}
                      cy={head.y}
                      rx={interpolate(shockProgress, [0, 1], [8, isVertical ? 125 : 155])}
                      ry={interpolate(shockProgress, [0, 1], [4, isVertical ? 60 : 74])}
                      fill="none"
                      stroke="#FFFFFF"
                      strokeWidth={interpolate(shockProgress, [0, 1], [1.8, 0.3])}
                      opacity={interpolate(shockProgress, [0, 1], [0.7, 0])}
                      transform={`rotate(-18 ${head.x} ${head.y})`}
                    />
                  </g>
                ) : null}

                {/* Ambient halo aura + Star core + 4-point flare for leader */}
                {isLeader ? (
                  <circle
                    cx={head.x}
                    cy={head.y}
                    r={46 + Math.sin(timeSec * 4.2) * 8}
                    fill={entity.color}
                    opacity={0.14 + (showShockwave ? (1 - shockProgress) * 0.22 : 0)}
                    filter="url(#starGlow)"
                  />
                ) : null}
                <circle
                  cx={head.x}
                  cy={head.y}
                  r={isLeader ? 10 + (showShockwave ? (1 - shockProgress) * 5 : 0) : 5.5}
                  fill="#FFFFFF"
                  filter="url(#starGlow)"
                />
                {isLeader ? (
                  <g opacity={0.95}>
                    <line
                      x1={head.x - (48 + (showShockwave ? (1 - shockProgress) * 32 : 0))}
                      y1={head.y}
                      x2={head.x + (48 + (showShockwave ? (1 - shockProgress) * 32 : 0))}
                      y2={head.y}
                      stroke="#FFFFFF"
                      strokeWidth={2.4}
                    />
                    <line
                      x1={head.x}
                      y1={head.y - (48 + (showShockwave ? (1 - shockProgress) * 32 : 0))}
                      x2={head.x}
                      y2={head.y + (48 + (showShockwave ? (1 - shockProgress) * 32 : 0))}
                      stroke="#FFFFFF"
                      strokeWidth={2.4}
                    />
                  </g>
                ) : null}

              </g>
            );
          });
          return <>{trails}
            <g opacity={raceLayerOpacity}>
              {badges.map(a => {
                const box = labels.get(a.id);
                if (!box) return null;
                const {x,y,w,h} = box;
                return <line key={a.id} x1={a.x} y1={a.y} x2={x + w/2} y2={y + h/2}
                  stroke={a.entity.color} strokeWidth={1.6} opacity={.65} />;
              })}
              {badges.map(a => {
                const box = labels.get(a.id);
                if (!box) return null;
                const {x,y,w,h} = box;
                return <g key={a.id} transform={`translate(${x},${y})`}>
                  <rect width={w} height={h} rx={12} fill="#020617" fillOpacity={.84}
                    stroke={a.leader ? '#FDE047' : a.entity.color} strokeOpacity={a.leader ? .85 : .42} />
                  {a.lines.map((line, i) => (
                    <text key={i} x={16} y={a.lines.length > 1 ? (i+1)*h/2 - 9 : a.leader ? 36 : 30}
                      fontSize={a.size} fontWeight={800} fill={style?.text_color || '#F8FAFC'}
                      lengthAdjust="spacingAndGlyphs" textLength={Math.min(w-32, measure(line, a.size, 800))}>{line}</text>
                  ))}
                  {a.lines.length === 1 && a.entity.org && <text x={16} y={h-12} fontSize={21} fontWeight={700} fill={a.entity.color}
                    lengthAdjust="spacingAndGlyphs" textLength={Math.min(w-32, a.orgWidth)}>{a.entity.org}</text>}
                </g>;
              })}
            </g>
          </>;
        })()}

        {/* Converging '?' Meteor Burst for Intro / Outro (all trails converge directly into the star flare) */}
        {convergeBlend > 0.02 ? (
          <g opacity={convergeBlend}>
            {(() => {
              const starX = width * 0.62;
              const starY = height * 0.43;
              const pulse = 1 + Math.sin(timeSec * 3.8) * 0.09;
              return (
                <>
                  {race.entities.slice(0, 7).map((entity, idx) => {
                    const spread = (idx - 3) * (isVertical ? 72 : 105);
                    const d = `M -80 ${starY + spread * 0.95} C ${width * 0.22} ${starY + spread * 0.55 + Math.sin(timeSec * 2 + idx) * 26}, ${width * 0.44} ${starY + spread * 0.14}, ${starX} ${starY}`;
                    return (
                      <g key={`conv-${entity.id}`}>
                        <path d={d} fill="none" stroke={entity.color} strokeWidth={10} opacity={0.28} filter="url(#starGlow)" />
                        <path d={d} fill="none" stroke={entity.color} strokeWidth={3.5} strokeLinecap="round" />
                      </g>
                    );
                  })}
                  <g transform={`translate(${starX}, ${starY})`}>
                    <circle cx={0} cy={0} r={92 * pulse} fill="#38BDF8" opacity={0.12} filter="url(#starGlow)" />
                    <ellipse cx={0} cy={0} rx={125 * pulse} ry={58 * pulse} fill="none" stroke="#93C5FD" strokeWidth={1.6} opacity={0.45} transform="rotate(-14)" />
                    <line x1={-135 * pulse} y1={0} x2={135 * pulse} y2={0} stroke="#FFFFFF" strokeWidth={3} opacity={0.95} filter="url(#starGlow)" />
                    <line x1={0} y1={-135 * pulse} x2={0} y2={135 * pulse} stroke="#FFFFFF" strokeWidth={3} opacity={0.95} filter="url(#starGlow)" />
                    <line x1={-55 * pulse} y1={-55 * pulse} x2={55 * pulse} y2={55 * pulse} stroke="#FFFFFF" strokeWidth={1.4} opacity={0.65} />
                    <line x1={55 * pulse} y1={-55 * pulse} x2={-55 * pulse} y2={55 * pulse} stroke="#FFFFFF" strokeWidth={1.4} opacity={0.65} />
                    <circle cx={0} cy={0} r={20 * pulse} fill="#FFFFFF" filter="url(#starGlow)" />
                    <text x={38} y={-28} fill="#F8FAFC" fontSize={isVertical ? 72 : 84} fontWeight={900} filter="url(#starGlow)">?</text>
                  </g>
                </>
              );
            })()}
          </g>
        ) : null}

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
              textLength={Math.min(384, measure(prevKf.event_label || '-17%', 32, 900))}
              lengthAdjust="spacingAndGlyphs"
              fontSize={32}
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
          top: isVertical ? 144 : 52,
          maxWidth: isVertical ? 890 : 640,
          overflowWrap: 'anywhere',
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
          {displayDate}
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
            fontSize: Math.min(isVertical ? 46 : 42, Math.floor(46 * (isVertical ? 864 : 625) /
              Math.max(1, measure(leaderEntity?.name || '', 46, 900)))),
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
            bottom: isVertical ? 428 : 174,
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
