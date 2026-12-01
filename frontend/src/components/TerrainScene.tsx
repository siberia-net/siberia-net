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

const OVERVIEW: [number, number, number] = [0, 6.8, 8.4];

function heightAt(x: number, z: number) {
  const ridge = Math.pow(Math.abs(x) / 5, 1.55) * 1.25;
  const noise = Math.sin(x * 1.2 + z * 0.7) * 0.09 + Math.cos(z * 1.8) * 0.07;
  const river = Math.sin(z * 0.72) * 0.9;
  const carve = Math.max(0, 0.62 - Math.abs(x - river)) * 0.62;
  return 0.18 + ridge + noise - carve;
}

function Terrain({ relief }: { relief: boolean }) {
  const geometry = useMemo(() => {
    const geo = new THREE.PlaneGeometry(10, 7, 90, 64);
    geo.rotateX(-Math.PI / 2);
    const pos = geo.attributes.position;
    const colors: number[] = [];
    const low = new THREE.Color("#3d5050");
    const mid = new THREE.Color("#566a5c");
    const high = new THREE.Color("#96a69d");
    for (let i = 0; i < pos.count; i += 1) {
      const x = pos.getX(i);
      const z = pos.getZ(i);
      const y = heightAt(x, z);
      pos.setY(i, y);
      const t = Math.min(1, Math.max(0, (y - 0.1) / 1.5));
      const color = low.clone().lerp(mid, Math.min(1, t * 1.7)).lerp(high, Math.max(0, t - 0.55));
      color.offsetHSL(0, 0, Math.sin(y * 23) * 0.035);
      colors.push(color.r, color.g, color.b);
    }
    geo.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
    geo.computeVertexNormals();
    return geo;
  }, []);

  const river = useMemo(() => {
    const points = [];
    for (let i = 0; i <= 40; i += 1) {
      const z = -3.4 + (i / 40) * 6.8;
      points.push(new THREE.Vector3(Math.sin(z * 0.72) * 0.9, 0.13, z));
    }
    return new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points), 64, 0.1, 8, false);
  }, []);

  return (
    <group>
      <mesh geometry={geometry} receiveShadow castShadow>
        <meshStandardMaterial vertexColors roughness={0.86} metalness={0.04} />
      </mesh>
      {relief && (
        <mesh geometry={geometry}>
          <meshBasicMaterial wireframe color="#c5d2cd" transparent opacity={0.24} />
        </mesh>
      )}
      <mesh geometry={river}>
        <meshStandardMaterial color="#477785" roughness={0.22} metalness={0.15} emissive="#173640" emissiveIntensity={0.25} />
      </mesh>
    </group>
  );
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
    ctx.fillText(text, 128, 38);
  }
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

function Marker({ drone, x, z, selected, onSelect, reduced, index }: {
  drone: SwarmDrone;
  x: number;
  z: number;
  selected: boolean;
  onSelect: (id: string) => void;
  reduced: boolean;
  index: number;
}) {
  const group = useRef<THREE.Group>(null);
  const y = heightAt(x, z) + 0.05;
  const color = selected ? "#ffb46b" : "#eef0ea";
  const texture = useMemo(() => labelTexture(drone.drone_id, color), [drone.drone_id, color]);
  useFrame((state) => {
    if (group.current && selected && !reduced) {
      group.current.position.y = y + Math.sin(state.clock.elapsedTime * 2.4) * 0.035;
    }
  });
  return (
    <group ref={group} position={[x, y, z]}>
      <mesh position={[0, 0.12, 0]} rotation={[0, Math.PI / 4, 0]} onClick={(event) => { event.stopPropagation(); onSelect(drone.drone_id); }}>
        <octahedronGeometry args={[0.11, 0]} />
        <meshStandardMaterial color={color} emissive={color} emissiveIntensity={selected ? 0.55 : 0.12} roughness={0.42} />
      </mesh>
      {selected && (
        <mesh position={[0, 0.015, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[0.2, 0.235, 32]} />
          <meshBasicMaterial color={color} transparent opacity={0.7} side={THREE.DoubleSide} />
        </mesh>
      )}
      <mesh position={[0, 0.32, 0]} visible={false}>
        <sphereGeometry args={[0.5, 10, 8]} />
        <meshBasicMaterial />
      </mesh>
      <sprite position={[x < -1.4 ? 0.72 : x > 1.4 ? -0.72 : index % 2 ? 0.55 : -0.55, 0.52 + (index % 3) * 0.22, 0]} scale={[1.25, 0.31, 1]}>
        <spriteMaterial map={texture} transparent depthTest={false} />
      </sprite>
    </group>
  );
}

function CameraRig({ target }: { target: [number, number, number] | null }) {
  const { camera } = useThree();
  useFrame(() => {
    const pos = target
      ? new THREE.Vector3(target[0] * 0.32, 5.5, target[2] * 0.32 + 6.3)
      : new THREE.Vector3(...OVERVIEW);
    camera.position.lerp(pos, 0.07);
    camera.lookAt(target ? new THREE.Vector3(target[0], 0.7, target[2]) : new THREE.Vector3(0, 0.2, 0));
  });
  return null;
}

export function TerrainScene({ drones, selectedId, onSelect, relief, reduced, focus }: TerrainProps) {
  const coords = useMemo(() => {
    const lats = drones.map((d) => d.lat);
    const lons = drones.map((d) => d.lon);
    const minLat = Math.min(...lats, 57.1);
    const maxLat = Math.max(...lats, 57.14);
    const minLon = Math.min(...lons, 83.6);
    const maxLon = Math.max(...lons, 83.66);
    return drones.map((drone) => ({
      drone,
      x: ((drone.lon - minLon) / (maxLon - minLon || 1) - 0.5) * 8.6,
      z: ((maxLat - drone.lat) / (maxLat - minLat || 1) - 0.5) * 5.8,
    }));
  }, [drones]);
  const selected = coords.find((item) => item.drone.drone_id === selectedId);
  return (
    <Canvas shadows dpr={[1, 1.75]} camera={{ position: OVERVIEW, fov: 36, near: 0.1, far: 50 }}>
      <color attach="background" args={["#111920"]} />
      <fog attach="fog" args={["#111920", 10, 24]} />
      <ambientLight intensity={0.9} color="#dce6e4" />
      <directionalLight position={[5, 8, 4]} intensity={2.5} color="#f8f1e4" castShadow shadow-mapSize={[1024, 1024]} />
      <directionalLight position={[-5, 3, -4]} intensity={0.9} color="#9eb9bf" />
      <Terrain relief={relief} />
      {coords.map(({ drone, x, z }, index) => (
        <Marker key={drone.drone_id} drone={drone} x={x} z={z} selected={drone.drone_id === selectedId} onSelect={onSelect} reduced={reduced} index={index} />
      ))}
      <CameraRig target={focus && selected ? [selected.x, 0, selected.z] : null} />
    </Canvas>
  );
}
