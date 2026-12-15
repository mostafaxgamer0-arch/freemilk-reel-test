import type { FC, ReactNode } from "react";
import { Suspense, useMemo } from "react";
import { Easing, interpolate, staticFile } from "remotion";
import { useGLTF } from "@react-three/drei";
import * as THREE from "three";
import { GlbProp, LabelSprite, LOOK_REGISTRY, makeLabelTexture, makeMicroGrainTexture } from "../../../engine";
import { backOut, hash, seg, spring as frameSpring } from "../../../engine";

/**
 * ProceduralHeroes (System v2.2, mcdonalds-landlord-v2) — subject-accurate
 * bespoke multi-part Three.js heroes replacing mismatched generic CC0 .glb
 * assets. Built to the FAM / LookRegistry clay world (matte plaster, warm
 * brass, glass, crisp asphalt/grass parcel). Every transform is a pure
 * function of the shot-local frame (`local`) — no useFrame/Math.random.
 * Heroes are grounded at y=0 of their parent group; the composition seats
 * the group on the studio floor (y=-2.2) and centers X/Z on 0.
 */

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);
const clay = LOOK_REGISTRY.clay.families;
// v2.4 micro-grain roughness map shared by plaster/asphalt/roof matte PBR
const grainTex = makeMicroGrainTexture();

/**
 * OverrideOrBlockout (System v2.3 .glb intake): renders the sculpted .glb
 * via GlbProp when the drop-in file exists in public/props/, otherwise the
 * procedural blockout children — zero scene rewrites when assets land.
 * While the .glb loads (Suspense) the blockout stays on screen.
 */
for (const f of ["hero_burger.glb", "hero_drivethru.glb", "hero_car.glb", "hero_padlock.glb"]) {
  useGLTF.preload(staticFile(`props/mcdonalds-landlord-v2/${f}`));
}

const OverrideOrBlockout: FC<{
  src: string;
  targetSize: number;
  position?: [number, number, number];
  children: ReactNode;
}> = ({ src, targetSize, position, children }) => {
  let ok = true;
  try {
    // eslint-disable-next-line react-hooks/rules-of-hooks
    useGLTF(staticFile(src));
  } catch {
    ok = false; // missing/404 drop-in (or still loading): show the blockout
  }
  if (!ok) return <>{children}</>;
  return (
    <Suspense fallback={<>{children}</>}>
      <GlbProp src={src} targetSize={targetSize} position={position} />
    </Suspense>
  );
};

/* ---------------------------------- shared bits ---------------------------------- */

const ArchM: FC<{ y?: number; z?: number; scale?: number }> = ({ y = 2.32, z = 1.18, scale = 1 }) => {
  const geo = useMemo(() => {
    // v2.3b: smooth beveled architectural arch — ExtrudeGeometry over a sampled
    // double-parabola (M) ribbon outline, replacing the jagged tube zigzag.
    const N = 44;
    const top: [number, number][] = [];
    for (let i = 0; i <= N; i++) {
      const x = -1.5 + (3 * i) / N;
      const yy = 0.98 * Math.exp(-(((x + 0.74) / 0.4) ** 2)) + 0.98 * Math.exp(-(((x - 0.74) / 0.4) ** 2));
      top.push([x * scale, yy * scale]);
    }
    const shape = new THREE.Shape();
    shape.moveTo(top[0][0], top[0][1] - 0.17 * scale);
    top.forEach((p) => shape.lineTo(p[0], p[1]));
    for (let i = N; i >= 0; i--) shape.lineTo(top[i][0], top[i][1] - 0.17 * scale);
    shape.closePath();
    const g = new THREE.ExtrudeGeometry(shape, {
      depth: 0.1 * scale,
      bevelEnabled: true,
      bevelThickness: 0.035 * scale,
      bevelSize: 0.035 * scale,
      bevelSegments: 2,
      curveSegments: 4,
    });
    g.translate(0, 0, -0.05 * scale);
    return g;
  }, [scale]);
  return (
    <mesh geometry={geo} position={[0, y, z]} castShadow>
      <meshStandardMaterial color="#FFC72C" emissive="#FFC72C" emissiveIntensity={1.1} roughness={0.3} metalness={0.15} envMapIntensity={1.0} />
    </mesh>
  );
};

const ParcelTree: FC<{ position: [number, number, number]; s?: number }> = ({ position, s = 1 }) => (
  <group position={position} scale={s}>
    <mesh position={[0, 0.32, 0]} castShadow>
      <cylinderGeometry args={[0.07, 0.1, 0.64, 8]} />
      <meshStandardMaterial color="#7A5230" roughness={0.9} />
    </mesh>
    <mesh position={[0, 0.85, 0]} castShadow>
      <icosahedronGeometry args={[0.42, 0]} />
      <meshStandardMaterial color="#6FA354" roughness={0.92} flatShading envMapIntensity={0.45} />
    </mesh>
    <mesh position={[0.24, 1.14, 0.1]} castShadow>
      <icosahedronGeometry args={[0.3, 0]} />
      <meshStandardMaterial color="#7FB069" roughness={0.92} flatShading envMapIntensity={0.45} />
    </mesh>
    <mesh position={[-0.24, 1.08, -0.08]} castShadow>
      <icosahedronGeometry args={[0.24, 0]} />
      <meshStandardMaterial color="#63914A" roughness={0.95} flatShading envMapIntensity={0.4} />
    </mesh>
  </group>
);

