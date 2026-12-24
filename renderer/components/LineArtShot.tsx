import { resolveActiveCharacters, resolveSecondaryCharacter } from '../characterCast';
import { lineAt } from '../lineTiming';
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import type { CharacterProfile, ShotProps, LineBeat } from '../types';
import { Actor, clamp, ember, move, Prop } from './LineActor';
import { LineWorld, Pine, range, Waves } from './LineWorld';

const white = '#eef3f1';
const ink = '#070d0e';

function Vessel({wreck,t,p,impact,approach}: {wreck:boolean; t:number; p:number; impact:number; approach:number}) {
  const blast = clamp(impact*7)*Math.exp(-Math.max(0,impact)*.82);
  return <>
    <g transform={`translate(${720+145*p} ${544+9*Math.sin(t*3)+(wreck ? p*166 : 0)}) rotate(${wreck ? -11-p*30 : 2*Math.sin(t*2)+blast*7})`}
      stroke={white} strokeWidth="4" fill={ink} strokeLinejoin="round">
      <path d="M-293 -43H-181V-90H-38V-136H70V-93H128V-44H292L254 29H-256Z"/>
      <path d="M-30 -136V-246L203 -45H-232L-30 -246 M-70 -186H14 M-108 -92V-156H-70V-92 M-3 -135V-164H73V-135"/>
      <path d="M-30 -238l52 18 -52 8Z" fill={ember} stroke="none"/>
      <path d="M-140 -58H84 M148 -45V-66H198V-45M183 -65L252 -93M-268 11H261" strokeWidth="7"/>
      {range(19).map(i=><circle key={i} cx={i*26-234} cy="-16" r="4" fill={white} stroke="none"/>)}
      {range(9).map(i=><circle key={i} cx={-86-((t*34+18*i)%162)} cy={-170-(t*34+18*i)%162*.49}
        r={8+((t*34+18*i)%162)*.21} fill="#cbd5d6" stroke="none" opacity={.22*(1-((t*34+18*i)%162)/162)}/>)}
      {blast>0 && <g transform={`translate(86 -34) scale(${blast})`} stroke={ember} fill={ember}>
        <path d="M-46 8L-177 -177 -64 -94 -98 -370 16 -111 116 -325 88 -84 231 -160 66 6Z"/>
        {range(19).map(i=><path key={i} transform={`rotate(${i*9-82})`} d={`M0 -135v-${120+80*Math.sin(i+t*14)}`} strokeWidth="6"/>)}
      </g>}
    </g>
    {!wreck && <Waves t={t} y={558}/>}
    {approach>0 && impact<0 && <g transform={move(1420-598*clamp(approach/(approach-impact)),617)}>
      <path stroke="white" strokeWidth="4" d="M0 0h392M75 -18h120M110 20h317"/>
      <path fill={ember} d="M-53 0Q-41 -12 -12 -12H75V12H-12Q-41 12 -53 0"/>
    </g>}
  </>;
}

