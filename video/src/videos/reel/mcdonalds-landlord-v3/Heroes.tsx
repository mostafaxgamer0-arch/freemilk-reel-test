import type { FC, ReactNode } from "react";
import { useMemo } from "react";
import * as THREE from "three";
import { GlbProp, makeMicroGrainTexture } from "../../../engine";
import { makeLabelTexture } from "../../../engine/data/label";

/**
 * Bespoke v3 procedural maquette heroes (Phase 2.5 blockout_only fallbacks).
 * Original builds for mcdonalds-landlord-v3: beveled/lathed/extruded
 * architectural miniatures with FAM-mapped PBR materials (travertine body,
 * terracotta accent, brushed brass, wet slate dark, warm emissive glass).
 * HeroSlot is the .glb override gate: sculpted .glb drop-ins (props/needed.json)
 * render via GlbProp only when the `useGlbProps` input prop is passed; by
 * default the procedural maquette below renders. No useFrame/Math.random.
 */

const TRAVERTINE = "#E9DFC9";
const TERRACOTTA = "#A62626";
const BRASS = "#C99A3B";
const SLATE = "#232D3A";
const WALNUT = "#4A2F1D";

export const HeroSlot: FC<{
  useGlb?: boolean;
  glbSrc: string;
  targetSize: number;
  position?: [number, number, number];
  children: ReactNode;
}> = ({ useGlb = false, glbSrc, targetSize, position = [0, 0, 0], children }) => {
  if (useGlb) return <GlbProp src={glbSrc} targetSize={targetSize} position={position} />;
  return <group position={position}>{children}</group>;
};

export const MiniCar: FC<{ color?: string; glow?: boolean }> = ({ color = "#B8C4CC", glow = true }) => (
  <group>
    <mesh position={[0, 0.34, 0]} castShadow receiveShadow>
      <boxGeometry args={[1.2, 0.36, 0.54]} />
      <meshStandardMaterial color={color} roughness={0.38} metalness={0.35} envMapIntensity={0.9} />
    </mesh>
    <mesh position={[-0.06, 0.62, 0]} castShadow>
      <boxGeometry args={[0.62, 0.3, 0.48]} />
      <meshStandardMaterial color="#1C2632" roughness={0.18} metalness={0.4} envMapIntensity={1.1} />
    </mesh>
    <mesh position={[-0.06, 0.79, 0]} castShadow>
      <boxGeometry args={[0.66, 0.06, 0.5]} />
      <meshStandardMaterial color={color} roughness={0.38} metalness={0.35} envMapIntensity={0.9} />
    </mesh>
    {([-0.38, 0.38] as number[]).map((wx) =>
      ([-0.28, 0.28] as number[]).map((wz) => (
        <mesh key={`${wx}-${wz}`} position={[wx, 0.12, wz]} rotation={[Math.PI / 2, 0, 0]} castShadow>
          <cylinderGeometry args={[0.12, 0.12, 0.08, 18]} />
          <meshStandardMaterial color="#14181E" roughness={0.85} />
        </mesh>
      )),
    )}
    {glow ? (
      <>
        <mesh position={[0.61, 0.36, -0.16]}>
          <boxGeometry args={[0.03, 0.09, 0.12]} />
          <meshStandardMaterial color="#FFCE7A" emissive="#FFCE7A" emissiveIntensity={1.4} />
        </mesh>
        <mesh position={[0.61, 0.36, 0.16]}>
          <boxGeometry args={[0.03, 0.09, 0.12]} />
          <meshStandardMaterial color="#FFCE7A" emissive="#FFCE7A" emissiveIntensity={1.4} />
        </mesh>
      </>
    ) : null}
  </group>
);

