import { useEffect, useLayoutEffect, useMemo, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import * as THREE from "three";
export type ConsoleView = "perspective" | "side" | "top";
export type ConsolePart = "shell" | "rotors" | "camera";

type Props = {
  view: ConsoleView;
  reduced: boolean;
  part: ConsolePart | null;
  custom?: THREE.Object3D;
};

const BODY = new THREE.MeshStandardMaterial({
  color: "#737987",
  roughness: 0.58,
  metalness: 0.36,
});
const DARK = new THREE.MeshStandardMaterial({
  color: "#141c22",
  roughness: 0.7,
  metalness: 0.24,
});
const BRONZE = new THREE.MeshStandardMaterial({
  color: "#ae91ca",
  roughness: 0.4,
  metalness: 0.62,
});
const ACCENT = new THREE.MeshStandardMaterial({ color: "#ccb2ec", emissive: "#624585", emissiveIntensity: 0.28, roughness: 0.46 });
const GLASS = new THREE.MeshStandardMaterial({
  color: "#0b1116",
  roughness: 0.1,
  metalness: 0.65,
});

const CAMERA: Record<ConsoleView, [number, number, number]> = {
  perspective: [4.15, 2.55, 5.15],
  side: [0, 1.0, 7.0],
  top: [0, 7.4, 0.02],
};

function makeShell() {
  const shape = new THREE.Shape();
  shape.moveTo(-0.31, -0.6);
  shape.lineTo(0.31, -0.6);
  shape.lineTo(0.47, -0.25);
  shape.lineTo(0.42, 0.42);
  shape.lineTo(0.26, 0.63);
  shape.lineTo(-0.26, 0.63);
  shape.lineTo(-0.42, 0.42);
  shape.lineTo(-0.47, -0.25);
  shape.closePath();
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: 0.16, bevelEnabled: true, bevelSize: 0.045, bevelThickness: 0.045, bevelSegments: 2 });
  geometry.rotateX(-Math.PI / 2);
  return geometry;
}

