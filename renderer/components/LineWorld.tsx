import React from 'react';
import type { LineBeat } from '../types';
import { move, ember } from './LineActor';

export const range = (n: number) => Array.from({length:n}, (_,i)=>i);
const unit = (n: number) => (Math.sin(n * 83.149) + 1)/2;
const spark = 'M0 -112 C8 -16 14 -11 101 0 C14 10 8 17 0 100 C-9 16 -15 10 -102 0 C-16 -14 -8 -14 0 -112';

export const Pine: React.FC<{x: number;y: number;size: number;wind: number}> = ({x,y,size,wind}) =>
  <g transform={`translate(${x} ${y}) scale(${size}) skewX(${wind})`}>
    <path d="M0 0V-259" strokeWidth="5"/>
    <path d="M0 -292 L-48 -181 -23 -190 -75 -107 -38 -120 -92 -31 0 -60 97 -29 35 -120 78 -96 22 -189 51 -177Z"/>
  </g>;

export const Waves: React.FC<{t:number; y:number}> = ({t,y}) =>
  <g transform={move(0,y)}>
    {range(4).map(i=><g key={i} transform={move(-260+(50+i*9)*t%200, i*60+9*Math.sin(3*t+i))}>
      <path stroke={i===0?'#aebdbc':'#425154'} strokeWidth="3" fill={['#142025','#0e191c','#0a1113','#070b0c'][i]}
        d={'M-200 0 '+ 'q50 -21 100 0 t100 0 '.repeat(14)+'v700h-2800Z'}/>
      {range(20).map(j=><path key={j} stroke="#c2d1d2" opacity={unit(j)*.45} strokeWidth="3"
        d={`M${100*j} ${28+unit(i+j)*20} h${10+unit(j)*62}`}/>)}
    </g>)}
  </g>;

const Mountains: React.FC<{t:number}> = ({t}) => <>
  {range(3).map(i=>{
    const points = range(18).map(j=>{
      const x = j*135-290;
      const y = 590+72*i-130*unit(j+i*5)+Math.max(0,210-Math.abs(x-805))*.52;
      return `L${x} ${y} l47 ${21+unit(i+j)*55} 29 -8`;
    });
    return <path key={i} transform={move(-((t*(i+1)*6)%135),0)}
      fill={['#101618','#0b1012','#080c0d'][i]} stroke={['#242c2e','#343c3e','#4a5052'][i]}
      strokeWidth={2+i*.45} d={`M-350 780 ${points.join(' ')}V1290H-350Z`}/>;
  })}
</>;

