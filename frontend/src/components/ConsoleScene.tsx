import { useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import * as THREE from "three";
export type ConsoleView = "perspective" | "side" | "top";

type Props = {
  view: ConsoleView;
  reduced: boolean;
};

const BODY = new THREE.MeshStandardMaterial({
  color: "#2f352e",
  roughness: 0.58,
  metalness: 0.36,
});
const DARK = new THREE.MeshStandardMaterial({
  color: "#151a15",
  roughness: 0.7,
  metalness: 0.24,
});
const BRONZE = new THREE.MeshStandardMaterial({
  color: "#a57a4a",
  roughness: 0.4,
  metalness: 0.62,
});
const GLASS = new THREE.MeshStandardMaterial({
  color: "#0a0d0a",
  roughness: 0.1,
  metalness: 0.65,
});

const CAMERA: Record<ConsoleView, [number, number, number]> = {
  perspective: [5.4, 3.4, 6.6],
  side: [0, 1.05, 8.6],
  top: [0, 8.8, 0.02],
};

function Rotor({ x, z, reduced }: { x: number; z: number; reduced: boolean }) {
  const blades = useRef<THREE.Group>(null);
  useFrame(() => {
    if (blades.current && !reduced) blades.current.rotation.y += 0.42;
  });
  return (
    <group position={[x, 0.16, z]}>
      <mesh material={BRONZE} position={[0, 0.02, 0]}>
        <cylinderGeometry args={[0.06, 0.075, 0.12, 14]} />
      </mesh>
      <group ref={blades} position={[0, 0.13, 0]}>
        <mesh material={DARK} rotation={[0, 0.35, 0]}>
          <boxGeometry args={[0.5, 0.012, 0.045]} />
        </mesh>
        <mesh material={DARK} rotation={[0, 1.92, 0]}>
          <boxGeometry args={[0.5, 0.012, 0.045]} />
        </mesh>
      </group>
      <mesh material={DARK} position={[0, 0.115, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.27, 0.012, 8, 36]} />
      </mesh>
    </group>
  );
}

function Drone({ view, reduced }: { view: ConsoleView; reduced: boolean }) {
  const group = useRef<THREE.Group>(null);

  useFrame((state) => {
    if (!group.current) return;
    const targetY = view === "top" ? 0 : view === "side" ? 0.34 : 0.18;
    group.current.rotation.y = THREE.MathUtils.lerp(
      group.current.rotation.y,
      view === "top" ? 0 : view === "side" ? 0.36 : -0.34,
      0.075,
    );
    if (!reduced) {
      group.current.position.y = targetY + Math.sin(state.clock.elapsedTime * 0.7) * 0.012;
    } else {
      group.current.position.y = targetY;
    }
  });

  return (
    <group ref={group} position={[0, 0.18, 0]}>
      <mesh material={BODY} scale={[0.52, 0.19, 0.76]} castShadow>
        <sphereGeometry args={[1, 40, 28]} />
      </mesh>
      <mesh material={DARK} position={[0, 0.12, -0.08]} scale={[0.38, 0.1, 0.48]}>
        <sphereGeometry args={[1, 32, 20]} />
      </mesh>
      <mesh material={BRONZE} position={[0, 0.21, 0.03]} scale={[0.16, 0.025, 0.4]}>
        <sphereGeometry args={[1, 28, 16]} />
      </mesh>

      {[
        [0.62, 0.62],
        [-0.62, 0.62],
        [0.62, -0.62],
        [-0.62, -0.62],
      ].map(([x, z]) => (
        <mesh
          key={`${x}:${z}`}
          material={BODY}
          position={[x * 0.52, 0.02, z * 0.52]}
          rotation={[0, Math.atan2(x, z), 0]}
          castShadow
        >
          <boxGeometry args={[0.09, 0.075, 1.05]} />
        </mesh>
      ))}

      <Rotor x={0.62} z={0.62} reduced={reduced} />
      <Rotor x={-0.62} z={0.62} reduced={reduced} />
      <Rotor x={0.62} z={-0.62} reduced={reduced} />
      <Rotor x={-0.62} z={-0.62} reduced={reduced} />

      <group position={[0, -0.1, 0.7]}>
        <mesh material={DARK}>
          <sphereGeometry args={[0.15, 20, 14]} />
        </mesh>
        <mesh material={GLASS} position={[0, -0.01, 0.13]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.075, 0.075, 0.04, 20]} />
        </mesh>
        <mesh material={DARK} position={[0, -0.17, 0.04]} rotation={[0.5, 0, 0]}>
          <boxGeometry args={[0.2, 0.02, 0.18]} />
        </mesh>
      </group>

      <group position={[0, -0.26, 0]}>
        <mesh material={DARK} position={[0.35, 0, 0]}>
          <boxGeometry args={[0.035, 0.03, 0.72]} />
        </mesh>
        <mesh material={DARK} position={[-0.35, 0, 0]}>
          <boxGeometry args={[0.035, 0.03, 0.72]} />
        </mesh>
        {[0.35, -0.35].map((x) =>
          [0.26, -0.26].map((z) => (
            <mesh key={`${x}:${z}`} material={BRONZE} position={[x, 0.09, z]}>
              <cylinderGeometry args={[0.018, 0.018, 0.2, 10]} />
            </mesh>
          )),
        )}
      </group>
    </group>
  );
}

function CameraRig({ view }: { view: ConsoleView }) {
  const { camera } = useThree();
  useFrame(() => {
    const [x, y, z] = CAMERA[view];
    camera.position.lerp(new THREE.Vector3(x, y, z), 0.085);
    camera.lookAt(0, 0.16, 0);
  });
  return null;
}

function Stage() {
  return (
    <>
      <color attach="background" args={["#0b0e0b"]} />
      <fog attach="fog" args={["#0b0e0b", 11, 24]} />
      <ambientLight intensity={0.58} color="#dce4d6" />
      <directionalLight
        position={[4.8, 6.2, 4.2]}
        intensity={3.1}
        color="#ffe6c8"
        castShadow
        shadow-mapSize={[1024, 1024]}
      />
      <directionalLight position={[-5, 2.4, -3]} intensity={1.25} color="#b8c7b2" />
      <directionalLight position={[-2.5, 3.6, -5.2]} intensity={1.05} color="#8fae9b" />
      <spotLight position={[0, 7, 1]} angle={0.55} penumbra={0.9} intensity={1.9} color="#f3eadb" />
      <mesh position={[0, -0.46, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <circleGeometry args={[3.2, 96]} />
        <meshStandardMaterial color="#111510" roughness={0.94} metalness={0.05} />
      </mesh>
      <mesh position={[0, -0.445, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[2.12, 2.135, 96]} />
        <meshBasicMaterial color="#6e5639" transparent opacity={0.68} side={THREE.DoubleSide} />
      </mesh>
      <mesh position={[0, -0.443, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[1.58, 1.585, 96]} />
        <meshBasicMaterial color="#30362d" transparent opacity={0.6} side={THREE.DoubleSide} />
      </mesh>
    </>
  );
}

export function ConsoleScene({ view, reduced }: Props) {
  return (
    <Canvas
      shadows
      dpr={[1, 1.75]}
      gl={{ antialias: true, alpha: false, powerPreference: "high-performance" }}
      camera={{ position: CAMERA.perspective, fov: 31, near: 0.1, far: 60 }}
    >
      <Stage />
      <group name="model">
        <Drone view={view} reduced={reduced} />
      </group>
      <CameraRig view={view} />
    </Canvas>
  );
}
