import React from 'react';
import {createRoot} from 'react-dom/client';
import {Player, type PlayerRef} from '@remotion/player';
import {AbsoluteFill, Audio, Sequence} from 'remotion';
import {DocumentaryVideo} from './DocumentaryVideo';
import type {DocumentaryCompositionProps} from './types';

const fps = 30;
type Props = {project: DocumentaryCompositionProps};
const Preview: React.FC<Props> = ({project}) => (
  <AbsoluteFill>
    <DocumentaryVideo {...project}/>
    {project.shots.map(shot => (
      <Sequence key={shot.shot_id} from={Math.round(shot.start_sec * fps)}
        durationInFrames={Math.max(1, Math.round(shot.duration_sec * fps))}>
        {shot.sfx_url && <Audio src={shot.sfx_url} volume={.35}/>}
        {shot.voice_url && <Sequence from={Math.round(.25 * fps)}>
          <Audio src={shot.voice_url}/>
        </Sequence>}
      </Sequence>
    ))}
  </AbsoluteFill>
);

export function openPreview(element: HTMLElement, project: DocumentaryCompositionProps, onTime?: (seconds: number) => void) {
  const vertical = project.aspectRatio === '9:16';
  const asset = (path?: string | null) => path ? '/media/' + path : undefined;
  for (const shot of project.shots) {
    shot.asset_rel_path = asset(shot.asset_rel_path);
    shot.hero_rel_path = asset(shot.hero_rel_path);
    for (const sub of shot.sub_shots || []) sub.asset_rel_path = asset(sub.asset_rel_path);
  }
  const duration = Math.max(1, Math.ceil(project.totalDurationSec * fps));
  const root = createRoot(element);
  let player: PlayerRef | null = null;
  const updateTime = (event: {detail: {frame: number}}) => onTime?.(event.detail.frame / fps);
  const attach = (next: PlayerRef | null) => {
    player?.removeEventListener('timeupdate', updateTime);
    player = next;
    player?.addEventListener('timeupdate', updateTime);
  };
  root.render(<Player ref={attach} component={Preview} inputProps={{project}} controls
    compositionWidth={vertical ? 1080 : 1920} compositionHeight={vertical ? 1920 : 1080}
    fps={fps} durationInFrames={duration} numberOfSharedAudioTags={6}
    style={{width:'100%', maxWidth: vertical ? 270 : 900, margin:'auto'}}/>);
  return {
    seek: (seconds: number) => player?.seekTo(Math.min(duration-1, Math.max(0, Math.round(seconds * fps)))),
    close: () => root.unmount(),
  };
}
