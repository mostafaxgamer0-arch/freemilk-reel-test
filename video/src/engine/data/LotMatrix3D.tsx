import type { FC } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { hash, seg } from "../math";
import { LabelSprite } from "./label";

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

/**
 * LotMatrix3D (System v2.3) — Proportions & Ownership Shares archetype:
 * a 3D architectural 10x10 grid of beveled lot tiles on a dark plinth.
 * `landPct` tiles glow gold (owned land parcels); `buildingsPct` tiles grow
 * raised brass building blocks with pyramid roofs (owned buildings) —
 * exact percentages read at a glance, with labeled counter chips.
 * Deterministic: illumination/extrusion stagger from hash(i) + frame.
 */
export const LotMatrix3D: FC<{
  startFrame?: number;
  landPct?: number;
  buildingsPct?: number;
  floorY?: number;
  landLabel?: string;
  buildingsLabel?: string;
}> = ({
  startFrame = 0,
  landPct = 56,
  buildingsPct = 80,
  floorY = -2.2,
  landLabel = "56% LAND",
  buildingsLabel = "80% BUILDINGS",
}) => {
  const frame = useCurrentFrame() - startFrame;
  const pitch = 0.56;
  const tiles = Array.from({ length: 100 }, (_, i) => {
    const r = Math.floor(i / 10);
    const c = i % 10;
    const rank = hash(i + 1);
    const landK = interpolate(frame, [6 + rank * 42, 20 + rank * 42], [0, 1], { ...clamp, easing: expo });
    const buildK = i < buildingsPct ? seg(frame, 12 + rank * 48, 30 + rank * 48) : 0;
    return { i, r, c, landK, buildK, isLand: i < landPct, hasBuilding: i < buildingsPct };
  });
  return (
    <group>
      {/* dark architectural plinth */}
      <mesh position={[0, floorY + 0.09, -0.3]} receiveShadow castShadow>
        <boxGeometry args={[6.3, 0.18, 6.3]} />
        <meshStandardMaterial color="#141A26" roughness={0.85} envMapIntensity={0.35} />
      </mesh>
      {tiles.map((t) => {
        const x = (t.c - 4.5) * pitch;
        const z = (t.r - 4.5) * pitch - 0.3;
        const h = 0.1 + 0.16 * t.landK;
        const bh = 0.5 * t.buildK;
        return (
          <group key={t.i} position={[x, floorY + 0.18, z]}>
            <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[0.46, h, 0.46]} />
              {t.isLand ? (
                <meshStandardMaterial color="#E8B93B" emissive="#E8B93B" emissiveIntensity={0.38 * t.landK} roughness={0.55} envMapIntensity={0.7} />
              ) : (
                <meshStandardMaterial color="#2A3342" roughness={0.9} envMapIntensity={0.3} />
              )}
            </mesh>
            {t.hasBuilding && bh > 0.02 ? (
              <group position={[0, h, 0]}>
                <mesh position={[0, bh / 2, 0]} castShadow>
                  <boxGeometry args={[0.34, bh, 0.34]} />
                  <meshStandardMaterial color="#C9A227" metalness={0.75} roughness={0.38} envMapIntensity={1.05} />
                </mesh>
                <mesh position={[0, bh + 0.13, 0]} rotation={[0, Math.PI / 4, 0]} castShadow>
                  <coneGeometry args={[0.3, 0.26, 4]} />
                  <meshStandardMaterial color="#3A3F47" roughness={0.8} envMapIntensity={0.4} />
                </mesh>
              </group>
            ) : null}
          </group>
        );
      })}
      <LabelSprite text={landLabel} color="#FFC72C" position={[-1.3, floorY + 1.55, 1.35]} scale={[1.7, 0.44]} />
      <LabelSprite text={buildingsLabel} color="#C9A227" position={[1.3, floorY + 1.55, 1.35]} scale={[1.95, 0.44]} />
    </group>
  );
};
