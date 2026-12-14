import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OBJLoader } from "three/addons/loaders/OBJLoader.js";
import { PLYLoader } from "three/addons/loaders/PLYLoader.js";
import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { fetchTerrainBinary, type TerrainModel } from "../lib/api";

type ColorMode = "height" | "intensity" | "native";

const COLOR_LABELS: Record<ColorMode, string> = {
  height: "Высота",
  intensity: "Интенсивность",
  native: "Цвет файла",
};

type Stop = [number, number, number, number];

// Тёмная хлорофилловая база → chlorophyll → pollen → кость.
const RAMP_HEIGHT: Stop[] = [
  [0, 0.11, 0.17, 0.14],
  [0.3, 0.24, 0.35, 0.27],
  [0.6, 0.56, 0.69, 0.48],
  [0.84, 0.89, 0.7, 0.35],
  [1, 0.96, 0.93, 0.85],
];

const RAMP_INTENSITY: Stop[] = [
  [0, 0.1, 0.12, 0.11],
  [0.55, 0.52, 0.56, 0.54],
  [1, 0.95, 0.91, 0.85],
];

function paintRamp(ramp: Stop[], values: Float32Array, colors: Float32Array) {
  for (let index = 0; index < values.length; index += 1) {
    let t = values[index];
    if (!Number.isFinite(t)) t = 0;
    if (t < 0) t = 0;
    else if (t > 1) t = 1;
    let cursor = 0;
    while (cursor < ramp.length - 2 && t > ramp[cursor + 1][0]) cursor += 1;
    const [t0, r0, g0, b0] = ramp[cursor];
    const [t1, r1, g1, b1] = ramp[cursor + 1];
    const k = t1 > t0 ? (t - t0) / (t1 - t0) : 0;
    colors[index * 3] = r0 + (r1 - r0) * k;
    colors[index * 3 + 1] = g0 + (g1 - g0) * k;
    colors[index * 3 + 2] = b0 + (b1 - b0) * k;
  }
}

type Loaded = {
  object: THREE.Object3D;
  dispose: () => void;
  kind: "points" | "mesh";
  pointsShown: number | null;
  totalPoints: number | null;
  preview: boolean;
  colorModes: ColorMode[];
  defaultMode: ColorMode;
  colorApply?: (mode: ColorMode) => void;
  minY: number;
  note: string;
};

function disposeObject(root: THREE.Object3D) {
  const materials = new Set<THREE.Material>();
  root.traverse((node) => {
    const holder = node as THREE.Mesh;
    if (holder.geometry) holder.geometry.dispose();
    const material = holder.material;
    if (Array.isArray(material)) material.forEach((item) => materials.add(item));
    else if (material) materials.add(material);
  });
  const textures = new Set<THREE.Texture>();
  for (const material of materials) {
    for (const value of Object.values(material as unknown as Record<string, unknown>)) {
      if (value instanceof THREE.Texture) textures.add(value);
    }
    material.dispose();
  }
  textures.forEach((texture) => {
    const image = texture.image as { close?: () => void } | undefined;
    image?.close?.();
    texture.dispose();
  });
}

function normalizeObject(object: THREE.Object3D, target = 6): { holder: THREE.Group; minY: number } {
  object.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(object);
  if (box.isEmpty()) throw new Error("В файле нет геометрии для отображения.");
  const size = box.getSize(new THREE.Vector3());
  const extent = Math.max(size.x, size.y, size.z);
  if (!Number.isFinite(extent) || extent <= 0) throw new Error("Размер модели нулевой.");
  const center = box.getCenter(new THREE.Vector3());
  const scale = target / extent;
  const holder = new THREE.Group();
  holder.scale.setScalar(scale);
  holder.position.copy(center).multiplyScalar(-scale);
  holder.add(object);
  return { holder, minY: (box.min.y - center.y) * scale };
}

function rampPointCloud(geometry: THREE.BufferGeometry, heights: Float32Array, intensities: Float32Array | null): (mode: ColorMode) => void {
  if (!geometry.attributes.color) {
    geometry.setAttribute("color", new THREE.BufferAttribute(new Float32Array(heights.length * 3), 3));
  }
  const colors = (geometry.attributes.color as THREE.BufferAttribute).array as Float32Array;
  return (mode: ColorMode) => {
    const useIntensity = mode === "intensity" && intensities !== null;
    paintRamp(useIntensity ? RAMP_INTENSITY : RAMP_HEIGHT, useIntensity && intensities ? intensities : heights, colors);
    (geometry.attributes.color as THREE.BufferAttribute).needsUpdate = true;
  };
}