export const DeedSlab: FC<{ label: string; glowK?: number; width?: number; depth?: number }> = ({
  label,
  glowK = 0,
  width = 3.6,
  depth = 2.6,
}) => {
  const tex = useMemo(() => makeLabelTexture(label, BRASS), [label]);
  return (
    <group>
      <mesh position={[0, 0.09, 0]} castShadow receiveShadow>
        <boxGeometry args={[width, 0.18, depth]} />
        <meshStandardMaterial
          color={BRASS}
          metalness={0.86}
          roughness={0.32}
          envMapIntensity={1.35}
          emissive={BRASS}
          emissiveIntensity={0.12 + 0.5 * glowK}
        />
      </mesh>
      <mesh position={[0, 0.19, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[width * 0.82, depth * 0.42]} />
        <meshBasicMaterial map={tex} transparent opacity={0.35 + 0.65 * glowK} />
      </mesh>
    </group>
  );
};

export const HeroCornerDiner: FC<{ hingeK?: number; carK?: number; lit?: number }> = ({
  hingeK = 0,
  carK = 0,
  lit = 1,
}) => {
  const grain = useMemo(() => makeMicroGrainTexture(256, 208, 36, 11), []);
  const roofGeo = useMemo(() => {
    const s = new THREE.Shape();
    s.moveTo(-1.78, 0);
    s.lineTo(1.78, 0);
    s.lineTo(1.32, 0.74);
    s.lineTo(-1.32, 0.74);
    s.closePath();
    return new THREE.ExtrudeGeometry(s, { depth: 2.3, bevelEnabled: true, bevelThickness: 0.04, bevelSize: 0.04, bevelSegments: 1 });
  }, []);
  const hingeRad = -hingeK * 0.96;
  return (
    <group>
      {/* layered travertine corner plinth + drive lane */}
      <mesh position={[0, 0.16, 0]} receiveShadow castShadow>
        <boxGeometry args={[5.4, 0.32, 4.3]} />
        <meshStandardMaterial color={TRAVERTINE} roughnessMap={grain} roughness={0.84} envMapIntensity={0.5} />
      </mesh>
      <mesh position={[-0.4, 0.42, -0.2]} receiveShadow castShadow>
        <boxGeometry args={[4.4, 0.2, 3.4]} />
        <meshStandardMaterial color="#DCCFB2" roughnessMap={grain} roughness={0.84} envMapIntensity={0.5} />
      </mesh>
      <mesh position={[0.9, 0.36, 1.75]} receiveShadow>
        <boxGeometry args={[5.2, 0.1, 1.1]} />
        <meshStandardMaterial color={SLATE} roughness={0.32} metalness={0.1} envMapIntensity={0.7} />
      </mesh>
      {[-1.4, -0.7, 0, 0.7].map((sx) => (
        <mesh key={`xw${sx}`} position={[sx - 0.9, 0.42, 1.75]}>
          <boxGeometry args={[0.34, 0.02, 0.95]} />
          <meshStandardMaterial color="#F2ECE1" roughness={0.6} />
        </mesh>
      ))}
      {/* brass parcel slab revealed by vault hinge (seated on plinth top, y slab) */}
      <group position={[-0.9, 0.52, -0.2]}>
        <DeedSlab label="LAND + BUILDING" glowK={hingeK} width={3.7} depth={2.5} />
      </group>
      {/* hinged shell pivot at rear edge */}
      <group position={[-0.9, 0.56, -1.45]} rotation={[hingeRad, 0, 0]}>
        <group position={[0, 0, 1.25]}>
          {/* walls */}
          <mesh position={[0, 0.75, 0]} castShadow receiveShadow>
            <boxGeometry args={[3.2, 1.5, 2.2]} />
            <meshStandardMaterial color={TRAVERTINE} roughnessMap={grain} roughness={0.84} envMapIntensity={0.55} />
          </mesh>
          {([-1.56, 1.56] as number[]).map((qx) =>
            ([-1.06, 1.06] as number[]).map((qz) => (
              <mesh key={`q${qx}${qz}`} position={[qx, 0.75, qz]} castShadow>
                <boxGeometry args={[0.16, 1.5, 0.16]} />
                <meshStandardMaterial color="#CBB98F" roughness={0.8} envMapIntensity={0.45} />
              </mesh>
            )),
          )}
          {/* fascia + mansard roof */}
          <mesh position={[0, 1.68, 0]} castShadow>
            <boxGeometry args={[3.45, 0.4, 2.45]} />
            <meshStandardMaterial color={TERRACOTTA} roughness={0.48} metalness={0.08} envMapIntensity={0.7} />
          </mesh>
          <mesh position={[0, 1.86, -1.15]} castShadow receiveShadow geometry={roofGeo}>
            <meshStandardMaterial color={TERRACOTTA} roughness={0.48} metalness={0.08} envMapIntensity={0.7} />
          </mesh>
          <mesh position={[0, 2.64, 0]} castShadow>
            <boxGeometry args={[2.7, 0.09, 2.2]} />
            <meshStandardMaterial color="#7E1D1D" roughness={0.55} envMapIntensity={0.5} />
          </mesh>
          {/* brass arch sign on fascia */}
          <mesh position={[0, 1.62, 1.26]} castShadow>
            <torusGeometry args={[0.52, 0.07, 12, 32, Math.PI]} />
            <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.3} envMapIntensity={1.35} emissive="#8A6520" emissiveIntensity={0.35} />
          </mesh>
          {/* recessed warm windows + mullions (front) */}
          {[-1.05, 0, 1.05].map((wx) => (
            <group key={`win${wx}`} position={[wx, 0.82, 1.11]}>
              <mesh>
                <boxGeometry args={[0.74, 0.8, 0.07]} />
                <meshStandardMaterial color="#1C2632" roughness={0.4} metalness={0.3} />
              </mesh>
              <mesh position={[0, 0, 0.045]}>
                <planeGeometry args={[0.6, 0.64]} />
                <meshStandardMaterial color="#FFCE7A" emissive="#FFCE7A" emissiveIntensity={0.65 * lit} roughness={0.4} />
              </mesh>
              <mesh position={[0, 0, 0.06]}>
                <boxGeometry args={[0.05, 0.64, 0.02]} />
                <meshStandardMaterial color="#1C2632" roughness={0.5} />
              </mesh>
              <mesh position={[0, 0, 0.06]}>
                <boxGeometry args={[0.6, 0.05, 0.02]} />
                <meshStandardMaterial color="#1C2632" roughness={0.5} />
              </mesh>
            </group>
          ))}
          {/* door */}
          <group position={[1.35, 0.62, 1.11]}>
            <mesh>
              <boxGeometry args={[0.62, 1.24, 0.07]} />
              <meshStandardMaterial color="#2A3644" roughness={0.35} metalness={0.4} envMapIntensity={0.9} />
            </mesh>
            <mesh position={[0, 0.18, 0.045]}>
              <planeGeometry args={[0.44, 0.7]} />
              <meshStandardMaterial color="#FFCE7A" emissive="#FFCE7A" emissiveIntensity={0.45 * lit} />
            </mesh>
          </group>
          {/* drive-thru canopy on +x side with columns */}
          <group position={[2.15, 0, 0.2]}>
            <mesh position={[0, 1.42, 0]} castShadow>
              <boxGeometry args={[1.5, 0.14, 2.5]} />
              <meshStandardMaterial color={TRAVERTINE} roughnessMap={grain} roughness={0.84} envMapIntensity={0.5} />
            </mesh>
            <mesh position={[0, 1.3, 1.26]} castShadow>
              <boxGeometry args={[1.5, 0.18, 0.08]} />
              <meshStandardMaterial color={TERRACOTTA} roughness={0.48} metalness={0.08} />
            </mesh>
            {([-1.05, 1.05] as number[]).map((cz) => (
              <mesh key={`col${cz}`} position={[0.62, 0.68, cz]} castShadow>
                <cylinderGeometry args={[0.07, 0.09, 1.36, 14]} />
                <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.35} envMapIntensity={1.2} />
              </mesh>
            ))}
          </group>
        </group>
      </group>
      {/* miniature cars on front lane (carK 0..1 progress) */}
      <group position={[-2.3 + carK * 4.6, 0.41, 1.75]}>
        <MiniCar color="#B8C4CC" />
      </group>
      <group position={[-3.1 + carK * 4.6, 0.41, 1.95]} scale={[0.82, 0.82, 0.82]}>
        <MiniCar color="#8FA3B0" />
      </group>
    </group>
  );
};