const Subject: React.FC<{
  beat:LineBeat; t:number; p:number; shot:ShotProps; sec:number;
  primary?: CharacterProfile; secondary?: CharacterProfile; hasTwo?: boolean;
}> = ({beat,t,p,shot,sec,primary,secondary,hasTwo}) => {
  const {subject,action,world} = beat;
  switch (subject) {
    case 'ship':
    case 'wreck':
      return <Vessel wreck={subject==='wreck'} t={t} p={p} impact={sec-(shot.event_times?.impact??Infinity)}
        approach={sec-(shot.event_times?.approach??Infinity)}/>;
    case 'shark':
      return <g transform={move(645+p*316,447+31*Math.sin(t*3))} fill={ink} stroke={white} strokeWidth="4">
        <path d={`M-191 11 Q-232 -28 -280 ${-103+31*Math.sin(t*6)} Q-266 -14 -249 7 L-288 ${75+31*Math.sin(t*6)} L-191 30 Q-66 88 48 62 L-44 154 Q32 138 109 56 Q198 55 259 13 Q207 -46 44 -56 L-16 -151 Q-34 -87 -58 -40Z`}/>
        <path d="M159 27Q184 44 245 21M84 -16l-4 32M98 -14l-4 32M112 -12l-4 32M-18 -145l21 33 -25 -2Z" fill={white}/>
        <circle cx="176" cy="-5" r="8" fill={ember} stroke="none"/>
      </g>;
    case 'plane':
      return <g transform={`translate(${570+p*450} ${378-p*103}) scale(.82)`} stroke={white} strokeWidth="5">
        <path fill={ink} d="M-224 -8L-275 -95H-236L-153 -28H-18L-96 -199H-47L73 -28Q245 -40 254 0Q245 40 73 28L-47 199H-96L-18 28H-153L-236 95H-275Z"/>
        <path d="M-317 0H-1190M-263 21H-672" strokeOpacity=".44"/><circle cx="173" r="13" fill={ember}/></g>;
    case 'rocket':
      return <g transform={`translate(${707+172*p} ${594-p*391}) rotate(19)`} fill={ink} stroke={white} strokeWidth="6">
        <path d="M-22 102Q-16 174 0 299Q26 177 20 102" fill={ember} stroke={ember} transform={`scale(1 ${1+.08*Math.sin(t*34)})`}/>
        <path d="M-48 4Q-99 28 -103 123L-39 86M48 4Q99 28 103 123L39 86M-43 99Q-83 -101 0 -180Q83 -101 43 99Z"/>
        <circle cy="-38" r="31" fill={ember}/><path d="M-38 -113H38M-49 67H49"/>
        {range(9).map(i=><path key={i} d={`M${i%2 ? -129-23*i : 119+26*i} ${(t*426+i*143)%1050-600}v147`} opacity=".28" strokeWidth="2"/>)}
      </g>;
    case 'planet':
      return <g transform={`translate(800 400) rotate(${t*3}) scale(${1.15-.32*p})`} stroke={white} strokeWidth="4" fill={ink}>
        <circle r="186"/><path fill="#34444a" d="M-168 -78L-83 -96 -26 -62 -90 0 -119 -8 -113 51 -38 76 -76 143 -134 88 -180 31 -183 -23ZM11 -133L92 -129 157 -77 119 -24 76 -44 98 8 49 87 7 69 -6 -16 22 -55 -16 -86Z"/>
        <path d="M-186 0Q-360 152 30 43Q348 -54 179 -52" fill="none"/>
        <circle cx={258*Math.cos(t*1.6)} cy={-80*Math.cos(t*1.6)+54*Math.sin(t*1.6)} r="17" fill={ember} stroke="none"/>
      </g>;
    case 'tree':
      return <g fill="#102020" stroke={white} strokeWidth="4">
        <path d="M0 748H1600"/><Pine x={800} y={748} size={.23+1.61*(1-(1-p)**3)} wind={3*Math.sin(3*t)}/>
        {range(8).map(i=><circle key={i} cx={800+Math.sin(i*3)*103} cy={700-i*38} r={10*clamp((p-.35)*4)} stroke="none" fill={ember}/>)}
      </g>;
    default: {
      const swim = action === 'swim' || world==='deep';
      const walking = action==='walk' || action==='run';
      const hasProp = beat.symbol==='question' || beat.nodes?.length;
      const showPair = subject==='pair' || Boolean(hasTwo && !swim);
      const x = showPair ? 666 : 800+(walking ? (p-.5)*231 : swim ? (p-.5)*114 : 0)-(hasProp?50:0);
      const afloat = world==='sea' || swim;
      return <>
        {!afloat && <path stroke="#dae3e3" strokeWidth="3" fill={ink} d={world==='peak' && !walking ?
          'M-100 1000L258 886 412 914 710 748 896 748 1072 883 1268 919 1490 882 1730 1020V1370H-100Z':
          'M-100 749H1730V1370H-100Z'}/>}
        {showPair && <g transform="translate(929 748) scale(-.89 .89)"><Actor action="wave" t={t+.38} emotion={beat.emotion} character={secondary}/></g>}
        <g transform={`translate(${x} ${afloat? 794+14*Math.sin(4*t) : 748})`}>
          <Actor action={swim?'swim':action} t={t} emotion={beat.emotion} character={primary}/>
          {!showPair && <Prop beat={beat} t={t}/>}
        </g>
        {afloat && world!=='deep' && <Waves t={t} y={625}/>}
      </>;
    }
  }
};

const font = 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
const starPath = 'M0 -34 C3 -6 6 -4 34 0 C6 4 3 6 0 34 C-3 6 -6 4 -34 0 C-6 -4 -3 -6 0 -34 Z';

