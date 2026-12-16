import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';
import { cityCamera, coverScale } from '../camera';

/**
 * A layered 2D walking scene drawn entirely in SVG.
 *
 * Unlike the illustrated shots, nothing here is a raster image: the skyline,
 * the road, the lamps and every walker are separate layers that move at their
 * own speed. That is what gives the frame depth, and why the figures can swing
 * their arms and legs instead of holding one painted pose.
 */

import type { SceneContent } from '../types';

type Props = {
  content?: SceneContent;
  shotSeconds?: number;
  /** Deterministic seed so the same shot always renders the same street. */
  seed?: string;
  aspectRatio?: '16:9' | '9:16';
};

const PALETTE = {
  skyTop: '#08182A',
  skyMid: '#355369',
  skyLow: '#C99972',
  horizonGlow: '#E8B36A',
  farHill: '#4A5462',
  far: '#34495C',
  mid: '#192D3D',
  road: '#17222E',
  lane: '#C9B98A',
  sidewalk: '#64717A',
  paving: '#445462',
  lamp: '#F7D79A',
  hair: '#101720',
  shoes: '#12161C',
  coat: ['#B27B4F', '#3F6365', '#765452', '#48607B'],
};

/** Darkens a hex colour: the limbs on the far side of a walker read as depth. */
function shade(hex: string, factor: number): string {
  const value = hex.replace('#', '');
  const r = Math.round(parseInt(value.slice(0, 2), 16) * factor);
  const g = Math.round(parseInt(value.slice(2, 4), 16) * factor);
  const b = Math.round(parseInt(value.slice(4, 6), 16) * factor);
  return `rgb(${r}, ${g}, ${b})`;
}

function makeRandom(seedText: string): () => number {
  let state = 0;
  for (let i = 0; i < seedText.length; i += 1) {
    state = (state * 131 + seedText.charCodeAt(i)) % 2147483647;
  }
  state = state || 7;
  return () => {
    state = (state * 1103515245 + 12345) % 2147483648;
    return state / 2147483648;
  };
}

/** One horizontal layer that tiles and scrolls forever without a visible seam. */
const Strip: React.FC<{
  tileWidth: number;
  scroll: number;
  top: number;
  height: number;
  children: React.ReactNode;
}> = ({ tileWidth, scroll, top, height, children }) => {
  const { width } = useVideoConfig();
  const copies = Math.ceil(width / tileWidth) + 1;
  const offset = ((scroll % tileWidth) + tileWidth) % tileWidth;
  return (
    <div
      style={{
        position: 'absolute',
        left: 0,
        top,
        height,
        width: tileWidth * copies,
        transform: `translateX(${-offset}px)`,
      }}
    >
      {Array.from({ length: copies }, (_, copy) => (
        <svg
          key={copy}
          width={tileWidth}
          height={height}
          viewBox={`0 0 ${tileWidth} ${height}`}
          style={{ position: 'absolute', left: copy * tileWidth, top: 0 }}
        >
          {children}
        </svg>
      ))}
    </div>
  );
};

// Each repeated SVG needs its own filter, including during a cross-fade.
const Clouds: React.FC<React.PropsWithChildren> = ({ children }) => {
  const filterId = `cloudBlur-${React.useId()}`;
  return (
    <>
      <defs>
        <filter id={filterId} x="-50%" y="-200%" width="200%" height="500%">
          <feGaussianBlur stdDeviation="18" />
        </filter>
      </defs>
      <g filter={`url(#${filterId})`}>{children}</g>
    </>
  );
};