function Rotor({ x, z, reduced, highlighted }: { x: number; z: number; reduced: boolean; highlighted: boolean }) {
  const blades = useRef<THREE.Group>(null);
  useFrame((_, delta) => {
    if (blades.current && !reduced && !highlighted) blades.current.rotation.y += Math.min(delta, 0.06) * 5;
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
      <mesh material={highlighted ? ACCENT : BODY} position={[0, 0.115, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <torusGeometry args={[0.27, 0.012, 8, 36]} />
      </mesh>
    </group>
  );
}

function Drone({ view, reduced, part }: Props) {
  const group = useRef<THREE.Group>(null);
  const shell = useMemo(makeShell, []);

  useFrame((state, delta) => {
    if (!group.current) return;
    const targetY = view === "top" ? 0 : view === "side" ? 0.34 : 0.18;
    group.current.rotation.y = THREE.MathUtils.lerp(
      group.current.rotation.y,
      view === "top" ? 0 : view === "side" ? 0.36 : -0.34,
      reduced ? 1 : 1 - Math.exp(-3.8 * delta),
    );
    if (!reduced) {
      const height = targetY + Math.sin(state.clock.elapsedTime * 0.74) * 0.045;
      group.current.position.y = THREE.MathUtils.damp(group.current.position.y, height, 3.8, delta);
    } else {
      group.current.position.y = targetY;
    }
  });

  return (
    <group ref={group} position={[0, 0.18, 0]}>
      <mesh geometry={shell} material={DARK} position={[0, -0.14, 0]} castShadow />
      <mesh geometry={shell} material={part === "shell" ? ACCENT : BODY} position={[0, 0.01, 0]} scale={[0.94, 0.58, 0.93]} castShadow />
      <mesh material={BRONZE} position={[0, 0.14, -0.07]}>
        <boxGeometry args={[0.04, 0.012, 0.73]} />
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

      <Rotor x={0.62} z={0.62} reduced={reduced} highlighted={part === "rotors"} />
      <Rotor x={-0.62} z={0.62} reduced={reduced} highlighted={part === "rotors"} />
      <Rotor x={0.62} z={-0.62} reduced={reduced} highlighted={part === "rotors"} />
      <Rotor x={-0.62} z={-0.62} reduced={reduced} highlighted={part === "rotors"} />

      <group position={[0, -0.085, 0.68]}>
        <mesh material={part === "camera" ? ACCENT : DARK}>
          <boxGeometry args={[0.26, 0.22, 0.23]} />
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

function CameraRig({ view, reduced, part }: Props) {
  const { camera } = useThree();
  const ready = useRef(false);
  const orbit = useRef({
    from: new THREE.Spherical(),
    to: new THREE.Spherical(),
    focusFrom: 0,
    focusTo: 0,
    elapsed: 0,
  });
  const center = useRef(new THREE.Vector3(0, 0.24, 0));
  const duration = 1.85;

  useLayoutEffect(() => {
    if (!ready.current && !reduced) camera.position.set(6.5, 1.9, 5.4);
    ready.current = true;
    const move = orbit.current;
    move.from.setFromVector3(camera.position);
    const destination: [number, number, number] = part === "camera" ? [1.7, 0.85, 4.1] : CAMERA[view];
    move.to.setFromCartesianCoords(...destination);
    const turn = move.to.theta - move.from.theta;
    move.to.theta = move.from.theta + Math.atan2(Math.sin(turn), Math.cos(turn));
    move.focusFrom = center.current.z;
    move.focusTo = part === "camera" ? 0.48 : 0;
    move.elapsed = reduced ? duration : 0;
  }, [camera, part, reduced, view]);

  useFrame((_, delta) => {
    const move = orbit.current;
    move.elapsed = Math.min(duration, move.elapsed + delta);
    const t = move.elapsed / duration;
    const mix = t * t * t * (t * (6 * t - 15) + 10);
    camera.position.setFromSphericalCoords(
      THREE.MathUtils.lerp(move.from.radius, move.to.radius, mix),
      THREE.MathUtils.lerp(move.from.phi, move.to.phi, mix),
      THREE.MathUtils.lerp(move.from.theta, move.to.theta, mix),
    );
    center.current.z = THREE.MathUtils.lerp(move.focusFrom, move.focusTo, mix);
    camera.lookAt(center.current);
  });
  return null;
}

function LocalCamera({ view, reduced }: Pick<Props, "view" | "reduced">) {
  const { camera, gl } = useThree();
  const controller = useRef<OrbitControls | null>(null);
  const moving = useRef(true);
  const destination = useRef(new THREE.Vector3());

  useEffect(() => {
    const orbit = new OrbitControls(camera, gl.domElement);
    orbit.enablePan = false;
    orbit.enableDamping = !reduced;
    orbit.minDistance = 2.6;
    orbit.maxDistance = 12;
    const takeControl = () => { moving.current = false; };
    orbit.addEventListener("start", takeControl);
    controller.current = orbit;
    return () => {
      orbit.removeEventListener("start", takeControl);
      orbit.dispose();
      controller.current = null;
    };
  }, [camera, gl, reduced]);

  useEffect(() => {
    destination.current.set(...CAMERA[view]);
    moving.current = true;
  }, [view]);

  useFrame((_, delta) => {
    if (moving.current) {
      camera.position.lerp(destination.current, reduced ? 1 : 1 - Math.exp(-3.6 * delta));
      if (camera.position.distanceToSquared(destination.current) < .001) moving.current = false;
    }
    controller.current?.update();
  });
  return null;
}

function Stage({ withFloor, reduced }: { withFloor: boolean; reduced: boolean }) {
  const rim = useRef<THREE.DirectionalLight>(null);
  useFrame(({ clock }) => {
    if (!rim.current) return;
    const drift = reduced ? 0 : Math.sin(clock.elapsedTime * .47);
    rim.current.position.set(-2.5 + 2.2 * drift, 3.6, -5.2);
    rim.current.intensity = 1.65 + .3 * drift;
  });
  return (
    <>
      <color attach="background" args={["#161224"]} />
      <fog attach="fog" args={["#161224", 10, 28]} />
      <ambientLight intensity={0.86} color="#e3e8dc" />
      <directionalLight
        position={[4.8, 6.2, 4.2]}
        intensity={3.5}
        color="#ffe6c8"
        castShadow
        shadow-mapSize={[1024, 1024]}
      />
      <directionalLight position={[-5, 2.4, -3]} intensity={1.55} color="#c4d0bc" />
      <directionalLight ref={rim} position={[-2.5, 3.6, -5.2]} intensity={1.65} color="#c1a8ef" />
      <spotLight position={[0, 7, 1]} angle={0.55} penumbra={0.9} intensity={2.4} color="#fff0d8" />
      {withFloor && <mesh position={[0, -0.5, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[5.6, 5.6]} />
        <shadowMaterial transparent opacity={0.32} />
      </mesh>}
    </>
  );
}

export function ConsoleScene({ view, reduced, part, custom }: Props) {
  return (
    <Canvas
      shadows
      dpr={[1, 1.75]}
      gl={{ antialias: true, alpha: false, powerPreference: "high-performance" }}
      camera={{ position: CAMERA.perspective, fov: 31, near: 0.1, far: 60 }}
    >
      <Stage withFloor={!custom} reduced={reduced} />
      {custom ? (
        <>
          <primitive object={custom} />
          <LocalCamera key={custom.uuid} view={view} reduced={reduced} />
        </>
      ) : (
        <>
          <group name="model" scale={1.2}>
            <Drone view={view} reduced={reduced} part={part} />
          </group>
          <CameraRig view={view} reduced={reduced} part={part} />
        </>
      )}
    </Canvas>
  );
}