export const HeroBurgerTray: FC = () => (
  <group>
    <mesh position={[0, 0.05, 0]} scale={[1, 1, 0.74]} castShadow receiveShadow>
      <cylinderGeometry args={[0.92, 0.76, 0.09, 36]} />
      <meshStandardMaterial color="#C8CFD4" roughness={0.35} metalness={0.55} envMapIntensity={0.9} />
    </mesh>
    <mesh position={[0, 0.1, 0]} scale={[1, 1, 0.74]} rotation={[Math.PI / 2, 0, 0]}>
      <torusGeometry args={[0.88, 0.035, 10, 48]} />
      <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.3} envMapIntensity={1.2} />
    </mesh>
    {/* burger stack */}
    <group position={[-0.28, 0, 0.05]}>
      <mesh position={[0, 0.16, 0]} castShadow>
        <cylinderGeometry args={[0.36, 0.4, 0.13, 24]} />
        <meshStandardMaterial color="#E8B06A" roughness={0.65} />
      </mesh>
      <mesh position={[0, 0.28, 0]} castShadow>
        <cylinderGeometry args={[0.42, 0.42, 0.12, 24]} />
        <meshStandardMaterial color="#4A2E1B" roughness={0.85} />
      </mesh>
      <mesh position={[0, 0.36, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
        <boxGeometry args={[0.8, 0.04, 0.8]} />
        <meshStandardMaterial color="#F2A93B" roughness={0.45} />
      </mesh>
      <mesh position={[0, 0.42, 0]} castShadow>
        <cylinderGeometry args={[0.46, 0.46, 0.05, 24]} />
        <meshStandardMaterial color="#6FA84F" roughness={0.7} />
      </mesh>
      <mesh position={[0, 0.48, 0]} castShadow>
        <cylinderGeometry args={[0.35, 0.35, 0.06, 24]} />
        <meshStandardMaterial color="#C0392B" roughness={0.5} />
      </mesh>
      <mesh position={[0, 0.54, 0]} scale={[1, 0.62, 1]} castShadow>
        <sphereGeometry args={[0.39, 24, 16]} />
        <meshStandardMaterial color="#E8B06A" roughness={0.6} />
      </mesh>
      {([[-0.16, -0.1], [0.1, -0.18], [0.2, 0.08], [-0.05, 0.16], [0.14, 0.2]] as [number, number][]).map(([sx, sz], i) => (
        <mesh key={`ses${i}`} position={[sx, 0.76, sz]}>
          <sphereGeometry args={[0.035, 8, 8]} />
          <meshStandardMaterial color="#FFF3D6" roughness={0.5} />
        </mesh>
      ))}
    </group>
    {/* fry sleeve + fries */}
    <group position={[0.38, 0, -0.08]}>
      <mesh position={[0, 0.3, 0]} castShadow>
        <cylinderGeometry args={[0.17, 0.22, 0.44, 18]} />
        <meshStandardMaterial color={TERRACOTTA} roughness={0.65} />
      </mesh>
      <mesh position={[0, 0.38, 0]}>
        <cylinderGeometry args={[0.185, 0.2, 0.1, 18]} />
        <meshStandardMaterial color="#F2ECE1" roughness={0.6} />
      </mesh>
      {([-0.09, -0.03, 0.03, 0.09] as number[]).map((fx, i) => (
        <mesh key={`fry${i}`} position={[fx, 0.62, (i % 2 === 0 ? -0.04 : 0.05)]} rotation={[0, 0, fx * 2.2]} castShadow>
          <boxGeometry args={[0.055, 0.44, 0.055]} />
          <meshStandardMaterial color="#F5C95C" roughness={0.55} />
        </mesh>
      ))}
    </group>
    {/* cup */}
    <group position={[0.66, 0, 0.22]}>
      <mesh position={[0, 0.3, 0]} castShadow>
        <cylinderGeometry args={[0.14, 0.18, 0.46, 20]} />
        <meshStandardMaterial color="#F2ECE1" roughness={0.5} />
      </mesh>
      <mesh position={[0, 0.34, 0]}>
        <cylinderGeometry args={[0.175, 0.185, 0.12, 20]} />
        <meshStandardMaterial color="#4B7FA3" roughness={0.5} />
      </mesh>
      <mesh position={[0, 0.55, 0]}>
        <cylinderGeometry args={[0.19, 0.19, 0.05, 20]} />
        <meshStandardMaterial color="#D8DEE2" roughness={0.4} />
      </mesh>
      <mesh position={[0.05, 0.72, 0]} rotation={[0, 0, -0.28]}>
        <cylinderGeometry args={[0.028, 0.028, 0.34, 10]} />
        <meshStandardMaterial color={TERRACOTTA} roughness={0.5} />
      </mesh>
    </group>
  </group>
);

export const HeroBrassRentClock: FC<{ localFrame?: number }> = ({ localFrame = 0 }) => {
  const standGeo = useMemo(() => {
    const pts = [
      new THREE.Vector2(0.52, 0), new THREE.Vector2(0.52, 0.1), new THREE.Vector2(0.3, 0.18),
      new THREE.Vector2(0.2, 0.5), new THREE.Vector2(0.3, 0.72), new THREE.Vector2(0.2, 0.95),
      new THREE.Vector2(0.34, 1.1), new THREE.Vector2(0.2, 1.24), new THREE.Vector2(0.001, 1.28),
    ];
    return new THREE.LatheGeometry(pts, 28);
  }, []);
  const secondAngle = -(Math.floor(Math.max(0, localFrame) / 15) / 120) * Math.PI * 2;
  const minuteAngle = -(Math.max(0, localFrame) / 1800) * Math.PI * 2;
  const hourAngle = 2.4 - (Math.max(0, localFrame) / 21600) * Math.PI * 2;
  const pendulum = 0.32 * Math.sin((Math.max(0, localFrame) * Math.PI) / 30);
  return (
    <group>
      <mesh position={[0, 0, 0]} castShadow receiveShadow geometry={standGeo}>
        <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.3} envMapIntensity={1.35} />
      </mesh>
      <group position={[0, 2.05, 0]}>
        <mesh castShadow>
          <torusGeometry args={[1.0, 0.12, 16, 56]} />
          <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.28} envMapIntensity={1.35} emissive="#6E4E14" emissiveIntensity={0.25} />
        </mesh>
        <mesh rotation={[Math.PI / 2, 0, 0]} castShadow>
          <cylinderGeometry args={[0.94, 0.94, 0.1, 48]} />
          <meshStandardMaterial color="#F2ECE1" roughness={0.55} envMapIntensity={0.5} />
        </mesh>
        <mesh position={[0, 0, 0.07]}>
          <torusGeometry args={[0.8, 0.025, 10, 48]} />
          <meshStandardMaterial color="#3A3F47" roughness={0.5} metalness={0.4} />
        </mesh>
        {Array.from({ length: 12 }, (_, i) => {
          const a = (i / 12) * Math.PI * 2;
          return (
            <mesh key={`tick${i}`} position={[Math.sin(a) * 0.82, Math.cos(a) * 0.82, 0.06]} rotation={[0, 0, -a]}>
              <boxGeometry args={[i % 3 === 0 ? 0.07 : 0.045, i % 3 === 0 ? 0.18 : 0.11, 0.02]} />
              <meshStandardMaterial color="#232D3A" roughness={0.5} />
            </mesh>
          );
        })}
        <group position={[0, 0, 0.12]} rotation={[0, 0, hourAngle]}>
          <mesh position={[0, 0.2, 0]} castShadow>
            <boxGeometry args={[0.09, 0.44, 0.03]} />
            <meshStandardMaterial color="#232D3A" roughness={0.4} metalness={0.5} />
          </mesh>
        </group>
        <group position={[0, 0, 0.16]} rotation={[0, 0, minuteAngle]}>
          <mesh position={[0, 0.32, 0]} castShadow>
            <boxGeometry args={[0.06, 0.68, 0.03]} />
            <meshStandardMaterial color="#232D3A" roughness={0.4} metalness={0.5} />
          </mesh>
        </group>
        <group position={[0, 0, 0.2]} rotation={[0, 0, secondAngle]}>
          <mesh position={[0, 0.36, 0]} castShadow>
            <boxGeometry args={[0.03, 0.8, 0.02]} />
            <meshStandardMaterial color={TERRACOTTA} roughness={0.4} />
          </mesh>
        </group>
        <mesh position={[0, 0, 0.22]} rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.09, 0.09, 0.06, 20]} />
          <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.3} envMapIntensity={1.35} />
        </mesh>
        {/* pendulum */}
        <group position={[0, -0.72, 0.34]} rotation={[0, 0, pendulum]}>
          <mesh position={[0, -0.42, 0]} castShadow>
            <cylinderGeometry args={[0.035, 0.035, 0.84, 10]} />
            <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.35} envMapIntensity={1.2} />
          </mesh>
          <mesh position={[0, -0.88, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow>
            <cylinderGeometry args={[0.3, 0.3, 0.09, 32]} />
            <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.28} envMapIntensity={1.35} />
          </mesh>
        </group>
        <group position={[0, -0.72, -0.08]}>
          {([-0.22, 0.22] as number[]).map((rx) => (
            <mesh key={`rod${rx}`} position={[rx, -0.75, -0.02]} castShadow>
              <cylinderGeometry args={[0.025, 0.025, 1.5, 8]} />
              <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.35} envMapIntensity={1.2} />
            </mesh>
          ))}
        </group>
      </group>
    </group>
  );
};