const Buildings: React.FC<{
  tileWidth: number;
  height: number;
  seed: number;
  fill: string;
  windowColor: string;
  minWidth: number;
  maxWidth: number;
  minHeight: number;
  maxHeight: number;
  antennas?: boolean;
}> = ({
  tileWidth,
  height,
  seed,
  fill,
  windowColor,
  minWidth,
  maxWidth,
  minHeight,
  maxHeight,
  antennas,
}) => {
  const random = makeRandom(`b${seed}`);
  const buildings: React.ReactNode[] = [];
  let x = 0;
  let index = 0;
  while (x < tileWidth) {
    const width = minWidth + random() * (maxWidth - minWidth);
    const buildingHeight = minHeight + random() * (maxHeight - minHeight);
    const y = height - buildingHeight;
    const facade = index % 3 === 0 ? shade(fill, 0.82) : fill;
    const cols = Math.max(1, Math.floor(width / 24));
    const rows = Math.max(1, Math.floor(buildingHeight / 30));
    const windows: React.ReactNode[] = [];
    for (let c = 0; c < cols; c += 1) {
      for (let r = 0; r < rows; r += 1) {
        if (random() > 0.5) continue;
        windows.push(
          <rect
            key={`${c}-${r}`}
            x={x + 8 + c * 24}
            y={y + 14 + r * 30}
            width={index % 3 ? 8 : 13}
            height={index % 2 ? 10 : 15}
            fill={r % 5 === 1 ? '#9AB9CB' : windowColor}
            opacity={0.3 + random() * 0.55}
          />,
        );
      }
    }
    const antenna =
      antennas && random() > 0.62 ? (
        <g>
          <rect x={x + width / 2 - 1.5} y={y - 46} width={3} height={46} fill={fill} />
          <rect x={x + width / 2 - 20} y={y - 50} width={40} height={3} fill={fill} />
        </g>
      ) : null;
    buildings.push(
      <g key={index}>
        <rect x={x} y={y} width={width + 2} height={buildingHeight + 6} fill={facade} />
        <rect x={x} y={y} width={width * 0.22} height={buildingHeight} fill="#011327" opacity={0.21} />
        <rect x={x} y={y} width={width} height={2} fill="#E2C393" opacity={0.4} />
        {index % 3 === 0 && <rect x={x + 12} y={y - 14} width={width * 0.46} height={14} fill={facade} />}
        {windows}
        {antenna}
      </g>,
    );
    x += width + 3;
    index += 1;
  }
  return <>{buildings}</>;
};

const StreetLamps: React.FC<{ tileWidth: number; baseY: number; spacing: number }> = ({
  tileWidth,
  baseY,
  spacing,
}) => {
  const glow = React.useId();
  const lamps: React.ReactNode[] = [];
  const count = Math.ceil(tileWidth / spacing);
  for (let i = 0; i < count; i += 1) {
    const x = (i + 0.5) * tileWidth / count;
    lamps.push(
      <g key={i}>
        <rect x={x - 3} y={baseY - 210} width={6} height={210} fill="#161B22" />
        <rect x={x - 30} y={baseY - 216} width={60} height={8} rx={4} fill="#161B22" />
        <circle cx={x} cy={baseY - 212} r={9} fill={PALETTE.lamp} />
        <path d={`M${x - 10} ${baseY - 210} h20 l78 210 h-176 Z`} fill="#FFD187" opacity={0.055} />
        <circle cx={x} cy={baseY - 212} r={73} fill={`url(#${glow})`} />
        <circle cx={x} cy={baseY - 212} r={6} fill="#FFFADC" />
      </g>,
    );
  }
  return (
    <>
      <defs>
        <radialGradient id={glow}>
          <stop stopColor="#FFE1A4" stopOpacity={0.96} />
          <stop offset="0.24" stopColor="#FFC465" stopOpacity={0.32} />
          <stop offset="1" stopColor="#FFA146" stopOpacity={0} />
        </radialGradient>
      </defs>
      {lamps}
    </>
  );
};

const Car: React.FC<{ x: number; y: number; scale: number; color: string }> = ({
  x,
  y,
  scale,
  color,
}) => (
  <g transform={`translate(${x} ${y}) scale(${scale})`}>
    <ellipse cy={12} rx={86} ry={6} fill="#11161F" opacity={0.7} />
    <path
      d="M -72 0 L -62 -30 L -22 -36 L 2 -62 L 42 -62 L 62 -34 L 76 -30 L 80 0 Z"
      fill={color}
    />
    <path d="M 4 -58 L 36 -58 L 53 -36 L -10 -36 Z" fill="#9DB4C6" opacity={0.4} />
    <path d="M -61 -29 L -20 -34 L 2 -60 H 41" fill="none" stroke="#A7B3C0" strokeWidth={2} opacity={0.5} />
    <rect x={68} y={-24} width={8} height={6} rx={2} fill="#E3785C" />
    <path d="M -60 -26 L -148 4 L -62 -4 Z" fill="#F6D8A0" opacity={0.1} />
    <circle cx={-42} cy={0} r={13} fill="#0B0F14" />
    <circle cx={54} cy={0} r={13} fill="#0B0F14" />
    <rect x={-62} y={-26} width={12} height={5} rx={2} fill="#F6D8A0" opacity={0.85} />
  </g>
);

