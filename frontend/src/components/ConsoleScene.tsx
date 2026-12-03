import { useEffect, useLayoutEffect, useRef } from "react";
import { Canvas, useFrame, useThree } from "@react-three/fiber";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import * as THREE from "three";
import { DisplayDrone } from "./DisplayDrone";
export type ConsoleView = "perspective" | "side" | "top";
export type ConsolePart = "shell" | "rotors" | "camera";

type Props = {
  view: ConsoleView;
  reduced: boolean;
  part: ConsolePart | null;
  custom?: THREE.Object3D;
};

const CAMERA: Record<ConsoleView, [number, number, number]> = {
  perspective: [4.15, 2.55, 5.15],
  side: [0, 1.0, 7.0],
  top: [0, 7.9, 0.02],
};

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
    move.focusTo = part === "camera" ? 0.73 : 0;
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

export function ConsoleScene({ view, reduced, part, custom, onInspect }: Props & { onInspect: (part: ConsolePart) => void }) {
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
          <group name="model" scale={1.12}>
            <DisplayDrone view={view} reduced={reduced} part={part} onInspect={onInspect} />
          </group>
          <CameraRig view={view} reduced={reduced} part={part} />
        </>
      )}
    </Canvas>
  );
}
