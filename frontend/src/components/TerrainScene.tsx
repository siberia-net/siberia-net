import { contours } from "d3-contour";
import { ImprovedNoise } from "three/addons/math/ImprovedNoise.js";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useEffect, useMemo, useRef } from "react";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import * as THREE from "three";
import type { SwarmDrone } from "../lib/swarm";

export type TerrainCommand = { type: "zoom-in" | "zoom-out" | "reset" };

type TerrainProps = {
  drones: SwarmDrone[];
  selectedId: string;
  onSelect: (id: string) => void;
  relief: boolean;
  reduced: boolean;
  focus: boolean;
  command: TerrainCommand | null;
};

const FIELD_WIDTH = 18;
const FIELD_DEPTH = 13.5;

const OVERVIEW: [number, number, number] = [5.6, 6.9, 9.8];

const groundNoise = new ImprovedNoise();

function riverX(z: number) {
  return 0.58 * Math.sin(z * 0.62) + 0.2 * Math.sin(z * 1.75 + 0.7);
}

function heightAt(x: number, z: number) {
  const rx = riverX(z);
  const riverD = Math.abs(x - rx);
  const ridgeZ = -1.15 + 0.3 * Math.sin(x * 0.55) + 0.12 * Math.sin(x * 1.25);
  const ridge =
    1.6 *
    Math.exp(-Math.pow((z - ridgeZ) / 0.92, 2)) *
    (0.72 + 0.28 * Math.cos(x * 0.5));
  const south = z > ridgeZ ? Math.min(0.48, (z - ridgeZ) * 0.12) : 0;
  const base = 0.14 + 0.045 * (Math.abs(x) / 5);
  const channel = 0.4 * Math.exp(-Math.pow(riverD / 0.32, 2));
  const bank = 0.14 * Math.exp(-Math.pow((riverD - 0.58) / 0.42, 2));
  const land = Math.min(1, riverD / 0.75);
  const grain = land * (groundNoise.noise(x * 0.7, z * 0.7, 3) * 0.28
    + groundNoise.noise(x * 2.4, z * 2.4, 3) * 0.075);
  const foothills = 0.48 * Math.exp(-((x - 3.6) ** 2 / 6 + (z + 2.4) ** 2 / 3))
    + 0.39 * Math.exp(-((x + 4.8) ** 2 / 5 + (z - 1.8) ** 2 / 4));
  const valley = THREE.MathUtils.smoothstep(riverD, 0.1, 1.08);
  return base + ridge * (0.25 + 0.75 * valley) + south + bank + grain + foothills - channel;
}

function buildTerrain() {
  const geo = new THREE.PlaneGeometry(FIELD_WIDTH, FIELD_DEPTH, 168, 126);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  const colors: number[] = [];
  const low = new THREE.Color("#434940");
  const mid = new THREE.Color("#66715b");
  const high = new THREE.Color("#b5a68e");
  const shadeColor = new THREE.Color("#403a38");
  const edgeColor = new THREE.Color("#100d1c");

  for (let i = 0; i < pos.count; i += 1) {
    const x = pos.getX(i);
    const z = pos.getZ(i);
    const y = heightAt(x, z);
    pos.setY(i, y);
    const t = Math.min(1, Math.max(0, (y + 0.1) / 2.3));
    const color = low
      .clone()
      .lerp(mid, Math.min(1, t * 1.8))
      .lerp(high, THREE.MathUtils.smoothstep(t, 0.46, 1));
    const slope = Math.abs(heightAt(x + 0.15, z) - y) + Math.abs(heightAt(x, z + 0.15) - y);
    color.lerp(shadeColor, Math.min(0.28, slope * 0.35));
    color.offsetHSL(0, 0, groundNoise.noise(x * 3, z * 3, 5) * 0.085);
    const rim = Math.max(Math.abs(x) / (FIELD_WIDTH / 2), Math.abs(z) / (FIELD_DEPTH / 2));
    color.lerp(edgeColor, THREE.MathUtils.smoothstep(rim, 0.78, 1) * 0.88);
    colors.push(color.r, color.g, color.b);
  }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  geo.computeVertexNormals();
  return geo;
}

