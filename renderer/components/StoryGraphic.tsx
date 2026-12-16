import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import type { MotionGraphicSpec, SceneContent } from '../types';

const clamp = { extrapolateRight: 'clamp', extrapolateLeft: 'clamp' } as const;

export const SignalNetwork: React.FC<{content?: SceneContent; ink?: string}> = ({ content = {}, ink = '#EBF3F7' }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const t = frame / fps * (content.speed ?? 1);
  const progress = frame / durationInFrames;
  const accent = content.accent ?? '#67D4CB';
  const labels = content.labels ?? [];
  const count = labels.length || content.count || 5;
  const x = width / 2;
  const y = height * 0.47;
  const portrait = height > width;
  const id = React.useId();
  const spread = content.action === 'closing' ? 1 - progress * 0.22 :
    content.action === 'opening' ? 0.78 + progress * 0.22 : 1;
  return (
    <svg width={width} height={height} style={{ position: 'absolute' }}>
      <defs>
        <radialGradient id={id}>
          <stop stopColor={accent} stopOpacity="0.34" />
          <stop offset="1" stopColor={accent} stopOpacity="0" />
        </radialGradient>
      </defs>
      <circle cx={x} cy={y} r={390} fill={`url(#${id})`} />
      {Array.from({ length: 40 }, (_, i) => {
        const a = i * 2.4 + t * 0.032;
        const r = 170 + i % 10 * 30;
        return <circle key={i} cx={x + Math.cos(a) * r} cy={y + Math.sin(a) * r * 0.6} r={2 + i % 3} fill={accent} opacity={0.25} />;
      })}
      {Array.from({ length: count }, (_, i) => {
        const left = i % 2 === 0;
        const rows = Math.ceil((count - (left ? 0 : 1)) / 2);
        const row = rows < 2 ? 0 : (Math.floor(i / 2) / (rows - 1) - 0.5) * 2;
        const dx = (left ? -1 : 1) * width * (portrait ? 0.298 : 0.313) * spread;
        const dy = row * height * (portrait ? 0.234 : 0.198) + 7 * Math.sin(t + i);
        const x2 = x + dx;
        const y2 = y + dy;
        const path = `M${x} ${y} C${x + dx * 0.55} ${y} ${x + dx * 0.45} ${y2} ${x2} ${y2}`;
        const label = labels[i] ?? '';
        return (
          <g key={i} opacity={interpolate(t, [i * 0.32, i * 0.32 + 0.7], [0, 1], clamp)}>
            <path d={path} stroke={accent} strokeWidth="3" opacity="0.4" fill="none" />
            <path d={path} stroke={accent} strokeWidth="6" strokeLinecap="round" fill="none"
              strokeDasharray="12 175" strokeDashoffset={-t * 104 + i * 43} />
            <circle cx={x2} cy={y2} r={28 + 6 * Math.sin(2 * t + i)} stroke={accent} strokeWidth="2" fill="none" />
            <circle cx={x2} cy={y2} r="10" fill={accent} />
            <text x={x2} y={y2 + 78} fill={ink} textAnchor="middle" fontWeight={600}
              fontSize={Math.min(34, width * 0.47 / Math.max(1, label.length))}>{label}</text>
          </g>
        );
      })}
      <g transform={`translate(${x} ${y})`}>
        <circle r="95" fill="#0A1B2B" stroke={accent} strokeWidth="3" />
        <circle r={112 + 4 * Math.cos(t * 2)} stroke={accent} strokeWidth="6" strokeDasharray="3 13" fill="none" transform={`rotate(${t * 7})`} />
        {Array.from({ length: 25 }, (_, i) => <rect key={i} x={i % 5 * 22 - 52} y={Math.floor(i / 5) * 22 - 52}
          width="16" height="16" rx="3" fill={accent} opacity={0.58 + 0.42 * Math.sin(i + t * 3)} />)}
      </g>
    </svg>
  );
};