const ParcelCar: FC<{ position: [number, number, number]; rotY?: number; color: string }> = ({
  position,
  rotY = 0,
  color,
}) => (
  <group position={position} rotation={[0, rotY, 0]}>
    <OverrideOrBlockout src="props/mcdonalds-landlord-v2/hero_car.glb" targetSize={1.15} position={[0, 0, 0]}>
    <mesh position={[0, 0.24, 0]} castShadow receiveShadow>
      <boxGeometry args={[1.05, 0.34, 0.52]} />
      <meshStandardMaterial color={color} roughness={0.45} metalness={0.25} envMapIntensity={0.8} />
    </mesh>
    <mesh position={[-0.05, 0.52, 0]} castShadow>
      <boxGeometry args={[0.58, 0.3, 0.46]} />
      <meshStandardMaterial color="#22303C" roughness={0.18} metalness={0.35} envMapIntensity={1.35} />
    </mesh>
    {/* wheel-arch dark backing + arch trim over each wheel */}
    {([-0.34, 0.34] as number[]).map((x) =>
      ([-0.26, 0.26] as number[]).map((z) => (
        <mesh key={`arch${x}${z}`} position={[x, 0.16, z]} rotation={[0, z > 0 ? 0 : Math.PI, 0]}>
          <torusGeometry args={[0.16, 0.05, 8, 18, Math.PI]} />
          <meshStandardMaterial color="#1C1F24" roughness={0.7} />
        </mesh>
      )),
    )}
    {/* sloped hood wedge + trunk lip: beveled minimalist car silhouette */}
    <mesh position={[0.47, 0.36, 0]} rotation={[0, 0, -0.22]} castShadow>
      <boxGeometry args={[0.34, 0.16, 0.5]} />
      <meshStandardMaterial color={color} roughness={0.45} metalness={0.25} envMapIntensity={0.8} />
    </mesh>
    <mesh position={[-0.5, 0.38, 0]} rotation={[0, 0, 0.14]} castShadow>
      <boxGeometry args={[0.2, 0.13, 0.5]} />
      <meshStandardMaterial color={color} roughness={0.45} metalness={0.25} envMapIntensity={0.8} />
    </mesh>
    {([-0.34, 0.34] as number[]).map((x) =>
      ([-0.27, 0.27] as number[]).map((z) => (
        <mesh key={`${x}${z}`} position={[x, 0.09, z]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.09, 0.09, 0.06, 12]} />
          <meshStandardMaterial color="#1C1F24" roughness={0.8} />
        </mesh>
      )),
    )}
    </OverrideOrBlockout>
  </group>
);

/** Raised architectural corner parcel: plaster slab, asphalt parking,
 *  grass corners, crossing roads with dashed lane marks, drive-thru lane. */
export const CornerParcel: FC = () => (
  <group>
    {/* plaster parcel slab */}
    <mesh position={[0, 0.14, 0]} receiveShadow castShadow>
      <boxGeometry args={[4.3, 0.28, 3.7]} />
      <meshStandardMaterial color="#E8DCC3" roughness={clay.body?.roughness ?? 0.88} />
    </mesh>
    {/* asphalt parking apron (front-left) */}
    <mesh position={[-1.05, 0.3, 1.05]} receiveShadow>
      <boxGeometry args={[2.1, 0.05, 1.5]} />
      <meshStandardMaterial color="#3A3F47" roughness={0.95} />
    </mesh>
    {/* parking stall lines */}
    {[-1.75, -1.05, -0.35].map((x) => (
      <mesh key={x} position={[x, 0.34, 1.05]}>
        <boxGeometry args={[0.06, 0.02, 1.2]} />
        <meshBasicMaterial color="#F5F2EA" />
      </mesh>
    ))}
    {/* grass corners */}
    <mesh position={[-1.7, 0.3, -1.35]} receiveShadow>
      <boxGeometry args={[1.1, 0.05, 0.9]} />
      <meshStandardMaterial color="#7FA85A" roughness={1} />
    </mesh>
    <mesh position={[1.85, 0.3, -1.5]} receiveShadow>
      <boxGeometry args={[0.8, 0.05, 0.7]} />
      <meshStandardMaterial color="#74A04F" roughness={1} />
    </mesh>
    {/* front road + dashed centreline (south), side road (east) */}
    <mesh position={[0, 0.29, 1.92]} receiveShadow>
      <boxGeometry args={[4.3, 0.04, 0.62]} />
      <meshStandardMaterial color="#2E333B" roughness={0.97} roughnessMap={grainTex} />
    </mesh>
    {[-1.8, -1.1, -0.4, 0.3, 1.0, 1.7].map((x) => (
      <mesh key={x} position={[x, 0.32, 1.92]}>
        <boxGeometry args={[0.42, 0.015, 0.07]} />
        <meshBasicMaterial color="#FFC72C" />
      </mesh>
    ))}
    <mesh position={[2.02, 0.29, -0.3]} receiveShadow>
      <boxGeometry args={[0.56, 0.04, 3.1]} />
      <meshStandardMaterial color="#2E333B" roughness={0.97} roughnessMap={grainTex} />
    </mesh>
    {/* drive-thru lane (east side, wraps the building) */}
    <mesh position={[1.62, 0.31, 0.35]} receiveShadow>
      <boxGeometry args={[0.95, 0.04, 2.9]} />
      <meshStandardMaterial color="#444A53" roughness={0.95} />
    </mesh>
    <ParcelTree position={[-1.9, 0.28, -1.45]} s={1.1} />
    <ParcelTree position={[-1.95, 0.28, 0.15]} s={0.85} />
    <ParcelCar position={[-1.35, 0.32, 1.15]} rotY={Math.PI / 2} color="#C8102E" />
    <ParcelCar position={[-0.45, 0.32, 1.15]} rotY={Math.PI / 2} color="#2E7D8C" />
    <ParcelCar position={[1.62, 0.33, 1.25]} rotY={0} color="#E8E2D4" />
  </group>
);

