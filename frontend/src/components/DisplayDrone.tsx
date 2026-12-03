import { useRef } from "react";
import { useFrame, useThree, type ThreeEvent } from "@react-three/fiber";
import { RoundedBoxGeometry } from "three/addons/geometries/RoundedBoxGeometry.js";
import * as THREE from "three";
import type { ConsolePart, ConsoleView } from "./ConsoleScene";

type Props = { view: ConsoleView; part: ConsolePart | null; reduced: boolean; onInspect: (part: ConsolePart) => void };

const ceramic = new THREE.MeshPhysicalMaterial({
  color: "#b9b9b3", roughness: .34, metalness: .24, clearcoat: .48, clearcoatRoughness: .28,
});
const graphite = new THREE.MeshStandardMaterial({ color: "#242932", roughness: .48, metalness: .36 });
const rubber = new THREE.MeshStandardMaterial({ color: "#171820", roughness: .82 });
const alloy = new THREE.MeshStandardMaterial({ color: "#9da7b2", roughness: .31, metalness: .81 });
const copper = new THREE.MeshStandardMaterial({ color: "#bd764c", roughness: .36, metalness: .65 });
const selected = new THREE.MeshStandardMaterial({ color: "#c5a5ef", roughness: .39, emissive: "#715187", emissiveIntensity: .28 });
const optics = new THREE.MeshPhysicalMaterial({ color: "#1b3946", roughness: .12, metalness: .52, clearcoat: 1 });
const sensor = new THREE.MeshStandardMaterial({ color: "#516675", roughness: .18, metalness: .52 });

function makeFuselage() {
  const sections = [
    [-.72, .12, -.08, .10], [-.65, .21, -.13, .15], [-.49, .26, -.16, .22],
    [-.25, .31, -.17, .27], [.02, .34, -.18, .28], [.25, .345, -.17, .265],
    [.46, .325, -.16, .235], [.62, .28, -.14, .195], [.71, .21, -.105, .13],
    [.755, .09, -.035, .07],
  ];
  const vertices: number[] = [];
  const upper: number[] = [];
  const lower: number[] = [];
  const sides = 24;
  for (const [z, width, bottom, top] of sections) {
    const center = (top + bottom) / 2;
    for (let side = 0; side < sides; side += 1) {
      const angle = side * Math.PI * 2 / sides;
      const x = Math.cos(angle);
      vertices.push(Math.sign(x) * Math.pow(Math.abs(x), .72) * width, center + Math.sin(angle) * (top - center), z);
    }
  }
  for (let ring = 0; ring < sections.length - 1; ring += 1) {
    for (let side = 0; side < sides; side += 1) {
      const a = ring * sides + side;
      const b = ring * sides + (side + 1) % sides;
      (side < sides / 2 ? upper : lower).push(a, b, a + sides, b, b + sides, a + sides);
    }
  }
  for (let side = 1; side < sides - 1; side += 1) {
    const end = (sections.length - 1) * sides;
    lower.push(0, side + 1, side, end, end + side, end + side + 1);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.Float32BufferAttribute(vertices, 3));
  geometry.setIndex([...upper, ...lower]);
  geometry.addGroup(0, upper.length, 0);
  geometry.addGroup(upper.length, lower.length, 1);
  geometry.computeVertexNormals();
  return geometry;
}

function makeBlade() {
  const blade = new THREE.Shape();
  blade.moveTo(0, -.024);
  blade.bezierCurveTo(.12, -.025, .24, -.09, .345, -.063);
  blade.quadraticCurveTo(.39, -.045, .365, -.012);
  blade.bezierCurveTo(.26, .031, .105, .039, 0, .026);
  blade.closePath();
  const geometry = new THREE.ExtrudeGeometry(blade, { depth: .012, bevelEnabled: false, curveSegments: 10 });
  geometry.rotateX(-Math.PI / 2);
  return geometry;
}

const fuselage = makeFuselage();
const blade = makeBlade();
const arm = new RoundedBoxGeometry(.145, .09, .63, 2, .034);
const hinge = new RoundedBoxGeometry(.2, .13, .21, 2, .044);
const cameraBody = new RoundedBoxGeometry(.27, .216, .24, 2, .065);
const nose = new RoundedBoxGeometry(.39, .16, .17, 2, .047);
const feet = new RoundedBoxGeometry(.06, .038, .18, 2, .018);
const plan = [
  { side: -1, end: 1 }, { side: 1, end: 1 }, { side: -1, end: -1 }, { side: 1, end: -1 },
];

