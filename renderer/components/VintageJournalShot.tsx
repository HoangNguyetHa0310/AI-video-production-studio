import React from 'react';
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import { MotionGraphicSpec } from '../types';

interface Props {
  spec: MotionGraphicSpec;
  aspectRatio: '16:9' | '9:16';
}

export const VintageJournalShot: React.FC<Props> = ({ spec, aspectRatio }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  const paperColor = spec.bg_color && spec.bg_color.startsWith('#') ? spec.bg_color : '#F2EAD3';
  const redInk = spec.accent_color && spec.accent_color.startsWith('#') ? spec.accent_color : '#C93B2B';

  const quote =
    spec.quote_text ||
    '“The Oceanic Whitetip is, without question, the most dangerous of all sharks.”';
  const attribution = spec.attribution || '— Jacques-Yves Cousteau, Commander of RV Calypso (1956)';
  const headerTitle = spec.headline || 'JOURNAL DE BORD  •  ARCHIVES MARITIMES (1956)';

  // Macro tilt & slow camera drift across the page
  const tiltRotate = interpolate(frame, [0, durationInFrames], [-2.2, 0.8]);
  const scale = interpolate(frame, [0, durationInFrames], [1.03, 1.13]);
  const translateY = interpolate(frame, [0, durationInFrames], [18, -16]);

  // Progressive ink handwriting reveal from 8% to 66% of shot
  const revealEnd = Math.max(20, Math.floor(durationInFrames * 0.64));
  const charsShown = Math.floor(
    interpolate(frame, [Math.floor(fps * 0.4), revealEnd], [0, quote.length], {
      extrapolateLeft: 'clamp',
      extrapolateRight: 'clamp',
    })
  );
  const visibleQuote = quote.slice(0, charsShown);

  // Decisive crimson underline stroke starting at 68% of shot
  const underlineStart = Math.floor(durationInFrames * 0.67);
  const underlineProgress = spring({
    frame: Math.max(0, frame - underlineStart),
    fps,
    config: { damping: 18, stiffness: 95, mass: 0.8 },
  });

  const attrOpacity = interpolate(
    frame,
    [Math.floor(durationInFrames * 0.58), Math.floor(durationInFrames * 0.75)],
    [0, 1],
    { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' }
  );

  const isPortrait = aspectRatio === '9:16';

  return (
    <AbsoluteFill
      style={{
        background: 'radial-gradient(circle at 50% 42%, #2C1E16 0%, #170F0A 68%, #0B0705 100%)',
        justifyContent: 'center',
        alignItems: 'center',
        overflow: 'hidden',
      }}
    >
      {/* Subtle Wood Grain Lines on Captain's Desk */}
      <AbsoluteFill style={{ opacity: 0.16 }}>
        {Array.from({ length: 14 }).map((_, i) => (
          <div
            key={i}
            style={{
              position: 'absolute',
              top: `${i * 7.5}%`,
              left: 0,
              right: 0,
              height: 2,
              background: 'linear-gradient(90deg, transparent, #6B442A, transparent)',
            }}
          />
        ))}
      </AbsoluteFill>

      {/* Vintage Logbook Card (#F2EAD3) with Macro Tilt */}
      <div
        style={{
          width: isPortrait ? '88%' : '74%',
          maxWidth: 1320,
          minHeight: isPortrait ? 920 : 620,
          backgroundColor: paperColor,
          borderRadius: 8,
          padding: isPortrait ? '74px 60px' : '68px 96px',
          boxShadow: '0 38px 90px rgba(0, 0, 0, 0.78), inset 0 0 85px rgba(139, 108, 66, 0.26)',
          border: '1px solid #D5C5A3',
          position: 'relative',
          transform: `perspective(1400px) rotateX(4deg) rotateZ(${tiltRotate}deg) scale(${scale}) translateY(${translateY}px)`,
          display: 'flex',
          flexDirection: 'column',
          justifyContent: 'space-between',
        }}
      >
        {/* Ruled Horizontal Notebook Lines */}
        <div style={{ position: 'absolute', inset: '110px 0 70px 0', pointerEvents: 'none' }}>
          {Array.from({ length: 11 }).map((_, idx) => (
            <div
              key={idx}
              style={{
                height: isPortrait ? 66 : 46,
                borderBottom: '1px solid rgba(110, 92, 68, 0.22)',
              }}
            />
          ))}
        </div>

        {/* Left Margin Red Vertical Line */}
        <div
          style={{
            position: 'absolute',
            top: 0,
            bottom: 0,
            left: isPortrait ? 44 : 72,
            width: 2,
            backgroundColor: 'rgba(201, 59, 43, 0.28)',
          }}
        />

        {/* Archival Header */}
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            borderBottom: '2px solid rgba(62, 46, 30, 0.35)',
            paddingBottom: 16,
            fontFamily: "'Courier New', monospace",
            color: '#5A4632',
            fontSize: isPortrait ? 20 : 19,
            letterSpacing: 2.5,
            fontWeight: 700,
            zIndex: 2,
          }}
        >
          <span>{headerTitle}</span>
          <span>REF. C-1956</span>
        </div>

        {/* Handwritten / Serif Italic Quote + Crimson Underline (#C93B2B) */}
        <div style={{ position: 'relative', zIndex: 2, margin: '36px 0' }}>
          <div
            style={{
              fontFamily: "'Georgia', 'Times New Roman', serif",
              fontStyle: 'italic',
              fontSize: isPortrait ? 48 : 52,
              lineHeight: 1.48,
              color: '#1E1915',
              fontWeight: 500,
              letterSpacing: 0.4,
              minHeight: isPortrait ? 260 : 170,
            }}
          >
            {visibleQuote}
            {charsShown < quote.length && (
              <span style={{ color: '#4A3B2C', opacity: 0.75 }}>|</span>
            )}
          </div>

          {/* Decisive Red Fountain Pen Underline (#C93B2B) */}
          <svg
            width="100%"
            height="36"
            viewBox="0 0 900 36"
            preserveAspectRatio="none"
            style={{ marginTop: 10, overflow: 'visible' }}
          >
            <path
              d="M 8 20 Q 240 10, 470 18 T 885 15"
              fill="none"
              stroke={redInk}
              strokeWidth="7.5"
              strokeLinecap="round"
              strokeDasharray="920"
              strokeDashoffset={920 * (1 - underlineProgress)}
              style={{ filter: 'drop-shadow(0 2px 3px rgba(201, 59, 43, 0.35))' }}
            />
            <path
              d="M 45 29 Q 310 23, 680 27"
              fill="none"
              stroke={redInk}
              strokeWidth="3.5"
              strokeLinecap="round"
              strokeDasharray="660"
              strokeDashoffset={660 * (1 - Math.max(0, (underlineProgress - 0.35) / 0.65))}
              opacity={0.82}
            />
          </svg>
        </div>

        {/* Author Attribution */}
        <div
          style={{
            zIndex: 2,
            opacity: attrOpacity,
            textAlign: 'right',
            fontFamily: "'Georgia', serif",
            fontSize: isPortrait ? 26 : 27,
            fontWeight: 700,
            color: '#3B2D20',
            letterSpacing: 0.6,
          }}
        >
          {attribution}
        </div>
      </div>

      {/* Warm Desk Lamp Vignette */}
      <AbsoluteFill
        style={{
          background: 'radial-gradient(circle at 50% 48%, rgba(255, 214, 153, 0.08) 0%, rgba(5, 3, 2, 0.72) 100%)',
          pointerEvents: 'none',
        }}
      />
    </AbsoluteFill>
  );
};
