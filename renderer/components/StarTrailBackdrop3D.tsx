import React, { useMemo } from 'react';
import { ThreeCanvas } from '@remotion/three';
import { useThree } from '@react-three/fiber';
import * as THREE from 'three';

interface StarTrailBackdrop3DProps {
  width: number;
  height: number;
  timeSec: number;
  accentColor: string;
  eventType?: string;
  shockProgress: number;
  showShockwave: boolean;
}

const CameraRig: React.FC<{ timeSec: number }> = ({ timeSec }) => {
  const { camera } = useThree();
  camera.position.set(
    Math.sin(timeSec * 0.18) * 1.4,
    Math.cos(timeSec * 0.14) * 0.9 + 0.6,
    24 - Math.sin(timeSec * 0.12) * 1.6
  );
  camera.lookAt(0, 0, 0);
  return null;
};

function createSoftCircleTexture(): THREE.CanvasTexture | null {
  if (typeof document === 'undefined') return null;
  const size = 64;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return null;
  const grad = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  grad.addColorStop(0, 'rgba(255, 255, 255, 1)');
  grad.addColorStop(0.35, 'rgba(226, 232, 240, 0.75)');
  grad.addColorStop(1, 'rgba(255, 255, 255, 0)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);
  const tex = new THREE.CanvasTexture(canvas);
  tex.needsUpdate = true;
  return tex;
}

const DeepStarfield3D: React.FC<{ timeSec: number }> = ({ timeSec }) => {
  const { geometry, sprite } = useMemo(() => {
    const count = 480;
    const positions = new Float32Array(count * 3);
    const colors = new Float32Array(count * 3);
    const c = new THREE.Color();
    for (let i = 0; i < count; i++) {
      const r1 = Math.sin(i * 127.1 + 1.1) * 43758.5453;
      const r2 = Math.sin(i * 269.5 + 2.3) * 43758.5453;
      const r3 = Math.sin(i * 419.2 + 3.7) * 43758.5453;
      positions[i * 3] = ((r1 - Math.floor(r1)) - 0.5) * 64;
      positions[i * 3 + 1] = ((r2 - Math.floor(r2)) - 0.5) * 44;
      positions[i * 3 + 2] = ((r3 - Math.floor(r3)) - 0.5) * 58 - 14;
      c.setHSL(0.59 + (i % 5) * 0.025, 0.35, 0.84);
      colors[i * 3] = c.r;
      colors[i * 3 + 1] = c.g;
      colors[i * 3 + 2] = c.b;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(positions, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return { geometry: geo, sprite: createSoftCircleTexture() };
  }, []);

  return (
    <points geometry={geometry} rotation={[0, timeSec * 0.018, 0]} position={[0, 0, (timeSec * 0.55) % 16]}>
      <pointsMaterial
        size={0.26}
        map={sprite ?? undefined}
        alphaTest={0.02}
        vertexColors
        transparent
        opacity={0.72}
        depthWrite={false}
      />
    </points>
  );
};

export const StarTrailBackdrop3D: React.FC<StarTrailBackdrop3DProps> = ({
  width,
  height,
  timeSec,
  accentColor,
  eventType,
}) => {
  const glowColor = eventType === 'stock_drop' || eventType === 'red_alert' ? '#EF4444' : accentColor;

  return (
    <div style={{ position: 'absolute', inset: 0, pointerEvents: 'none', opacity: 0.88 }}>
      <ThreeCanvas
        width={width}
        height={height}
        camera={{ fov: 48, near: 0.1, far: 200, position: [0, 0.6, 24] }}
        style={{ width: '100%', height: '100%' }}
      >
        <CameraRig timeSec={timeSec} />
        <ambientLight intensity={0.75} color="#1E293B" />
        <pointLight position={[0, 4, 8]} intensity={2.2} color={glowColor} distance={50} />
        <DeepStarfield3D timeSec={timeSec} />
      </ThreeCanvas>
    </div>
  );
};