export const LineWorld: React.FC<{beat: LineBeat; t: number; id: string}> = ({beat,t,id}) => {
  const {world,subject} = beat;
  const isGraphicLayout = Boolean(beat.layout && beat.layout !== 'minimal_stage' && beat.layout !== 'title_card');
  const sun = subject === 'sun' && !isGraphicLayout;
  const minimal = world === 'minimal';
  const peak = world === 'peak' && !sun;
  const sea = world === 'sea' || world === 'deep';
  const space = world === 'space';
  const snow = world === 'snow';
  const mapWorld = world === 'map';
  const light = sun ? '#ffd6af' : sea ? '#a6cdde' : '#ffffff';
  const cx = sun ? 962 : 800;
  const cy = sun ? 287-t*15 : 112;
  return <>
    <defs>
      <radialGradient id={id+'sky'}>
        <stop stopColor={light} stopOpacity={peak ? .72 : minimal ? .22 : .31}/>
        <stop offset=".25" stopColor={light} stopOpacity={peak ? .24 : minimal ? .08 : .13}/>
        <stop offset="1" stopColor={light} stopOpacity="0"/>
      </radialGradient>
      <linearGradient id={id+'beam'} x2="0" y2="1">
        <stop stopColor={light} stopOpacity=".20"/>
        <stop offset="1" stopColor={light} stopOpacity="0"/>
      </linearGradient>
    </defs>
    <rect x="-320" y="-500" width="2300" height="2000" fill={sea ? '#081116' : minimal ? '#050506' : '#060a0b'}/>
    <circle cx={cx} cy={cy} r={peak ? 655 : 890} fill={`url(#${id}sky)`}/>
    {world !== 'room' && range(space ? 135 : minimal ? 24 : 54).map(i=>
      <circle key={i} cx={i*937%1750 + Math.sin(i+t)*5} cy={unit(i)*1110-220 - (sea? 18 : 2)*t}
        r={i%11===0 ? 2.8 : 1.3} fill={light} opacity={(space ? .51 : minimal ? .14 : .22)+.12*Math.sin(i+3*t)}/>)}
    {snow && <g>
      {range(72).map(i => {
        const sx = ((i * 211 + t * (45 + (i % 5) * 14)) % 1900) - 150;
        const sy = ((i * 173 + t * (90 + (i % 4) * 25)) % 1300) - 250;
        return <circle key={i} cx={sx} cy={sy} r={1.8 + (i % 3) * 1.1} fill="#eef5f8" opacity={0.35 + (i % 4) * 0.14}/>;
      })}
      <path d="M-200 760 Q250 710 680 755 T1750 740 V1250 H-200 Z" fill="#0c1114" stroke="#47565d" strokeWidth="2.5"/>
    </g>}
    {mapWorld && <g opacity=".75">
      {range(12).map(i => <line key={`v${i}`} x1={i*160} y1="-260" x2={i*160} y2="1150" stroke="#243038" strokeWidth="1.5"/>)}
      {range(9).map(i => <line key={`h${i}`} x1="-100" y1={i*140-200} x2="1700" y2={i*140-200} stroke="#243038" strokeWidth="1.5"/>)}
      <path d="M360 560 Q560 440 760 465 T1180 390" fill="none" stroke="#3c4f59" strokeWidth="3" strokeDasharray="10 10"/>
      <path d="M440 530 Q680 430 980 420" fill="none" stroke={ember} strokeWidth="5" strokeLinecap="round"
        strokeDasharray="620" strokeDashoffset={Math.max(0, 620 - t * 140)}/>
      <circle cx="980" cy="420" r={8 + 3 * Math.sin(t * 5)} fill={ember} opacity=".85"/>
    </g>}
    {(peak || sea || sun) && <g transform={move(cx,cy)}>
      {range(19).map(i=><path key={i} transform={`rotate(${i*137+.84*t})`} d={`M0 0 L${1+unit(i)*7} 1120 H-3Z`}
        fill={light} opacity={(i%3 === 0 ? .13 : .048)+.025*Math.sin(t+i)}/>)}
      <path d="M0 0L-256 679H256Z" fill={`url(#${id}beam)`}/>
      {peak ? <>
        {range(4).map(i=><ellipse key={i} transform={`rotate(${6*Math.sin(.34*t+i)})`}
          rx={175+i*84} ry={46+12*i} fill="none" stroke={light} strokeWidth="2.6" opacity=".23"/>)}
        <circle r="191" fill={`url(#${id}sky)`}/>
        <path d={spark} transform={`scale(${.88+.08*Math.sin(3*t)})`} fill="#fff"/>
      </> : sun && <>
        <circle r="113" fill={ember}/><circle r="130" fill="none" stroke={light} opacity=".5"/>
      </>}
    </g>}
    {space && <>
      {range(4).map(i=><g key={i} transform={`translate(790 464) rotate(${i*12-38+t*.6})`}>
        <ellipse rx={350+i*182} ry={92+i*61} stroke={light} strokeWidth="2" opacity=".18" fill="none"/>
        <circle cx={Math.cos(t*.35+i)*(350+i*182)} cy={Math.sin(t*.35+i)*(92+i*61)} r={6+i*2} fill={light}/>
      </g>)}
      <path transform="translate(590 173) scale(.24)" d={spark} fill="white"/>
    </>}
    {peak && <Mountains t={t}/>}
    {world === 'city' && [0,1].map(layer=>
      <g key={layer} transform={move(-t*13*(layer+1),layer*115)}>
        {range(20).map(i=><g key={i} transform={move((i-1)*128,170+unit(i+layer*4)*384)}>
          <path d="M0 760V0H128V760M26 0V-46" stroke="#51585a" fill={layer===1?'#0a1011':'#242a2c'} strokeWidth="2"/>
          {range(16).map(j=><rect key={j} x={18+(j%4)*25} y={23+Math.floor(j/4)*44} width="10" height="18"
            fill={i%5===0 ? ember : light} opacity={unit(i*8+j+layer) > .56 ? .72 : .08}/>)}
        </g>)}
      </g>)}
    {world === 'forest' && [0,1].map(i=><g key={i} stroke={i?'#526061':'#374043'} strokeWidth="2" fill={i?'#0a1011':'#172021'}>
      {range(18).map(j=><Pine key={j} x={j*145-142-t*(i+1)*18} y={745+i*50} size={.62+unit(i*7+j)*1.7}
        wind={2*Math.sin(j*.7+t*2)}/>)}
    </g>)}
    {world==='room' && <g stroke="#525b5d" strokeWidth="4" fill="none">
      <path d="M0 632H1600 M450 900L630 632 M1150 900L970 632 M566 40H1034V393H566ZM800 40V393M566 213H1034"/>
      <path d="M568 42H1032L1412 714H701Z" stroke="none" fill={`url(#${id}beam)`}/>
      <circle cx="924" cy="137" r="44" fill={light}/>
    </g>}
    {world==='sea' && <Waves t={t} y={561}/>}
    {world==='deep' && <g fill="none" stroke="#abc4ce">
      {range(24).map(i=><circle key={i} opacity=".32" cx={320+i*263%1080+16*Math.sin(t*2+i)}
        cy={1050-(1000*unit(i)+t*75)%1280} r={4+unit(i)*12} strokeWidth="2"/>)}
    </g>}
  </>;
};