function wrapLines(text: string, maxChars: number): string[] {
  const words = text.trim().split(/\s+/).filter(Boolean);
  const lines: string[] = [];
  let cur = '';
  for (const w of words) {
    if (cur && (cur + ' ' + w).length > maxChars) {
      lines.push(cur);
      cur = w;
    } else {
      cur = cur ? cur + ' ' + w : w;
    }
  }
  if (cur) lines.push(cur);
  return lines.slice(0, 3);
}

const HeadlineBanner: React.FC<{text?: string; p: number; y: number; large?: boolean}> = ({text, p, y, large}) => {
  if (!text?.trim()) return null;
  const fade = clamp(p * 4.5);
  const lines = wrapLines(text, large ? 20 : 26);
  const size = large ? 48 : 38;
  const lineH = large ? 58 : 48;
  const barW = Math.min(320, Math.max(120, (lines[lines.length - 1]?.length ?? 6) * (large ? 20 : 15))) * clamp(p * 3.2);
  const barY = y + (lines.length - 1) * lineH + 22;
  return <g opacity={fade} transform={`translate(0 ${(1 - fade) * 18})`}>
    {lines.map((line, i) => (
      <text key={i} x="800" y={y + i * lineH} textAnchor="middle" fill={white}
        fontFamily={font} fontSize={size} fontWeight="700" letterSpacing="-0.02em">
        {line}
      </text>
    ))}
    <line x1={800 - barW / 2} y1={barY} x2={800 + barW / 2} y2={barY}
      stroke={ember} strokeWidth="6" strokeLinecap="round"/>
  </g>;
};

const StatCallout: React.FC<{beat: LineBeat; t: number; p: number; vertical: boolean}> = ({beat, t, p, vertical}) => {
  const pop = clamp(p * 3.5);
  const val = beat.stat_value || '6 / 10';
  const ratioM = val.match(/(\d+)\s*\/\s*(\d+)/);
  const pctM = val.match(/(\d+)\s*%/);
  const isRatio = Boolean(ratioM || pctM);
  const litCount = ratioM
    ? Math.min(10, Math.round((Number(ratioM[1]) / Math.max(1, Number(ratioM[2]))) * 10))
    : pctM ? Math.min(10, Math.round(Number(pctM[1]) / 10)) : 0;
  const topY = vertical ? 45 : 120;
  return <g>
    {beat.stat_label && <text x="800" y={topY} textAnchor="middle" fill="#b8c4c7"
      fontFamily={font} fontSize="32" fontWeight="600" opacity={pop}>{beat.stat_label}</text>}
    <text x="800" y={topY + 115} textAnchor="middle" fill={ember}
      fontFamily={font} fontSize={val.length > 8 ? '82' : '108'} fontWeight="800" letterSpacing="-0.03em"
      transform={`translate(800 ${topY + 85}) scale(${0.86 + 0.14 * pop}) translate(-800 ${-(topY + 85)})`}>
      {val}
    </text>
    {isRatio ? <>
      <line x1="480" y1="749" x2="1120" y2="749" stroke="#364145" strokeWidth="3"/>
      {range(10).map(i => {
        const lit = i < litCount && p * 10 >= i * 0.45;
        const x = 512 + i * 64;
        return <g key={i} transform={`translate(${x} 748)`} opacity={lit ? 1 : 0.28}>
          <circle cx="0" cy="-148" r="19" fill={lit ? white : '#5a666a'}/>
          <path d="M0 -128 V-58 M0 -110 L-16 -76 M0 -110 L16 -76 M0 -58 L-14 0 M0 -58 L14 0"
            stroke={lit ? white : '#5a666a'} strokeWidth="4.5" strokeLinecap="round" fill="none"/>
          {lit && <path d="M-9 -185 L-2 -177 L11 -195" stroke={ember} strokeWidth="4.5" strokeLinecap="round" strokeLinejoin="round" fill="none"/>}
        </g>;
      })}
    </> : <>
      <rect x="510" y={topY + 175} width="580" height="14" rx="7" fill="#1e2528"/>
      <rect x="510" y={topY + 175} width={580 * pop} height="14" rx="7" fill={ember}/>
      <g transform="translate(800 748) scale(0.86)">
        <Actor action={beat.action} t={t} emotion={beat.emotion}/>
      </g>
    </>}
    <path d={starPath} fill={white} opacity={0.45 + 0.25 * Math.sin(t * 4)}
      transform={`translate(800 ${topY + 235}) scale(${0.45 + 0.06 * Math.sin(t * 3)})`}/>
  </g>;
};

