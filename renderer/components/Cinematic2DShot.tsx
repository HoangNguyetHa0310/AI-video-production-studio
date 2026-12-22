import React from 'react';
import { AbsoluteFill, Img, OffthreadVideo, interpolate, staticFile, useCurrentFrame, useVideoConfig } from 'remotion';
import { ShotProps } from '../types';
import {
  buildCameraPath,
  coverScale,
  handheldDrift,
  impactShake,
  sampleCamera,
  seedFromString,
  type ResolvedFraming,
} from '../camera';

const media = (path: string) => path.startsWith('/media/') ? path : staticFile(path);

interface Props {
  shot: ShotProps;
  aspectRatio: '16:9' | '9:16';
}

const FLAT_FRAMING: ResolvedFraming = { scale: 1, x: 0, y: 0, rot: 0 };

function combine(a: ResolvedFraming, b: ResolvedFraming): ResolvedFraming {
  return {
    scale: a.scale * b.scale,
    x: a.x + b.x,
    y: a.y + b.y,
    rot: a.rot + b.rot,
  };
}

export const Cinematic2DShot: React.FC<Props> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  // The sequence includes extra cross-fade frames after the narration ends.
  const durationSec = Math.max(0.1, shot.duration_sec);
  const durationInFrames = Math.round(durationSec * fps);
  const progress = Math.min(1, frame / (durationSec * fps));

  const active = shot.sub_shots?.find(s => frame/fps >= s.start_sec && frame/fps < s.end_sec);
  const motion = active?.camera_motion || shot.camera_motion;
  const local = motion !== shot.camera_motion && active;
  const path = React.useMemo(
    () => buildCameraPath(motion, local ? undefined : shot.beats, local ? local.end_sec - local.start_sec : durationSec, shot.limit_zoom),
    [motion, local, shot.beats, durationSec, shot.limit_zoom],
  );
  const key = sampleCamera(path, local ? (frame/fps - local.start_sec) / (local.end_sec - local.start_sec) : progress);
  const camera: ResolvedFraming = {
    scale: key.scale,
    x: key.x * width,
    y: key.y * height,
    rot: key.rot,
  };
  const rig = combine(
    combine(camera, handheldDrift(frame, fps, seedFromString(shot.shot_id))),
    // 2. Explosion shockwave shake (only for the blast preset)
    shot.camera_motion === 'shake_push_in' ? impactShake(frame, durationInFrames) : FLAT_FRAMING,
  );

  // 2.5 Resolve active SubShot artwork (if the shot has multi-image sub-shots)
  const currentSec = frame / fps;
  const subShots = (shot.sub_shots || []).filter((s) => Boolean(s.asset_rel_path));
  let activeAsset = shot.asset_rel_path;
  let prevAsset: string | undefined;
  let crossFadeOpacity = 1;
  if (subShots.length > 0) {
    const activeIdx = Math.max(
      0,
      subShots.findIndex((s, i) =>
        currentSec >= s.start_sec && (currentSec < s.end_sec || i === subShots.length - 1),
      ),
    );
    const currentSub = subShots[activeIdx] || subShots[0];
    activeAsset = currentSub.asset_rel_path || shot.asset_rel_path;
    if (activeIdx > 0) {
      const elapsedInSub = Math.max(0, currentSec - currentSub.start_sec);
      if (elapsedInSub < 0.35) {
        prevAsset = subShots[activeIdx - 1].asset_rel_path || shot.asset_rel_path;
        crossFadeOpacity = prevAsset === activeAsset ? 1 : interpolate(elapsedInSub, [0, 0.35], [0, 1], {
          extrapolateLeft: 'clamp',
          extrapolateRight: 'clamp',
        });
      }
    }
  }

  // 3. Explosion Flash Overlay if explosion_fire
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
          transform: `translate(${rig.x}px, ${rig.y}px) scale(${coverScale(rig, width, height)}) rotate(${rig.rot}deg)`,
          transformOrigin: '50% 50%',
        }}
      >
        {prevAsset && prevAsset !== activeAsset && (
          <Img
            src={media(prevAsset)}
            style={{
              position: 'absolute',
              inset: 0,
              width: '100%',
              height: '100%',
              objectFit: 'cover',
            }}
          />
        )}
        {activeAsset ? (
          <Img
            src={media(activeAsset)}
            style={{
              width: '100%',
              height: '100%',
              objectFit: 'cover',
              opacity: crossFadeOpacity,
            }}
          />
        ) : (
          <AbsoluteFill
            style={{
              background: 'radial-gradient(circle at 50% 40%, #152B42 0%, #050B14 100%)',
            }}
          />
        )}
        {shot.hero_rel_path && frame < 4.85 * fps && (
          <OffthreadVideo muted src={media(shot.hero_rel_path)} style={{
            position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'cover',
            opacity: interpolate(frame / fps, [4.25, 4.85], [1, 0], { extrapolateLeft: 'clamp' }),
          }} />
        )}
      </AbsoluteFill>

      {/* Subtle Cinematic Light Sweep Sheen */}
      <AbsoluteFill
        style={{
          pointerEvents: 'none',
          background: `linear-gradient(115deg, transparent ${interpolate(progress, [0, 1], [-30, 85])}%, rgba(255,255,255,0.06) ${interpolate(progress, [0, 1], [-10, 105])}%, transparent ${interpolate(progress, [0, 1], [10, 125])}%)`,
          mixBlendMode: 'screen',
        }}
      />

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
