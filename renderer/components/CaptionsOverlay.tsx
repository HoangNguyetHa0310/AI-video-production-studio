import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { WordTimestamp } from '../types';

interface Props {
  words: WordTimestamp[];
  aspectRatio: '16:9' | '9:16';
}

export const CaptionsOverlay: React.FC<Props> = ({ words, aspectRatio }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  if (!words || words.length === 0) {
    return null;
  }

  const currentMs = (frame / fps) * 1000;
  const groupSize = aspectRatio === '9:16' ? 5 : 8;

  // Find active word or closest upcoming/recent group
  let activeIdx = words.findIndex((w) => currentMs >= w.start_ms && currentMs <= w.end_ms + 220);
  if (activeIdx === -1) {
    // Check if between two words within the spoken phrase
    for (let i = 0; i < words.length - 1; i++) {
      if (currentMs > words[i].end_ms && currentMs < words[i + 1].start_ms && currentMs - words[i].end_ms < 650) {
        activeIdx = i;
        break;
      }
    }
  }

  if (activeIdx === -1) {
    return null;
  }

  const groupStart = Math.floor(activeIdx / groupSize) * groupSize;
  const groupWords = words.slice(groupStart, groupStart + groupSize);
  const isPortrait = aspectRatio === '9:16';

  return (
    <AbsoluteFill
      style={{
        justifyContent: 'flex-end',
        alignItems: 'center',
        paddingBottom: isPortrait ? 145 : 54,
        pointerEvents: 'none',
      }}
    >
      <div
        style={{
          maxWidth: isPortrait ? '88%' : '78%',
          backgroundColor: 'rgba(6, 11, 19, 0.76)',
          backdropFilter: 'blur(8px)',
          padding: isPortrait ? '18px 28px' : '14px 30px',
          borderRadius: 14,
          border: '1px solid rgba(255, 255, 255, 0.12)',
          boxShadow: '0 14px 36px rgba(0, 0, 0, 0.65)',
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'center',
          gap: isPortrait ? '10px 12px' : '8px 11px',
        }}
      >
        {groupWords.map((w, idx) => {
          const globalIdx = groupStart + idx;
          const isCurrent = globalIdx === activeIdx;
          return (
            <span
              key={`${globalIdx}-${w.word}`}
              style={{
                fontFamily: "'Inter', 'Helvetica Neue', Arial, sans-serif",
                fontSize: isPortrait ? 42 : 34,
                fontWeight: isCurrent ? 800 : 600,
                color: isCurrent ? '#FBBF24' : '#F8FAFC',
                transform: isCurrent ? 'scale(1.06)' : 'scale(1)',
                textShadow: isCurrent
                  ? '0 2px 16px rgba(251, 191, 36, 0.55)'
                  : '0 2px 8px rgba(0, 0, 0, 0.9)',
                transition: 'color 0.08s ease',
              }}
            >
              {w.word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