/** Iconic 1-story corner fast-food restaurant: red fascia, gold trim,
 *  mansard hip roof, glowing golden-arch M silhouette, drive-thru canopy
 *  + menu board. Clean architectural silhouette — no trademarked logos. */
export const RestaurantHero: FC = () => (
  <group position={[-0.75, 0.28, -0.35]}>
    <OverrideOrBlockout src="props/mcdonalds-landlord-v2/hero_drivethru.glb" targetSize={4.6} position={[0.4, 0, 0]}>
    {/* body */}
    <mesh position={[0, 0.85, 0]} castShadow receiveShadow>
      <boxGeometry args={[3.1, 1.7, 2.1]} />
      <meshStandardMaterial color="#EFE3C8" roughness={clay.body?.roughness ?? 0.88} roughnessMap={grainTex} envMapIntensity={0.55} />
    </mesh>
    {/* red fascia + gold trim */}
    <mesh position={[0, 1.92, 0]} castShadow>
      <boxGeometry args={[3.3, 0.48, 2.3]} />
      <meshStandardMaterial color="#C8102E" roughness={0.55} />
    </mesh>
    <mesh position={[0, 1.66, 0]}>
      <boxGeometry args={[3.34, 0.09, 2.34]} />
      <meshStandardMaterial color="#FFC72C" emissive="#FFC72C" emissiveIntensity={0.35} roughness={0.4} />
    </mesh>
    {/* clean overhanging eave slab: seals the roof/fascia seam into one roofline */}
    <mesh position={[0, 2.19, 0]} castShadow>
      <boxGeometry args={[3.48, 0.13, 2.48]} />
      <meshStandardMaterial color="#2B2F36" roughness={0.8} roughnessMap={grainTex} envMapIntensity={0.45} />
    </mesh>
    {/* mansard hip roof */}
    <mesh position={[0, 2.62, 0]} rotation={[0, Math.PI / 4, 0]} scale={[1.08, 1, 0.74]} castShadow>
      <coneGeometry args={[1.95, 0.8, 4]} />
      <meshStandardMaterial color="#33383F" roughness={0.85} roughnessMap={grainTex} flatShading envMapIntensity={0.4} />
    </mesh>
    <mesh position={[0, 3.06, 0]} castShadow>
      <boxGeometry args={[1.05, 0.12, 0.72]} />
      <meshStandardMaterial color="#3E454F" roughness={0.85} />
    </mesh>
    {/* golden-arch M silhouette on the fascia (clear of the roof edge) */}
    <ArchM y={1.5} z={1.24} scale={0.55} />
    {/* warm glass storefront: dark inset frames + glowing glass proud of the wall */}
    {[-1.05, 0, 1.05].map((x) => (
      <group key={x}>
        <mesh position={[x, 0.92, 1.045]}>
          <boxGeometry args={[0.94, 0.97, 0.05]} />
          <meshStandardMaterial color="#2B2F36" roughness={0.7} envMapIntensity={0.4} />
        </mesh>
        <mesh position={[x, 0.92, 1.08]} castShadow>
          <boxGeometry args={[0.82, 0.85, 0.05]} />
          <meshStandardMaterial color="#7FB6D9" emissive="#FFD27A" emissiveIntensity={0.3} roughness={0.12} metalness={0.25} envMapIntensity={1.3} />
        </mesh>
      </group>
    ))}
    <mesh position={[0, 0.42, 1.06]}>
      <boxGeometry args={[0.7, 0.16, 0.06]} />
      <meshStandardMaterial color="#8A6A3B" roughness={0.6} />
    </mesh>
    {/* drive-thru canopy over the east lane */}
    <group position={[2.15, 0, 0.55]}>
      <mesh position={[0, 1.95, 0]} castShadow>
        <boxGeometry args={[1.25, 0.14, 2.1]} />
        <meshStandardMaterial color="#C8102E" roughness={0.55} envMapIntensity={0.6} />
      </mesh>
      {/* beveled canopy lip: rounded front roll + underside trim */}
      <mesh position={[0, 1.9, 1.06]} rotation={[0, 0, Math.PI / 2]} castShadow>
        <cylinderGeometry args={[0.09, 0.09, 1.25, 14]} />
        <meshStandardMaterial color="#C8102E" roughness={0.5} envMapIntensity={0.6} />
      </mesh>
      <mesh position={[0, 1.84, 0]}>
        <boxGeometry args={[1.3, 0.07, 2.15]} />
        <meshStandardMaterial color="#FFC72C" emissive="#FFC72C" emissiveIntensity={0.3} roughness={0.4} />
      </mesh>
      {[[-0.5, -0.9], [-0.5, 0.9], [0.5, -0.9], [0.5, 0.9]].map(([x, z]) => (
        <mesh key={`${x}${z}`} position={[x, 0.95, z]} castShadow>
          <cylinderGeometry args={[0.06, 0.06, 1.9, 10]} />
          <meshStandardMaterial color="#9AA1AB" roughness={0.4} metalness={0.6} />
        </mesh>
      ))}
      {/* menu board */}
      <group position={[-0.35, 0, 1.55]} rotation={[0, -0.35, 0]}>
        <mesh position={[0, 0.55, 0]} castShadow>
          <boxGeometry args={[0.12, 1.1, 0.7]} />
          <meshStandardMaterial color="#2B2F36" roughness={0.7} />
        </mesh>
        <mesh position={[-0.08, 0.62, 0]}>
          <boxGeometry args={[0.03, 0.8, 0.52]} />
          <meshStandardMaterial color="#F7EEDD" emissive="#FFE9B8" emissiveIntensity={0.55} roughness={0.4} />
        </mesh>
        {/* crisp lit menu rows on the sign face */}
        {[0.82, 0.62, 0.42].map((y) => (
          <group key={y}>
            <mesh position={[-0.105, y, -0.12]}>
              <boxGeometry args={[0.02, 0.045, 0.3]} />
              <meshBasicMaterial color="#8A6A3B" />
            </mesh>
            <mesh position={[-0.105, y, 0.16]}>
              <boxGeometry args={[0.02, 0.045, 0.12]} />
              <meshBasicMaterial color="#C8102E" />
            </mesh>
          </group>
        ))}
      </group>
    </group>
    </OverrideOrBlockout>
  </group>
);

