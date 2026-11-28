import { useEffect, useMemo, useRef } from "react";
import { useFrame, useLoader } from "@react-three/fiber";
import * as THREE from "three";
import { DEMO_IMAGES, type LayerMode } from "../lib/layers";

type Props = {
  active: LayerMode;
  progress: { current: number };
  onReady: () => void;
};

const WIDTH = 2.55;
const HEIGHT = 1.9125;

function smoothstep(edge0: number, edge1: number, value: number) {
  const t = Math.min(1, Math.max(0, (value - edge0) / (edge1 - edge0)));
  return t * t * (3 - 2 * t);
}

export function PhotoLayers({ active, progress, onReady }: Props) {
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

  const geometry = useMemo(() => new THREE.PlaneGeometry(WIDTH, HEIGHT), []);
  const borderGeometry = useMemo(() => new THREE.PlaneGeometry(WIDTH + 0.055, HEIGHT + 0.055), []);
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
    const fade = 1 - smoothstep(0.12, 0.2, p);
    const mode = activeRef.current;

    const framesTarget = mode === "frames" ? 1 : reveal > 0.06 ? 0.3 : 0;
    const maskTarget = mode === "vegetation" ? 0.93 : reveal > 0.06 ? 0.18 : 0;
    const lerp = 0.08;

    if (baseMaterial.current) baseMaterial.current.opacity += (fade - baseMaterial.current.opacity) * lerp;
    if (framesMaterial.current) {
      framesMaterial.current.opacity += (framesTarget * fade - framesMaterial.current.opacity) * lerp;
    }
    if (maskMaterial.current) {
      maskMaterial.current.opacity += (maskTarget * fade - maskMaterial.current.opacity) * lerp;
    }
    if (framesBorder.current) {
      const target = (mode === "frames" ? 0.95 : 0.25) * fade;
      framesBorder.current.opacity += (target - framesBorder.current.opacity) * lerp;
    }
    if (maskBorder.current) {
      const target = (mode === "vegetation" ? 0.95 : 0.22) * fade;
      maskBorder.current.opacity += (target - maskBorder.current.opacity) * lerp;
    }
    if (baseBorder.current) {
      const target = (mode === "original" ? 0.8 : 0.38) * fade;
      baseBorder.current.opacity += (target - baseBorder.current.opacity) * lerp;
    }

    if (framesLayer.current) {
      framesLayer.current.position.z = 0.04 + reveal * 0.34;
      framesLayer.current.position.x = reveal * 0.13;
      framesLayer.current.position.y = reveal * 0.07;
      framesLayer.current.rotation.z = reveal * 0.018;
    }
    if (maskLayer.current) {
      maskLayer.current.position.z = 0.08 + reveal * 0.68;
      maskLayer.current.position.x = reveal * 0.27;
      maskLayer.current.position.y = reveal * 0.14;
      maskLayer.current.rotation.z = reveal * 0.035;
    }

    sweepUniforms.uSweep.value = -0.2 + reveal * 1.4;
    sweepUniforms.uIntensity.value = Math.sin(reveal * Math.PI) * 0.32;

    group.current.rotation.y += (-0.1 + reveal * 0.62 - group.current.rotation.y) * 0.045;
    group.current.rotation.x += (0.02 + reveal * 0.24 - group.current.rotation.x) * 0.045;
    group.current.position.x += (1.85 - group.current.position.x) * 0.04;
    group.current.position.y += (0.02 + reveal * 0.12 - group.current.position.y) * 0.04;
    group.current.visible = fade > 0.01;
    group.current.scale.setScalar(0.82 + smoothstep(0.13, 0.25, p) * 0.05);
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
          <meshBasicMaterial ref={framesBorder} color="#d6a45e" transparent opacity={0} depthWrite={false} />
        </mesh>
        <mesh geometry={geometry} renderOrder={3}>
          <meshBasicMaterial ref={framesMaterial} map={textures[1]} transparent opacity={0} toneMapped={false} />
        </mesh>
      </group>

      <group ref={maskLayer}>
        <mesh geometry={borderGeometry} position={[0, 0, -0.012]} renderOrder={2}>
          <meshBasicMaterial ref={maskBorder} color="#d6a45e" transparent opacity={0} depthWrite={false} />
        </mesh>
        <mesh geometry={geometry} renderOrder={3}>
          <meshBasicMaterial ref={maskMaterial} map={textures[2]} transparent opacity={0} toneMapped={false} />
        </mesh>
      </group>

      <mesh geometry={geometry} position={[0, 0, 0.86]} renderOrder={4} material={sweepMaterial} />
    </group>
  );
}