function heightValues(positions: ArrayLike<number>, axis: 1 | 2): Float32Array {
  const count = Math.floor(positions.length / 3);
  const values = new Float32Array(count);
  let min = Infinity;
  let max = -Infinity;
  for (let i = 0; i < count; i += 1) {
    const value = positions[i * 3 + axis];
    values[i] = value;
    if (value < min) min = value;
    if (value > max) max = value;
  }
  const span = max - min || 1;
  for (let i = 0; i < count; i += 1) values[i] = (values[i] - min) / span;
  return values;
}

async function loadPointPreview(model: TerrainModel): Promise<Loaded> {
  const buffer = await fetchTerrainBinary(`/api/terrain/models/${encodeURIComponent(model.id)}/preview`);
  const points = new Float32Array(buffer);
  const count = Math.floor(points.length / 4);
  if (count === 0) throw new Error("В облаке точек нет данных.");
  const positions = new Float32Array(count * 3);
  const heights = new Float32Array(count);
  const intensities = new Float32Array(count);
  let hMin = Infinity;
  let hMax = -Infinity;
  let iMax = 0;
  for (let i = 0; i < count; i += 1) {
    const x = points[i * 4];
    const y = points[i * 4 + 1];
    const z = points[i * 4 + 2];
    const intensity = points[i * 4 + 3];
    positions[i * 3] = x;
    positions[i * 3 + 1] = z;
    positions[i * 3 + 2] = -y;
    heights[i] = z;
    intensities[i] = intensity;
    if (z < hMin) hMin = z;
    if (z > hMax) hMax = z;
    if (intensity > iMax) iMax = intensity;
  }
  const span = hMax - hMin || 1;
  for (let i = 0; i < count; i += 1) {
    heights[i] = (heights[i] - hMin) / span;
    if (iMax > 0) intensities[i] = intensities[i] / iMax;
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(positions, 3));
  const apply = rampPointCloud(geometry, heights, intensities);
  apply("height");
  geometry.computeBoundingSphere();
  const material = new THREE.PointsMaterial({
    size: 0.045,
    vertexColors: true,
    sizeAttenuation: true,
    transparent: true,
    opacity: 0.94,
  });
  const cloud = new THREE.Points(geometry, material);
  const { holder, minY } = normalizeObject(cloud);
  const total = model.points ?? count;
  const preview = total > count;
  return {
    object: holder,
    dispose: () => disposeObject(holder),
    kind: "points",
    pointsShown: count,
    totalPoints: total,
    preview,
    colorModes: iMax > 0 ? ["height", "intensity"] : ["height"],
    defaultMode: "height",
    colorApply: apply,
    minY,
    note: preview
      ? `Для просмотра облако прорежено до ${count.toLocaleString("ru-RU")} точек. Исходный файл не изменён.`
      : "Облако точек показано в исходных координатах, высота — по оси Z.",
  };
}

async function loadPly(model: TerrainModel): Promise<Loaded> {
  const buffer = await fetchTerrainBinary(`/api/terrain/models/${encodeURIComponent(model.id)}/file`);
  const geometry = new PLYLoader().parse(buffer);
  const positions = geometry.attributes.position;
  if (!positions || positions.count === 0) throw new Error("В PLY нет вершин.");
  const count = positions.count;
  const hasColor = Boolean(geometry.attributes.color);
  let apply: Loaded["colorApply"];
  let modes: ColorMode[];
  if (hasColor) {
    modes = ["native"];
  } else {
    const heights = heightValues(positions.array as ArrayLike<number>, 2);
    apply = rampPointCloud(geometry, heights, null);
    apply("height");
    modes = ["height"];
  }
  const isMesh = Boolean(geometry.index);
  let object: THREE.Object3D;
  if (isMesh) {
    if (!geometry.attributes.normal) geometry.computeVertexNormals();
    const material = new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.92,
      metalness: 0.02,
      side: THREE.DoubleSide,
    });
    object = new THREE.Mesh(geometry, material);
  } else {
    const material = new THREE.PointsMaterial({
      size: 0.045,
      vertexColors: true,
      sizeAttenuation: true,
    });
    object = new THREE.Points(geometry, material);
  }
  geometry.computeBoundingSphere();
  const { holder, minY } = normalizeObject(object);
  return {
    object: holder,
    dispose: () => disposeObject(holder),
    kind: isMesh ? "mesh" : "points",
    pointsShown: count,
    totalPoints: count,
    preview: false,
    colorModes: modes,
    defaultMode: modes[0],
    colorApply: apply,
    minY,
    note: isMesh ? "Полигональная поверхность из PLY, цвета вершин сохранены." : "Облако точек PLY.",
  };
}

