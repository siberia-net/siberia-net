import { useEffect, useMemo, useRef } from "react";
import { useFrame, useLoader, useThree } from "@react-three/fiber";
import * as THREE from "three";
import { DEMO_IMAGES, type LayerMode } from "../lib/layers";

type Props = {
  active: LayerMode;
  progress: { current: number };
  handoff: React.MutableRefObject<{
    left: number;
    top: number;
    width: number;
    height: number;
  } | null>;
  onHandoff: (active: boolean) => void;
  onReady: () => void;
};

const WIDTH = 2.55;
const HEIGHT = 1.9125;

function smoothstep(edge0: number, edge1: number, value: number) {
  const t = Math.min(1, Math.max(0, (value - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}

export function PhotoLayers({ active, progress, handoff, onHandoff, onReady }: Props) {
  const textures = useLoader(THREE.TextureLoader, [
    DEMO_IMAGES.original,
    DEMO_IMAGES.frames,
    DEMO_IMAGES.vegetation,
  ]);
  const group = useRef<THREE.Group>(null);
  const framesLayer = useRef<THREE.Group>(null);
  const maskLayer = useRef<THREE.Group>(null);
  const baseMaterial = useRef<THREE.MeshBasicMaterial>(null);
  const framesMaterial = useRef<THREE.MeshBasicMaterial>(null);
  const maskMaterial = useRef<THREE.MeshBasicMaterial>(null);
  const framesBorder = useRef<THREE.MeshBasicMaterial>(null);
  const maskBorder = useRef<THREE.MeshBasicMaterial>(null);
  const baseBorder = useRef<THREE.MeshBasicMaterial>(null);
  const activeRef = useRef(active);
  activeRef.current = active;
  const handoffState = useRef(false);

  const { size, camera } = useThree();
  const geometry = useMemo(() => new THREE.PlaneGeometry(WIDTH, HEIGHT), []);
  const borderGeometry = useMemo(
    () => new THREE.PlaneGeometry(WIDTH + 0.045, HEIGHT + 0.045),
    [],
  );
  const sweepUniforms = useMemo(
    () => ({ uSweep: { value: -0.2 }, uIntensity: { value: 0 } }),
    [],
  );
  const sweepMaterial = useMemo(
    () =>
      new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: THREE.AdditiveBlending,
        uniforms: sweepUniforms,
        vertexShader: `
          varying vec2 vUv;
          void main() {
            vUv = uv;
            gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
          }
        `,
        fragmentShader: `
          uniform float uSweep;
          uniform float uIntensity;
          varying vec2 vUv;
          void main() {
            float band = exp(-pow((vUv.x - uSweep) / 0.09, 2.0));
            float falloff = smoothstep(0.0, 0.12, vUv.y) * smoothstep(1.0, 0.82, vUv.y);
            gl_FragColor = vec4(1.0, 0.77, 0.43, band * falloff * uIntensity);
          }
        `,
      }),
    [sweepUniforms],
  );

  useEffect(() => {
    textures.forEach((texture) => {
      texture.colorSpace = THREE.SRGBColorSpace;
      texture.anisotropy = 4;
    });
    onReady();
  }, [textures, onReady]);

  useEffect(
    () => () => {
      geometry.dispose();
      borderGeometry.dispose();
      sweepMaterial.dispose();
    },
    [geometry, borderGeometry, sweepMaterial],
  );

  useFrame(() => {
    if (!group.current) return;
    const p = progress.current;
    const reveal = smoothstep(0.008, 0.19, p);
    const mode = activeRef.current;

    const rect = handoff.current;
    const approach = rect
      ? 1 - smoothstep(size.height * 0.4, size.height * 1.06, rect.top)
      : 0;
    const flat = smoothstep(0.18, 0.55, approach);
    const fade = 1 - smoothstep(0.78, 0.9, approach);
    const presence = smoothstep(0.02, 0.09, reveal);
    const nextHandoff = approach > 0.9;
    if (nextHandoff !== handoffState.current) {
      handoffState.current = nextHandoff;
      onHandoff(nextHandoff);
    }
    const separation = 1 - flat;

    const framesTarget = mode === "frames" ? 1 : mode === "vegetation" ? 0.12 : reveal > 0.06 ? 0.3 : 0;
    const maskTarget = mode === "vegetation" ? 0.95 : mode === "frames" ? 0.18 : reveal > 0.06 ? 0.34 : 0;
    const lerp = 0.14;

    if (baseMaterial.current) baseMaterial.current.opacity += (fade * presence - baseMaterial.current.opacity) * lerp;
    if (framesMaterial.current) {
      framesMaterial.current.opacity += (framesTarget * fade * presence - framesMaterial.current.opacity) * lerp;
    }
    if (maskMaterial.current) {
      maskMaterial.current.opacity += (maskTarget * fade * presence - maskMaterial.current.opacity) * lerp;
    }
    if (framesBorder.current) {
      const target = (mode === "frames" ? 0.6 : reveal > 0.06 ? 0.32 : 0.2) * fade * presence;
      framesBorder.current.opacity += (target - framesBorder.current.opacity) * lerp;
    }
    if (maskBorder.current) {
      const target = (mode === "vegetation" ? 0.6 : reveal > 0.06 ? 0.3 : 0.18) * fade * presence;
      maskBorder.current.opacity += (target - maskBorder.current.opacity) * lerp;
    }
    if (baseBorder.current) {
      const target = (mode === "original" ? 0.52 : 0.38) * fade * presence;
      baseBorder.current.opacity += (target - baseBorder.current.opacity) * lerp;
    }

    const framesDepth =
      mode === "frames" ? 0.46 : mode === "vegetation" ? 0.12 : -0.06;
    const maskDepth =
      mode === "vegetation" ? 0.52 : mode === "frames" ? 0.16 : -0.12;

    if (framesLayer.current) {
      framesLayer.current.position.z =
        (framesDepth + reveal * (mode === "frames" ? 0.12 : mode === "vegetation" ? 0.3 : 0)) *
        separation;
      framesLayer.current.position.x = reveal * 0.3 * separation;
      framesLayer.current.position.y = reveal * 0.16 * separation;
      framesLayer.current.rotation.z = reveal * 0.035 * separation;
    }
    if (maskLayer.current) {
      maskLayer.current.position.z =
        (maskDepth + reveal * (mode === "vegetation" ? 0.16 : mode === "frames" ? 0.62 : 0)) *
        separation;
      maskLayer.current.position.x = reveal * 0.44 * separation;
      maskLayer.current.position.y = reveal * 0.24 * separation;
      maskLayer.current.rotation.z = reveal * 0.07 * separation;
    }

    sweepUniforms.uSweep.value = -0.2 + reveal * 1.4;
    sweepUniforms.uIntensity.value = Math.sin(reveal * Math.PI) * 0.46 * separation;

    const halfHeight = Math.tan(((camera as THREE.PerspectiveCamera).fov * Math.PI) / 360) * camera.position.z;
    const halfWidth = halfHeight * (size.width / size.height);
    const homeScale = 0.9;
    const homeX = halfWidth - (WIDTH * homeScale) / 2 - 0.5;
    const homeY = 0.02;
    const anchorX = rect
      ? (((rect.left + rect.width / 2) / size.width) * 2 - 1) * halfWidth
      : homeX;
    const anchorY = rect
      ? (1 - (2 * (rect.top + rect.height / 2)) / size.height) * halfHeight
      : homeY;
    const anchorScale = rect ? (rect.width / size.width) * (2 * halfWidth) / WIDTH : homeScale;

    if (flat > 0.35 && rect) {
      group.current.rotation.set(0, 0, 0);
      group.current.position.set(anchorX, anchorY, 0);
      group.current.scale.setScalar(anchorScale);
      framesLayer.current?.position.set(0, 0, 0);
      maskLayer.current?.position.set(0, 0, 0);
    } else {
      group.current.rotation.y += ((-0.1 + reveal * 0.62) * separation - group.current.rotation.y) * 0.11;
      group.current.rotation.x += ((0.02 + reveal * 0.24) * separation - group.current.rotation.x) * 0.11;
      group.current.position.x += (homeX + (anchorX - homeX) * flat - group.current.position.x) * 0.11;
      group.current.position.y += (homeY + (anchorY - homeY) * flat - group.current.position.y) * 0.11;
      group.current.scale.setScalar(homeScale + (anchorScale - homeScale) * flat);
    }
    group.current.visible = fade * presence > 0.01;
  });

  return (
    <group ref={group} position={[1.85, 0.02, 0]}>
      <mesh geometry={borderGeometry} position={[0, 0, -0.012]} renderOrder={2}>
        <meshBasicMaterial ref={baseBorder} color="#9b9488" transparent opacity={0.5} depthWrite={false} />
      </mesh>
      <mesh geometry={geometry} renderOrder={3}>
        <meshBasicMaterial ref={baseMaterial} map={textures[0]} transparent opacity={1} toneMapped={false} />
      </mesh>

      <group ref={framesLayer}>
        <mesh geometry={borderGeometry} position={[0, 0, -0.012]} renderOrder={2}>
          <meshBasicMaterial ref={framesBorder} color="#9b9488" transparent opacity={0} depthWrite={false} />
        </mesh>
        <mesh geometry={geometry} renderOrder={3}>
          <meshBasicMaterial ref={framesMaterial} map={textures[1]} transparent opacity={0} toneMapped={false} />
        </mesh>
      </group>

      <group ref={maskLayer}>
        <mesh geometry={borderGeometry} position={[0, 0, -0.012]} renderOrder={2}>
          <meshBasicMaterial ref={maskBorder} color="#9b9488" transparent opacity={0} depthWrite={false} />
        </mesh>
        <mesh geometry={geometry} renderOrder={3}>
          <meshBasicMaterial ref={maskMaterial} map={textures[2]} transparent opacity={0} toneMapped={false} />
        </mesh>
      </group>

      <mesh geometry={geometry} position={[0, 0, 0.86]} renderOrder={4} material={sweepMaterial} />
    </group>
  );
}