const TimelineLayout: React.FC<{beat: LineBeat; t: number; p: number; vertical: boolean}> = ({beat, t, p, vertical}) => {
  const grow = 1 - Math.pow(1 - clamp(p * 2.5), 3);
  const dateText = beat.stat_value || beat.items?.[0] || '1812';
  const y = vertical ? 360 : 380;
  return <g>
    <HeadlineBanner text={beat.headline} p={p} y={vertical ? 40 : 110}/>
    <text x="800" y={y - 60} textAnchor="middle" fill={ember}
      fontFamily={font} fontSize="64" fontWeight="800" letterSpacing="-0.02em" opacity={grow}>
      {dateText}
    </text>
    <line x1="470" y1={y + 40} x2="1130" y2={y + 40} stroke="#384347" strokeWidth="4" strokeLinecap="round"/>
    <line x1="470" y1={y + 40} x2={470 + 660 * grow} y2={y + 40} stroke={ember} strokeWidth="5" strokeLinecap="round"/>
    {range(7).map(i => {
      const cx = 490 + i * 103;
      const active = grow >= i / 6.5;
      return <circle key={i} cx={cx} cy={y + 40} r={active ? 10 : 6}
        fill={active ? ember : '#4a5559'} stroke={active ? white : 'none'} strokeWidth="2.5"/>;
    })}
    <g transform={`translate(${540 + 460 * grow} 748) scale(0.75)`}>
      <Actor action="walk" t={t} emotion={beat.emotion}/>
    </g>
  </g>;
};

const ComparisonLayout: React.FC<{beat: LineBeat; t: number; p: number; vertical: boolean}> = ({beat, t, p, vertical}) => {
  const grow = 1 - Math.pow(1 - clamp(p * 2.4), 3);
  const leftLabel = beat.items?.[0] || 'Kỳ vọng';
  const rightLabel = beat.items?.[1] || 'Thực tế';
  const hLeft = 170 * grow;
  const hRight = 320 * grow;
  const baseY = 740;
  return <g>
    <HeadlineBanner text={beat.headline} p={p} y={vertical ? 20 : 95}/>
    <line x1="460" y1={baseY} x2="1140" y2={baseY} stroke="#505c60" strokeWidth="3"/>
    <g transform={`translate(565 ${baseY}) scale(0.78)`}>
      <Actor action="point" t={t} emotion={beat.emotion}/>
    </g>
    <rect x="690" y={baseY - hLeft} width="150" height={hLeft} rx="6" fill="#232a2d" stroke="#5b676b" strokeWidth="3"/>
    <rect x="910" y={baseY - hRight} width="150" height={hRight} rx="6" fill={white} stroke={white} strokeWidth="3"/>
    <line x1="665" y1={baseY - hLeft} x2="1085" y2={baseY - hLeft} stroke={ember} strokeWidth="3" strokeDasharray="8 8" opacity={grow}/>
    <path d={starPath} fill={white} transform={`translate(985 ${baseY - hRight - 42}) scale(${0.65 * grow})`}/>
    <text x="765" y={baseY + 46} textAnchor="middle" fill="#a8b4b7" fontFamily={font} fontSize="26" fontWeight="600">{leftLabel}</text>
    <text x="985" y={baseY + 46} textAnchor="middle" fill={white} fontFamily={font} fontSize="26" fontWeight="700">{rightLabel}</text>
  </g>;
};

const DialogueLayout: React.FC<{
  beat: LineBeat; t: number; p: number; vertical: boolean;
  primary?: CharacterProfile; secondary?: CharacterProfile;
}> = ({beat, t, p, vertical, primary, secondary}) => {
  const pop = clamp(p * 3.8);
  const lines = wrapLines(beat.speech_text || beat.headline || '?', 24);
  const boxH = 56 + lines.length * 42;
  const boxY = vertical ? 70 : 120;
  return <g>
    <line x1="450" y1="749" x2="1150" y2="749" stroke="#3c474a" strokeWidth="3"/>
    <g opacity={pop} transform={`translate(0 ${(1 - pop) * 16})`}>
      <rect x="515" y={boxY} width="570" height={boxH} rx="18" fill="#121719" stroke={ember} strokeWidth="3.5"/>
      <path d={`M750 ${boxY + boxH} L730 ${boxY + boxH + 30} L785 ${boxY + boxH}`} fill="#121719" stroke={ember} strokeWidth="3.5"/>
      {lines.map((line, i) => (
        <text key={i} x="800" y={boxY + 52 + i * 42} textAnchor="middle" fill={white}
          fontFamily={font} fontSize="32" fontWeight="600">{line}</text>
      ))}
    </g>
    <g transform="translate(680 748)">
      <Actor action={beat.action} t={t} emotion={beat.emotion || 'curious'} character={primary}/>
    </g>
    {secondary && <g transform="translate(940 748) scale(-.92 .92)">
      <Actor action="wonder" t={t + 0.35} emotion="neutral" character={secondary}/>
    </g>}
  </g>;
};