/** Stylized 3D architectural burger over a mini corner parcel. The burger
 *  lifts and tilts on the hook beat, revealing the parcel underneath. */
export const BurgerHero: FC<{ local: number }> = ({ local }) => {
  // v2.3b signature gag: damped-spring vault-lid pop (anticipation overshoot +
  // settle wobble) lifting the burger to reveal the deeded parcel beneath.
  const liftRaw = frameSpring(local, 16, 1.05, 2.1);
  const lift = Math.max(0, Math.min(liftRaw, 1.3));
  const tilt = -0.16 * Math.max(0, Math.min(liftRaw, 1));
  const sesame: [number, number, number][] = [
    [-0.85, 2.18, 0.35], [-0.4, 2.3, -0.3], [0.15, 2.36, 0.45], [0.7, 2.24, -0.15],
    [1.0, 2.05, 0.4], [-1.15, 2.0, -0.25], [0.35, 2.28, -0.7], [-0.65, 2.12, 0.8],
    [0.95, 1.98, -0.6], [0, 2.42, 0.05],
  ];
  return (
    <group>
      {/* the corner parcel the burger sits on / reveals */}
      <mesh position={[0, 0.15, 0]} receiveShadow castShadow>
        <boxGeometry args={[4.2, 0.3, 3.6]} />
        <meshStandardMaterial color="#E8DCC3" roughness={0.9} />
      </mesh>
      <mesh position={[0, 0.32, 0]} receiveShadow>
        <boxGeometry args={[3.9, 0.04, 3.3]} />
        <meshStandardMaterial color="#EFE6D2" roughness={0.95} />
      </mesh>
      {/* mini restaurant + roads on the parcel (revealed by the lift) */}
      <group position={[0, 0.34, -0.15]}>
        <mesh position={[0, 0.3, 0]} castShadow>
          <boxGeometry args={[1.5, 0.6, 1.0]} />
          <meshStandardMaterial color="#EFE3C8" roughness={0.9} />
        </mesh>
        <mesh position={[0, 0.72, 0]} castShadow>
          <boxGeometry args={[1.62, 0.24, 1.1]} />
          <meshStandardMaterial color="#C8102E" roughness={0.55} />
        </mesh>
        <ArchM y={0.52} z={0.56} scale={0.32} />
        <ParcelTree position={[-1.5, 0, -0.9]} s={0.8} />
        <ParcelTree position={[1.45, 0, 0.85]} s={0.7} />
        <mesh position={[0, 0.03, 1.35]} receiveShadow>
          <boxGeometry args={[3.9, 0.03, 0.5]} />
          <meshStandardMaterial color="#2E333B" roughness={0.97} roughnessMap={grainTex} />
        </mesh>
      </group>
      {/* etched brass corner-lot deed plate (revealed front strip, full reveal on lift) */}
      <group position={[0, 0.35, 1.12]}>
        <mesh receiveShadow castShadow>
          <boxGeometry args={[1.7, 0.05, 0.95]} />
          <meshStandardMaterial color="#C9A227" metalness={0.85} roughness={0.32} envMapIntensity={1.15} />
        </mesh>
        {[-0.24, 0, 0.24].map((dz) => (
          <mesh key={dz} position={[-0.1, 0.035, dz]}>
            <boxGeometry args={[1.25, 0.015, 0.07]} />
            <meshStandardMaterial color="#5A4310" roughness={0.55} />
          </mesh>
        ))}
        <mesh position={[0.62, 0.045, 0]} rotation={[0, 0, 0]}>
          <cylinderGeometry args={[0.17, 0.19, 0.05, 20]} />
          <meshStandardMaterial color="#A9851D" metalness={0.85} roughness={0.3} envMapIntensity={1.1} />
        </mesh>
        <LabelSprite text="LOT 56 · DEED" color="#C9A227" position={[0, 0.42, 0.1]} scale={[1.25, 0.31]} />
      </group>
      {/* burger assembly (lifts + tilts); hero_burger.glb overrides when dropped in */}
      <group position={[0, lift * 1.55, 0]} rotation={[0, 0, tilt]}>
        <OverrideOrBlockout src="props/mcdonalds-landlord-v2/hero_burger.glb" targetSize={3.4} position={[0, 0.34, 0]}>
        <mesh position={[0, 0.62, 0]} castShadow receiveShadow>
          <cylinderGeometry args={[1.5, 1.38, 0.42, 36]} />
          <meshStandardMaterial color="#E8A854" roughness={0.75} />
        </mesh>
        <mesh position={[0, 0.95, 0]} rotation={[-Math.PI / 2, 0, 0]} castShadow>
          <torusGeometry args={[1.42, 0.17, 10, 36]} />
          <meshStandardMaterial color="#7FB069" roughness={0.85} />
        </mesh>
        <mesh position={[0, 1.05, 0]} castShadow>
          <cylinderGeometry args={[1.42, 1.42, 0.3, 36]} />
          <meshStandardMaterial color="#6B3F22" roughness={0.9} />
        </mesh>
        <mesh position={[0, 1.23, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
          <boxGeometry args={[2.5, 0.09, 2.5]} />
          <meshStandardMaterial color="#F5A623" roughness={0.5} />
        </mesh>
        <mesh position={[0, 1.36, 0]} castShadow>
          <cylinderGeometry args={[1.28, 1.28, 0.17, 36]} />
          <meshStandardMaterial color="#D64541" roughness={0.6} />
        </mesh>
        <mesh position={[0, 1.62, 0]} scale={[1.5, 0.92, 1.5]} castShadow>
          <sphereGeometry args={[1, 36, 24]} />
          <meshStandardMaterial color="#EFB45F" roughness={0.7} />
        </mesh>
        {sesame.map((p, i) => (
          <mesh key={i} position={p} scale={[0.09, 0.05, 0.13]} rotation={[0, i * 0.7, 0]} castShadow>
            <sphereGeometry args={[1, 10, 8]} />
            <meshStandardMaterial color="#FBF3DF" roughness={0.6} />
          </mesh>
        ))}
        </OverrideOrBlockout>
      </group>
    </group>
  );
};

/** Stacked brass lease deed + architectural padlock (20-year beat). */
export const DeedStack: FC<{ local: number }> = ({ local }) => {
  const settle = interpolate(local, [2, 20], [0.55, 0], { ...clamp, easing: expo });
  const lockClick = interpolate(local, [16, 24], [0, 1], { ...clamp, easing: expo });
  const wobble = Math.sin(Math.max(0, local - 24) * 0.5) * Math.exp(-Math.max(0, local - 24) / 9) * 0.1;
  // v2.3b SIGNATURE MOMENT: oversized brass RENT DUE stamp slams onto the deed
  // stack on the anchor word ("sign," ~local 30) with backOut overshoot + recoil.
  const rentDueTex = useMemo(() => makeLabelTexture("RENT DUE", "#FFC72C"), []);
  const embossTex = useMemo(() => makeLabelTexture("RENT DUE", "#C8102E"), []);
  const slamK = backOut(seg(local, 26, 42), 1.4);
  const recoil = local > 42 ? Math.sin((local - 42) * 0.9) * Math.exp(-(local - 42) / 10) * 0.1 : 0;
  // post-slam lift reveals the embossed mark stamped into the top deed (contact law)
  const stampY = 0.64 + (1 - slamK) * 2.3 + recoil + seg(local, 58, 80) * 0.55;
  const embossO = seg(local, 42, 52);
  return (
    <group position={[0, settle, 0]}>
      {[
        { y: 0.12, x: -0.06, r: 0.05 },
        { y: 0.3, x: 0.05, r: -0.04 },
        { y: 0.48, x: 0, r: 0.02 },
      ].map((s, i) => (
        <group key={i} position={[s.x, s.y, 0]} rotation={[0, s.r, 0]}>
          <mesh castShadow receiveShadow>
            <boxGeometry args={[2.5, 0.16, 3.2]} />
            <meshStandardMaterial color="#F4ECD9" roughness={0.92} />
          </mesh>
          <mesh position={[0, 0.09, 0]}>
            <boxGeometry args={[2.58, 0.025, 3.28]} />
            <meshStandardMaterial color="#C9A227" roughness={0.35} metalness={0.7} />
          </mesh>
        </group>
      ))}
      {/* wax-gold seal on the top deed */}
      <mesh position={[0.75, 0.6, -1.0]} castShadow>
        <cylinderGeometry args={[0.42, 0.46, 0.1, 24]} />
        <meshStandardMaterial color="#C9A227" metalness={0.8} roughness={0.3} envMapIntensity={1.15} />
      </mesh>
      <mesh position={[0.75, 0.66, -1.0]}>
        <cylinderGeometry args={[0.26, 0.26, 0.06, 6]} />
        <meshStandardMaterial color="#A9851D" metalness={0.8} roughness={0.35} />
      </mesh>
      {/* metallic collar the padlock clasps around the deed stack (contact law) */}
      <mesh position={[0, 0.62, 0]} rotation={[Math.PI / 2, 0, 0]} scale={[1.45, 1.85, 1]} castShadow>
        <torusGeometry args={[1, 0.07, 12, 48]} />
        <meshStandardMaterial color="#B9BDC4" metalness={0.9} roughness={0.28} envMapIntensity={1.1} />
      </mesh>
      {/* embossed RENT DUE mark left in the top deed after the slam */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0.7, 0.615, 1.1]}>
        <planeGeometry args={[1.45, 0.36]} />
        <meshBasicMaterial map={embossTex} transparent opacity={embossO} />
      </mesh>
      {/* SIGNATURE: brass RENT DUE stamp slamming onto the deed stack */}
      <group position={[0.7, stampY, 1.1]} rotation={[0.1, -0.12, 0.05]}>
        <mesh position={[0, 0.28, 0]} castShadow>
          <boxGeometry args={[1.6, 0.5, 1.0]} />
          <meshStandardMaterial color="#C9A227" metalness={0.78} roughness={0.34} envMapIntensity={1.15} />
        </mesh>
        <mesh position={[0, 0.02, 0]}>
          <boxGeometry args={[1.68, 0.1, 1.08]} />
          <meshStandardMaterial color="#3A2C10" roughness={0.6} />
        </mesh>
        <mesh position={[0, 0.95, 0]} castShadow>
          <cylinderGeometry args={[0.09, 0.11, 1.15, 12]} />
          <meshStandardMaterial color="#7A5230" roughness={0.75} />
        </mesh>
        <mesh position={[0, 1.6, 0]} castShadow>
          <sphereGeometry args={[0.17, 16, 12]} />
          <meshStandardMaterial color="#C9A227" metalness={0.85} roughness={0.3} envMapIntensity={1.15} />
        </mesh>
        <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, 0.545, 0.28]}>
          <planeGeometry args={[1.35, 0.34]} />
          <meshBasicMaterial map={rentDueTex} transparent />
        </mesh>
      </group>
      {/* brass padlock leaning on the stack front; hero_padlock.glb overrides */}
      <group position={[-0.52, 0.95 + lockClick * 0.12, 1.82]} rotation={[-0.18 + wobble, 0, wobble * 0.6]}>
        <OverrideOrBlockout src="props/mcdonalds-landlord-v2/hero_padlock.glb" targetSize={1.15} position={[0, -0.55, 0]}>
        <mesh castShadow>
          <boxGeometry args={[0.98, 1.02, 0.34]} />
          <meshStandardMaterial color={clay.brass?.color ?? "#C9A227"} metalness={0.85} roughness={0.32} envMapIntensity={clay.brass?.envMapIntensity ?? 1.15} />
        </mesh>
        <mesh position={[0, 0.62, 0]} rotation={[0, 0, 0]}>
          <torusGeometry args={[0.36, 0.09, 12, 24, Math.PI]} />
          <meshStandardMaterial color="#B9BDC4" metalness={0.9} roughness={0.25} />
        </mesh>
        <mesh position={[0, 0.08, 0.18]}>
          <cylinderGeometry args={[0.13, 0.13, 0.05, 16]} />
          <meshStandardMaterial color="#3A2C10" roughness={0.5} metalness={0.4} />
        </mesh>
        <mesh position={[0, -0.18, 0.18]}>
          <boxGeometry args={[0.16, 0.3, 0.05]} />
          <meshStandardMaterial color="#3A2C10" roughness={0.5} metalness={0.4} />
        </mesh>
        </OverrideOrBlockout>
      </group>
    </group>
  );
};

