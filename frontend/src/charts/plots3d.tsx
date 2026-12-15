import { useEffect, useMemo, useRef, useState } from "react";
import { Canvas, useThree } from "@react-three/fiber";
import * as THREE from "three";
import type { ChartColor } from "./core";

const COLOR_HEX: Record<ChartColor, string> = {
  chlorophyll: "#93b77d",
  pollen: "#e3b25a",
  steel: "#8fb1c5",
  clay: "#d98a75",
  violet: "#c7a6d9",
  teal: "#7fc4b0",
};

const HALF = 0.48;

function labelTexture(text: string, color = "#a9a397"): THREE.CanvasTexture {
  const canvas = document.createElement("canvas");
  canvas.width = 512;
  canvas.height = 128;
  const context = canvas.getContext("2d");
  if (context) {
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.font = '600 56px "Golos Text", "Segoe UI", sans-serif';
    context.textAlign = "center";
    context.textBaseline = "middle";
    context.fillStyle = color;
    context.fillText(text, canvas.width / 2, canvas.height / 2);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.needsUpdate = true;
  return texture;
}

function AxisLetter({
  text,
  position,
  color = "#e0dacd",
}: {
  text: string;
  position: [number, number, number];
  color?: string;
}) {
  const texture = useMemo(() => labelTexture(text, color), [text, color]);
  useEffect(() => () => texture.dispose(), [texture]);
  return (
    <sprite position={position} scale={[0.2, 0.05, 1]}>
      <spriteMaterial map={texture} transparent depthWrite={false} />
    </sprite>
  );
}

function CameraRig({ yaw, pitch, radius }: { yaw: number; pitch: number; radius: number }) {
  const camera = useThree((state) => state.camera);
  const invalidate = useThree((state) => state.invalidate);
  useEffect(() => {
    const target = new THREE.Vector3(0, 0.27, 0);
    camera.position.set(
      target.x + radius * Math.cos(pitch) * Math.sin(yaw),
      target.y + radius * Math.sin(pitch),
      target.z + radius * Math.cos(pitch) * Math.cos(yaw),
    );
    camera.lookAt(target);
    invalidate();
  }, [camera, invalidate, yaw, pitch, radius]);
  return null;
}

function useOrbit(initial: { yaw: number; pitch: number; radius: number }) {
  const [view, setView] = useState(initial);
  const drag = useRef<{ x: number; y: number; yaw: number; pitch: number } | null>(null);
  const handlers = {
    onPointerDown: (event: React.PointerEvent<HTMLDivElement>) => {
      if ((event.target as HTMLElement).closest("button")) return;
      drag.current = { x: event.clientX, y: event.clientY, yaw: view.yaw, pitch: view.pitch };
      event.currentTarget.setPointerCapture(event.pointerId);
    },
    onPointerMove: (event: React.PointerEvent<HTMLDivElement>) => {
      const start = drag.current;
      if (!start) return;
      const dx = event.clientX - start.x;
      const dy = event.clientY - start.y;
      setView((current) => ({
        ...current,
        yaw: start.yaw - dx * 0.008,
        pitch: Math.max(0.14, Math.min(1.32, start.pitch + dy * 0.006)),
      }));
    },
    onPointerUp: (event: React.PointerEvent<HTMLDivElement>) => {
      drag.current = null;
      if (event.currentTarget.hasPointerCapture(event.pointerId)) {
        event.currentTarget.releasePointerCapture(event.pointerId);
      }
    },
    onPointerCancel: () => {
      drag.current = null;
    },
    onWheel: (event: React.WheelEvent<HTMLDivElement>) => {
      event.preventDefault();
      setView((current) => ({
        ...current,
        radius: Math.max(1.45, Math.min(3.7, current.radius + event.deltaY * 0.0012)),
      }));
    },
  };
  return { view, setView, handlers };
}

function ramp(t: number): [number, number, number] {
  const clamped = Math.max(0, Math.min(1, t));
  const a: [number, number, number] = [27, 42, 35];
  const b: [number, number, number] = [86, 130, 110];
  const c: [number, number, number] = [227, 178, 90];
  const mix = (left: [number, number, number], right: [number, number, number], k: number): [number, number, number] => [
    Math.round(left[0] + (right[0] - left[0]) * k) / 255,
    Math.round(left[1] + (right[1] - left[1]) * k) / 255,
    Math.round(left[2] + (right[2] - left[2]) * k) / 255,
  ];
  return clamped <= 0.5 ? mix(a, b, clamped / 0.5) : mix(b, c, (clamped - 0.5) / 0.5);
}

function AxesLines() {
  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute(
      "position",
      new THREE.Float32BufferAttribute(
        [
          -HALF, 0.03, HALF, HALF, 0.03, HALF,
          -HALF, 0.03, HALF, -HALF, 0.03, -HALF,
          -HALF, 0.03, HALF, -HALF, 0.62, HALF,
        ],
        3,
      ),
    );
    return geo;
  }, []);
  useEffect(() => () => geometry.dispose(), [geometry]);
  return (
    <lineSegments geometry={geometry}>
      <lineBasicMaterial color="#d8d2c5" transparent opacity={0.42} />
    </lineSegments>
  );
}

