/**
 * LivingField — процедурное поле KARDON.
 *
 * Инстансированные стебли на плоскости с ветром в вершинном шейдере,
 * полосой «сканирования» и туманом к горизонту. Сцена декоративная:
 * она не заменяет данные приложения.
 *
 * Уровни качества подбираются автоматически по измеренному времени кадра,
 * либо вручную (кнопка в углу сцены или параметр ?gfx=ultra|high|balanced|low|mobile).
 */

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";

export type Tier = "ultra" | "high" | "balanced" | "low" | "mobile";
type Setting = "auto" | Tier;

const KEY = "kardon:field-tier";
const TIERS: Tier[] = ["ultra", "high", "balanced", "low", "mobile"];

const PRESET: Record<Tier, { blades: number; segments: number; dpr: number; radius: number }> = {
  ultra: { blades: 150000, segments: 6, dpr: 2, radius: 46 },
  high: { blades: 95000, segments: 5, dpr: 1.6, radius: 42 },
  balanced: { blades: 48000, segments: 4, dpr: 1.25, radius: 36 },
  low: { blades: 17000, segments: 3, dpr: 1, radius: 28 },
  mobile: { blades: 9000, segments: 3, dpr: 1, radius: 22 },
};

const LABEL: Record<Setting, string> = {
  auto: "Авто",
  ultra: "Ultra",
  high: "High",
  balanced: "Balanced",
  low: "Low",
  mobile: "Mobile",
};

const vertexShader = /* glsl */ `
  uniform float uTime;
  uniform float uScan;
  uniform float uGust;
  varying float vY;
  varying float vDepth;
  varying float vScan;
  varying float vSeed;
  varying float vLight;

  attribute vec3 aOffset; // x, z, seed
  attribute vec2 aShape;  // высота, поворот

  void main() {
    float y = uv.y;
    float seed = aOffset.z;
    float height = aShape.x;
    float rot = aShape.y;
    float taper = 1.0 - pow(y, 1.7);
    float width = 0.035 + 0.03 * fract(seed * 7.31);

    vec3 local = vec3(position.x * taper * width, y * height, 0.0);
    float c = cos(rot);
    float s = sin(rot);
    vec3 q = vec3(local.x * c, local.y, local.x * s);

    vec2 wp = aOffset.xy;
    float w1 = sin(wp.x * 0.31 + uTime * 0.85 + seed * 6.283);
    float w2 = sin(wp.y * 0.23 - uTime * 0.55 + seed * 3.17);
    float w3 = sin((wp.x + wp.y) * 1.21 + uTime * 2.1 + seed * 11.0);
    float wind = w1 * 0.55 + w2 * 0.4 + w3 * 0.12;
    float bend = (0.16 + uGust * 0.42 * wind * wind + 0.08 * wind) * y * y * height;
    q.x += bend * 0.92;
    q.z += bend * 0.38;

    vec3 world = vec3(aOffset.x + q.x, q.y, aOffset.y + q.z);
    vec4 view = viewMatrix * vec4(world, 1.0);
    vY = y;
    vSeed = seed;
    vDepth = -view.z;
    vLight = 0.5 + 0.5 * wind;
    vScan = 1.0 - smoothstep(0.0, 2.4, abs(wp.y - uScan));
    gl_Position = projectionMatrix * view;
  }
`;

const fragmentShader = /* glsl */ `
  uniform vec3 uBase;
  uniform vec3 uMid;
  uniform vec3 uTip;
  uniform vec3 uSignal;
  uniform vec3 uFog;
  uniform float uFogNear;
  uniform float uFogFar;
  varying float vY;
  varying float vDepth;
  varying float vScan;
  varying float vSeed;
  varying float vLight;

  void main() {
    vec3 color = mix(uBase, uMid, smoothstep(0.0, 0.55, vY));
    color = mix(color, uTip, smoothstep(0.55, 1.0, vY) * (0.35 + 0.65 * vLight));
    color *= 0.82 + 0.36 * fract(vSeed * 13.7);
    color += uSignal * vScan * (0.25 + 0.75 * vY);
    float fog = smoothstep(uFogNear, uFogFar, vDepth);
    color = mix(color, uFog, fog);
    gl_FragColor = vec4(color, 1.0);
  }
`;