export const HeroNotaryStamp: FC = () => {
  const gripGeo = useMemo(() => {
    const pts = [
      new THREE.Vector2(0.001, 0), new THREE.Vector2(0.3, 0.02), new THREE.Vector2(0.34, 0.14),
      new THREE.Vector2(0.22, 0.3), new THREE.Vector2(0.19, 0.52), new THREE.Vector2(0.27, 0.66),
      new THREE.Vector2(0.3, 0.74), new THREE.Vector2(0.001, 0.78),
    ];
    return new THREE.LatheGeometry(pts, 28);
  }, []);
  return (
    <group>
      <mesh position={[0, 0.04, 0]} castShadow>
        <boxGeometry args={[1.06, 0.08, 1.06]} />
        <meshStandardMaterial color="#8A6520" metalness={0.86} roughness={0.35} envMapIntensity={1.3} />
      </mesh>
      <mesh position={[0, 0.22, 0]} castShadow>
        <boxGeometry args={[0.96, 0.28, 0.96]} />
        <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.3} envMapIntensity={1.35} />
      </mesh>
      <mesh position={[0, 0.45, 0]} castShadow>
        <cylinderGeometry args={[0.36, 0.4, 0.18, 28]} />
        <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.28} envMapIntensity={1.35} />
      </mesh>
      <mesh position={[0, 0.54, 0]} castShadow receiveShadow geometry={gripGeo}>
        <meshStandardMaterial color={WALNUT} roughness={0.58} envMapIntensity={0.6} />
      </mesh>
    </group>
  );
};
