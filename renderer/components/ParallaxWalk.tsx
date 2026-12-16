import React from 'react';
import { AbsoluteFill, useCurrentFrame, useVideoConfig } from 'remotion';

/**
 * A layered 2D walking scene drawn entirely in SVG.
 *
 * Unlike the illustrated shots, nothing here is a raster image: the skyline,
 * the road, the lamps and every walker are separate layers that move at their
 * own speed. That is what gives the frame depth, and why the figures can swing
 * their arms and legs instead of holding one painted pose.
 */

type Props = {
  shotSeconds?: number;
  /** Deterministic seed so the same shot always renders the same street. */
  seed?: string;
  aspectRatio?: '16:9' | '9:16';
};

const PALETTE = {
  skyTop: '#16202E',
  skyMid: '#3A4553',
  skyLow: '#A8926E',
  horizonGlow: '#E8B36A',
  farHill: '#4A5462',
  far: '#39434F',
  mid: '#2B333E',
  road: '#242A31',
  lane: '#C9B98A',
  sidewalk: '#3B424B',
  paving: '#242A33',
  lamp: '#F7D79A',
  hair: '#101720',
  shoes: '#12161C',
  coat: ['#C2603F', '#3E7A6D', '#8A5079', '#40608C'],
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
            width={8}
            height={12}
            fill={windowColor}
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
        <rect x={x} y={y} width={width + 2} height={buildingHeight + 6} fill={fill} />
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
  const lamps: React.ReactNode[] = [];
  const count = Math.ceil(tileWidth / spacing);
  for (let i = 0; i < count; i += 1) {
    const x = (i + 0.5) * tileWidth / count;
    lamps.push(
      <g key={i}>
        <rect x={x - 3} y={baseY - 210} width={6} height={210} fill="#161B22" />
        <rect x={x - 30} y={baseY - 216} width={60} height={8} rx={4} fill="#161B22" />
        <circle cx={x} cy={baseY - 212} r={9} fill={PALETTE.lamp} />
        <circle cx={x} cy={baseY - 212} r={30} fill={PALETTE.lamp} opacity={0.22} />
        <circle cx={x} cy={baseY - 212} r={72} fill={PALETTE.lamp} opacity={0.08} />
      </g>,
    );
  }
  return <>{lamps}</>;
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
  holdingHand?: boolean;
  bag?: boolean;
}> = ({ x, feetY, scale, phase, coat, holdingHand, bag }) => {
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
    const stroke = side === 1 ? coat : shade(coat, 0.5);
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
    const forward = holdingHand && side === 1;
    const wristX = elbowX + Math.sin(forward ? 0.9 : swing - 0.3) * 30;
    const wristY = elbowY + Math.cos(forward ? 0.9 : swing - 0.3) * 30;
    const stroke = side === 1 ? coat : shade(coat, 0.55);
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
    <g transform={`translate(${x} ${feetY}) scale(${scale})`}>
      <ellipse cx={4} cy={3} rx={30} ry={6.5} fill="#0A0E13" opacity={0.55} />
      <g transform={`translate(0 ${bob})`}>
        {leg(-1)}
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
        <circle cx={1} cy={-180} r={12.5} fill="#141C25" />
        <path
          d="M -12 -184 q 13 -15 25 -1 q -6 -9 -13 -8 q -8 1 -12 9 z"
          fill={PALETTE.hair}
        />
        {bag && <rect x={-22} y={-118} width={16} height={22} rx={3} fill="#1B222B" />}
        {arm(1)}
        {leg(1)}
      </g>
    </g>
  );
};