function Pod({ side, end, reduced, active }: { side: number; end: number; reduced: boolean; active: boolean }) {
  const propeller = useRef<THREE.Group>(null);
  useFrame((_, delta) => {
    if (propeller.current && !reduced && !active) propeller.current.rotation.y += side * end * Math.min(delta, .05) * 2.4;
  });
  const z = end > 0 ? .8 : -.65;
  return (
    <>
      <mesh geometry={hinge} material={graphite} position={[side * .275, -.016, end * .35]} castShadow />
      <mesh geometry={arm} material={ceramic} position={[side * .55, -.021, (z + end * .35) / 2]} rotation={[0, side * end * .91, 0]} castShadow />
      <group position={[side * .86, 0, z]}>
        <mesh material={graphite} position={[0, -.01, 0]} castShadow>
          <cylinderGeometry args={[.092, .081, .155, 22]} />
        </mesh>
        <mesh material={active ? selected : copper} position={[0, .071, 0]}>
          <cylinderGeometry args={[.093, .093, .022, 24]} />
        </mesh>
        <mesh material={alloy} position={[0, .093, 0]}>
          <cylinderGeometry args={[.058, .07, .023, 20]} />
        </mesh>
        <group ref={propeller} rotation={[0, side * .72 + end * .47, 0]} position={[0, .112, 0]}>
          <mesh geometry={blade} material={active ? selected : rubber} />
          <mesh geometry={blade} material={active ? selected : rubber} rotation={[0, Math.PI, 0]} />
          <mesh material={alloy} position={[0, .012, 0]}><cylinderGeometry args={[.022, .025, .022, 12]} /></mesh>
        </group>
        <mesh geometry={feet} material={rubber} position={[0, -.123, 0]} />
      </group>
    </>
  );
}

export function DisplayDrone({ view, part, reduced, onInspect }: Props) {
  const group = useRef<THREE.Group>(null);
  const { gl } = useThree();
  const inspect = (detail: ConsolePart) => ({
    onClick: (event: ThreeEvent<MouseEvent>) => {
      event.stopPropagation();
      onInspect(detail);
    },
    onPointerOver: (event: ThreeEvent<PointerEvent>) => {
      event.stopPropagation();
      gl.domElement.style.cursor = "pointer";
    },
    onPointerOut: () => { gl.domElement.style.cursor = ""; },
  });
  useFrame(({ clock, pointer }, delta) => {
    const model = group.current;
    if (!model) return;
    const rate = reduced ? 1 : 1 - Math.exp(-4 * delta);
    const reactToPointer = !reduced && view === "perspective" && !part;
    const yaw = view === "side" ? -.48 : view === "top" ? 0 : .12;
    model.rotation.y = THREE.MathUtils.lerp(model.rotation.y, yaw + (reactToPointer ? pointer.x * .17 : 0), rate);
    model.rotation.x = THREE.MathUtils.lerp(model.rotation.x, reactToPointer ? -pointer.y * .075 : 0, rate);
    model.position.y = THREE.MathUtils.lerp(model.position.y, reduced ? .19 : .19 + Math.sin(clock.elapsedTime * .76) * .026, rate);
  });

  return (
    <group ref={group} position={[0, .19, 0]}>
      <mesh geometry={fuselage} material={[part === "shell" ? selected : ceramic, graphite]} castShadow {...inspect("shell")} />
      <mesh geometry={nose} material={graphite} position={[0, .005, .686]} />
      {[-1, 1].map((side) => (
        <group key={side} position={[side * .138, .031, .778]}>
          <mesh material={rubber} rotation={[Math.PI / 2, 0, 0]}><cylinderGeometry args={[.035, .038, .018, 18]} /></mesh>
          <mesh material={sensor} position={[0, 0, .012]} rotation={[Math.PI / 2, 0, 0]}><cylinderGeometry args={[.023, .023, .011, 16]} /></mesh>
        </group>
      ))}
      <mesh material={copper} position={[0, .278, .08]}><boxGeometry args={[.15, .017, .045]} /></mesh>
      {[-.055, 0, .055].map((x) => (
        <mesh key={x} material={graphite} position={[x, .198, -.49]}><boxGeometry args={[.024, .012, .13]} /></mesh>
      ))}
      {plan.map(({ side, end }) => <Pod key={`${side}:${end}`} side={side} end={end} reduced={reduced} active={part === "rotors"} />)}
      <group position={[0, -.157, .69]} {...inspect("camera")}>
        <mesh material={graphite} position={[0, .09, -.064]} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[.09, .09, .31, 24]} />
        </mesh>
        <mesh geometry={cameraBody} material={graphite} castShadow />
        <mesh material={part === "camera" ? selected : alloy} rotation={[Math.PI / 2, 0, 0]} position={[0, 0, .117]}>
          <cylinderGeometry args={[.084, .088, .045, 30]} />
        </mesh>
        <mesh material={rubber} rotation={[Math.PI / 2, 0, 0]} position={[0, 0, .142]}>
          <cylinderGeometry args={[.067, .071, .024, 26]} />
        </mesh>
        <mesh material={optics} position={[0, 0, .154]} scale={[1, 1, .34]}>
          <sphereGeometry args={[.053, 24, 12]} />
        </mesh>
      </group>
    </group>
  );
}
