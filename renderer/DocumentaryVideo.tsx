import { LineArtShot } from './components/LineArtShot';
import { BouzuuComicShot } from './components/BouzuuComicShot';
import React from 'react';
import { AbsoluteFill, Sequence, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import { DocumentaryCompositionProps, ShotProps, CharacterProfile } from './types';
import { inferProjectFallbackCast } from './characterCast';
import { Cinematic2DShot } from './components/Cinematic2DShot';
import { NavalRadarMapShot } from './components/NavalRadarMapShot';
import { VintageJournalShot } from './components/VintageJournalShot';
import { DataInfographicShot } from './components/DataInfographicShot';
import { ExplainerCardShot } from './components/ExplainerCardShot';
import { StarTrailRace } from './components/StarTrailRace';
import { CaptionsOverlay } from './components/CaptionsOverlay';
import { CretaceousCoast } from './components/CretaceousCoast';
import { StoryGraphic } from './components/StoryGraphic';
import { AnimatedScene } from './components/AnimatedScene';
import { ParallaxWalk } from './components/ParallaxWalk';

const ShotContainer: React.FC<{
  shot: ShotProps;
  characters: CharacterProfile[];
  style?: DocumentaryCompositionProps['style'];
  aspectRatio: '16:9' | '9:16';
  subtitlesEnabled: boolean;
  isFirst: boolean;
  isLast: boolean;
}> = ({ shot, characters, style, aspectRatio, subtitlesEnabled, isFirst, isLast }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();

  // Smooth cinema cross-fade in/out
  const fadeFrames = 12;
  const opacityIn = isFirst
    ? interpolate(frame, [0, 18], [0, 1], { extrapolateRight: 'clamp' })
    : interpolate(frame, [0, fadeFrames], [0, 1], { extrapolateRight: 'clamp' });
  const opacityOut = isLast
    ? interpolate(frame, [Math.max(0, durationInFrames - 24), durationInFrames], [1, 0], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })
    : 1;

  const renderVisual = () => {
    if (shot.shot_type === 'motion_graphic') {
      switch (shot.motion_graphic?.template) {
        case 'map_focus':
        case 'quote_card':
        case 'network':
        case 'timeline':
          return <StoryGraphic spec={shot.motion_graphic} />;
        case 'naval_radar_map':
          return <NavalRadarMapShot spec={shot.motion_graphic} aspectRatio={aspectRatio} />;
        case 'vintage_journal_quote':
          return <VintageJournalShot cues={shot.event_times} spec={shot.motion_graphic} aspectRatio={aspectRatio} />;
        case 'data_stat_card':
          return <DataInfographicShot spec={shot.motion_graphic} aspectRatio={aspectRatio} />;
        case 'explainer_card':
          return <ExplainerCardShot style={style} spec={shot.motion_graphic} aspectRatio={aspectRatio} />;
        case 'star_trail_race':
          return shot.motion_graphic.data_race?.keyframes.length && shot.motion_graphic.data_race.entities.length
            ? <StarTrailRace style={style} spec={shot.motion_graphic.data_race} aspectRatio={aspectRatio} />
            : null;
        default:
          return <Cinematic2DShot shot={shot} aspectRatio={aspectRatio} />;
      }
    }
    if (shot.scene_template === 'bouzuu_comic') return <BouzuuComicShot shot={shot} characters={characters} style={style} />;
    if (shot.scene_template === 'line_art') return <LineArtShot shot={shot} characters={characters} />;
    if (['signal_network', 'orbital_system', 'control_room'].includes(shot.scene_template ?? '')) {
      return <AnimatedScene shot={shot} />;
    }
    if (shot.scene_template === 'cretaceous_coast') {
      return <CretaceousCoast shotSeconds={shot.duration_sec} />;
    }
    if (shot.scene_template === 'parallax_city_walk') {
      return (
        <ParallaxWalk
          shotSeconds={shot.duration_sec}
          seed={shot.shot_id}
          content={shot.scene_content}
          aspectRatio={aspectRatio}
        />
      );
    }
    return <Cinematic2DShot shot={shot} aspectRatio={aspectRatio} />;
  };

  return (
    <AbsoluteFill style={{ opacity: (shot.scene_template === 'line_art' || shot.scene_template === 'bouzuu_comic') ? 1 : opacityIn * opacityOut }}>
      {renderVisual()}
      {subtitlesEnabled && (
        <CaptionsOverlay
          narration={shot.narration_en}
          words={shot.word_timestamps}
          aspectRatio={aspectRatio}
          bouzuuStyle={shot.scene_template === 'bouzuu_comic'}
          style={style}
        />
      )}
    </AbsoluteFill>
  );
};

export const DocumentaryVideo: React.FC<DocumentaryCompositionProps> = ({
  shots,
  characters,
  style,
  aspectRatio,
  subtitlesEnabled,
}) => {
  const { fps } = useVideoConfig();
  const overlapFrames = 10;
  const lockedCast = React.useMemo(
    () => (characters && characters.length ? characters : inferProjectFallbackCast(shots)),
    [characters, shots],
  );

  let cursorSec = 0;

  return (
    <AbsoluteFill style={{ backgroundColor: '#030712' }}>
      {shots.map((shot, idx) => {
        const seqFrom = Math.round(cursorSec * fps);
        cursorSec += shot.duration_sec;
        const baseFrames = Math.max(1, Math.round(cursorSec * fps) - seqFrom);
        const seqDuration = idx < shots.length - 1 ? baseFrames + overlapFrames : baseFrames;

        return (
          <Sequence key={shot.shot_id + '-' + idx} from={seqFrom} durationInFrames={seqDuration}>
            <ShotContainer
              shot={shot}
              characters={lockedCast}
              style={style}
              aspectRatio={aspectRatio}
              subtitlesEnabled={subtitlesEnabled}
              isFirst={idx === 0}
              isLast={idx === shots.length - 1}
            />
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};
