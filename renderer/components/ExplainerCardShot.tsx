import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { CompositionStyle, MotionGraphicSpec } from '../types';

export const ExplainerCardShot: React.FC<{
  spec: MotionGraphicSpec;
  style?: CompositionStyle | null;
  aspectRatio: '16:9' | '9:16';
}> = ({ spec, style, aspectRatio }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const isVertical = aspectRatio === '9:16';

  const bg = spec.bg_color || style?.bg_color || '#F8FAFC';
  const accent = spec.accent_color || style?.accent_color || '#2563EB';
  const isDark = bg.toLowerCase().startsWith('#0') || bg.toLowerCase().startsWith('#1');
  const cardBg = isDark ? 'rgba(15, 23, 42, 0.92)' : '#FFFFFF';
  const ink = isDark ? '#F8FAFC' : '#0F172A';
  const muted = isDark ? '#94A3B8' : '#475569';
  const border = isDark ? 'rgba(148, 163, 184, 0.25)' : '#E2E8F0';

  const cardSpring = spring({ frame, fps, config: { damping: 16, stiffness: 120 } });
  const scale = interpolate(cardSpring, [0, 1], [0.92, 1]);
  const translateY = interpolate(cardSpring, [0, 1], [28, 0]);
  const labels = spec.labels && spec.labels.length > 0 ? spec.labels : [];

  return (
    <AbsoluteFill
      style={{
        backgroundColor: bg,
        justifyContent: 'center',
        alignItems: 'center',
        padding: isVertical ? '96px 56px' : '72px 120px',
        fontFamily: style?.font_family || 'Inter, -apple-system, BlinkMacSystemFont, sans-serif',
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: isVertical ? 940 : 1280,
          backgroundColor: cardBg,
          border: `2px solid ${border}`,
          borderRadius: 28,
          padding: isVertical ? '52px 44px' : '56px 64px',
          boxShadow: '0 24px 60px rgba(15, 23, 42, 0.14)',
          transform: `translateY(${translateY}px) scale(${scale})`,
          opacity: cardSpring,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, marginBottom: 24 }}>
          <div style={{ width: 14, height: 14, borderRadius: 999, backgroundColor: accent }} />
          <span
            style={{
              fontSize: isVertical ? 24 : 22,
              fontWeight: 700,
              letterSpacing: '0.08em',
              textTransform: 'uppercase',
              color: accent,
            }}
          >
            {spec.telemetry_label || 'STEP BREAKDOWN'}
          </span>
        </div>

        <h1
          style={{
            margin: 0,
            fontSize: isVertical ? 54 : 60,
            lineHeight: 1.15,
            fontWeight: 800,
            color: ink,
          }}
        >
          {spec.headline || 'Key Concept'}
        </h1>

        {spec.subheadline ? (
          <p
            style={{
              marginTop: 18,
              marginBottom: 0,
              fontSize: isVertical ? 30 : 28,
              lineHeight: 1.45,
              color: muted,
            }}
          >
            {spec.subheadline}
          </p>
        ) : null}

        {labels.length > 0 ? (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 16, marginTop: 34 }}>
            {labels.map((item, idx) => {
              const pillProgress = spring({
                frame: Math.max(0, frame - 8 - idx * 6),
                fps,
                config: { damping: 18, stiffness: 140 },
              });
              return (
                <div
                  key={`${item}-${idx}`}
                  style={{
                    padding: '14px 24px',
                    borderRadius: 14,
                    backgroundColor: isDark ? 'rgba(37, 99, 235, 0.18)' : 'rgba(37, 99, 235, 0.08)',
                    border: `1.5px solid ${accent}`,
                    color: ink,
                    fontSize: isVertical ? 26 : 24,
                    fontWeight: 600,
                    opacity: pillProgress,
                    transform: `translateY(${interpolate(pillProgress, [0, 1], [14, 0])}px)`,
                  }}
                >
                  {item}
                </div>
              );
            })}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