export type Surface3DProps = {
  xValues: number[];
  yValues: number[];
  matrix: number[][];
  xLabel: string;
  yLabel: string;
  zLabel: string;
  formatX: (value: number) => string;
  formatY: (value: number) => string;
  formatZ: (value: number) => string;
};

export function Surface3D({
  xValues,
  yValues,
  matrix,
  xLabel,
  yLabel,
  zLabel,
  formatX,
  formatY,
  formatZ,
}: Surface3DProps) {
  const wrapper = useRef<HTMLDivElement | null>(null);
  const initial = { yaw: -0.7, pitch: 0.54, radius: 2.25 };
  const { view, setView, handlers } = useOrbit(initial);
  const rows = matrix.length;
  const cols = matrix[0]?.length ?? 0;
  const flat = matrix.flat();
  const minZ = Math.min(...flat);
  const maxZ = Math.max(...flat);
  const spanZ = maxZ - minZ || 1;
  const geometry = useMemo(() => {
    const geo = new THREE.BufferGeometry();
    if (rows < 2 || cols < 2) return geo;
    const positions: number[] = [];
    const colors: number[] = [];
    for (let row = 0; row < rows; row += 1) {
      const z = HALF - (row / Math.max(1, rows - 1)) * (2 * HALF);
      for (let col = 0; col < cols; col += 1) {
        const x = -HALF + (col / Math.max(1, cols - 1)) * (2 * HALF);
        const value = matrix[row]?.[col] ?? minZ;
        const t = (value - minZ) / spanZ;
        const height = 0.05 + t * 0.5;
        positions.push(x, height, z);
        const [r, g, b] = ramp(t);
        colors.push(r, g, b);
      }
    }
    const indices: number[] = [];
    for (let row = 0; row < rows - 1; row += 1) {
      for (let col = 0; col < cols - 1; col += 1) {
        const a = row * cols + col;
        const b = a + 1;
        const c = a + cols;
        const d = c + 1;
        indices.push(a, c, b, b, c, d);
      }
    }
    geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
    geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    geo.setIndex(indices);
    geo.computeVertexNormals();
    return geo;
  }, [matrix, rows, cols, minZ, spanZ]);
  useEffect(() => () => geometry.dispose(), [geometry]);
  const wireGeometry = useMemo(() => new THREE.WireframeGeometry(geometry), [geometry]);
  useEffect(() => () => wireGeometry.dispose(), [wireGeometry]);

  const savePng = () => {
    const canvas = wrapper.current?.querySelector("canvas");
    if (!canvas) return;
    const link = document.createElement("a");
    link.href = canvas.toDataURL("image/png");
    link.download = "kardon-surface-3d.png";
    link.click();
  };

  return (
    <>
      <div className="k2-plot3d-axes">
        <span><b>X</b>{xLabel}: {formatX(xValues[0])} — {formatX(xValues[xValues.length - 1])}</span>
        <span><b>Y</b>{yLabel}: {formatY(yValues[0])} — {formatY(yValues[yValues.length - 1])}</span>
        <span><b>Z</b>{zLabel}: {formatZ(minZ)} — {formatZ(maxZ)}</span>
      </div>
      <div className="kc-plot3d" ref={wrapper} {...handlers} role="img" aria-label={`3D поверхность: ${zLabel}`}>
        <Canvas
          frameloop="demand"
          dpr={[1, 1.6]}
          camera={{ fov: 34, near: 0.05, far: 20, position: [1.4, 1.2, 1.5] }}
          gl={{ antialias: true, alpha: true, powerPreference: "low-power", preserveDrawingBuffer: true }}
          fallback={<div className="kc-empty">WebGL недоступен — используйте 2D-тепловую карту или таблицу.</div>}
        >
          <CameraRig yaw={view.yaw} pitch={view.pitch} radius={view.radius} />
          <ambientLight intensity={0.9} />
          <directionalLight position={[2.5, 4, 2]} intensity={1.8} />
          <directionalLight position={[-2, 1.5, -2]} intensity={0.5} color="#8fb1c5" />
          <mesh geometry={geometry}>
            <meshStandardMaterial vertexColors side={THREE.DoubleSide} roughness={0.5} metalness={0.06} />
          </mesh>
          <lineSegments geometry={wireGeometry}>
            <lineBasicMaterial color="#0a0b0a" transparent opacity={0.22} />
          </lineSegments>
          <AxesLines />
          <AxisLetter text="X" position={[0, 0.02, HALF + 0.14]} />
          <AxisLetter text="Y" position={[-HALF - 0.14, 0.02, 0]} />
          <AxisLetter text="Z" position={[-HALF, 0.68, HALF]} color="#e3b25a" />
        </Canvas>
        <div className="kc-plot3d-hint">
          <span>Перетащите — поворот · колесо — масштаб</span>
          <button type="button" onClick={() => setView(initial)}>Сбросить вид</button>
          <button type="button" onClick={savePng}>PNG</button>
        </div>
      </div>
      <div className="kc-plot3d-legend">
        <span><i style={{ background: "linear-gradient(90deg, rgb(27,42,35), rgb(86,130,110), rgb(227,178,90))" }} />низ → верх</span>
        <span>Сетка — расчётная поверхность по двум выбранным допущениям; 2D-тепловая карта и таблица показывают точные значения.</span>
      </div>
    </>
  );
}

