import React from 'react';
import type { CharacterProfile, LineBeat } from '../types';

const white = '#f5f8f5';
const ink = '#080c0d';
export const ember = '#ff5038';
export const clamp = (x: number) => Math.min(1, Math.max(0, x));
export const move = (x: number, y: number) => `translate(${x} ${y})`;

// The origin is the point between the planted feet. Angles are relative to vertical.
export const Actor: React.FC<{
  action: LineBeat['action'];
  t: number;
  emotion?: LineBeat['emotion'];
  character?: CharacterProfile;
}> = ({action, t, emotion = 'neutral', character}) => {
  const run = action === 'run';
  const stride = run || action === 'walk';
  const swim = action === 'swim';
  const sit = action === 'sit';
  const sad = action === 'sad' || emotion === 'worried';
  const stridePhase = t * (run ? 11 : 6.5);
  const swing = Math.sin(stridePhase);
  const breath = Math.sin(t * 3);
  const lift = 1 - Math.pow(1 - clamp(t * 2.7), 3);
  const dip = sit ? 73 : stride ? -Math.abs(swing) * (run ? 20 : 8) : breath * 3;
  const lean = (run ? 48 : stride ? 16 : sad ? 18 : 4) + 4 * breath;
  const blink = 1 - .96 * clamp(1 - Math.abs((t + .8) % 3.15 - 1.7) * 13);
  const gaze = action === 'wonder' || action === 'reach' || emotion === 'curious';
  return <g fill="none" stroke={white} strokeWidth="5" strokeLinecap="round" strokeLinejoin="round">
    {sit && <g fill={ink} stroke="#9da7a8">
      <path d="M-65 -81V0 M48 -81V0 M-66 -81V-201 Q-66 -214 -52 -214H-48V-81"/>
      <rect x="-70" y="-88" width="127" height="11" rx="5" />
    </g>}
    {[-1, 1].map(side => {
      const phase = side * swing;
      const knee = stride ? Math.max(0, side * Math.cos(stridePhase)) : 0;
      const x = sit ? 78 + side*17 : stride ? phase*(run ? 90 : 57) : side*22;
      const y = stride ? -knee * (run ? 76 : 34) : swim ? side*breath*32 : 0;
      return <path key={side} d={`M0 ${-157+dip} L${sit ? x : x*.53+32*knee} ${sit ? -79 : -82+dip*.4+y*.67} L${x} ${y} h18`}
        opacity={side < 0 && stride ? .7 : 1} />;
    })}
    <g transform={move(0,dip)}>
      <path d={`M0 -157 L${lean} -285`} />
      <g transform={move(lean,-283)}>
        {[-1, 1].map(side => {
          let upper = side*20, lower = side*9;
          if (stride) {
            upper = -side * swing * (run ? 66 : 44);
            lower = upper+ (run ? 72 : 25);
          } else if (swim) {
            upper = t*200+90*side;
            lower = upper+42;
          } else if (action === 'celebrate') {
            upper = side*(135+breath*10);
            lower = side*151;
          } else if (sit) {
            upper = 27+side*20;
            lower = 63+side*21;
          } else if (sad) {
            upper = 17+side*8;
            lower = -5;
          } else if (side === 1) {
            const angles = {wonder: [42,148], point: [72,98], reach: [127,142], wave: [58,172+24*Math.sin(t*10)]};
            [upper, lower] = angles[action as keyof typeof angles] ?? [36,126];
            upper = 22+(upper-22)*lift;
            lower = 10+(lower-10)*lift;
          }
          return <g key={side} transform={`rotate(${-upper})`}>
            <path d="M0 0 V76" />
            <path transform={`translate(0 76) rotate(${upper-lower})`} d="M0 0 V88" />
          </g>;
        })}
        <g transform={`rotate(${sad ? 27 : gaze ? -8*lift : 0}) translate(0 -84) rotate(${breath*3})`}>
          {character?.gender === 'female' && (
            character.hair_style === 'ponytail' ? (
              <path d="M-66 -38 Q-122 -24 -116 44 Q-92 66 -78 24 Q-74 -12 -52 -24 Z" fill={ink} stroke={white} strokeWidth="4"/>
            ) : character.hair_style === 'bun' ? (
              <circle cx="-10" cy="-102" r="24" fill={ink} stroke={white} strokeWidth="4"/>
            ) : (
              <path d="M-78 -26 Q-96 42 -76 92 Q-46 98 -32 70 M-76 -26 Q-58 -92 14 -88 Q68 -84 74 -44" fill="none" stroke={white} strokeWidth="4.5"/>
            )
          )}
          <circle cx="-5" cy="1" r="82" opacity=".55" strokeWidth="2"/>
          <circle r="82" strokeWidth="3" fill={ink}/>
          <circle cx="12" cy="-6" r="73" fill={white} stroke="none"/>
          {character?.accessory === 'glasses' && (
            <g stroke={ink} strokeWidth="3.5" fill="none">
              <circle cx="16" cy="-4" r="15"/>
              <circle cx="52" cy="-4" r="15"/>
              <line x1="31" y1="-4" x2="37" y2="-4"/>
            </g>
          )}
          {emotion === 'worried' ? <>
            {[16, 48].map(x => <path key={x} d={`M${x-8} 2 Q${x} 14 ${x+8} 2`} stroke={ink} strokeWidth="4.5" fill="none"/>)}
            <g stroke={ember} strokeWidth="3.2" opacity=".85">
              <path d="M10 -22 l-4 14 M22 -24 l-4 14 M34 -22 l-4 14"/>
            </g>
          </> : emotion === 'happy' ? <>
            {[16, 48].map(x => <path key={x} d={`M${x-9} 2 Q${x} -12 ${x+9} 2`} stroke={ink} strokeWidth="4.5" fill="none"/>)}
          </> : <>
            {[13,54].map(x => <g key={x} transform={`translate(${x+4*breath} ${sad ? 19 : gaze ? -9*lift : -4}) scale(1 ${blink})`} stroke="none">
              <ellipse rx="7.4" ry="10.4" fill={ink}/>
              <circle cx="2" cy="-3" r="2.1" fill={white}/>
            </g>)}
            {emotion === 'determined' && <g stroke={ink} strokeWidth="4.2">
              <path d="M4 -20 L25 -13 M63 -20 L42 -13"/>
            </g>}
          </>}
        </g>
      </g>
    </g>
  </g>;
};

export const Prop: React.FC<{beat: LineBeat; t: number}> = ({beat,t}) => {
  const q = beat.symbol === 'question';
  if (!q && !beat.nodes?.length) return null;
  const pop = clamp((t-.08)*3.2);
  const held = !q && beat.action === 'sit';
  const scale = (held ? .66 : 1)*pop*(1+.15*Math.sin(Math.PI*pop))*(1+.035*Math.sin(4*t));
  return <g transform={`translate(${held ? 126 : 218} ${(held ? -155 : -364)+5*Math.sin(t*3)}) rotate(${4*Math.sin(2*t)}) scale(${scale})`}
    stroke={ember} fill="none" strokeLinecap="round" strokeLinejoin="round">
    {q ? <>
      <path strokeWidth="22" d="M-32 -41 C-19 -70 34 -66 34 -33 C34 -7 0 -8 0 15"/>
      <circle fill={ember} cy="51" r="12" stroke="none"/>
    </> : <g strokeWidth="1.65" transform="translate(-68 -68) scale(5.67)">
      {beat.nodes.map(([tag,attrs],i) => React.createElement(tag,{...attrs,key:i}))}
    </g>}
  </g>;
};
