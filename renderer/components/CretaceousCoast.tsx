import React, { useLayoutEffect } from 'react';
import { ThreeCanvas } from '@remotion/three';
import { useThree } from '@react-three/fiber';
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from 'remotion';

type Point = [number, number, number];

const rockPalette = ['#756155', '#544c47', '#95745c', '#ba8b61'];
const ash = Array.from({ length: 46 }, (_, i) => ({
  x: Math.sin(i * 25.7) * 22, y: 0.5 + (i % 11) * 0.44,
  z: Math.cos(i * 10.85) * 8, size: 0.012 + (i % 5) * 0.011,
}));

const Facet: React.FC<{ at: Point; size: Point; color: string }> = ({ at, size, color }) => (
  <mesh position={at} scale={size}>
    <icosahedronGeometry args={[1, 1]} />
    <meshStandardMaterial color={color} roughness={0.91} flatShading />
  </mesh>
);

const Fern: React.FC<{ at: Point; scale: number; time: number }> = ({ at, scale, time }) => (
  <group position={at} scale={scale} rotation={[0.06, 0.3, Math.sin(time * 2.2) * 0.17]}>
    {[-1, 1].map((side) => (
      <group key={side} rotation={[0, side * 0.65, side * 0.52]}>
        <mesh position={[0, 0.48, 0]}>
          <cylinderGeometry args={[0.013, 0.025, 0.99, 4]} />
          <meshStandardMaterial color="#536052" />
        </mesh>
        {[0.24, 0.43, 0.62, 0.80].map((height, i) => (
          <group key={height} position={[0, height, 0]}>
            <Facet at={[-0.14, 0.055, 0]} size={[0.18 - i * 0.022, 0.04, 0.06]} color="#536959" />
            <Facet at={[0.14, 0.055, 0]} size={[0.18 - i * 0.022, 0.04, 0.06]} color="#78846b" />
          </group>
        ))}
      </group>
    ))}
  </group>
);

const Limb: React.FC<{ at: Point; phase: number; short?: boolean; color: string }> = ({ at, phase, short, color }) => {
  const length = short ? 0.43 : 0.75;
  const stride = Math.sin(phase);
  return (
    <group position={at} rotation={[0, 0, (short ? 0.48 : -0.06) + stride * (short ? 0.3 : 0.69)]}>
      <Facet at={[0, -length * 0.45, 0]} size={[0.19, length * 0.65, 0.17]} color={color} />
      <group position={[0, -length * 0.9, 0]} rotation={[0, 0, -0.2 - Math.max(0, stride) * 0.88]}>
        <Facet at={[0, -length * 0.39, 0]} size={[0.11, length * 0.55, 0.12]} color={color} />
        <Facet at={[0.10, -length * 0.79, 0]} size={[0.22, 0.12, 0.14]} color={color} />
      </group>
    </group>
  );
};

const Dino: React.FC<{ x: number; z: number; phase: number; smaller?: boolean }> = ({ x, z, phase, smaller }) => {
  const body = smaller ? '#c48c4c' : '#417a74';
  const shadow = smaller ? '#91603b' : '#2a595a';
  const crest = smaller ? '#ecb76e' : '#9bb384';
  const size = smaller ? 0.65 : 1;
  const rise = Math.abs(Math.cos(phase)) * 0.13;
  return (
    <group position={[x, 0, z]} scale={size} rotation={[0, -0.065, 0]}>
      <mesh position={[0, 0.014, 0]} rotation={[-Math.PI / 2, 0, 0]} scale={[1.9, 0.68, 1]}>
        <circleGeometry args={[1, 24]} />
        <meshBasicMaterial color="#302923" transparent opacity={0.34} depthWrite={false} />
      </mesh>
      <group position={[0, 1.54 + rise, 0]} rotation={[0, 0, Math.sin(phase) * 0.045]}>
        <Limb at={[-0.14, -0.12, -0.32]} phase={phase + Math.PI} color={shadow} />
        <Limb at={[0.59, 0.01, -0.28]} phase={phase} color={shadow} short />
        <Facet at={[0, 0, 0]} size={[1.01, 0.57, 0.47]} color={body} />
        <Facet at={[0.33, -0.26, 0.05]} size={[0.67, 0.29, 0.38]} color={crest} />
        <group position={[-0.72, 0.11, 0]} rotation={[0, Math.sin(phase * 0.5) * 0.29, 0.24]}>
          <Facet at={[-0.5, 0, 0]} size={[0.75, 0.24, 0.26]} color={shadow} />
          <group position={[-0.98, 0, 0]} rotation={[0, Math.sin(phase * 0.5 - 0.9) * 0.39, -0.11]}>
            <Facet at={[-0.41, 0, 0]} size={[0.62, 0.11, 0.14]} color={body} />
          </group>
        </group>
        <Limb at={[-0.14, -0.12, 0.34]} phase={phase} color={body} />
        <Limb at={[0.59, 0.01, 0.30]} phase={phase + Math.PI} color={body} short />
        <group position={[0.60, 0.19, 0]} rotation={[0, 0, -0.12 + Math.sin(phase - 0.5) * 0.10]}>
          <Facet at={[0.18, 0.23, 0]} size={[0.41, 0.56, 0.31]} color={body} />
          <Facet at={[0.52, 0.62, 0]} size={[0.52, 0.35, 0.30]} color={body} />
          <Facet at={[0.91, 0.49, 0]} size={[0.42, 0.18, 0.23]} color={body} />
          <Facet at={[0.83, 0.36, 0]} size={[0.34, 0.11, 0.20]} color={crest} />
          <Facet at={[0.42, 0.84, 0]} size={[0.36, smaller ? 0.32 : 0.20, 0.21]} color={crest} />
          {[-1, 1].map((side) => (
            <group key={side}>
              <Facet at={[0.61, 0.69, side * 0.255]} size={[0.106, 0.086, 0.048]} color="#f1ba60" />
              <Facet at={[0.644, 0.69, side * 0.295]} size={[0.048, 0.056, 0.025]} color="#171714" />
            </group>
          ))}
        </group>
      </group>
    </group>
  );
};