const HALF_STEP = 38;

/**
 * One walker. The limbs are two-segment chains driven by a single phase, so a
 * change of cadence or stride length animates the whole body consistently.
 */
const Walker: React.FC<{
  x: number;
  feetY: number;
  scale: number;
  phase: number;
  coat: string;
  reverse: boolean;
  hat: boolean;
  bag?: boolean;
}> = ({ x, feetY, scale, phase, coat, reverse, hat, bag }) => {
  const thighLength = 48;
  const shinLength = 46;
  const bob = -7 * Math.sin(phase) ** 2;
  const hipY = -88;
  const shoulderY = hipY - 52;

  const leg = (side: -1 | 1) => {
    // Move the planted ankle back at pavement speed. Lift the other foot
    // through its return arc, then solve the two rigid segments for the knee.
    const cycle = (phase / Math.PI + (side === 1 ? 0 : 1)) % 2;
    const swing = Math.max(0, cycle - 1);
    const hipX = side * 4;
    const ankleX = hipX + HALF_STEP * (cycle < 1 ? 1 - 2 * cycle : -Math.cos(Math.PI * swing));
    const ankleY = -4 - bob - 12 * Math.sin(Math.PI * swing);
    const dx = ankleX - hipX;
    const dy = ankleY - hipY;
    const length = Math.hypot(dx, dy);
    const along = (thighLength ** 2 - shinLength ** 2 + length ** 2) / (2 * length);
    const bend = Math.sqrt(Math.max(0, thighLength ** 2 - along ** 2));
    const kneeX = hipX + (along * dx + bend * dy) / length;
    const kneeY = hipY + (along * dy - bend * dx) / length;
    const stroke = side === 1 ? '#253544' : '#152331';
    return (
      <g key={`leg${side}`}>
        <line
          x1={hipX}
          y1={hipY}
          x2={kneeX}
          y2={kneeY}
          stroke={stroke}
          strokeWidth={13}
          strokeLinecap="round"
        />
        <line
          x1={kneeX}
          y1={kneeY}
          x2={ankleX}
          y2={ankleY}
          stroke={stroke}
          strokeWidth={11}
          strokeLinecap="round"
        />
        <line
          x1={ankleX}
          y1={ankleY}
          x2={ankleX + 13}
          y2={ankleY + 1}
          stroke={side === 1 ? PALETTE.shoes : '#191E25'}
          strokeWidth={7}
          strokeLinecap="round"
        />
      </g>
    );
  };

  const arm = (side: -1 | 1) => {
    const armPhase = phase + (side === 1 ? Math.PI : 0);
    const swing = 0.42 * Math.cos(armPhase);
    const elbowX = side * 5 + Math.sin(swing) * 33;
    const elbowY = shoulderY + Math.cos(swing) * 33;
    const forward = bag && side === 1;
    const wristX = elbowX + Math.sin(forward ? 0.9 : swing + 0.18) * 30;
    const wristY = elbowY + Math.cos(forward ? 0.9 : swing + 0.18) * 30;
    const stroke = shade(coat, side === 1 ? 0.76 : 0.5);
    return (
      <g key={`arm${side}`}>
        <line
          x1={side * 6}
          y1={shoulderY}
          x2={elbowX}
          y2={elbowY}
          stroke={stroke}
          strokeWidth={10}
          strokeLinecap="round"
        />
        <line
          x1={elbowX}
          y1={elbowY}
          x2={wristX}
          y2={wristY}
          stroke={stroke}
          strokeWidth={9}
          strokeLinecap="round"
        />
        <circle cx={wristX} cy={wristY} r={4.5} fill={side === 1 ? '#0E1218' : '#12181F'} />
      </g>
    );
  };

  return (
    <g transform={`translate(${x} ${feetY}) scale(${reverse ? -scale : scale} ${scale})`}>
      <path d="M-32 0 L32 0 L-34 14 L-93 14 Z" opacity={0.24} fill="#111C27" />
      <ellipse cx={4} cy={3} rx={30} ry={6.5} fill="#0A0E13" opacity={0.55} />
      <g transform={`translate(0 ${bob})`}>
        {leg(-1)}
        {leg(1)}
        <g transform={`rotate(${3 + 1.2 * Math.sin(phase)} 0 -88)`}>
          {arm(-1)}
          {/* coat */}
          <path
            d="M -17 -162 q 17 -8 34 0 l 6 40 q -2 18 -6 34 h -34 q -4 -16 -6 -34 z"
            fill={coat}
            stroke="#0E131A"
            strokeWidth={2.5}
          />
          <path d="M -17 -162 q 17 9 34 0 l 2 14 q -19 9 -38 0 z" fill="#0B1016" opacity={0.4} />
          <line x1={0} y1={-146} x2={0} y2={-92} stroke="#0B1016" strokeWidth={2} opacity={0.45} />
          {/* neck + head */}
          <rect x={-5} y={-172} width={10} height={14} rx={3} fill="#1C2430" />
          <path d="M-9 -174 Q-16 -193 2 -193 Q13 -193 13 -182 L17 -176 L13 -175 L11 -167 L1 -167 L-5 -161 Z" fill="#AC7F63" />
          <path d="M-9 -170 Q-22 -193 0 -196 Q13 -196 15 -184 L4 -185 L0 -175 Z" fill={PALETTE.hair} />
          {hat && <path d="M-14 -182 Q-17 -202 0 -201 Q13 -201 15 -186 L23 -184 L22 -181 Z" fill="#293945" />}
          {reverse && <path d="M-4 -189 Q-20 -191 -21 -175 L-27 -151 Q-11 -152 -6 -171 Z" fill={PALETTE.hair} />}
          <path d="M-15 -165 L10 -166 L16 -156 L-13 -155 Z" fill={shade(coat, 0.66)} />
          <path d="M11 -161 Q20 -150 22 -124" fill="none" stroke="#FFCF97" strokeWidth={2} opacity={0.68} />
          {bag && (
            <g>
              <path d="M6 -155 L-20 -110" stroke="#14222D" strokeWidth={4} />
              <rect x={-34} y={-120} width={25} height={30} rx={6} fill="#24303A" />
              <rect x={-34} y={-115} width={25} height={3} fill="#B89669" />
            </g>
          )}
          {arm(1)}
        </g>
      </g>
    </g>
  );
};