export const StoryGraphic: React.FC<{spec: MotionGraphicSpec}> = ({ spec }) => {
  const frame = useCurrentFrame();
  const { width, height, durationInFrames } = useVideoConfig();
  const p = frame / durationInFrames;
  const portrait = height > width;
  const { template, headline, subheadline, accent_color: accent, bg_color: bg, events = [] } = spec;
  const quote = template === 'quote_card';
  const coords = spec.latitude != null && spec.longitude != null;
  const focusX = width * (0.14 + 0.72 * ((spec.longitude ?? 0) + 180) / 360);
  const focusY = height * (0.28 + 0.36 * (90 - (spec.latitude ?? 0)) / 180);
  const light = parseInt(bg.slice(1, 3), 16) * 0.3 + parseInt(bg.slice(3, 5), 16) * 0.59 + parseInt(bg.slice(5), 16) * 0.11 > 148;
  const ink = light ? '#132236' : '#EFF7FC';
  return (
    <AbsoluteFill style={{ backgroundColor: bg, color: ink, fontFamily: 'Helvetica Neue, Arial, sans-serif',
      overflow: 'hidden', textAlign: 'center', alignItems: 'center', justifyContent: 'center' }}>
      <div style={{ position: 'absolute', top: '10%', width: '85%', fontSize: portrait ? 44 : 52, fontWeight: 700 }}>{headline}</div>
      {template === 'network' && <SignalNetwork ink={light ? ink : undefined} content={{ labels: spec.labels, accent }} />}
      {template === 'timeline' && (
        <div style={{ width: '78%', display: 'flex', flexDirection: 'column', gap: portrait ? 54 : 24 }}>
          {events.map((event, i) => {
            const start = i * 0.72 / events.length;
            const reveal = interpolate(p, [start, start + 0.09], [0, 1], clamp);
            return <div key={i} style={{ opacity: reveal, transform: `translateX(${(1 - reveal) * 45}px)`,
              borderLeft: '5px solid ' + accent, paddingLeft: 34, gap: 14, display: 'flex', alignItems: 'baseline',
              flexDirection: portrait ? 'column' : 'row', textAlign: 'left', fontSize: portrait ? 34 : 32 }}>
              <strong style={{ color: accent, minWidth: '23%' }}>{event.date}</strong><span>{event.label}</span>
            </div>;
          })}
        </div>
      )}
      {quote && <div style={{ width: '74%', textAlign: 'left', borderLeft: '8px solid ' + accent, paddingLeft: 54,
        transform: `translateY(${(1 - p) * 32}px)`, opacity: Math.min(1, p * 8) }}>
        <div style={{ font: `italic ${Math.min(68, 1050 / Math.sqrt(spec.quote_text.length))}px/1.32 Georgia` }}>{spec.quote_text}</div>
        <div style={{ fontSize: 32, marginTop: 40, color: accent }}>{spec.attribution}</div>
      </div>}
      {template === 'map_focus' && <>
        <svg width={width} height={height} style={{ position: 'absolute' }}>
          {Array.from({ length: 13 }, (_, i) => <line key={i} x1={width * (0.14 + 0.06 * i)} x2={width * (0.14 + 0.06 * i)}
            y1={height * 0.28} y2={height * 0.64} stroke={ink} opacity={0.24} />)}
          {Array.from({ length: 7 }, (_, i) => <line key={i} y1={height * (0.28 + 0.06 * i)} y2={height * (0.28 + 0.06 * i)}
            x1={width * 0.14} x2={width * 0.86} stroke={ink} opacity={0.24} />)}
          {coords && <g transform={`translate(${focusX} ${focusY})`}>
            <circle r="12" fill={accent} />
            <circle r={20 + (p * 6 % 1) * 110} fill="none" strokeWidth="4" stroke={accent} opacity={1 - p * 6 % 1} />
          </g>}
        </svg>
        <div style={{position: 'absolute', top: '69%', font: '36px monospace'}}>{spec.coordinates || (coords ? `${spec.latitude}°, ${spec.longitude}°` : '')}</div>
      </>}
      <div style={{ position: 'absolute', bottom: '20%', width: '85%', fontSize: 30 }}>{subheadline || spec.telemetry_label}</div>
    </AbsoluteFill>
  );
};
