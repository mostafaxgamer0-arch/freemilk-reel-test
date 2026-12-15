import type { FC } from "react";
import { useMemo } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { LabelSprite, makeLabelTexture } from "./label";

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

/**
 * PodiumCompare3D (System v2.4) — Strict Categorical Comparison archetype:
 * beveled podiums with rim-light trim and a SINGLE front-face label plate
 * per podium (never duplicated top+front). Structurally forbids any
 * connecting trend line (no trend API). 9:16-safe: podium X clamped to
 * [-1.55, +1.55] at FOV 35-36 and max height lowered (2.5) so badges never
 * reach the headline zone (<32% height) or crop past frame edges.
 * `revealAtFrame` (absolute) pops labels in only after a paired
 * SplitFlapBoard roll lands — no split-flap spoilers.
 * `deltaLabel` renders a golden delta bracket between the first two
 * podium tops (e.g. "+$4.42B GAP" on the rent-wins beat).
 */
export const PodiumCompare3D: FC<{
  startFrame?: number;
  podiums: { value: number; color: string; label: string }[];
  floorY?: number;
  revealAtFrame?: number;
  deltaLabel?: string;
}> = ({ startFrame = 0, podiums, floorY = -2.2, revealAtFrame, deltaLabel }) => {
  const frame = useCurrentFrame();
  const local = frame - startFrame;
  const grow = interpolate(local, [6, 54], [0, 1], { ...clamp, easing: expo });
  const labelO =
    revealAtFrame === undefined
      ? 1
      : interpolate(frame, [revealAtFrame, revealAtFrame + 7], [0, 1], { ...clamp, easing: expo });
  const n = podiums.length;
  const spacing = n > 1 ? Math.min(2.9, 3.1 / (n - 1)) : 0;
  const maxH = 2.5;
  const posX = (i: number) => Math.max(-1.55, Math.min(1.55, (i - (n - 1) / 2) * spacing));
  const heights = podiums.map((p) => Math.max(0.22, p.value * maxH * grow));
  const labelTexs = useMemo(
    () => podiums.map((p) => makeLabelTexture(p.label, p.color)),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [podiums.map((p) => p.label).join("|")],
  );
  return (
    <group>
      {podiums.map((p, i) => {
        const h = heights[i];
        const x = posX(i);
        return (
          <group key={i} position={[x, floorY, -0.8]}>
            {/* plinth */}
            <mesh position={[0, 0.1, 0]} receiveShadow castShadow>
              <boxGeometry args={[1.85, 0.2, 1.85]} />
              <meshStandardMaterial color="#1B2230" roughness={0.8} envMapIntensity={0.4} />
            </mesh>
            {/* beveled podium body + cap */}
            <mesh position={[0, 0.2 + h / 2, 0]} castShadow receiveShadow>
              <boxGeometry args={[1.45, h, 1.45]} />
              <meshStandardMaterial color={p.color} emissive={p.color} emissiveIntensity={0.5} roughness={0.35} metalness={0.15} envMapIntensity={0.8} />
            </mesh>
            <mesh position={[0, 0.28 + h, 0]} castShadow>
              <boxGeometry args={[1.62, 0.16, 1.62]} />
              <meshStandardMaterial color={p.color} emissive={p.color} emissiveIntensity={0.75} roughness={0.3} envMapIntensity={0.9} />
            </mesh>
            {/* rim-light edge strips (front verticals) */}
            {([-0.74, 0.74] as number[]).map((ex) => (
              <mesh key={ex} position={[ex, 0.2 + h / 2, 0.74]}>
                <boxGeometry args={[0.07, h, 0.05]} />
                <meshBasicMaterial color={p.color} />
              </mesh>
            ))}
            {/* SINGLE front-face label plate (pops in at revealAtFrame) —
                a plane bonded to the podium face: no billboard edge clipping */}
            <mesh position={[0, 0.2 + h * 0.55, 0.74]}>
              <planeGeometry args={[1.3, 0.33]} />
              <meshBasicMaterial map={labelTexs[i]} transparent opacity={labelO} />
            </mesh>
          </group>
        );
      })}
      {/* golden delta bracket between the first two podium tops */}
      {deltaLabel && n >= 2 ? (
        (() => {
          const x0 = posX(0);
          const x1 = posX(1);
          // bracket sits at the SHORTER podium's top (the gap level), well
          // clear of the headline/motif-bar zone
          const topY = floorY + 0.36 + heights[1] + 0.3;
          const bracketO = labelO;
          return (
            <group>
              <mesh position={[(x0 + x1) / 2, topY, -0.8]}>
                <boxGeometry args={[Math.abs(x1 - x0), 0.09, 0.09]} />
                <meshBasicMaterial color="#FFC72C" transparent opacity={bracketO} />
              </mesh>
              {[x0, x1].map((x) => (
                <mesh key={x} position={[x, topY - 0.16, -0.8]}>
                  <boxGeometry args={[0.09, 0.34, 0.09]} />
                  <meshBasicMaterial color="#FFC72C" transparent opacity={bracketO} />
                </mesh>
              ))}
              <LabelSprite text={deltaLabel} color="#FFC72C" position={[(x0 + x1) / 2, topY - 0.52, 0.35]} scale={[1.5, 0.38]} opacity={bracketO} />
            </group>
          );
        })()
      ) : null}
    </group>
  );
};
