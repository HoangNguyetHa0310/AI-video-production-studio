import React from 'react';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { MotionGraphicSpec } from '../types';

interface Props {
  spec: MotionGraphicSpec;
  shotId: string;
  aspectRatio: '16:9' | '9:16';
}

export const NavalRadarMapShot: React.FC<Props> = ({ spec, shotId, aspectRatio }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const bgColor = spec.bg_color || '#081B29';
  const zoomScale = interpolate(frame, [0, durationInFrames], [1.26, 1.0], {
    extrapolateRight: 'clamp',
  });
  const sweepAngle = (frame * 2.4) % 360;
  const pulse = (frame % Math.round(fps * 1.4)) / (fps * 1.4);
  const pulse2 = ((frame + Math.round(fps * 0.7)) % Math.round(fps * 1.4)) / (fps * 1.4);

  const radarSize = aspectRatio === '9:16' ? 760 : 720;
  const coordsText = spec.coordinates || "12°02'N  134°48'E — PHILIPPINE SEA";
  const headline = spec.headline || 'LAST KNOWN POSITION: USS INDIANAPOLIS (CA-35)';
  const telemetry = spec.telemetry_label || 'SOS TRANSMISSION: FAILED  •  RESCUE CONTACTS: 00';

  return (
    <AbsoluteFill
      style={{
        backgroundColor: bgColor,
        overflow: 'hidden',
        fontFamily: "'Courier New', 'SF Mono', monospace",
        color: '#8BD3E6',
      }}
    >
      {/* Zooming Top-Down Naval Chart Canvas */}
      <AbsoluteFill
        style={{
          transform: `scale(${zoomScale})`,
          transformOrigin: '50% 50%',
          justifyContent: 'center',
          alignItems: 'center',
        }}
      >
        {/* Bathymetric Grid & Ocean Contours SVG */}
        <svg
          width="100%"
          height="100%"
          viewBox="0 0 1920 1080"
          preserveAspectRatio="xMidYMid slice"
          style={{ position: 'absolute', inset: 0, opacity: 0.55 }}
        >
          <defs>
            <radialGradient id="oceanDepth" cx="50%" cy="50%" r="65%">
              <stop offset="0%" stopColor="#0E2D44" />
              <stop offset="65%" stopColor={bgColor} />
              <stop offset="100%" stopColor="#040D15" />
            </radialGradient>
          </defs>
          <rect width="1920" height="1080" fill="url(#oceanDepth)" />

          {/* Latitude & Longitude Tactical Grid */}
          {Array.from({ length: 16 }).map((_, i) => (
            <line
              key={`v-${i}`}
              x1={i * 128}
              y1={0}
              x2={i * 128}
              y2={1080}
              stroke="#1E4968"
              strokeWidth={i % 4 === 0 ? 1.6 : 0.8}
              strokeDasharray={i % 4 === 0 ? 'none' : '5 7'}
            />
          ))}
          {Array.from({ length: 10 }).map((_, i) => (
            <line
              key={`h-${i}`}
              x1={0}
              y1={i * 120}
              x2={1920}
              y2={i * 120}
              stroke="#1E4968"
              strokeWidth={i % 3 === 0 ? 1.6 : 0.8}
              strokeDasharray={i % 3 === 0 ? 'none' : '5 7'}
            />
          ))}

          {/* Stylized Distant Coastlines & Mariana Trench Contours */}
          <path
            d="M 180,180 C 260,240 230,360 290,450 C 330,520 270,640 320,760 C 260,820 190,770 150,650 Z"
            fill="#0B2436"
            stroke="#275B80"
            strokeWidth="2"
          />
          <path
            d="M 1520,140 C 1600,290 1580,520 1490,710 C 1440,830 1480,930 1560,980"
            fill="none"
            stroke="#1A4360"
            strokeWidth="3"
            strokeDasharray="10 8"
          />
          <ellipse cx="960" cy="540" rx="580" ry="420" fill="none" stroke="#183F5A" strokeWidth="1.2" />
          <ellipse cx="960" cy="540" rx="780" ry="560" fill="none" stroke="#143349" strokeWidth="1" strokeDasharray="8 8" />
        </svg>

        {/* Central Circular Naval Radar Scope */}
        <div
          style={{
            width: radarSize,
            height: radarSize,
            borderRadius: '50%',
            border: '2px solid rgba(94, 211, 243, 0.42)',
            position: 'relative',
            boxShadow: '0 0 80px rgba(14, 165, 233, 0.14), inset 0 0 60px rgba(8, 27, 41, 0.85)',
            display: 'flex',
            justifyContent: 'center',
            alignItems: 'center',
          }}
        >
          {/* Concentric Range Rings */}
          {[0.25, 0.5, 0.75].map((r, idx) => (
            <div
              key={idx}
              style={{
                position: 'absolute',
                width: `${r * 100}%`,
                height: `${r * 100}%`,
                borderRadius: '50%',
                border: '1px solid rgba(94, 211, 243, 0.22)',
              }}
            />
          ))}

          {/* Crosshairs */}
          <div style={{ position: 'absolute', width: '100%', height: 1, backgroundColor: 'rgba(94, 211, 243, 0.22)' }} />
          <div style={{ position: 'absolute', width: 1, height: '100%', backgroundColor: 'rgba(94, 211, 243, 0.22)' }} />

          {/* Rotating Phosphor Radar Sweep */}
          <div
            style={{
              position: 'absolute',
              inset: 0,
              borderRadius: '50%',
              background: `conic-gradient(from ${sweepAngle}deg, rgba(56, 189, 248, 0.34) 0deg, rgba(56, 189, 248, 0.08) 38deg, transparent 75deg)`,
            }}
          />

          {/* Lonely Blinking Distress Dot in Vast Empty Ocean */}
          <div style={{ position: 'relative', width: 24, height: 24, display: 'flex', justifyContent: 'center', alignItems: 'center' }}>
            <div
              style={{
                position: 'absolute',
                width: 24 + pulse * 130,
                height: 24 + pulse * 130,
                borderRadius: '50%',
                border: '2px solid rgba(248, 113, 113, 0.75)',
                opacity: 1 - pulse,
              }}
            />
            <div
              style={{
                position: 'absolute',
                width: 24 + pulse2 * 130,
                height: 24 + pulse2 * 130,
                borderRadius: '50%',
                border: '1.5px solid rgba(248, 113, 113, 0.55)',
                opacity: 1 - pulse2,
              }}
            />
            <div
              style={{
                width: 13,
                height: 13,
                borderRadius: '50%',
                backgroundColor: '#EF4444',
                boxShadow: '0 0 22px #EF4444, 0 0 40px rgba(239, 68, 68, 0.85)',
                opacity: frame % 24 < 17 ? 1 : 0.35,
              }}
            />
          </div>
        </div>
      </AbsoluteFill>

      {/* Top Naval Telemetry Header */}
      <div
        style={{
          position: 'absolute',
          top: aspectRatio === '9:16' ? 90 : 48,
          left: aspectRatio === '9:16' ? 48 : 72,
          right: aspectRatio === '9:16' ? 48 : 72,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          letterSpacing: 2.2,
          textTransform: 'uppercase',
        }}
      >
        <div>
          <div style={{ fontSize: aspectRatio === '9:16' ? 22 : 18, color: '#38BDF8', opacity: 0.85 }}>
            US NAVY PACIFIC FLEET ARCHIVE // SHOT {shotId}
          </div>
          <div style={{ fontSize: aspectRatio === '9:16' ? 30 : 28, fontWeight: 700, color: '#E0F2FE', marginTop: 6 }}>
            {headline}
          </div>
        </div>
        <div
          style={{
            padding: '10px 18px',
            border: '1px solid rgba(239, 68, 68, 0.55)',
            backgroundColor: 'rgba(127, 29, 29, 0.28)',
            color: '#FCA5A5',
            fontSize: 18,
            fontWeight: 700,
            borderRadius: 6,
          }}
        >
          SOS: NO SIGNAL
        </div>
      </div>

      {/* Bottom Coordinates & Flatlining Radio Telemetry */}
      <div
        style={{
          position: 'absolute',
          bottom: aspectRatio === '9:16' ? 260 : 135,
          left: aspectRatio === '9:16' ? 48 : 72,
          right: aspectRatio === '9:16' ? 48 : 72,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          borderTop: '1px solid rgba(56, 189, 248, 0.28)',
          paddingTop: 16,
          fontSize: 19,
          letterSpacing: 2,
        }}
      >
        <span style={{ color: '#93C5FD' }}>{coordsText}</span>
        <span style={{ color: '#F87171', fontWeight: 700 }}>{telemetry}</span>
      </div>

      {/* Cinema Vignette */}
      <AbsoluteFill
        style={{
          background: 'radial-gradient(circle at center, transparent 48%, rgba(2, 8, 16, 0.82) 100%)',
          pointerEvents: 'none',
        }}
      />
    </AbsoluteFill>
  );
};