async function loadObj(model: TerrainModel): Promise<Loaded> {
  const buffer = await fetchTerrainBinary(`/api/terrain/models/${encodeURIComponent(model.id)}/file`);
  const text = new TextDecoder().decode(buffer);
  const group = new OBJLoader().parse(text);
  let meshes = 0;
  group.traverse((node) => {
    const mesh = node as THREE.Mesh;
    if (!mesh.isMesh) return;
    meshes += 1;
    if (!mesh.geometry.attributes.normal) mesh.geometry.computeVertexNormals();
    const material = mesh.material as THREE.Material;
    if (material instanceof THREE.MeshPhongMaterial || material instanceof THREE.MeshLambertMaterial) {
      material.color.set("#cbc4b4");
    }
    material.side = THREE.DoubleSide;
  });
  if (!meshes) throw new Error("В OBJ не найдено полигонов.");
  const { holder, minY } = normalizeObject(group);
  return {
    object: holder,
    dispose: () => disposeObject(holder),
    kind: "mesh",
    pointsShown: null,
    totalPoints: null,
    preview: false,
    colorModes: [],
    defaultMode: "native",
    minY,
    note: "Полигональная модель OBJ. Внешние текстуры и материалы из соседних файлов не подгружаются.",
  };
}

async function loadGltf(model: TerrainModel): Promise<Loaded> {
  const buffer = await fetchTerrainBinary(`/api/terrain/models/${encodeURIComponent(model.id)}/file`);
  const loader = new GLTFLoader();
  let payload: ArrayBuffer | string = buffer;
  if (model.format === "gltf") {
    const text = new TextDecoder().decode(buffer);
    try {
      const manifest = JSON.parse(text) as { buffers?: { uri?: string }[]; images?: { uri?: string }[] };
      const external = [...(manifest.buffers ?? []), ...(manifest.images ?? [])].some(
        (item) => item.uri && !item.uri.startsWith("data:"),
      );
      if (external) throw new Error("GLTF со ссылками на внешние файлы не поддерживается. Сохраните модель одним файлом GLB.");
    } catch (error) {
      if (error instanceof Error && error.message.startsWith("GLTF")) throw error;
      throw new Error("Файл GLTF не является корректным JSON.", { cause: error }) as Error;
    }
    payload = text;
  }
  const gltf = await loader.parseAsync(payload, "");
  const scene = gltf.scene ?? gltf.scenes[0];
  if (!scene) throw new Error("В файле нет сцены.");
  let meshes = 0;
  scene.traverse((node) => {
    const mesh = node as THREE.Mesh;
    if (!mesh.isMesh) return;
    meshes += 1;
    if (!mesh.geometry.attributes.normal) mesh.geometry.computeVertexNormals();
    const material = mesh.material as THREE.Material;
    if (material && "side" in material) material.side = THREE.DoubleSide;
  });
  if (!meshes) throw new Error("В модели нет полигонов.");
  const { holder, minY } = normalizeObject(scene);
  return {
    object: holder,
    dispose: () => disposeObject(holder),
    kind: "mesh",
    pointsShown: null,
    totalPoints: null,
    preview: false,
    colorModes: [],
    defaultMode: "native",
    minY,
    note: "Модель glTF показана с собственными материалами и текстурами внутри контейнера.",
  };
}

async function loadTerrain(model: TerrainModel): Promise<Loaded> {
  if (model.format === "las" || model.format === "laz") return loadPointPreview(model);
  if (model.format === "ply") return loadPly(model);
  if (model.format === "obj") return loadObj(model);
  if (model.format === "glb" || model.format === "gltf") return loadGltf(model);
  throw new Error(`Формат ${model.format} не поддерживается просмотрщиком.`);
}

