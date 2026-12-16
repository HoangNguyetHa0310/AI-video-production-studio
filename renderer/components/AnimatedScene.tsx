import React from 'react';
import { AbsoluteFill, Easing, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';
import type { ShotProps } from '../types';
import { SignalNetwork } from './StoryGraphic';
import { cityCamera } from '../camera';

type Props = { shot: ShotProps };

export const AnimatedScene: React.FC<Props> = ({ shot }) => {
  const frame = useCurrentFrame();
  const { width, height, fps, durationInFrames } = useVideoConfig();
  const content = shot.scene_content ?? {};
  const { accent = '#67D4CB', lighting = 'night', count = 3, speed = 1, action = 'steady' } = content;
  const t = frame * speed / fps;
  const p = frame / durationInFrames;
  const uid = React.useId();
  const camera = cityCamera(frame, fps, durationInFrames, shot.shot_id);
  const portrait = height > width;
  const daylight = lighting === 'day';
  const room = shot.scene_template === 'control_room';
  const door = interpolate(p, [0.18, 0.88], [0, 1], {
    easing: Easing.inOut(Easing.cubic), extrapolateLeft: 'clamp', extrapolateRight: 'clamp',
  });
  const open = action === 'opening' ? door : action === 'closing' ? 1 - door : 0.82;
  const span = portrait ? 860 : 1560;
  return (
    <AbsoluteFill style={{
      background: `radial-gradient(ellipse at 50% 42%, ${accent}4D, #091623 72%)`,
      fontFamily: 'Helvetica Neue, Arial, sans-serif', overflow: 'hidden',
      transform: `translate(${camera.x}px, ${camera.y}px) scale(${camera.scale})`,
    }}>
      {shot.scene_template === 'signal_network' ? <SignalNetwork content={content} /> : (
        <svg width={width} height={height} viewBox={portrait ? '0 -260 1080 1920' : '0 0 1920 1080'}>
          <defs>
            <radialGradient id={uid + 'planet'} cx="24%" cy="24%" r="72%">
              <stop stopColor="#FCF6D6" /><stop offset="0.26" stopColor={accent} />
              <stop offset="0.73" stopColor="#183951" /><stop offset="1" stopColor="#080F1C" />
            </radialGradient>
            <linearGradient id={uid + 'sky'} x1="0" y1="0" x2="0" y2="1">
              <stop stopColor={daylight ? '#537B94' : '#081427'} />
              <stop offset="1" stopColor={daylight ? '#FFDF9D' : lighting === 'dusk' ? '#CA7652' : '#37637D'} />
            </linearGradient>
          </defs>
          {room ? <g transform={`translate(${width / 2} ${portrait ? 116 : 0})`}>
            <rect x={-span / 2} y="65" width={span} height="688" fill={`url(#${uid}sky)`} />
            {Array.from({ length: 24 }, (_, i) => (
              <g key={i} transform={`translate(${(i / 24 - 0.5) * span} ${270 + 90 * Math.sin(i * 53)})`}>
                <rect width={span / 24 - 3} height="378" fill="#132D42" opacity={0.52} />
                {Array.from({length: 7}, (_, j) => <rect key={j} x="9" y={18 + j * 36} width={span / 24 - 18} height="5"
                  fill={accent} opacity={0.4 + Math.sin(i + j * 2 + t * 1.4) * 0.32} />)}
              </g>
            ))}
            <rect x="-1000" y="615" width="2000" height="900" fill="#0D1C2B" />
            {[-1, 1].map(side => (
              <g key={side} transform={`scale(${side} 1) translate(${open * span * 0.47} 0)`}>
                <rect y="46" width={span} height="640" fill="#142637" stroke="#324557" strokeWidth="16" />
                <rect x="12" y="54" width="5" height="620" fill={accent} />
                {Array.from({length: 10}, (_, i) => <rect key={i} x="50" y={95 + i * 52} width={span * 0.4} height="32" fill="#0B1726" />)}
                <rect x="30" y="395" width="74" height="10" fill={accent} />
              </g>
            ))}
            <rect x={-span / 2} y="40" width={span} height="26" fill="#040E19" />
            <rect x={-span * 0.35} y="56" width={span * 0.7} height="5" fill={accent} />
            {Array.from({ length: count }, (_, i) => {
              const x = ((i + 0.5) / count - 0.5) * span;
              const size = Math.min(1.15, span / count / 334);
              const lean = Math.sin(0.72 * t + i * 2);
              return (
                <g key={i} transform={`translate(${x} 660) scale(${size})`}>
                  <rect x="-152" y="-238" width="304" height="183" rx="9" fill="#07141E" stroke="#466579" strokeWidth="5" />
                  <rect x="-140" y="-226" width="280" height="158" fill={accent} opacity="0.1" />
                  {Array.from({length: 22}, (_, j) => {
                    const h = 48 + 30 * Math.sin(t * 1.7 + j * 0.44 + i) + 14 * Math.sin(t * 3 + j * 0.9);
                    return <rect key={j} x={-127 + j * 12} y={-94 - h} width="7" height={h} fill={accent} opacity={0.65} />;
                  })}
                  <rect x="-18" y="-56" width="36" height="56" fill="#0A1520" />
                  <rect x="-167" y="-6" width="334" height="21" fill="#395165" />
                  <g transform={`translate(${lean * 9} 0) rotate(${2.5 * lean})`}>
                    <path d="M-94 315 L-84 10 Q-79 -33 -21 -42 L-20 -68 H22 L27 -43 Q88 -36 92 20 L116 315 Z"
                      fill="#09121E" stroke={accent} strokeOpacity="0.4" strokeWidth="3" />
                    <ellipse cx={lean * 5} cy="-94" rx="41" ry="54" fill="#09121E" stroke={accent} strokeWidth="2" />
                    <path d="M-70 20 Q0 -10 69 20 L80 212 H-80Z" fill="#142230" />
                    <path d={`M70 -4 Q112 48 ${126 + 14 * lean} ${-42 - 21 * lean}`}
                      stroke="#101D29" strokeWidth="28" fill="none" strokeLinecap="round" />
                  </g>
                </g>
              );
            })}
            <path d="M-990 920 Q0 795 990 920 V1600 H-990Z" fill="#07111C" />
            <ellipse cy="930" rx="703" ry="49" fill={accent} opacity="0.08" />
          </g> : <g transform={`translate(${width / 2} ${portrait ? 660 : 483}) scale(${portrait ? 0.72 : 1})`}>
            {Array.from({ length: 160 }, (_, i) => <circle key={i} cx={Math.sin(i * 392) * 965}
              cy={Math.cos(i * 119) * 1250} r={i % 3 + 0.6} fill="#D3EBF6" opacity={0.48 + 0.3 * Math.sin(i + t)} />)}
            <g transform="rotate(-19)">
              {Array.from({length: count}, (_, i) => (
                <ellipse key={i} rx={325 + i * 73} ry={135 + i * 32} fill="none" stroke={accent} opacity="0.41" strokeWidth="2" />
              ))}
              {[-1, 1].map(side => <React.Fragment key={side}>
                {side === 1 && <circle r="196" fill={`url(#${uid}planet)`} stroke={accent} strokeWidth="3" />}
                {Array.from({length: count}, (_, i) => {
                  const a = t * 0.83 / (1 + i * 0.46) + i * 2;
                  return Math.sign(Math.sin(a)) === -side ? null : <circle key={i}
                    cx={(325 + i * 73) * Math.cos(a)} cy={(135 + i * 32) * Math.sin(a)}
                    r={13 + i * 2} fill={`url(#${uid}planet)`} />;
                })}
              </React.Fragment>)}
            </g>
          </g>}
        </svg>
      )}
    </AbsoluteFill>
  );
};
