import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { useMemo, useRef } from "react";
import * as THREE from "three";
import type { SwarmDrone } from "../lib/swarm";

type TerrainProps = {
  drones: SwarmDrone[];
  selectedId: string;
  onSelect: (id: string) => void;
  relief: boolean;
  reduced: boolean;
  focus: boolean;
};

const OVERVIEW: [number, number, number] = [0, 7.3, 10.2];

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
  const grain = 0.035 * Math.sin(x * 1.45 + z * 0.9) + 0.018 * Math.cos(z * 2.4);
  return base + ridge + south + bank + grain - channel;
}

function buildTerrain() {
  const geo = new THREE.PlaneGeometry(12, 8.4, 120, 84);
  geo.rotateX(-Math.PI / 2);
  const pos = geo.attributes.position;
  const colors: number[] = [];
  const low = new THREE.Color("#30484d");
  const mid = new THREE.Color("#556b5e");
  const high = new THREE.Color("#9aaba1");
  const shadeColor = new THREE.Color("#263a40");

  for (let i = 0; i < pos.count; i += 1) {
    const x = pos.getX(i);
    const z = pos.getZ(i);
    const y = heightAt(x, z);
    pos.setY(i, y);
    const t = Math.min(1, Math.max(0, (y + 0.1) / 2.3));
    const color = low
      .clone()
      .lerp(mid, Math.min(1, t * 1.8))
      .lerp(high, Math.max(0, t - 0.58));
    const slope = Math.abs(heightAt(x + 0.15, z) - y) + Math.abs(heightAt(x, z + 0.15) - y);
    color.lerp(shadeColor, Math.min(0.28, slope * 0.35));
    color.offsetHSL(0, 0, Math.sin(y * 19) * 0.025);
    colors.push(color.r, color.g, color.b);
  }
  geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
  geo.computeVertexNormals();
  return geo;
}

function buildRiver() {
  const segments = 72;
  const positions: number[] = [];
  const indices: number[] = [];
  for (let i = 0; i <= segments; i += 1) {
    const z = -3.9 + (i / segments) * 7.8;
    const center = riverX(z);
    const half = 0.3 + 0.08 * Math.sin(z * 1.2 + 0.8) + 0.05 * Math.sin(z * 2.6);
    const y = heightAt(center, z) + 0.035;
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

function buildContours() {
  const thresholds = [0.35, 0.6, 0.85, 1.1, 1.35, 1.6, 1.85, 2.1];
  const positions: number[] = [];
  const step = 0.16;
  const x0 = -5.9;
  const z0 = -4.1;
  const nx = 74;
  const nz = 52;
  const value = (ix: number, iz: number) => heightAt(x0 + ix * step, z0 + iz * step);

  for (const level of thresholds) {
    for (let ix = 0; ix < nx; ix += 1) {
      for (let iz = 0; iz < nz; iz += 1) {
        const xa = x0 + ix * step;
        const za = z0 + iz * step;
        const h00 = value(ix, iz);
        const h10 = value(ix + 1, iz);
        const h11 = value(ix + 1, iz + 1);
        const h01 = value(ix, iz + 1);
        const points: number[] = [];
        const edge = (ha: number, hb: number, ax: number, az: number, bx: number, bz: number) => {
          if ((ha - level) * (hb - level) < 0) {
            const t = (level - ha) / (hb - ha);
            points.push(ax + (bx - ax) * t, level + 0.012, az + (bz - az) * t);
          }
        };
        edge(h00, h10, xa, za, xa + step, za);
        edge(h10, h11, xa + step, za, xa + step, za + step);
        edge(h11, h01, xa + step, za + step, xa, za + step);
        edge(h01, h00, xa, za + step, xa, za);
        if (points.length >= 6) positions.push(...points.slice(0, 6));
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
        <sprite position={[index % 2 ? 0.62 : -0.62, 0.48 + (index % 3) * 0.16, 0]} scale={[1.2, 0.3, 1]}>
          <spriteMaterial map={texture} transparent depthTest={false} />
        </sprite>
      )}
    </group>
  );
}

function CameraRig({ target, reduced }: { target: [number, number, number] | null; reduced: boolean }) {
  const { camera } = useThree();
  const desired = useRef(new THREE.Vector3(...OVERVIEW));

  useFrame(() => {
    desired.current.set(
      target ? target[0] * 0.28 : OVERVIEW[0],
      target ? 5.2 : OVERVIEW[1],
      target ? target[2] + 4.9 : OVERVIEW[2],
    );
    if (reduced) {
      camera.position.copy(desired.current);
    } else {
      camera.position.lerp(desired.current, 0.075);
    }
    camera.lookAt(target ? new THREE.Vector3(target[0], 0.35, target[2] - 0.5) : new THREE.Vector3(0, 0.26, -0.5));
  });
  return null;
}

export function TerrainScene({ drones, selectedId, onSelect, relief, reduced, focus }: TerrainProps) {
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
      <color attach="background" args={["#111920"]} />
      <fog attach="fog" args={["#111920", 15, 30]} />
      <ambientLight intensity={0.82} color="#dce7e4" />
      <directionalLight
        position={[6, 8, 5]}
        intensity={3.1}
        color="#fff1dc"
        castShadow
        shadow-mapSize={[1024, 1024]}
      />
      <directionalLight position={[-6, 3.4, -4]} intensity={1.15} color="#8faab4" />
      <directionalLight position={[0, 2.4, 6]} intensity={0.5} color="#b7c6c7" />
      <mesh geometry={geometry} receiveShadow castShadow>
        <meshStandardMaterial vertexColors roughness={0.9} metalness={0.02} />
      </mesh>
      <mesh geometry={river}>
        <meshStandardMaterial color="#3b6672" roughness={0.34} metalness={0.12} transparent opacity={0.96} side={THREE.DoubleSide} />
      </mesh>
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
          showLabel={drone.drone_id === selectedId || (!focus && window.innerWidth > 700)}
          onSelect={onSelect}
          reduced={reduced}
          index={index}
        />
      ))}
      <CameraRig target={focus && selected ? [selected.x, 0, selected.z] : null} reduced={reduced} />
    </Canvas>
  );
}