export const ParallaxWalk: React.FC<Props> = ({ shotSeconds, seed = 'city', aspectRatio }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const total = shotSeconds ? Math.round(shotSeconds * fps) : durationInFrames;
  const t = Math.min(frame, Math.max(1, total - 1)) / fps;

  const vertical = aspectRatio === '9:16' || height > width;
  const roadBottom = Math.round(height * (vertical ? 0.74 : 0.84));
  const roadTop = roadBottom - Math.round(height * 0.115);
  const sidewalkHeight = Math.round(height * 0.052);
  const sidewalkBottom = roadBottom + sidewalkHeight;
  const feetY = roadBottom + sidewalkHeight * 0.72;
  const tileWidth = width * 2;

  const groundSpeed = 130; // pixels per second
  const groundScroll = t * groundSpeed;
  const midScroll = groundScroll * 0.34;
  const farScroll = groundScroll * 0.14;
  const trafficScroll = groundScroll * 2.2;

  const random = makeRandom(seed);
  const walkers = Array.from({ length: 4 }, (_, index) => {
    const scale = (vertical ? 0.95 : 1.05) + index * 0.09;
    const cadence = Math.PI * groundSpeed / (2 * HALF_STEP * scale);
    return {
      x: width * (0.16 + index * 0.2 + (random() - 0.5) * 0.05),
      scale,
      phase: t * cadence + index * 1.31 + random() * 0.6,
      coat: PALETTE.coat[index % PALETTE.coat.length],
      holdingHand: index === 2,
      bag: index === 3,
    };
  });

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(177deg, ${PALETTE.skyTop} 2%, ${PALETTE.skyMid} 34%, ${PALETTE.skyLow} 60%)`,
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
        <g>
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
      <Strip tileWidth={tileWidth} scroll={farScroll} top={roadTop - 390} height={400}>
        <Buildings
          tileWidth={tileWidth}
          height={400}
          seed={2}
          fill={PALETTE.far}
          windowColor="#EFCE95"
          minWidth={58}
          maxWidth={140}
          minHeight={150}
          maxHeight={340}
          antennas
        />
      </Strip>

      {/* Mid skyline */}
      <Strip tileWidth={tileWidth} scroll={midScroll} top={roadTop - 260} height={270}>
        <Buildings
          tileWidth={tileWidth}
          height={270}
          seed={5}
          fill={PALETTE.mid}
          windowColor="#F7DDA6"
          minWidth={76}
          maxWidth={170}
          minHeight={110}
          maxHeight={250}
        />
      </Strip>

      {/* Lamps stand on the far kerb */}
      <Strip tileWidth={tileWidth} scroll={midScroll * 1.35} top={roadTop - 290} height={296}>
        <StreetLamps tileWidth={tileWidth} baseY={292} spacing={vertical ? 360 : 430} />
      </Strip>

      {/* Road surface */}
      <AbsoluteFill style={{ top: roadTop, height: roadBottom - roadTop, backgroundColor: PALETTE.road }} />

      {/* Traffic behind the pedestrians */}
      <Strip tileWidth={tileWidth} scroll={trafficScroll} top={roadTop} height={roadBottom - roadTop}>
        <g>
          {Array.from({ length: 3 }, (_, i) => (
            <Car
              key={i}
              x={i * (tileWidth / 3) + 220}
              y={(roadBottom - roadTop) * 0.76}
              scale={vertical ? 1.25 : 1}
              color={i % 2 ? '#394758' : '#45515D'}
            />
          ))}
        </g>
      </Strip>

      {/* Lane markings */}
      <AbsoluteFill style={{ top: roadBottom - 8, height: 6, overflow: 'hidden' }}>
        <Strip tileWidth={200} scroll={groundScroll * 1.35} top={0} height={6}>
          <rect x={0} y={0} width={96} height={6} fill={PALETTE.lane} opacity={0.55} />
        </Strip>
      </AbsoluteFill>

      {/* Near sidewalk */}
      <AbsoluteFill
        style={{
          top: roadBottom,
          height: sidewalkHeight,
          backgroundColor: PALETTE.sidewalk,
        }}
      />
      <Strip tileWidth={tileWidth} scroll={groundScroll} top={roadBottom} height={sidewalkHeight}>
        <g>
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
          <Walker
            key={index}
            x={walker.x}
            feetY={feetY}
            scale={walker.scale}
            phase={walker.phase}
            coat={walker.coat}
            holdingHand={walker.holdingHand}
            bag={walker.bag}
          />
        ))}
      </svg>

      {/* Foreground paving, fastest layer, keeps the bottom of frame alive */}
      <AbsoluteFill
        style={{ top: sidewalkBottom, height: height - sidewalkBottom, backgroundColor: PALETTE.paving }}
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
              <rect x={i * 190} y={10} width={150} height={3} rx={1.5} fill="#333B45" />
              <rect x={i * 190 + 40} y={46} width={150} height={3} rx={1.5} fill="#2E353F" />
              <rect x={i * 190} y={82} width={150} height={3} rx={1.5} fill="#2B323B" />
            </g>
          ))}
        </g>
      </Strip>

      {/* Warm grade + vignette */}
      <AbsoluteFill
        style={{
          background:
            'radial-gradient(ellipse at 50% 44%, transparent 38%, rgba(7, 10, 15, 0.58) 100%)',
          pointerEvents: 'none',
        }}
      />
    </AbsoluteFill>
  );
};