function kindLabel(kind: string): string {
  if (kind === "lidar") return "LiDAR · облако точек";
  if (kind === "pointcloud") return "PLY · точки или поверхность";
  return "3D-модель";
}

function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes <= 0) return "0 Б";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} КБ`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} МБ`;
}

function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return value.toLocaleString("ru-RU");
}

function formatMeters(values: number[] | undefined): string | null {
  if (!values || values.length < 3) return null;
  const [dx, dy, dz] = values;
  return [dx, dy, dz].map((value) => value.toLocaleString("ru-RU", { maximumFractionDigits: 2 })).join(" × ");
}

function StageEnvironment() {
  const { gl, scene } = useThree();
  useEffect(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const environment = pmrem.fromScene(new RoomEnvironment(), 0.04);
    scene.environment = environment.texture;
    return () => {
      scene.environment = null;
      environment.dispose();
      pmrem.dispose();
    };
  }, [gl, scene]);
  return null;
}

function CameraRig({ reduced, spin, resetKey }: { reduced: boolean; spin: boolean; resetKey: number }) {
  const { camera, gl } = useThree();
  const controls = useRef<OrbitControls | null>(null);

  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    controls.current = orbit;
    orbit.enableDamping = !reduced;
    orbit.dampingFactor = 0.08;
    orbit.screenSpacePanning = true;
    orbit.minDistance = 1.2;
    orbit.maxDistance = 42;
    orbit.maxPolarAngle = Math.PI * 0.55;
    orbit.target.set(0, 0, 0);
    orbit.update();
    const element = gl.domElement;
    element.tabIndex = 0;
    element.setAttribute("aria-label", "Трёхмерный просмотр модели. Перетаскивание вращает, колесо масштабирует.");
    return () => {
      orbit.dispose();
      controls.current = null;
    };
  }, [camera, gl, reduced]);

  useEffect(() => {
    const orbit = controls.current;
    if (!orbit) return;
    orbit.autoRotate = spin && !reduced;
    orbit.autoRotateSpeed = 1.1;
  }, [spin, reduced]);

  useEffect(() => {
    if (resetKey === 0) return;
    camera.position.set(7.2, 5.4, 8.4);
    controls.current?.target.set(0, 0, 0);
    controls.current?.update();
  }, [resetKey, camera]);

  useFrame(() => {
    controls.current?.update();
  });
  return null;
}

type ViewState =
  | { status: "loading" }
  | { status: "ready"; loaded: Loaded }
  | { status: "error"; message: string };