export const ParallaxWalk: React.FC<Props> = ({ shotSeconds, seed = 'city', aspectRatio, content }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const total = shotSeconds ? Math.round(shotSeconds * fps) : durationInFrames;
  const t = Math.min(frame, Math.max(1, total - 1)) / fps;

  const day = content?.lighting === 'day';
  const vertical = aspectRatio === '9:16' || height > width;
  const layout = vertical
    ? { road: 0.79, lanes: 0.13, sidewalk: 0.105, towers: 810, blocks: 510, people: 1.58 }
    : { road: 0.78, lanes: 0.14, sidewalk: 0.08, towers: 415, blocks: 270, people: 1.22 };
  const roadBottom = Math.round(height * (content?.action === 'closing' ? 0.70 : layout.road));
  const roadTop = roadBottom - Math.round(height * layout.lanes);
  const sidewalkHeight = Math.round(height * layout.sidewalk);
  const sidewalkBottom = roadBottom + sidewalkHeight;
  const tileWidth = width * 2;
  const rig = cityCamera(frame, fps, total, seed);
  const groundSpeed = 116 * layout.people * (content?.speed ?? 1);
  const groundScroll = t * groundSpeed;
  const distant = content?.action === 'closing';
  const midScroll = groundScroll * (distant ? 0.065 : 0.34);
  const farScroll = groundScroll * (distant ? 0.02 : 0.14);
  const trafficScroll = groundScroll * 2.2;
  const lampScroll = midScroll * 1.35;
  const lampSpacing = vertical ? 360 : 430;
  const lampCount = Math.ceil(tileWidth / lampSpacing);

  const random = makeRandom(seed);
  // The camera tracks the main group. Opposing pedestrians pass closer
  // to the lens. Body travel and cadence share the same planted-foot speed.
  const walkers = [
    { start: 0.17, size: 0.90, speed: 0.98, depth: 0.39, hat: true },
    { start: 0.48, size: 1.08, speed: 1.03, depth: 0.56, bag: true },
    { start: 0.77, size: 1.00, speed: 0.99, depth: 0.68 },
    { start: 0.90, size: 1.16, speed: -1.08, depth: 0.86 },
  ].map(({ start, size, speed, depth, hat, bag }, index) => {
    const scale = layout.people * size;
    const cadence = Math.PI * groundSpeed * Math.abs(speed) / (2 * HALF_STEP * scale);
    const span = width + 260;
    const travel = width * start + groundScroll * (speed - 1);
    return {
      x: ((travel + 130) % span + span) % span - 130,
      feetY: roadBottom + sidewalkHeight * depth,
      scale,
      phase: t * cadence + index * 1.62 + random() * 1.2,
      coat: PALETTE.coat[index],
      reverse: speed < 0,
      hat: Boolean(hat),
      bag,
    };
  });

  return (
    <AbsoluteFill
      style={{
        transform: `translate(${rig.x}px, ${rig.y}px) scale(${coverScale(rig, width, height)}) rotate(${rig.rot}deg)`,
        transformOrigin: '50% 64%',
        background: `linear-gradient(177deg, ${day ? '#537B94' : PALETTE.skyTop} 2%, ${day ? '#ACCFD6' : PALETTE.skyMid} 34%, ${day ? '#FFDC9C' : PALETTE.skyLow} 60%)`,
        overflow: 'hidden',
      }}
    >
      {/* Horizon warmth */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(ellipse at 70% 52%, ${PALETTE.horizonGlow}66 0%, transparent 55%)`,
        }}
      />

      {/* Stars, moon and thin cloud bands keep the sky from reading as an empty wall */}
      <Strip tileWidth={tileWidth} scroll={farScroll * 0.3} top={0} height={Math.round(height * 0.5)}>
        <g opacity={day ? 0.22 : 1}>
          {Array.from({ length: 46 }, (_, i) => {
            const sx = random() * tileWidth;
            const sy = random() * height * 0.36;
            const r = 0.8 + random() * 1.5;
            return (
              <circle
                key={i}
                cx={sx}
                cy={sy}
                r={r}
                fill="#E9DFC8"
                opacity={0.18 + random() * 0.42}
              />
            );
          })}
          <circle cx={width * 0.72} cy={height * 0.13} r={34} fill="#F3E3BE" opacity={0.16} />
          <circle cx={width * 0.72} cy={height * 0.13} r={22} fill="#F7EAC9" opacity={0.82} />
        </g>
      </Strip>
      <Strip
        tileWidth={tileWidth}
        scroll={farScroll * 0.5}
        top={Math.round(height * 0.22)}
        height={Math.round(height * 0.26)}
      >
        <Clouds>
          {Array.from({ length: 5 }, (_, i) => {
            const cx = (i / 5) * tileWidth + random() * 180;
            const cy = 72 + random() * (height * 0.12);
            const w = 180 + random() * 220;
            return (
              <ellipse
                key={i}
                cx={cx}
                cy={cy}
                rx={w}
                ry={14 + random() * 12}
                fill="#C9B48E"
                opacity={0.16 + random() * 0.08}
              />
            );
          })}
        </Clouds>
      </Strip>

      {/* Far hills, barely moving */}
      <Strip tileWidth={tileWidth} scroll={farScroll * 0.6} top={roadTop - 210} height={220}>
        <g>
          <path
            d={`M 0 220 L ${tileWidth * 0.18} 96 L ${tileWidth * 0.31} 168 L ${
              tileWidth * 0.44
            } 78 L ${tileWidth * 0.58} 176 L ${tileWidth * 0.72} 104 L ${
              tileWidth * 0.86
            } 172 L ${tileWidth} 220 Z`}
            fill={PALETTE.farHill}
            opacity={0.55}
          />
        </g>
      </Strip>

      {/* Far skyline */}
      <Strip tileWidth={tileWidth} scroll={farScroll} top={roadTop - layout.towers - 60} height={layout.towers + 60}>
        <Buildings
          tileWidth={tileWidth}
          height={layout.towers + 60}
          seed={2}
          fill={day ? '#617985' : PALETTE.far}
          windowColor="#EFCE95"
          minWidth={vertical ? 92 : 64}
          maxWidth={vertical ? 205 : 166}
          minHeight={layout.towers * 0.46}
          maxHeight={layout.towers}
          antennas
        />
      </Strip>

      {/* Mid skyline */}
      <Strip tileWidth={tileWidth} scroll={midScroll} top={roadTop - layout.blocks - 20} height={layout.blocks + 20}>
        <Buildings
          tileWidth={tileWidth}
          height={layout.blocks + 20}
          seed={5}
          fill={day ? '#415866' : PALETTE.mid}
          windowColor="#F7DDA6"
          minWidth={100}
          maxWidth={vertical ? 220 : 180}
          minHeight={layout.blocks * 0.35}
          maxHeight={layout.blocks}
        />
      </Strip>

      {/* Lamps stand on the far kerb */}
      <Strip tileWidth={tileWidth} scroll={lampScroll} top={roadTop - 290} height={296}>
        <StreetLamps tileWidth={tileWidth} baseY={292} spacing={lampSpacing} />
      </Strip>

      {/* Road surface */}
      <AbsoluteFill style={{ top: roadTop, height: roadBottom - roadTop, background: `linear-gradient(${PALETTE.road}, #394755 66%, #24303A)` }} />

      {/* Reflected lamp streaks follow their sources across the wet road. */}
      <Strip tileWidth={tileWidth} scroll={lampScroll} top={roadTop} height={roadBottom - roadTop}>
        {Array.from({ length: lampCount }, (_, i) => (
          <g key={i} transform={`translate(${(i + 0.5) * tileWidth / lampCount} 0)`}>
            {Array.from({ length: 25 }, (_, j) => (
              <ellipse
                key={j}
                cx={Math.sin(j * 7) * 12}
                cy={(roadBottom - roadTop) * j / 25}
                rx={12 + (j * 53) % 35}
                ry={vertical ? 3 : 2}
                fill="#FFC27C"
                opacity={0.26 * (1 - j / 25)}
              />
            ))}
          </g>
        ))}
      </Strip>
      <Strip tileWidth={tileWidth} scroll={-groundScroll * 0.82} top={roadTop} height={roadBottom - roadTop}>
        <g transform={`translate(${tileWidth} 0) scale(-1 1)`}>
          {[0.18, 0.47, 0.83].map(x => (
            <Car key={x} x={x * tileWidth} y={(roadBottom - roadTop) * 0.34}
              scale={vertical ? 0.94 : 0.72} color="#293F50" />
          ))}
        </g>
      </Strip>

      {/* Lane paint, behind the wheels and well above the near curb */}
      <Strip tileWidth={200} scroll={groundScroll * 0.78} top={roadTop + (roadBottom - roadTop) * 0.46} height={5}>
        <rect width={94} height={5} fill={PALETTE.lane} opacity={0.65} />
      </Strip>

      {/* Traffic behind the pedestrians */}
      <Strip tileWidth={tileWidth} scroll={trafficScroll} top={roadTop} height={roadBottom - roadTop}>
        <g>
          {Array.from({ length: 5 }, (_, i) => (
            <Car
              key={i}
              x={(i + 0.5) * (tileWidth / 5) + (i % 2) * 78}
              y={(roadBottom - roadTop) * 0.76}
              scale={vertical ? 1.25 : 1}
              color={i % 2 ? '#394758' : '#45515D'}
            />
          ))}
        </g>
      </Strip>

      {/* Near sidewalk */}
      <AbsoluteFill
        style={{
          top: roadBottom,
          height: sidewalkHeight,
          background: `linear-gradient(#C5B092 0 5%, #3D4952 5% 14%, ${PALETTE.sidewalk} 16%, #495968)`,
        }}
      />
      <Strip tileWidth={tileWidth} scroll={groundScroll} top={roadBottom} height={sidewalkHeight}>
        <g>
          {Array.from({ length: Math.ceil(tileWidth / 150) }, (_, i) => (
            <path key={i} d={`M${i * 150} 0 l-32 ${sidewalkHeight}`} stroke="#283441" opacity={0.58} strokeWidth={2} />
          ))}
          {Array.from({ length: Math.ceil(tileWidth / 150) }, (_, i) => (
            <rect
              key={i}
              x={i * 150}
              y={sidewalkHeight * 0.55}
              width={110}
              height={2}
              fill="#1B2027"
              opacity={0.7}
            />
          ))}
        </g>
      </Strip>

      {/* Walkers */}
      <svg
        width={width}
        height={height}
        viewBox={`0 0 ${width} ${height}`}
        style={{ position: 'absolute', left: 0, top: 0 }}
      >
        {walkers.map((walker, index) => (
          <Walker key={index} {...walker} />
        ))}
      </svg>

      {/* Foreground paving, fastest layer, keeps the bottom of frame alive */}
      <AbsoluteFill
        style={{ top: sidewalkBottom, height: height - sidewalkBottom, background: `linear-gradient(${PALETTE.paving}, #283946)` }}
      />
      <Strip
        tileWidth={tileWidth}
        scroll={groundScroll * 1.9}
        top={sidewalkBottom + 6}
        height={height - sidewalkBottom - 6}
      >
        <g>
          {Array.from({ length: Math.ceil(tileWidth / 190) }, (_, i) => (
            <g key={i}>
              <rect x={i * 190} y={10} width={150} height={3} rx={1.5} fill="#72808B" />
              <rect x={i * 190 + 40} y={46} width={150} height={3} rx={1.5} fill="#506373" />
              <rect x={i * 190} y={82} width={150} height={3} rx={1.5} fill="#546577" />
            </g>
          ))}
        </g>
      </Strip>

      {content?.action === 'closing' && (
        <svg width={width} height={height} style={{ position: 'absolute' }}>
          {/* A closer point of view from a room above the street. */}
          <rect y={height * 0.66} width={width} height={height * 0.34} fill="#09131F" />
          <rect y={height * 0.65} width={width} height={12} fill="#617486" />
          <rect width={width} height={height * 0.65} fill="#174765" opacity={0.22} />
          {[0, 0.25, 0.5, 0.75, 1].map(x => (
            <rect key={x} x={width * x - 16} width={32} height={height * 0.65} fill="#081424" />
          ))}
          <path d={`M0 0 H${width * 0.35} L0 ${height * 0.55}Z`} fill="#B4E8FF" opacity={0.065} />
          <g transform={`translate(${width * 0.62} ${height * 0.66}) scale(${vertical ? 2.3 : 1.6})`}>
            <path d="M-87 320 L-82 -63 Q-79 -107 -22 -113 L-21 -150 H19 L25 -114 Q82 -97 80 -58 L90 320Z"
              fill="#06101C" stroke="#465663" strokeWidth={1.6} />
            <ellipse cx={Math.sin(t * 0.4) * 5} cy="-170" rx="39" ry="53" fill="#07101A" stroke="#5D6B75" strokeWidth={2} />
            <path d="M-64 -82 L-49 124 M54 -83 L48 144" stroke="#102334" strokeWidth={4} />
          </g>
        </svg>
      )}

      {/* Warm grade + vignette */}
      <AbsoluteFill
        style={{
          background:
            'radial-gradient(ellipse at 50% 44%, transparent 38%, rgba(7, 10, 15, 0.34) 100%)',
          pointerEvents: 'none',
        }}
      />
    </AbsoluteFill>
  );
};
