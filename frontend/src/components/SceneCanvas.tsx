import { Suspense, useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
import type { QualityLevel } from "../lib/quality";
import { SceneFallback } from "./SceneFallback";
import { PhotoLayers } from "./PhotoLayers";
import type { LayerMode } from "../lib/layers";
import {
  coreFragment,
  coreVertex,
  particleFragment,
  particleVertex,
  ringFragment,
  ringVertex,
} from "./scene-shaders";

type Props = {
  progress: { current: number };
  quality: QualityLevel;
  reduced: boolean;
  webgl: boolean;
  onSlowFrame: () => void;
  onFailure: () => void;
  paused: boolean;
  active: LayerMode;
  handoff: React.MutableRefObject<{
    left: number;
    top: number;
    width: number;
    height: number;
  } | null>;
  onHandoff: (active: boolean) => void;
  onReady: () => void;
};

function seeded(seed: number) {
  let value = seed;
  return () => {
    value = (value * 16807) % 2147483647;
    return (value - 1) / 2147483646;
  };
}

function makeParticles(count: number) {
  const rand = seeded(20261128);
  const positions = new Float32Array(count * 3);
  const seeds = new Float32Array(count);
  const scales = new Float32Array(count);
  for (let i = 0; i < count; i += 1) {
    const radius = 1.25 + rand() * 1.45;
    const theta = rand() * Math.PI * 2;
    const phi = Math.acos(2 * rand() - 1);
    positions[i * 3] = Math.sin(phi) * Math.cos(theta) * radius;
    positions[i * 3 + 1] = Math.cos(phi) * radius;
    positions[i * 3 + 2] = Math.sin(phi) * Math.sin(theta) * radius;
    seeds[i] = rand();
    scales[i] = 0.25 + rand() * 0.85;
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(seeds, 1));
  geometry.setAttribute("aScale", new THREE.BufferAttribute(scales, 1));
  return geometry;
}

function LivingCore({
  progress,
  quality,
  reduced,
  onSlowFrame,
}: Pick<Props, "progress" | "quality" | "reduced" | "onSlowFrame">) {
  const group = useRef<THREE.Group>(null);
  const particles = useRef<THREE.Points>(null);
  const ring = useRef<THREE.Mesh>(null);
  const { pointer, size, camera } = useThree();
  const frames = useRef(0);
  const seconds = useRef(0);

  const detail = quality === "high" ? 3 : quality === "medium" ? 2 : 1;
  const geometry = useMemo(() => new THREE.IcosahedronGeometry(1, detail), [detail]);
  const particleGeometry = useMemo(
    () => makeParticles(quality === "high" ? 760 : quality === "medium" ? 340 : 130),
    [quality],
  );

  const uniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uMorph: { value: 0 },
      uBloom: { value: 0 },
      uFade: { value: 1 },
      uPointerX: { value: 0 },
      uPointerY: { value: 0 },
    }),
    [],
  );

  const particleUniforms = useMemo(
    () => ({
      uTime: { value: 0 },
      uMorph: { value: 0 },
      uPixelRatio: { value: Math.min(window.devicePixelRatio || 1, 2) },
    }),
    [],
  );

  const ringUniforms = useMemo(
    () => ({ uTime: { value: 0 }, uOpacity: { value: 0 } }),
    [quality],
  );

  useEffect(
    () => () => {
      geometry.dispose();
      particleGeometry.dispose();
    },
    [geometry, particleGeometry],
  );

  useFrame((state, delta) => {
    if (!group.current) return;
    const t = state.clock.elapsedTime;
    const p = progress.current;
    const desktop = size.width > 820;
    const breathe = Math.sin(t * 0.42) * 0.02;

    uniforms.uTime.value = t;
    uniforms.uMorph.value = p;
    uniforms.uBloom.value = Math.max(0, Math.sin(p * Math.PI)) * 0.9;
    const presence =
      p < 0.14 ? (1 - p / 0.14) * 1.0 : 0;
    uniforms.uFade.value += (presence - uniforms.uFade.value) * 0.04;
    uniforms.uPointerX.value = pointer.x;
    uniforms.uPointerY.value = pointer.y;
    particleUniforms.uTime.value = t;
    particleUniforms.uMorph.value = p;
    particleUniforms.uPixelRatio.value = Math.min(window.devicePixelRatio || 1, 2);
    ringUniforms.uTime.value = t;
    ringUniforms.uOpacity.value = Math.min(1, p * 3.5) * 0.48 * Math.max(0.3, presence);

    const targetX = desktop ? 1.45 + Math.sin(p * Math.PI) * 0.3 : 0;
    const targetY = (desktop ? 1.02 : -0.32) - p * 0.25;
    group.current.visible = p < 0.2;
    group.current.position.x += (targetX - group.current.position.x) * 0.035;
    group.current.position.y += (targetY - group.current.position.y) * 0.035;
    const targetScale = (desktop ? 0.56 : 0.82) * (1 - p * 0.12) + breathe;
    group.current.scale.setScalar(targetScale);
    group.current.rotation.y += delta * (reduced ? 0 : 0.1);
    group.current.rotation.x +=
      (pointer.y * 0.18 + p * 0.22 - group.current.rotation.x) * 0.035;

    if (particles.current) {
      particles.current.rotation.y -= delta * (reduced ? 0 : 0.035);
      particles.current.rotation.z = Math.sin(t * 0.08) * 0.08;
    }
    if (ring.current) {
      ring.current.rotation.z += delta * (reduced ? 0 : 0.02);
    }

    const cam = camera as THREE.PerspectiveCamera;
    cam.position.x += (pointer.x * 0.32 - cam.position.x) * 0.02;
    cam.position.y += (pointer.y * 0.2 - cam.position.y) * 0.02;
    cam.lookAt(0, 0, 0);

    frames.current += 1;
    seconds.current += delta;
    if (seconds.current > 2) {
      const fps = frames.current / seconds.current;
      if (fps < 38 && !reduced) onSlowFrame();
      frames.current = 0;
      seconds.current = 0;
    }
  });

  return (
    <group ref={group}>
      <mesh geometry={geometry}>
        <shaderMaterial
          vertexShader={coreVertex}
          fragmentShader={coreFragment}
          uniforms={uniforms}
          transparent
          depthWrite={false}
        />
      </mesh>

      {quality !== "low" && (
        <points ref={particles} geometry={particleGeometry}>
          <shaderMaterial
            vertexShader={particleVertex}
            fragmentShader={particleFragment}
            uniforms={particleUniforms}
            transparent
            depthWrite={false}
            blending={THREE.AdditiveBlending}
          />
        </points>
      )}

      {quality !== "low" && (
        <mesh ref={ring} rotation={[-Math.PI / 2, 0, 0]} position={[0, -1.5, 0]}>
          <planeGeometry args={[4.0, 4.0]} />
          <shaderMaterial
            vertexShader={ringVertex}
            fragmentShader={ringFragment}
            uniforms={ringUniforms}
            transparent
            depthWrite={false}
          />
        </mesh>
      )}
    </group>
  );
}