const groundVertex = /* glsl */ `
  varying vec2 vWorld;
  varying float vDepth;
  void main() {
    vec4 world = modelMatrix * vec4(position, 1.0);
    vWorld = world.xz;
    vec4 view = viewMatrix * world;
    vDepth = -view.z;
    gl_Position = projectionMatrix * view;
  }
`;

const groundFragment = /* glsl */ `
  uniform float uScan;
  uniform vec3 uFog;
  uniform vec3 uSignal;
  uniform vec3 uSoil;
  uniform float uFogNear;
  uniform float uFogFar;
  uniform float uTime;
  varying vec2 vWorld;
  varying float vDepth;

  float grid(vec2 p, float step, float width) {
    vec2 g = abs(fract(p / step - 0.5) - 0.5) / fwidth(p / step);
    float line = min(g.x, g.y);
    return 1.0 - min(line / width, 1.0);
  }

  void main() {
    vec3 color = uSoil;
    float fine = grid(vWorld, 1.0, 1.0) * 0.22;
    float coarse = grid(vWorld, 6.0, 1.4) * 0.4;
    color += vec3(0.55, 0.53, 0.48) * max(fine, coarse) * 0.16;
    float band = 1.0 - smoothstep(0.0, 2.6, abs(vWorld.y - uScan));
    color += uSignal * band * 0.28;
    float fog = smoothstep(uFogNear, uFogFar, vDepth);
    color = mix(color, uFog, fog);
    gl_FragColor = vec4(color, 1.0);
  }
`;

function autoTier(): Tier {
  const mobile = window.matchMedia("(max-width: 820px)").matches;
  const cores = navigator.hardwareConcurrency || 4;
  const memory = (navigator as Navigator & { deviceMemory?: number }).deviceMemory || 8;
  const coarse = window.matchMedia("(pointer: coarse)").matches;
  if (mobile || coarse) return "mobile";
  if (cores <= 4 || memory <= 4) return "balanced";
  if (cores >= 12 && memory >= 16) return "high";
  return "high";
}

function readSetting(): Setting {
  const query = new URLSearchParams(window.location.search).get("gfx");
  if (query && (TIERS as string[]).includes(query)) return query as Tier;
  const saved = localStorage.getItem(KEY);
  if (saved && (["auto", ...TIERS] as string[]).includes(saved)) return saved as Setting;
  return "auto";
}

function makeGeometry(preset: { blades: number; segments: number; radius: number }) {
  const rows = preset.segments + 1;
  const positions: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];
  for (let row = 0; row < rows; row += 1) {
    const v = row / preset.segments;
    positions.push(-0.5, v, 0, 0.5, v, 0);
    uvs.push(0, v, 1, v);
    if (row < preset.segments) {
      const a = row * 2;
      indices.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  }
  const geometry = new THREE.InstancedBufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uvs, 2));
  geometry.setIndex(indices);

  const offsets = new Float32Array(preset.blades * 3);
  const shapes = new Float32Array(preset.blades * 2);
  let seed = 20261214;
  const rand = () => {
    seed = (seed * 16807) % 2147483647;
    return (seed - 1) / 2147483646;
  };
  for (let i = 0; i < preset.blades; i += 1) {
    // Плотнее у камеры: радиус растёт нелинейно.
    const r = Math.pow(rand(), 0.62) * preset.radius;
    const angle = rand() * Math.PI * 2;
    offsets[i * 3] = Math.cos(angle) * r;
    offsets[i * 3 + 1] = Math.sin(angle) * r * 0.9 - 6;
    offsets[i * 3 + 2] = rand();
    shapes[i * 2] = 0.55 + rand() * 0.75;
    shapes[i * 2 + 1] = rand() * Math.PI;
  }
  geometry.setAttribute("aOffset", new THREE.InstancedBufferAttribute(offsets, 3));
  geometry.setAttribute("aShape", new THREE.InstancedBufferAttribute(shapes, 2));
  geometry.instanceCount = preset.blades;
  geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0, -6), preset.radius * 1.4);
  return geometry;
}

