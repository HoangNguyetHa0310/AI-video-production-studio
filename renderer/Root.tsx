import React from 'react';
import { Composition } from 'remotion';
import { DocumentaryVideo } from './DocumentaryVideo';
import { DocumentaryCompositionProps } from './types';
import { CretaceousCoast } from './components/CretaceousCoast';
import { ParallaxWalk } from './components/ParallaxWalk';

const defaultProps: DocumentaryCompositionProps = {
  projectId: 'preview',
  title: 'USS Indianapolis: Shadows Below',
  subtitle_en: 'July 30, 1945',
  aspectRatio: '16:9',
  subtitlesEnabled: true,
  totalDurationSec: 12,
  shots: [
    {
      shot_id: '1.3',
      timing_hint: '0:00 - 0:06',
      narration_vi: '',
      narration_en: 'No distress signal ever reached shore. Nobody knew where they were.',
      visual_description_vi: '',
      shot_type: 'motion_graphic',
      art_prompt_en: '',
      atmosphere_vfx: 'none',
      camera_motion: 'topdown_zoom_out',
      duration_sec: 6,
      start_sec: 0,
      end_sec: 6,
      word_timestamps: [],
      motion_graphic: {
        template: 'naval_radar_map',
        bg_color: '#081B29',
        accent_color: '#EF4444',
        headline: 'PHILIPPINE SEA — LAST KNOWN POSITION',
        subheadline: '',
        quote_text: '',
        attribution: '',
        telemetry_label: 'SOS SIGNAL: NONE RECEIVED',
        coordinates: "12°02'N 134°48'E",
        stat_value: '',
      },
    },
  ],
};

export const RemotionRoot: React.FC = () => {
  const fps = 30;
  return (
    <>
      <Composition
        id="CretaceousCoast"
        component={CretaceousCoast}
        durationInFrames={310}
        fps={30}
        width={1280}
        height={720}
      />
      <Composition
        id="CretaceousCoastVertical"
        component={CretaceousCoast}
        durationInFrames={310}
        fps={30}
        width={720}
        height={1280}
      />
      <Composition
        id="ParallaxWalk"
        component={ParallaxWalk}
        durationInFrames={300}
        fps={30}
        width={1920}
        height={1080}
        defaultProps={{ shotSeconds: 10, seed: 'preview', aspectRatio: '16:9' }}
      />
      <Composition
        id="ParallaxWalkVertical"
        component={ParallaxWalk}
        durationInFrames={300}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={{ shotSeconds: 10, seed: 'preview', aspectRatio: '9:16' }}
      />
      <Composition
        id="Documentary16x9"
        component={DocumentaryVideo as unknown as React.FC<Record<string, unknown>>}
        durationInFrames={360}
        fps={fps}
        width={1920}
        height={1080}
        defaultProps={defaultProps as unknown as Record<string, unknown>}
        calculateMetadata={({ props }) => {
          const typed = props as unknown as DocumentaryCompositionProps;
          const totalFrames = Math.max(60, Math.ceil((typed.totalDurationSec || 10) * fps));
          return {
            durationInFrames: totalFrames,
            width: typed.aspectRatio === '9:16' ? 1080 : 1920,
            height: typed.aspectRatio === '9:16' ? 1920 : 1080,
          };
        }}
      />
    </>
  );
};