/**
 * SliceFlow (v2.4 rebuild) — Split-Flow Coin/Parcel Stage for the
 * every-order-sends-a-slice-uphill beat: warm studio cutaway with crisp
 * gold coin stacks rising cleanly up stepped architectural stairs into a
 * brass landlord vault (arched extruded door). Reads in one second; no
 * stick, no floating discs, no brown cube.
 */
export const SliceFlow: FC<{ local: number }> = ({ local }) => {
  const vaultDoor = useMemo(() => {
    const s = new THREE.Shape();
    s.moveTo(-0.42, 0);
    s.lineTo(-0.42, 0.55);
    s.absarc(0, 0.55, 0.42, Math.PI, 0, true);
    s.lineTo(0.42, 0);
    s.closePath();
    const g = new THREE.ExtrudeGeometry(s, {
      depth: 0.08, bevelEnabled: true, bevelThickness: 0.02, bevelSize: 0.02, bevelSegments: 1, curveSegments: 16,
    });
    return g;
  }, []);
  const vaultGlow = interpolate(local, [28, 52], [0.15, 0.85], { ...clamp, easing: expo });
  const stairTop = (x: number) => {
    const step = Math.max(0, Math.min(3, Math.floor((x + 1.55) / 0.85)));
    return 0.42 + step * 0.3;
  };
  return (
    <group>
      {/* layered plaster plinth */}
      <mesh position={[0, 0.14, 0]} receiveShadow castShadow>
        <boxGeometry args={[4.5, 0.28, 3.3]} />
        <meshStandardMaterial color="#E8DCC3" roughness={0.88} roughnessMap={grainTex} envMapIntensity={0.5} />
      </mesh>
      {/* stepped architectural stairs climbing to the vault */}
      {[0, 1, 2, 3].map((i) => {
        const h = 0.42 + i * 0.3;
        return (
          <group key={i} position={[-1.55 + i * 0.85, 0, -0.55]}>
            <mesh position={[0, 0.28 + h / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.82, h, 1.7]} />
              <meshStandardMaterial color="#EFE3C8" roughness={0.88} roughnessMap={grainTex} envMapIntensity={0.5} />
            </mesh>
            <mesh position={[0, 0.28 + h + 0.02, 0.83]}>
              <boxGeometry args={[0.82, 0.045, 0.05]} />
              <meshStandardMaterial color="#C9A227" metalness={0.75} roughness={0.35} envMapIntensity={1.0} />
            </mesh>
          </group>
        );
      })}
      {/* brass landlord vault on the top step */}
      <group position={[1.62, 1.6, -0.55]}>
        <mesh castShadow receiveShadow>
          <boxGeometry args={[1.35, 1.5, 1.25]} />
          <meshStandardMaterial color="#8A6A3B" metalness={0.72} roughness={0.42} envMapIntensity={0.95} />
        </mesh>
        <mesh position={[0, 0.82, 0]} castShadow>
          <boxGeometry args={[1.5, 0.14, 1.4]} />
          <meshStandardMaterial color="#C9A227" metalness={0.85} roughness={0.32} envMapIntensity={1.15} />
        </mesh>
        <mesh geometry={vaultDoor} position={[0, -0.62, 0.64]} castShadow>
          <meshStandardMaterial color="#241C10" emissive="#FFC72C" emissiveIntensity={vaultGlow * 0.5} roughness={0.5} envMapIntensity={0.5} />
        </mesh>
        <mesh position={[0.22, -0.05, 0.78]} rotation={[0, 0, 0]} castShadow>
          <torusGeometry args={[0.13, 0.035, 10, 24]} />
          <meshStandardMaterial color="#FFC72C" metalness={0.85} roughness={0.3} envMapIntensity={1.1} />
        </mesh>
      </group>
      {/* crisp gold coin stacks growing on each tread */}
      {[0, 1, 2, 3].map((i) => {
        const k = interpolate(local, [8 + i * 12, 30 + i * 12], [0, 1], { ...clamp, easing: expo });
        const h = 0.08 + 0.52 * k;
        return (
          <group key={i} position={[-1.55 + i * 0.85, 0.7 + i * 0.3, -0.55]}>
            <mesh position={[0, h / 2, 0]} castShadow>
              <cylinderGeometry args={[0.27, 0.27, h, 24]} />
              <meshStandardMaterial color="#FFC72C" emissive="#FFC72C" emissiveIntensity={0.2} metalness={0.75} roughness={0.3} envMapIntensity={1.0} />
            </mesh>
            {[-0.17, 0, 0.17].map((dz) => (
              <mesh key={dz} position={[0, h + 0.012, dz]}>
                <boxGeometry args={[0.4, 0.02, 0.1]} />
                <meshStandardMaterial color="#A9851D" metalness={0.7} roughness={0.4} />
              </mesh>
            ))}
          </group>
        );
      })}
      {/* travelling coins climbing the stair path into the vault */}
      {[0, 1, 2, 3].map((i) => {
        const k = interpolate(local, [4 + i * 16, 44 + i * 16], [0, 1], { ...clamp, easing: expo });
        const x = -1.75 + k * 3.1;
        const y = stairTop(x) + 0.42 + Math.sin(k * Math.PI) * 0.22;
        return (
          <mesh key={i} position={[x, y, 0.15]} rotation={[Math.PI / 2.6 + k * 5, 0, k * 2]} castShadow>
            <cylinderGeometry args={[0.3, 0.3, 0.08, 24]} />
            <meshStandardMaterial color="#FFC72C" emissive="#FFC72C" emissiveIntensity={0.35} metalness={0.8} roughness={0.28} envMapIntensity={1.1} />
          </mesh>
        );
      })}
      {/* low counter origin at front-left */}
      <mesh position={[-1.55, 0.42, 0.95]} castShadow receiveShadow>
        <boxGeometry args={[1.7, 0.55, 1.15]} />
        <meshStandardMaterial color="#EFE3C8" roughness={0.88} roughnessMap={grainTex} envMapIntensity={0.5} />
      </mesh>
      <mesh position={[-1.55, 0.72, 0.95]}>
        <boxGeometry args={[1.78, 0.09, 1.22]} />
        <meshStandardMaterial color="#C8102E" roughness={0.55} envMapIntensity={0.6} />
      </mesh>
      <ParcelTree position={[-2.05, 0.28, -1.25]} s={0.85} />
      <ParcelTree position={[2.05, 0.28, 0.85]} s={0.7} />
    </group>
  );
};

