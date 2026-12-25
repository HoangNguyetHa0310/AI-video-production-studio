import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { CaptionVisualStyle, CompositionStyle, WordTimestamp } from '../types';
import { activeCaption, groupCaptions } from '../captions';

interface Props {
  words: WordTimestamp[];
  narration: string;
  aspectRatio: '16:9' | '9:16';
  bouzuuStyle?: boolean;
  style?: CompositionStyle | null;
}

export const CaptionsOverlay: React.FC<Props> = ({
  words,
  narration,
  aspectRatio,
  bouzuuStyle = false,
  style,
}) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const cues = React.useMemo(() => groupCaptions(words ?? [], narration, aspectRatio), [words, narration, aspectRatio]);
  const current = activeCaption(cues, (frame * 1000) / fps);
  if (!current) return null;

  const portrait = aspectRatio === '9:16';
  const maxWidth = width * (portrait ? 0.81 : 0.78);
  const longest = Math.max(...current.cue.lines.map((line) => line.map((w) => w.text).join(' ').length));
  const fontSize = Math.min(46, (maxWidth - 64) / (longest * 0.66));

  const resolvedStyle: CaptionVisualStyle =
    style?.style_dna?.caption_style || (bouzuuStyle ? 'white_box' : 'karaoke_pill');
  const accent = style?.accent_color || '#FBBF24';
  const ink = style?.style_dna?.ink_color || '#111416';
  const hasRealWordTiming = !['estimated', 'phrase_estimate'].includes(words[0]?.source ?? '');

  const boxStyles: Record<CaptionVisualStyle, React.CSSProperties> = {
    white_box: {
      backgroundColor: 'rgba(255, 255, 255, 0.96)',
      padding: '10px 26px',
      borderRadius: 6,
      border: `2.5px solid ${ink}`,
      boxShadow: '0 4px 16px rgba(0,0,0,0.45)',
    },
    dark_glass: {
      backgroundColor: 'rgba(8, 13, 23, 0.88)',
      padding: '11px 26px',
      borderRadius: 10,
      border: '1px solid rgba(148, 163, 184, 0.25)',
      boxShadow: '0 6px 20px rgba(0,0,0,0.5)',
    },
    karaoke_pill: {
      backgroundColor: 'rgba(6, 11, 19, 0.82)',
      padding: '12px 28px',
      borderRadius: 14,
      border: '1px solid rgba(255,255,255,0.12)',
    },
    minimal_clean: {
      backgroundColor: 'rgba(15, 23, 42, 0.90)',
      padding: '10px 24px',
      borderRadius: 8,
      border: `1.5px solid ${accent}`,
      boxShadow: '0 4px 14px rgba(15,23,42,0.22)',
    },
  };

  return (
    <AbsoluteFill
      style={{
        justifyContent: 'flex-end',
        alignItems: 'center',
        paddingBottom: portrait ? 264 : 54,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          maxWidth,
          ...boxStyles[resolvedStyle],
          fontFamily: style?.font_family || 'Inter, Helvetica Neue, Arial, sans-serif',
          fontSize,
          fontWeight: 700,
          lineHeight: 1.32,
          textAlign: 'center',
          whiteSpace: 'nowrap',
        }}
      >
        {current.cue.lines.map((line, row) => (
          <div key={row}>
            {line.map((word, i) => {
              let wordColor = '#F8FAFC';
              if (resolvedStyle === 'white_box') {
                wordColor = ink;
              } else if (word === current.active && hasRealWordTiming) {
                wordColor = resolvedStyle === 'karaoke_pill' ? '#FBBF24' : accent;
              }
              return (
                <span key={i} style={{ color: wordColor }}>
                  {i > 0 ? ' ' : ''}
                  {word.text}
                </span>
              );
            })}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