export function TerrainViewer({ model }: { model: TerrainModel }) {
  const [state, setState] = useState<ViewState>({ status: "loading" });
  const [mode, setMode] = useState<ColorMode>("height");
  const [showGrid, setShowGrid] = useState(true);
  const [spin, setSpin] = useState(false);
  const [resetKey, setResetKey] = useState(0);
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(query.matches);
    update();
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);

  useEffect(() => {
    let cancelled = false;
    setState({ status: "loading" });
    setSpin(false);
    setShowGrid(true);
    loadTerrain(model)
      .then((loaded) => {
        if (cancelled) {
          loaded.dispose();
          return;
        }
        setMode(loaded.defaultMode);
        setState({ status: "ready", loaded });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        setState({ status: "error", message: error instanceof Error ? error.message : String(error) });
      });
    return () => {
      cancelled = true;
    };
  }, [model]);

  useEffect(() => {
    if (state.status !== "ready") return;
    const loaded = state.loaded;
    return () => loaded.dispose();
  }, [state]);

  const chooseMode = (next: ColorMode) => {
    setMode(next);
    if (state.status === "ready") state.loaded.colorApply?.(next);
  };

  const ready = state.status === "ready" ? state.loaded : null;
  const bbox = model.bbox;
  const dims = bbox ? [bbox.max[0] - bbox.min[0], bbox.max[1] - bbox.min[1], bbox.max[2] - bbox.min[2]] : undefined;

  return (
    <div className="terrain-viewer-wrap">
      <div className="terrain-canvas">
        {ready ? (
          <Canvas
            camera={{ position: [7.2, 5.4, 8.4], fov: 38, near: 0.05, far: 200 }}
            dpr={[1, 2]}
            gl={{ antialias: true, alpha: true }}
          >
            <StageEnvironment />
            <ambientLight intensity={0.35} />
            <hemisphereLight args={["#e9e2d2", "#141715", 0.7]} />
            <directionalLight position={[6, 9, 4]} intensity={2.2} color="#fff3dd" />
            <directionalLight position={[-6, 4, -5]} intensity={0.7} color="#90a9ba" />
            <primitive object={ready.object} />
            {showGrid && (
              <gridHelper args={[12, 24, "#4a5148", "#2a2e29"]} position={[0, ready.minY - 0.01, 0]} />
            )}
            <CameraRig reduced={reduced} spin={spin} resetKey={resetKey} />
          </Canvas>
        ) : (
          <div className="terrain-placeholder" role="status">
            {state.status === "loading" ? (
              <>
                <span className="terrain-loader" aria-hidden="true" />
                <p>
                  Готовим модель: {model.format.toUpperCase()} · {formatBytes(model.size)}
                </p>
              </>
            ) : (
              <>
                <b>Не удалось открыть файл</b>
                <p role="alert">{state.status === "error" ? state.message : ""}</p>
              </>
            )}
          </div>
        )}
        <div className="terrain-hud" aria-hidden="true">
          <span>{kindLabel(model.kind)}</span>
          {ready && ready.pointsShown !== null ? (
            <span>
              {ready.preview
                ? `Показано ${formatCount(ready.pointsShown)} из ${formatCount(ready.totalPoints ?? model.points ?? ready.pointsShown)} точек`
                : `${formatCount(ready.pointsShown)} точек`}
            </span>
          ) : null}
        </div>
        {ready && (
          <div className="terrain-tools" role="toolbar" aria-label="Управление просмотром">
            <button type="button" onClick={() => setResetKey((value) => value + 1)}>
              Сбросить камеру
            </button>
            {ready.colorModes.length > 1
              ? ready.colorModes.map((item) => (
                  <button
                    key={item}
                    type="button"
                    aria-pressed={mode === item}
                    className={mode === item ? "is-active" : ""}
                    onClick={() => chooseMode(item)}
                  >
                    {COLOR_LABELS[item]}
                  </button>
                ))
              : null}
            <button
              type="button"
              aria-pressed={showGrid}
              className={showGrid ? "is-active" : ""}
              onClick={() => setShowGrid((value) => !value)}
            >
              Сетка
            </button>
            {!reduced && (
              <button
                type="button"
                aria-pressed={spin}
                className={spin ? "is-active" : ""}
                onClick={() => setSpin((value) => !value)}
              >
                Вращение
              </button>
            )}
          </div>
        )}
      </div>
      <div className="terrain-meta">
        {model.is_demo && (
          <p className="terrain-demo-note">Демонстрационная модель — не данные вашего хозяйства.</p>
        )}
        <dl>
          <div>
            <dt>Формат</dt>
            <dd>
              {model.format.toUpperCase()}
              {model.las_version ? ` · LAS ${model.las_version}` : ""}
              {model.has_faces ? " · с полигонами" : ""}
            </dd>
          </div>
          <div>
            <dt>Размер файла</dt>
            <dd>{formatBytes(model.size)}</dd>
          </div>
          {model.points != null && (
            <div>
              <dt>Точек в файле</dt>
              <dd>{formatCount(model.points)}</dd>
            </div>
          )}
          {dims && (
            <div>
              <dt>Габариты X × Y × Z</dt>
              <dd>{formatMeters(dims)} ед. файла</dd>
            </div>
          )}
          <div>
            <dt>Импортирован</dt>
            <dd>{new Date(model.imported_at).toLocaleString("ru-RU")}</dd>
          </div>
          <div>
            <dt>Источник</dt>
            <dd>{model.source || "не указан"}</dd>
          </div>
          <div>
            <dt>SHA-256</dt>
            <dd title={model.sha256} className="mono">
              {model.sha256.slice(0, 16)}…
            </dd>
          </div>
        </dl>
        {ready?.note && <p className="terrain-note">{ready.note}</p>}
      </div>
    </div>
  );
}