function VisibleCanvas(props: Props & { onFail: () => void }) {
  return (
    <Canvas
      camera={{ position: [0, 0, 6.2], fov: 38, near: 0.1, far: 40 }}
      dpr={props.quality === "high" ? [1, 1.8] : props.quality === "medium" ? [0.8, 1.25] : 1}
      gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
      frameloop={props.paused ? "never" : "always"}
      onCreated={({ gl }) => {
        gl.toneMapping = THREE.ACESFilmicToneMapping;
        gl.toneMappingExposure = 1.08;
        gl.domElement.addEventListener(
          "webglcontextlost",
          (event) => {
            event.preventDefault();
            props.onFail();
          },
          { once: true },
        );
      }}
    >
      <LivingCore {...props} />
      <Suspense fallback={null}>
        <PhotoLayers
          active={props.active}
          progress={props.progress}
          handoff={props.handoff}
          onHandoff={props.onHandoff}
          onReady={props.onReady}
        />
      </Suspense>
    </Canvas>
  );
}

export function SceneCanvas(props: Props) {
  const [visible, setVisible] = useState(() => document.visibilityState === "visible");
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const onVisibility = () => setVisible(document.visibilityState === "visible");
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, []);

  if (failed || !props.webgl) {
    return (
      <div className="scene-canvas">
        <SceneFallback />
      </div>
    );
  }

  const fail = () => {
    setFailed(true);
    props.onFailure();
  };

  return (
    <div className="scene-canvas">
      <VisibleCanvas {...props} paused={props.paused || !visible} onFail={fail} />
    </div>
  );
}
