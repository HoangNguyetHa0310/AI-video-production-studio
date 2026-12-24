import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { WordTimestamp } from '../types';
import { activeCaption, groupCaptions } from '../captions';

interface Props {
  words: WordTimestamp[];
  narration: string;
  aspectRatio: '16:9' | '9:16';
  bouzuuStyle?: boolean;
}

export const CaptionsOverlay: React.FC<Props> = ({ words, narration, aspectRatio, bouzuuStyle = false }) => {
  const frame = useCurrentFrame();
  const { fps, width } = useVideoConfig();
  const cues = React.useMemo(() => groupCaptions(words ?? [], narration, aspectRatio), [words, narration, aspectRatio]);
  const current = activeCaption(cues, frame * 1000 / fps);
  if (!current) return null;
  const portrait = aspectRatio === '9:16';
  const maxWidth = width * (portrait ? 0.81 : 0.78);
  const longest = Math.max(...current.cue.lines.map(line => line.map(w => w.text).join(' ').length));
  const fontSize = Math.min(46, (maxWidth - 64) / (longest * 0.66));
  return (
    <AbsoluteFill style={{
      justifyContent: 'flex-end', alignItems: 'center', paddingBottom: portrait ? 264 : 54,
      pointerEvents: 'none',
    }}>
      <div style={{
        maxWidth,
        backgroundColor: bouzuuStyle ? 'rgba(255, 255, 255, 0.96)' : 'rgba(6, 11, 19, 0.82)',
        padding: bouzuuStyle ? '10px 26px' : '12px 28px',
        borderRadius: bouzuuStyle ? 6 : 14,
        border: bouzuuStyle ? '2px solid #111416' : '1px solid rgba(255,255,255,0.12)',
        boxShadow: bouzuuStyle ? '0 4px 16px rgba(0,0,0,0.45)' : 'none',
        fontFamily: 'Inter, Helvetica Neue, Arial, sans-serif', fontSize,
        fontWeight: 700, lineHeight: 1.32, textAlign: 'center', whiteSpace: 'nowrap',
      }}>
        {current.cue.lines.map((line, row) => (
          <div key={row}>
            {line.map((word, i) => (
              <span key={i} style={{
                color: bouzuuStyle
                  ? '#111416'
                  : (word === current.active && !['estimated', 'phrase_estimate'].includes(words[0]?.source ?? '') ? '#FBBF24' : '#F8FAFC'),
              }}>
                {i > 0 ? ' ' : ''}{word.text}
              </span>
            ))}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