const Camera: React.FC<{ progress: number; x: number; vertical: boolean }> = ({ progress, x, vertical }) => {
  const camera = useThree((state) => state.camera);
  useLayoutEffect(() => {
    if (progress < 0.32) {
      camera.position.set(x + 3.8, 5.2, vertical ? 19 : 12.3);
      camera.lookAt(x - 1.1, 1.9, -3.1);
    } else if (progress < 0.68) {
      camera.position.set(x - 1.2, 0.74, vertical ? 16 : 6);
      camera.lookAt(x - 1, 1.14, -0.4);
    } else {
      camera.position.set(x + (vertical ? 7.7 : 5), 2.25, vertical ? 13.5 : 5);
      camera.lookAt(x + (vertical ? -0.7 : 0.36), 1.48, -0.18);
    }
    camera.updateMatrixWorld();
  }, [camera, progress, vertical, x]);
  return null;
};

const Coast: React.FC<{ shotSeconds?: number }> = ({ shotSeconds }) => {
  const frame = useCurrentFrame();
  const { fps, width, height, durationInFrames } = useVideoConfig();
  const sceneFrames = shotSeconds ? Math.max(1, Math.round(shotSeconds * fps)) : durationInFrames;
  const progress = Math.min(1, frame / Math.max(1, sceneFrames - 1));
  const time = Math.min(frame, sceneFrames - 1) / fps;
  const x = interpolate(progress, [0, 1], [-8, 9]);
  const tide = interpolate(progress, [0, 1], [-17, -4.5]);
  const sky = '#b8a089';
  return (
    <AbsoluteFill style={{ background: 'linear-gradient(162deg, #583d3a 2%, #8f6252 29%, #e7b990 62%)' }}>
      <ThreeCanvas width={width} height={height} camera={{ fov: 42, near: 0.1, far: 95 }}>
        <fog attach="fog" args={[sky, 13, 53]} />
        <hemisphereLight args={['#cce6f2', '#9f5637', 1.75]} />
        <directionalLight position={[-10, 8, -7]} color="#ffc587" intensity={2.5} />
        <directionalLight position={[6, 7, 8]} color="#b3d5d2" intensity={0.55} />
        <Camera progress={progress} x={x} vertical={height > width} />
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0, 2]}>
          <planeGeometry args={[100, 64]} />
          <meshStandardMaterial color="#98745a" />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.025, tide - 16]}>
          <planeGeometry args={[100, 32]} />
          <meshStandardMaterial color="#447c81" roughness={0.47} />
        </mesh>
        {Array.from({ length: 10 }, (_, i) => (
          <group key={i} position={[-39 + i * 8.6, 0, tide + Math.sin(i * 2.3 + time * 2.8) * 0.45]}>
            <Facet at={[0, 0.04, -0.6]} size={[5.8, 0.31 + progress * 1.05, 1.3]} color="#527f80" />
            <Facet at={[0, 0.22 + progress * 0.52, 0.15]}
              size={[5.1, 0.14 + progress * 0.27, 0.62]} color={i % 2 ? '#b2c9bd' : '#d3ddc8'} />
          </group>
        ))}
        {Array.from({ length: 15 }, (_, i) => (
          <Facet key={i} at={[-42 + i * 6.3, 2.6, -23 - (i % 3) * 5.3]}
            size={[4.8 + i % 4, 3.8 + (i * 7) % 7.4, 3.7]} color={rockPalette[i % 4]} />
        ))}
        {Array.from({ length: 24 }, (_, i) => (
          <Facet key={i} at={[-22 + i * 1.9, 0.06, Math.sin(i * 21) * 4 + 3.75]}
            size={[0.27 + i % 4 * 0.2, 0.09 + i % 3 * 0.1, 0.28]} color={rockPalette[i % 4]} />
        ))}
        {Array.from({ length: 15 }, (_, i) => (
          <Fern key={i} at={[-21 + i * 3.1, 0, 2.2 + Math.cos(i * 4.7) * 2.2]} scale={0.5 + i % 4 * 0.19} time={time + i} />
        ))}
        {Array.from({ length: 9 }, (_, i) => (
          <Facet key={i} at={[-29 + i * 7.3 - time * 0.34, 8.3 + i % 3 * 1.25, -26 - i % 2 * 5]}
            size={[5.8, 0.7 + i % 3 * 0.42, 2.9]} color={i % 2 ? '#8e7464' : '#aa8876'} />
        ))}
        <Dino x={x} z={0} phase={time * 8.9} />
        <Dino x={x - 3.15 + Math.sin(time * 1.5) * 0.23} z={-0.95} phase={time * 11.2 + 1.6} smaller />
        {ash.map((particle, i) => (
          <mesh key={i} position={[particle.x + Math.sin(time + i) * 0.3 + time * 0.24, particle.y - time * 0.065, particle.z]}>
            <octahedronGeometry args={[particle.size]} />
            <meshBasicMaterial color={i % 5 ? '#cfb59a' : '#ffb35f'} />
          </mesh>
        ))}
      </ThreeCanvas>
      <AbsoluteFill style={{ pointerEvents: 'none', background: 'radial-gradient(ellipse at 52% 48%, transparent 44%, #291b1933 100%)' }} />
    </AbsoluteFill>
  );
};

export const CretaceousCoast = Coast;