/**
 * ClimaxGrid (System v2.3 closing escalation) — a glowing 5x5 architectural
 * grid of corner lots anchored by the full center RestaurantHero. Lots rise
 * with a hash-staggered settle; the drone pullback reveals the empire.
 * Visually distinct from Beat 2's single-building angle by construction.
 */
export const ClimaxGrid: FC<{ local: number }> = ({ local }) => {
  const sunsetTex = useMemo(() => {
    const c = document.createElement("canvas");
    c.width = 512;
    c.height = 256;
    const g = c.getContext("2d")!;
    const grad = g.createLinearGradient(0, 0, 0, 256);
    grad.addColorStop(0, "#E8875A");
    grad.addColorStop(0.55, "#F7B267");
    grad.addColorStop(1, "#FFD9A0");
    g.fillStyle = grad;
    g.fillRect(0, 0, 512, 256);
    const sun = g.createRadialGradient(256, 200, 8, 256, 200, 90);
    sun.addColorStop(0, "rgba(255,244,214,0.95)");
    sun.addColorStop(1, "rgba(255,244,214,0)");
    g.fillStyle = sun;
    g.fillRect(0, 0, 512, 256);
    const t = new THREE.CanvasTexture(c);
    t.colorSpace = THREE.SRGBColorSpace;
    return t;
  }, []);
  const warmLight = interpolate(local, [16, 66], [6, 42], { ...clamp, easing: expo });
  const medallionY = 0.35 + 0.55 * seg(local, 26, 58);
  const lots = Array.from({ length: 25 }, (_, i) => {
    const r = Math.floor(i / 5);
    const c = i % 5;
    if (r === 2 && c === 2) return null;
    const dist = Math.max(Math.abs(r - 2), Math.abs(c - 2));
    const k = seg(local, 4 + hash(i + 3) * 34, 26 + hash(i + 3) * 34);
    const glowK = seg(local, 12 + dist * 14, 34 + dist * 14);
    const hgt = 0.6 + hash(i + 11) * 0.9;
    const tone = ["#EFE3C8", "#E8DCC3", "#E2D5B8"][i % 3];
    return { i, x: (c - 2) * 1.02, z: (r - 2) * 1.02 - 0.2, k, glowK, hgt, tone, pitched: hash(i + 23) < 0.6 };
  });
  return (
    <group scale={0.82}>
      {/* warm sunset backdrop + rim light shift */}
      <mesh position={[0, 3.2, -6.5]}>
        <planeGeometry args={[17, 8]} />
        <meshBasicMaterial map={sunsetTex} />
      </mesh>
      <pointLight position={[0, 3.4, 3.2]} intensity={warmLight} distance={30} color="#FFB36B" />
      {/* dark asphalt city base */}
      <mesh position={[0, 0.07, -0.2]} receiveShadow castShadow>
        <boxGeometry args={[5.9, 0.14, 5.9]} />
        <meshStandardMaterial color="#23272E" roughness={0.95} roughnessMap={grainTex} envMapIntensity={0.35} />
      </mesh>
      {/* intersecting street avenues + crosswalk zebras at the center crossing */}
      <mesh position={[0, 0.155, -0.2]} receiveShadow>
        <boxGeometry args={[0.55, 0.03, 5.9]} />
        <meshStandardMaterial color="#343A44" roughness={0.95} roughnessMap={grainTex} />
      </mesh>
      <mesh position={[0, 0.155, -0.2]} receiveShadow>
        <boxGeometry args={[5.9, 0.03, 0.55]} />
        <meshStandardMaterial color="#343A44" roughness={0.95} roughnessMap={grainTex} />
      </mesh>
      {([-0.62, 0.62] as number[]).map((off) =>
        [-0.18, 0, 0.18].map((dz) => (
          <mesh key={`zx${off}${dz}`} position={[off, 0.18, -0.2 + dz]}>
            <boxGeometry args={[0.34, 0.015, 0.1]} />
            <meshBasicMaterial color="#F5F2EA" />
          </mesh>
        )),
      )}
      {([-0.62, 0.62] as number[]).map((off) =>
        [-0.18, 0, 0.18].map((dx) => (
          <mesh key={`zz${off}${dx}`} position={[dx, 0.18, -0.2 + off]}>
            <boxGeometry args={[0.1, 0.015, 0.34]} />
            <meshBasicMaterial color="#F5F2EA" />
          </mesh>
        )),
      )}
      {lots.filter(Boolean).map((lot) => (
        <group key={lot!.i} position={[lot!.x, 0.14, lot!.z]} scale={[1, (0.25 + 0.75 * lot!.k) * lot!.hgt, 1]}>
          {/* warm glowing golden lot footprint (ripple from center) */}
          <mesh position={[0, 0.03, 0]} receiveShadow>
            <boxGeometry args={[0.92, 0.05, 0.92]} />
            <meshStandardMaterial color="#8A6A3B" emissive="#FFC72C" emissiveIntensity={0.12 + 0.75 * lot!.glowK} roughness={0.7} envMapIntensity={0.5} />
          </mesh>
          <mesh position={[0, 0.26, 0]} castShadow receiveShadow>
            <boxGeometry args={[0.56, 0.42, 0.48]} />
            <meshStandardMaterial color={lot!.tone} roughness={0.88} roughnessMap={grainTex} envMapIntensity={0.5} />
          </mesh>
          {lot!.pitched ? (
            <mesh position={[0, 0.6, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
              <coneGeometry args={[0.44, 0.3, 4]} />
              <meshStandardMaterial color="#33383F" roughness={0.85} roughnessMap={grainTex} envMapIntensity={0.4} />
            </mesh>
          ) : (
            <mesh position={[0, 0.5, 0]} castShadow>
              <boxGeometry args={[0.6, 0.07, 0.52]} />
              <meshStandardMaterial color="#3A3F47" roughness={0.85} roughnessMap={grainTex} />
            </mesh>
          )}
          <mesh position={[0, 0.16, 0.25]}>
            <boxGeometry args={[0.4, 0.12, 0.03]} />
            <meshStandardMaterial color="#FFC72C" emissive="#FFC72C" emissiveIntensity={0.25 + 0.65 * lot!.glowK} roughness={0.4} envMapIntensity={0.8} />
          </mesh>
        </group>
      ))}
      {/* center anchor: the full restaurant hero on the middle lot */}
      <group position={[0.62, -0.14, 0.15]} scale={0.8}>
        <RestaurantHero />
      </group>
      {/* physical 3D embossed brass OWNED medallion rising beneath the headline */}
      <group position={[0, medallionY, 2.55]}>
        <mesh rotation={[Math.PI / 2.6, 0, 0]} castShadow>
          <cylinderGeometry args={[0.52, 0.56, 0.12, 32]} />
          <meshStandardMaterial color="#C9A227" metalness={0.85} roughness={0.26} envMapIntensity={1.25} />
        </mesh>
        <LabelSprite text="OWNED" color="#FFC72C" position={[0, 0.3, 0.55]} scale={[1.5, 0.38]} />
      </group>
    </group>
  );
};