export function LivingField({ compact = false, forcedTier }: { compact?: boolean; forcedTier?: Tier } = {}) {
  const host = useRef<HTMLDivElement>(null);
  const [setting, setSetting] = useState<Setting>(() => forcedTier ?? readSetting());
  const [tier, setTier] = useState<Tier>(() => {
    if (forcedTier) return forcedTier;
    const initial = readSetting();
    return initial === "auto" ? autoTier() : (initial as Tier);
  });
  const [fps, setFps] = useState<number | null>(null);
  const [failed, setFailed] = useState(false);
  const reduced = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const cycle = () => {
    const order: Setting[] = ["auto", ...TIERS];
    const next = order[(order.indexOf(setting) + 1) % order.length];
    setSetting(next);
    localStorage.setItem(KEY, next);
    setTier(next === "auto" ? autoTier() : next);
  };

  useEffect(() => {
    const container = host.current;
    if (!container) return;
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("webgl2") || canvas.getContext("webgl");
    if (!context) {
      setFailed(true);
      return;
    }
    container.prepend(canvas);
    canvas.className = "living-field-canvas";

    const preset = PRESET[tier];
    const renderer = new THREE.WebGLRenderer({
      canvas,
      context: context as WebGLRenderingContext,
      antialias: tier === "ultra" || tier === "high",
      alpha: false,
      powerPreference: "high-performance",
    });
    renderer.setClearColor(0x0a0b0a, 1);
    let dpr = Math.min(window.devicePixelRatio || 1, preset.dpr);
    renderer.setPixelRatio(dpr);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(38, 1, 0.1, 120);
    camera.position.set(0, 1.15, 6.5);
    camera.lookAt(0, 0.55, -8);

    const uniforms = {
      uTime: { value: 0 },
      uScan: { value: -40 },
      uGust: { value: 1 },
      uBase: { value: new THREE.Color("#0c110d") },
      uMid: { value: new THREE.Color("#2f4634") },
      uTip: { value: new THREE.Color("#b8c79c") },
      uSignal: { value: new THREE.Color("#e3b25a") },
      uFog: { value: new THREE.Color("#0a0b0a") },
      uFogNear: { value: 10 },
      uFogFar: { value: preset.radius * 0.95 },
    };

    const blades = new THREE.Mesh(
      makeGeometry(preset),
      new THREE.ShaderMaterial({
        vertexShader,
        fragmentShader,
        uniforms,
        side: THREE.DoubleSide,
      }),
    );
    blades.frustumCulled = false;
    scene.add(blades);

    const groundUniforms = {
      uScan: uniforms.uScan,
      uTime: uniforms.uTime,
      uFog: uniforms.uFog,
      uSignal: uniforms.uSignal,
      uSoil: { value: new THREE.Color("#0d0f0d") },
      uFogNear: uniforms.uFogNear,
      uFogFar: uniforms.uFogFar,
    };
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(220, 220, 1, 1),
      new THREE.ShaderMaterial({ vertexShader: groundVertex, fragmentShader: groundFragment, uniforms: groundUniforms }),
    );
    ground.rotation.x = -Math.PI / 2;
    ground.position.y = 0;
    scene.add(ground);

    const resize = () => {
      const width = container.clientWidth || window.innerWidth;
      const height = container.clientHeight || window.innerHeight;
      renderer.setSize(width, height, false);
      camera.aspect = width / Math.max(1, height);
      camera.updateProjectionMatrix();
    };
    resize();

    const pointer = { x: 0, y: 0, tx: 0, ty: 0 };
    const onPointer = (event: PointerEvent) => {
      if (event.pointerType !== "mouse") return;
      pointer.tx = event.clientX / window.innerWidth - 0.5;
      pointer.ty = event.clientY / window.innerHeight - 0.5;
    };
    window.addEventListener("pointermove", onPointer, { passive: true });

    let visible = !document.hidden;
    let onScreen = true;
    const onVisibility = () => {
      visible = !document.hidden;
    };
    document.addEventListener("visibilitychange", onVisibility);
    const intersection = new IntersectionObserver(
      (entries) => {
        onScreen = entries.some((entry) => entry.isIntersecting);
      },
      { threshold: 0.02 },
    );
    intersection.observe(container);

    const onContextLost = (event: Event) => {
      event.preventDefault();
      setFailed(true);
    };
    canvas.addEventListener("webglcontextlost", onContextLost);

    const clock = new THREE.Clock();
    let frames = 0;
    let elapsed = 0;
    let raf = 0;
    let disposed = false;

    const render = (delta: number, time: number) => {
      pointer.x += (pointer.tx - pointer.x) * 0.04;
      pointer.y += (pointer.ty - pointer.y) * 0.04;
      uniforms.uTime.value = time;
      uniforms.uScan.value = ((time * 2.6) % 70) - 46;
      camera.position.x = pointer.x * 1.6;
      camera.position.y = 1.15 - pointer.y * 0.5;
      camera.lookAt(pointer.x * 0.6, 0.55, -8);
      renderer.render(scene, camera);
      void delta;
    };

    const tick = () => {
      if (disposed) return;
      raf = requestAnimationFrame(tick);
      if (!visible || !onScreen) return;
      const delta = clock.getDelta();
      frames += 1;
      elapsed += delta;
      if (elapsed >= 1) {
        const measured = frames / elapsed;
        if (!compact) setFps(Math.round(measured));
        // Адаптивное внутреннее разрешение: держим бюджет кадра.
        if (measured < 45 && dpr > 0.6) {
          dpr = Math.max(0.6, dpr - 0.15);
          renderer.setPixelRatio(dpr);
          resize();
        } else if (measured > 58 && dpr < Math.min(window.devicePixelRatio || 1, preset.dpr)) {
          dpr = Math.min(Math.min(window.devicePixelRatio || 1, preset.dpr), dpr + 0.1);
          renderer.setPixelRatio(dpr);
          resize();
        }
        frames = 0;
        elapsed = 0;
      }
      render(delta, clock.elapsedTime);
    };

    const observer = new ResizeObserver(() => {
      resize();
      if (reduced && !disposed) render(0, 4.2);
    });
    observer.observe(container);
    if (reduced) {
      render(0, 4.2);
    } else {
      raf = requestAnimationFrame(tick);
    }

    return () => {
      disposed = true;
      cancelAnimationFrame(raf);
      observer.disconnect();
      intersection.disconnect();
      document.removeEventListener("visibilitychange", onVisibility);
      window.removeEventListener("pointermove", onPointer);
      canvas.removeEventListener("webglcontextlost", onContextLost);
      blades.geometry.dispose();
      (blades.material as THREE.Material).dispose();
      ground.geometry.dispose();
      (ground.material as THREE.Material).dispose();
      renderer.dispose();
    };
  }, [tier, reduced, compact]);

  if (failed) return null;

  return (
    <div className={compact ? "living-field-wrap is-compact" : "living-field-wrap"}>
      <div className="living-field" ref={host} aria-hidden="true" />
      {!compact && (
        <button
          type="button"
          className="living-field-tier mono"
          onClick={cycle}
          aria-label={`Графика сцены: ${LABEL[setting]}. Нажмите, чтобы сменить уровень качества.`}
        >
          {LABEL[setting]}
          {setting === "auto" ? ` · ${LABEL[tier]}` : ""}
          {fps ? ` · ${fps} к/с` : ""}
        </button>
      )}
    </div>
  );
}
