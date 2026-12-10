import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { MotionGraphicSpec } from '../types';

interface Props {
  spec: MotionGraphicSpec;
  aspectRatio: '16:9' | '9:16';
}

export const DataInfographicShot: React.FC<Props> = ({ spec, aspectRatio }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const pop = spring({ frame, fps, config: { damping: 16, stiffness: 90 } });
  const drift = interpolate(frame, [0, durationInFrames], [1.0, 1.06]);

  const bg = spec.bg_color || '#0B1320';
  const accent = spec.accent_color || '#F59E0B';
  const statVal = spec.stat_value || '316 / 1,195';
  const headline = spec.headline || 'SURVIVORS PULLED FROM THE PACIFIC';
  const sub = spec.subheadline || spec.telemetry_label || 'FOUR DAYS ADRIFT WITHOUT RESCUE DISPATCH';

  return (
    <AbsoluteFill
      style={{
        backgroundColor: bg,
        justifyContent: 'center',
        alignItems: 'center',
        fontFamily: "'Inter', 'Helvetica Neue', sans-serif",
        overflow: 'hidden',
      }}
    >
      <AbsoluteFill
        style={{
          transform: `scale(${drift})`,
          background: `radial-gradient(circle at 50% 45%, rgba(245, 158, 11, 0.14), ${bg} 72%)`,
        }}
      />
      <div
        style={{
          zIndex: 2,
          textAlign: 'center',
          padding: '0 64px',
          transform: `scale(${0.88 + 0.12 * pop})`,
          opacity: pop,
        }}
      >
        <div
          style={{
            fontSize: aspectRatio === '9:16' ? 24 : 22,
            letterSpacing: 4,
            color: '#94A3B8',
            textTransform: 'uppercase',
            marginBottom: 24,
          }}
        >
          {headline}
        </div>
        <div
          style={{
            fontSize: aspectRatio === '9:16' ? 112 : 138,
            fontWeight: 900,
            color: accent,
            letterSpacing: -2,
            textShadow: `0 0 55px ${accent}55`,
          }}
        >
          {statVal}
        </div>
        <div
          style={{
            marginTop: 28,
            fontSize: aspectRatio === '9:16' ? 28 : 30,
            color: '#E2E8F0',
            fontWeight: 500,
            letterSpacing: 1.2,
          }}
        >
          {sub}
        </div>
      </div>
    </AbsoluteFill>
  );
};