const IconStripLayout: React.FC<{beat: LineBeat; t: number; p: number; vertical: boolean}> = ({beat, t, p, vertical}) => {
  const items = (beat.items?.length ? beat.items : ['Bước 1', 'Bước 2', 'Bước 3']).slice(0, 3);
  const y = vertical ? 410 : 430;
  return <g>
    <HeadlineBanner text={beat.headline} p={p} y={vertical ? 35 : 110}/>
    <line x1="470" y1={y + 150} x2="1130" y2={y + 150} stroke="#364145" strokeWidth="2.5"/>
    {items.map((label, i) => {
      const show = clamp((p - i * 0.18) * 4);
      const x = 580 + i * 220;
      return <g key={i} opacity={show} transform={`translate(${x} ${y + (1 - show) * 20})`}>
        <rect x="-86" y="-86" width="172" height="172" rx="22" fill="#101517" stroke={i === items.length - 1 ? ember : '#6a777b'} strokeWidth="3.5"/>
        <circle cx="0" cy="-12" r="24" fill="none" stroke={i === items.length - 1 ? ember : white} strokeWidth="4"/>
        <text x="0" y="-4" textAnchor="middle" fill={white} fontFamily={font} fontSize="24" fontWeight="700">{i + 1}</text>
        <text x="0" y="130" textAnchor="middle" fill={white} fontFamily={font} fontSize="24" fontWeight="600">
          {label.slice(0, 18)}
        </text>
      </g>;
    })}
    <path d={starPath} fill={white} opacity={0.45} transform={`translate(800 ${y - 165}) scale(${0.45 + 0.06 * Math.sin(t * 3)})`}/>
  </g>;
};

export const LineArtShot: React.FC<{shot:ShotProps; characters?: CharacterProfile[]}> = ({shot, characters}) => {
  const frame = useCurrentFrame();
  const {fps,width,height} = useVideoConfig();
  const id = React.useId().replace(/\W/g,'');
  const sec = frame/fps;
  const active = lineAt(shot.line_beats ?? [], sec, shot.duration_sec);
  if (!active) return null;
  const {beat, t, p} = active;
  const vertical = height > width;
  const zoom = 1+.042*clamp(sec/shot.duration_sec);
  const layout = beat.layout || 'minimal_stage';
  const activeChars = resolveActiveCharacters(characters, shot, beat);
  const primaryChar = activeChars[0];
  const secondaryChar = activeChars[1] ?? (layout === 'dialogue' || beat.subject === 'pair' ? resolveSecondaryCharacter(characters, primaryChar) : undefined);
  return <svg width={width} height={height} viewBox={vertical ? '422 -210 756 1344' : '0 0 1600 900'}>
    <g transform={`translate(800 444) scale(${zoom}) translate(-800 -444)`}>
      <LineWorld beat={beat} id={id} t={sec}/>
      {layout === 'stat_callout' ? (
        <StatCallout beat={beat} t={t} p={p} vertical={vertical}/>
      ) : layout === 'comparison' ? (
        <ComparisonLayout beat={beat} t={t} p={p} vertical={vertical}/>
      ) : layout === 'dialogue' ? (
        <DialogueLayout beat={beat} t={t} p={p} vertical={vertical} primary={primaryChar} secondary={secondaryChar}/>
      ) : layout === 'timeline' ? (
        <TimelineLayout beat={beat} t={t} p={p} vertical={vertical}/>
      ) : layout === 'icon_strip' ? (
        <IconStripLayout beat={beat} t={t} p={p} vertical={vertical}/>
      ) : (
        <>
          <HeadlineBanner text={beat.headline} p={p} y={vertical ? 30 : 95} large={layout === 'title_card'}/>
          <Subject beat={beat} t={t} p={p} shot={shot} sec={sec} primary={primaryChar} secondary={secondaryChar} hasTwo={activeChars.length >= 2}/>
        </>
      )}
    </g>
  </svg>;
};
