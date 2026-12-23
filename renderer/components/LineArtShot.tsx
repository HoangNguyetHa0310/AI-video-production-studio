import { lineAt } from '../lineTiming';
import React from 'react';
import { useCurrentFrame, useVideoConfig } from 'remotion';
import type { ShotProps, LineBeat } from '../types';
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

const Subject: React.FC<{beat:LineBeat; t:number; p:number; shot:ShotProps; sec:number}> = ({beat,t,p,shot,sec}) => {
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
      const x = subject==='pair' ? 666 : 800+(walking ? (p-.5)*231 : swim ? (p-.5)*114 : 0)-(hasProp?50:0);
      const afloat = world==='sea' || swim;
      return <>
        {!afloat && <path stroke="#dae3e3" strokeWidth="3" fill={ink} d={world==='peak' && !walking ?
          'M-100 1000L258 886 412 914 710 748 896 748 1072 883 1268 919 1490 882 1730 1020V1370H-100Z':
          'M-100 749H1730V1370H-100Z'}/>}
        {subject==='pair' && <g transform="translate(929 748) scale(-.89 .89)"><Actor action="wave" t={t+.38}/></g>}
        <g transform={`translate(${x} ${afloat? 794+14*Math.sin(4*t) : 748})`}>
          <Actor action={swim?'swim':action} t={t}/>
          {subject!=='pair' && <Prop beat={beat} t={t}/>}
        </g>
        {afloat && world!=='deep' && <Waves t={t} y={625}/>}
      </>;
    }
  }
};

export const LineArtShot: React.FC<{shot:ShotProps}> = ({shot}) => {
  const frame = useCurrentFrame();
  const {fps,width,height} = useVideoConfig();
  const id = React.useId().replace(/\W/g,'');
  const sec = frame/fps;
  const active = lineAt(shot.line_beats ?? [], sec, shot.duration_sec);
  if (!active) return null;
  const {beat, t, p} = active;
  const zoom = 1+.053*clamp(sec/shot.duration_sec);
  return <svg width={width} height={height} viewBox={height>width ? '422 -210 756 1344' : '0 0 1600 900'}>
    <g transform={`translate(800 444) scale(${zoom}) translate(-800 -444)`}>
      <LineWorld beat={beat} id={id} t={sec}/>
      <Subject beat={beat} t={t} p={p} shot={shot} sec={sec}/>
    </g>
  </svg>;
};