function buildRiver() {
  const segments = 180;
  const positions: number[] = [];
  const indices: number[] = [];
  for (let i = 0; i <= segments; i += 1) {
    const z = (i / segments - 0.5) * FIELD_DEPTH;
    const center = riverX(z);
    const half = 0.3 + 0.08 * Math.sin(z * 1.2 + 0.8) + 0.05 * Math.sin(z * 2.6);
    const y = heightAt(center, z) + 0.074;
    positions.push(center - half, y, z, center + half, y, z);
    if (i < segments) {
      const a = i * 2;
      indices.push(a, a + 1, a + 2, a + 1, a + 3, a + 2);
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  geo.setIndex(indices);
  geo.computeVertexNormals();
  return geo;
}

function RiverSurface({ geometry, reduced }: { geometry: THREE.BufferGeometry; reduced: boolean }) {
  const time = useRef({ value: 0 });
  useFrame((_, delta) => {
    time.current.value = reduced ? 0 : Math.min(4, time.current.value + delta);
  });
  return (
    <mesh geometry={geometry}>
      <meshStandardMaterial
        color="#3b6672"
        roughness={0.43}
        metalness={0.06}
        side={THREE.DoubleSide}
        onBeforeCompile={(shader) => {
          shader.uniforms.uFlow = time.current;
          shader.vertexShader = `varying float vRiverZ;\n${shader.vertexShader}`.replace(
            "#include <begin_vertex>", "#include <begin_vertex>\nvRiverZ = position.z;",
          );
          shader.fragmentShader = `uniform float uFlow;\nvarying float vRiverZ;\n${shader.fragmentShader}`.replace(
            "#include <color_fragment>",
            "#include <color_fragment>\nfloat distanceToGlint = vRiverZ - (uFlow * 2.4 - 4.8);\nfloat sweep = exp(-1.6 * distanceToGlint * distanceToGlint);\ndiffuseColor.rgb *= 1.0 + 0.36 * sweep * sin(uFlow * 0.785398);",
          );
        }}
      />
    </mesh>
  );
}

function buildContours() {
  const x0 = -FIELD_WIDTH / 2;
  const z0 = -FIELD_DEPTH / 2;
  const step = 0.14;
  const nx = Math.floor(FIELD_WIDTH / step) + 1;
  const nz = Math.floor(FIELD_DEPTH / step) + 1;
  const heights = Array.from({ length: nx * nz }, (_, i) =>
    heightAt(x0 + (i % nx) * step, z0 + Math.floor(i / nx) * step),
  );
  const lines = contours().size([nx, nz]).thresholds([0.3, 0.5, 0.7, 0.9, 1.1, 1.3, 1.5, 1.7])(heights);
  const positions: number[] = [];
  for (const { coordinates, value } of lines) {
    for (const polygon of coordinates) {
      for (const ring of polygon) {
        for (let i = 1; i < ring.length; i += 1) {
          const [ax, az] = ring[i - 1];
          const [bx, bz] = ring[i];
          if (ax === bx && (ax === 0 || ax === nx) || az === bz && (az === 0 || az === nz)) continue;
          positions.push(
            x0 + (ax - 0.5) * step, value + 0.014, z0 + (az - 0.5) * step,
            x0 + (bx - 0.5) * step, value + 0.014, z0 + (bz - 0.5) * step,
          );
        }
      }
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
  return geo;
}

function labelTexture(text: string, color: string) {
  const canvas = document.createElement("canvas");
  canvas.width = 256;
  canvas.height = 64;
  const ctx = canvas.getContext("2d");
  if (ctx) {
    ctx.clearRect(0, 0, 256, 64);
    ctx.font = "500 26px 'IBM Plex Mono', monospace";
    ctx.fillStyle = color;
    ctx.textAlign = "center";
    ctx.fillText(text, 128, 39);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function Marker({
  drone,
  x,
  z,
  selected,
  showLabel,
  onSelect,
  reduced,
  index,
}: {
  drone: SwarmDrone;
  x: number;
  z: number;
  selected: boolean;
  showLabel: boolean;
  onSelect: (id: string) => void;
  reduced: boolean;
  index: number;
}) {
  const group = useRef<THREE.Group>(null);
  const y = heightAt(x, z) + 0.06;
  const color = selected ? "#ffb46b" : "#eef0ea";
  const texture = useMemo(() => labelTexture(drone.drone_id, color), [drone.drone_id, color]);

  useFrame((state) => {
    if (group.current && selected && !reduced) {
      group.current.position.y = y + Math.sin(state.clock.elapsedTime * 2.2) * 0.025;
    }
  });

  return (
    <group ref={group} position={[x, y, z]}>
      <mesh
        position={[0, 0.14, 0]}
        rotation={[0, Math.PI / 4, 0]}
        onClick={(event) => {
          event.stopPropagation();
          onSelect(drone.drone_id);
        }}
      >
        <octahedronGeometry args={[0.1, 0]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={selected ? 0.55 : 0.1} roughness={0.42} />
      </mesh>
      <mesh
        position={[0, 0.12, 0]}
        onClick={(event) => {
          event.stopPropagation();
          onSelect(drone.drone_id);
        }}
      >
        <sphereGeometry args={[0.46, 10, 8]} />
        <meshBasicMaterial transparent opacity={0} depthWrite={false} />
      </mesh>
      {selected && (
        <mesh position={[0, 0.018, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.2, 0.235, 32]} />
          <meshBasicMaterial color={color} transparent opacity={0.72} side={THREE.DoubleSide} />
        </mesh>
      )}
      {showLabel && (
        <sprite position={[x < 0 ? 0.82 : -0.82, 0.42 + index * 0.18, 0]} scale={[1.2, 0.3, 1]}>
          <spriteMaterial map={texture} transparent depthTest={false} />
        </sprite>
      )}
    </group>
  );
}

function CameraRig({ target, reduced, command }: { target: [number, number, number] | null; reduced: boolean; command: TerrainCommand | null }) {
  const { camera, gl } = useThree();
  const controls = useRef<OrbitControls | null>(null);
  const destination = useRef(new THREE.Vector3());
  const center = useRef(new THREE.Vector3());
  const offset = useRef(new THREE.Vector3());
  const moving = useRef(false);
  const lastCommand = useRef(command);
  const x = target?.[0];
  const z = target?.[2];

  useEffect(() => {
    const element = gl.domElement;
    const orbit = new OrbitControls(camera, element);
    controls.current = orbit;
    orbit.enableDamping = !reduced;
    orbit.enablePan = true;
    orbit.minDistance = 3;
    orbit.maxDistance = 21;
    orbit.minPolarAngle = 0.18;
    orbit.maxPolarAngle = Math.PI * 0.46;
    orbit.mouseButtons.LEFT = THREE.MOUSE.PAN;
    orbit.mouseButtons.RIGHT = THREE.MOUSE.ROTATE;
    orbit.touches.ONE = THREE.TOUCH.PAN;
    orbit.touches.TWO = THREE.TOUCH.DOLLY_ROTATE;
    const stop = () => { moving.current = false; };
    orbit.addEventListener("start", stop);
    element.tabIndex = 0;
    element.setAttribute("aria-label", "Трёхмерная карта. Стрелки перемещают вид.");
    orbit.listenToKeyEvents(element);
    return () => {
      orbit.removeEventListener("start", stop);
      orbit.dispose();
      controls.current = null;
    };
  }, [camera, gl, reduced]);

  useEffect(() => {
    if (command && command !== lastCommand.current && command.type !== "reset") return;
    if (x === undefined || z === undefined) destination.current.set(...OVERVIEW);
    else destination.current.set(x * 0.4 + 2, 5.2, z + 5.1);
    center.current.set(x ?? 0, x === undefined ? 0.26 : 0.35, (z ?? 0.1) - 0.5);
    moving.current = true;
  }, [x, z, command, reduced]);

  useEffect(() => {
    if (!command || command === lastCommand.current) return;
    lastCommand.current = command;
    const orbit = controls.current;
    if (!orbit || command.type === "reset") return;
    moving.current = false;
    const ray = offset.current.subVectors(camera.position, orbit.target);
    const distance = THREE.MathUtils.clamp(ray.length() * (command.type === "zoom-in" ? 0.82 : 1.22), orbit.minDistance, orbit.maxDistance);
    destination.current.copy(orbit.target).add(ray.setLength(distance));
    center.current.copy(orbit.target);
    moving.current = true;
  }, [camera, command]);

  useFrame((_, dt) => {
    const orbit = controls.current;
    if (!orbit) return;
    if (moving.current) {
      const mix = reduced ? 1 : 1 - Math.exp(-7 * dt);
      camera.position.lerp(destination.current, mix);
      orbit.target.lerp(center.current, mix);
      if (camera.position.distanceToSquared(destination.current) < 0.0001 && orbit.target.distanceToSquared(center.current) < 0.0001) moving.current = false;
    }
    orbit.update();
  });
  return null;
}

export function TerrainScene({ drones, selectedId, onSelect, relief, reduced, focus, command }: TerrainProps) {
  const geometry = useMemo(() => buildTerrain(), []);
  const river = useMemo(() => buildRiver(), []);
  const contours = useMemo(() => buildContours(), []);

  const coords = useMemo(() => {
    const lats = drones.map((d) => d.lat);
    const lons = drones.map((d) => d.lon);
    const minLat = Math.min(...lats, 57.1);
    const maxLat = Math.max(...lats, 57.14);
    const minLon = Math.min(...lons, 83.6);
    const maxLon = Math.max(...lons, 83.66);
    return drones.map((drone) => ({
      drone,
      x: ((drone.lon - minLon) / (maxLon - minLon || 1) - 0.5) * 7.2,
      z: 0.45 + ((maxLat - drone.lat) / (maxLat - minLat || 1)) * 2.6,
    }));
  }, [drones]);

  const selected = coords.find((item) => item.drone.drone_id === selectedId);

  return (
    <Canvas
      shadows
      dpr={[1, 1.75]}
      camera={{ position: OVERVIEW, fov: 35, near: 0.1, far: 60 }}
    >
      <color attach="background" args={["#100d1c"]} />
      <fog attach="fog" args={["#100d1c", 12, 25]} />
      <ambientLight intensity={0.54} color="#dce7e4" />
      <directionalLight
        position={[-5, 6, 2]}
        intensity={2.7}
        color="#fff1dc"
        castShadow
        shadow-mapSize={[1024, 1024]}
      />
      <directionalLight position={[-6, 3.4, -4]} intensity={1.15} color="#8faab4" />
      <directionalLight position={[0, 2.4, 6]} intensity={0.5} color="#b7c6c7" />
      <mesh geometry={geometry} receiveShadow castShadow>
        <meshStandardMaterial vertexColors roughness={0.9} metalness={0.02} />
      </mesh>
      <RiverSurface geometry={river} reduced={reduced} />
      {relief && (
        <lineSegments geometry={contours}>
          <lineBasicMaterial color="#d0d9d3" transparent opacity={0.42} />
        </lineSegments>
      )}
      {coords.map(({ drone, x, z }, index) => (
        <Marker
          key={drone.drone_id}
          drone={drone}
          x={x}
          z={z}
          selected={drone.drone_id === selectedId}
          showLabel={drone.drone_id === selectedId && window.innerWidth > 700}
          onSelect={onSelect}
          reduced={reduced}
          index={index}
        />
      ))}
      <CameraRig target={focus && selected ? [selected.x, 0, selected.z] : null} reduced={reduced} command={command} />
    </Canvas>
  );
}