export type Scatter3DPoint = {
  x: number;
  y: number;
  z: number;
  group: string;
  label?: string;
};

export function Scatter3D({
  points,
  groups,
  xLabel,
  yLabel,
  zLabel,
  format = (value: number) => value.toLocaleString("ru-RU", { maximumFractionDigits: 2 }),
}: {
  points: Scatter3DPoint[];
  groups: Array<{ id: string; name: string; color?: ChartColor }>;
  xLabel: string;
  yLabel: string;
  zLabel: string;
  format?: (value: number) => string;
}) {
  const wrapper = useRef<HTMLDivElement | null>(null);
  const initial = { yaw: 0.7, pitch: 0.4, radius: 2.25 };
  const { view, setView, handlers } = useOrbit(initial);
  const [active, setActive] = useState<number | null>(null);
  const colorMap = useMemo(() => {
    const map: Record<string, string> = {};
    const palette: ChartColor[] = ["chlorophyll", "pollen", "steel", "clay", "violet", "teal"];
    groups.forEach((group, index) => {
      map[group.id] = COLOR_HEX[group.color ?? palette[index % palette.length]];
    });
    return map;
  }, [groups]);
  const ranges = useMemo(() => {
    const xs = points.map((point) => point.x);
    const ys = points.map((point) => point.y);
    const zs = points.map((point) => point.z);
    const bound = (values: number[]): [number, number] => {
      const min = Math.min(...values);
      const max = Math.max(...values);
      const pad = (max - min || 1) * 0.1;
      return [min - pad, max + pad];
    };
    return { x: bound(xs), y: bound(ys), z: bound(zs) };
  }, [points]);
  const normalized = useMemo(
    () =>
      points.map((point) => {
        const nx = ((point.x - ranges.x[0]) / (ranges.x[1] - ranges.x[0] || 1) - 0.5) * (2 * HALF);
        const ny = ((point.y - ranges.y[0]) / (ranges.y[1] - ranges.y[0] || 1) - 0.5) * 0.76 + 0.26;
        const nz = ((point.z - ranges.z[0]) / (ranges.z[1] - ranges.z[0] || 1) - 0.5) * (2 * HALF);
        return { ...point, nx, ny, nz };
      }),
    [points, ranges],
  );
  const savePng = () => {
    const canvas = wrapper.current?.querySelector("canvas");
    if (!canvas) return;
    const link = document.createElement("a");
    link.href = canvas.toDataURL("image/png");
    link.download = "kardon-scatter-3d.png";
    link.click();
  };

  return (
    <>
      <div className="k2-plot3d-axes">
        <span><b>X</b>{xLabel}</span>
        <span><b>Y</b>{yLabel}</span>
        <span><b>Z</b>{zLabel}</span>
      </div>
      <div className="kc-plot3d" ref={wrapper} {...handlers} role="img" aria-label="3D проекция многомерных измерений">
        <Canvas
          frameloop="demand"
          dpr={[1, 1.6]}
          camera={{ fov: 34, near: 0.05, far: 20, position: [1.4, 1.2, 1.5] }}
          gl={{ antialias: true, alpha: true, powerPreference: "low-power", preserveDrawingBuffer: true }}
          fallback={<div className="kc-empty">WebGL недоступен — используйте 2D-график.</div>}
        >
          <CameraRig yaw={view.yaw} pitch={view.pitch} radius={view.radius} />
          <ambientLight intensity={0.9} />
          <directionalLight position={[2.5, 4, 2]} intensity={1.6} />
          <AxesLines />
          <AxisLetter text="X" position={[0, 0.03, HALF + 0.14]} />
          <AxisLetter text="Y" position={[-HALF - 0.14, 0.03, 0]} />
          <AxisLetter text="Z" position={[-HALF, 0.68, HALF]} color="#e3b25a" />
          {normalized.map((point, index) => (
            <mesh
              key={`${point.label || point.group}-${index}`}
              position={[point.nx, point.ny, point.nz]}
              onPointerOver={(event) => {
                event.stopPropagation();
                setActive(index);
              }}
              onPointerOut={() => setActive((current) => (current === index ? null : current))}
            >
              <sphereGeometry args={[active === index ? 0.038 : 0.028, 16, 12]} />
              <meshStandardMaterial color={colorMap[point.group] ?? "#e3b25a"} roughness={0.4} metalness={0.1} />
            </mesh>
          ))}
        </Canvas>
        <div className="kc-plot3d-hint">
          <span>{active != null ? `${normalized[active].label || ""} · ${groups.find((group) => group.id === normalized[active].group)?.name || ""}` : "Перетащите — поворот · колесо — масштаб"}</span>
          <button type="button" onClick={() => setView(initial)}>Сбросить вид</button>
          <button type="button" onClick={savePng}>PNG</button>
        </div>
      </div>
      <div className="kc-plot3d-legend">
        {groups.map((group) => (
          <span key={group.id}>
            <i style={{ background: colorMap[group.id] ?? "#93b77d" }} />
            {group.name}
          </span>
        ))}
        {active != null ? (
          <b>
            {normalized[active].label}: {xLabel} {format(normalized[active].x)}, {yLabel} {format(normalized[active].y)}, {zLabel} {format(normalized[active].z)}
          </b>
        ) : null}
      </div>
    </>
  );
}
