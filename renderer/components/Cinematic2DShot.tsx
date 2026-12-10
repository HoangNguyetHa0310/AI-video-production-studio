import React from 'react';
import { AbsoluteFill, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { ShotProps } from '../types';

interface Props {
  shot: ShotProps;
  aspectRatio: '16:9' | '9:16';
}

export const Cinematic2DShot: React.FC<Props> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();

  // 1. Deterministic Cinema Camera Rig
  let scale = 1.1;
  let tx = 0;
  let ty = 0;
  let rot = 0;

  switch (shot.camera_motion) {
    case 'shake_push_in': {
      scale = interpolate(frame, [0, durationInFrames], [1.06, 1.2], { extrapolateRight: 'clamp' });
      // Torpedo blast shockwave shake around 22%-48% of shot
      const impactStart = Math.floor(durationInFrames * 0.22);
      const impactEnd = Math.floor(durationInFrames * 0.52);
      if (frame >= impactStart && frame <= impactEnd) {
        const decay = 1 - (frame - impactStart) / Math.max(1, impactEnd - impactStart);
        tx = Math.sin(frame * 1.9) * 18 * decay;
        ty = Math.cos(frame * 2.5) * 13 * decay;
        rot = Math.sin(frame * 1.3) * 1.1 * decay;
      }
      break;
    }
    case 'split_pan_down_up': {
      scale = 1.22;
      const mid = Math.floor(durationInFrames * 0.58);
      ty =
        frame <= mid
          ? interpolate(frame, [0, mid], [42, -52], { extrapolateRight: 'clamp' })
          : interpolate(frame, [mid, durationInFrames], [-52, 26], { extrapolateRight: 'clamp' });
      break;
    }
    case 'topdown_zoom_out': {
      scale = interpolate(frame, [0, durationInFrames], [1.28, 1.02], { extrapolateRight: 'clamp' });
      break;
    }
    case 'closeup_pan': {
      scale = interpolate(frame, [0, durationInFrames], [1.14, 1.22], { extrapolateRight: 'clamp' });
      tx = interpolate(frame, [0, durationInFrames], [-24, 24], { extrapolateRight: 'clamp' });
      break;
    }
    case 'birdseye_descend': {
      scale = interpolate(frame, [0, durationInFrames], [1.03, 1.25], { extrapolateRight: 'clamp' });
      rot = interpolate(frame, [0, durationInFrames], [-1.8, 0.4], { extrapolateRight: 'clamp' });
      ty = interpolate(frame, [0, durationInFrames], [-18, 22], { extrapolateRight: 'clamp' });
      break;
    }
    case 'orbital_dissolve': {
      scale = 1.18;
      tx = interpolate(frame, [0, durationInFrames], [-36, 36], { extrapolateRight: 'clamp' });
      rot = interpolate(frame, [0, durationInFrames], [-1.2, 1.2], { extrapolateRight: 'clamp' });
      break;
    }
    case 'macro_tilt': {
      scale = interpolate(frame, [0, durationInFrames], [1.08, 1.18], { extrapolateRight: 'clamp' });
      rot = interpolate(frame, [0, durationInFrames], [-1.5, 0.8], { extrapolateRight: 'clamp' });
      break;
    }
    case 'establishing_pan_right': {
      scale = 1.2;
      tx = interpolate(frame, [0, durationInFrames], [-58, 58], { extrapolateRight: 'clamp' });
      break;
    }
    case 'slow_zoom_in':
    default: {
      scale = interpolate(frame, [0, durationInFrames], [1.04, 1.16], { extrapolateRight: 'clamp' });
      break;
    }
  }

  // 2. Explosion Flash Overlay if explosion_fire
  let blastFlash = 0;
  if (shot.atmosphere_vfx === 'explosion_fire') {
    const peak = Math.floor(durationInFrames * 0.24);
    if (frame >= peak - 4 && frame <= peak + 22) {
      blastFlash = interpolate(frame, [peak - 4, peak, peak + 22], [0, 0.55, 0], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      });
    }
  }

  return (
    <AbsoluteFill style={{ backgroundColor: '#050911', overflow: 'hidden' }}>
      {/* Main 2D Artwork Layer with Camera Rig */}
      <AbsoluteFill
        style={{
          transform: `scale(${scale}) translate(${tx}px, ${ty}px) rotate(${rot}deg)`,
          transformOrigin: '50% 50%',
        }}
      >
        {shot.asset_rel_path ? (
          <Img
            src={staticFile(shot.asset_rel_path)}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
            }}
          />
        ) : (
          <AbsoluteFill
            style={{
              background: 'radial-gradient(circle at 50% 40%, #152B42 0%, #050B14 100%)',
            }}
          />
        )}
      </AbsoluteFill>

      {/* Atmospheric Particle & Lighting VFX Overlays */}
      {shot.atmosphere_vfx === 'explosion_fire' && (
        <AbsoluteFill style={{ pointerEvents: 'none' }}>
          {/* Fiery Blast Flash */}
          <AbsoluteFill
            style={{
              backgroundColor: '#FF6B1A',
              opacity: blastFlash,
              mixBlendMode: 'screen',
            }}
          />
          {/* Rising Glowing Embers */}
          {Array.from({ length: 18 }).map((_, idx) => {
            const seedX = ((idx * 137) % 92) + 4;
            const speed = 1.6 + (idx % 5) * 0.55;
            const yPos = 105 - (((frame * speed + idx * 45) / fps) * 18) % 115;
            const xDrift = Math.sin(frame * 0.06 + idx) * 22;
            const size = 4 + (idx % 4) * 2.5;
            return (
              <div
                key={idx}
                style={{
                  position: 'absolute',
                  left: `${seedX}%`,
                  top: `${yPos}%`,
                  width: size,
                  height: size,
                  borderRadius: '50%',
                  backgroundColor: idx % 2 === 0 ? '#FB923C' : '#FDE047',
                  boxShadow: '0 0 12px #F97316',
                  transform: `translateX(${xDrift}px)`,
                  opacity: 0.72,
                }}
              />
            );
          })}
        </AbsoluteFill>
      )}

      {(shot.atmosphere_vfx === 'underwater_abyss' || shot.atmosphere_vfx === 'ocean_sharks') && (
        <AbsoluteFill style={{ pointerEvents: 'none' }}>
          {/* Volumetric Underwater Sunbeams */}
          <AbsoluteFill
            style={{
              background:
                'repeating-linear-gradient(112deg, rgba(56, 189, 248, 0.07) 0px, rgba(56, 189, 248, 0.01) 90px, transparent 190px)',
              transform: `translateX(${Math.sin(frame * 0.025) * 35}px)`,
              mixBlendMode: 'screen',
            }}
          />
          {/* Rising Underwater Bubbles */}
          {Array.from({ length: 16 }).map((_, idx) => {
            const seedX = ((idx * 97) % 90) + 5;
            const yPos = 108 - (((frame * (1.2 + (idx % 4) * 0.4) + idx * 55) / fps) * 14) % 118;
            const sz = 6 + (idx % 4) * 4;
            return (
              <div
                key={idx}
                style={{
                  position: 'absolute',
                  left: `${seedX}%`,
                  top: `${yPos}%`,
                  width: sz,
                  height: sz,
                  borderRadius: '50%',
                  border: '1.5px solid rgba(186, 230, 253, 0.45)',
                  backgroundColor: 'rgba(186, 230, 253, 0.12)',
                }}
              />
            );
          })}
        </AbsoluteFill>
      )}

      {shot.atmosphere_vfx === 'dawn_glare' && (
        <AbsoluteFill
          style={{
            background:
              'radial-gradient(circle at 75% 28%, rgba(251, 146, 60, 0.28) 0%, rgba(234, 88, 12, 0.08) 45%, transparent 72%)',
            opacity: 0.8 + 0.2 * Math.sin(frame * 0.05),
            mixBlendMode: 'screen',
            pointerEvents: 'none',
          }}
        />
      )}

      {/* Cinema Anamorphic Vignette */}
      <AbsoluteFill
        style={{
          background: 'radial-gradient(circle at center, transparent 52%, rgba(2, 6, 14, 0.78) 100%)',
          pointerEvents: 'none',
        }}
      />
    </AbsoluteFill>
  );
};
