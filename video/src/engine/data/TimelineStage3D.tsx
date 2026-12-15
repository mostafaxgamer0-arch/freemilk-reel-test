import type { FC } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { LabelSprite } from "./label";

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

/**
 * TimelineStage3D (System v2.3) — Strict Chronological Series archetype:
 * a multi-year 3D ribbon/curve for true temporal arcs (2019 -> 2020 dip ->
 * recovery). AUTOMATIC VERTICAL CLEARANCE GUARD: label baselines are
 * forward-clamped so successive labels keep >=0.55 units of vertical
 * separation (markers can never overlap labels), then top-clamped inside
 * the frame. Use ONLY for genuine time series — never for categories.
 */
export const TimelineStage3D: FC<{
  startFrame?: number;
  points: { label: string; value: number; color?: string }[];
  accent?: string;
  floorY?: number;
}> = ({ startFrame = 0, points, accent = "#37D6C2", floorY = -2.2 }) => {
  const frame = useCurrentFrame() - startFrame;
  const n = points.length;
  const spacing = n > 1 ? Math.min(1.45, 3.8 / Math.max(1, n - 1)) : 0;
  const grown = points.map((p, i) => {
    const k = interpolate(frame, [8 + i * 13, 34 + i * 13], [0, 1], { ...clamp, easing: expo });
    return {
      // v2.4: horizontal safe padding on end nodes (never past the frame)
      x: Math.max(-1.85, Math.min(1.85, (i - (n - 1) / 2) * spacing)),
      y: floorY + 0.55 + p.value * 2.5 * k,
      nodeY: floorY + 0.55 + p.value * 2.5,
      label: p.label,
      color: p.color ?? accent,
    };
  });
  // clearance guard (on final node heights): forward pass min gap, then top clamp
  const labelYs: number[] = [];
  grown.forEach((g, i) => {
    const want = g.nodeY + 0.95; // v2.3b: extra clearance so labels never crowd node dots
    const prev = i > 0 ? (labelYs[i - 1] as number) + 0.55 : -Infinity;
    labelYs.push(Math.max(want, prev));
  });
  for (let i = labelYs.length - 1; i >= 0; i--) {
    const ceil = i === labelYs.length - 1 ? floorY + 3.15 : labelYs[i + 1] - 0.55;
    labelYs[i] = Math.min(labelYs[i], ceil);
  }
  return (
    <group>
      {/* floor ribbon */}
      <mesh position={[0, floorY + 0.06, 0.9]} receiveShadow>
        <boxGeometry args={[Math.max(2, (n - 1) * spacing + 0.8), 0.08, 0.5]} />
        <meshStandardMaterial color="#1B2230" roughness={0.85} envMapIntensity={0.35} />
      </mesh>
      {/* rising segments */}
      {grown.slice(1).map((g, i) => {
        const a = grown[i];
        const len = Math.hypot(g.x - a.x, g.y - a.y);
        const ang = Math.atan2(g.y - a.y, g.x - a.x);
        return (
          <mesh key={`seg${i}`} position={[(a.x + g.x) / 2, (a.y + g.y) / 2, 0.9]} rotation={[0, 0, ang]} castShadow>
            <boxGeometry args={[len, 0.13, 0.13]} />
            <meshStandardMaterial color={accent} emissive={accent} emissiveIntensity={0.55} roughness={0.35} envMapIntensity={0.7} />
          </mesh>
        );
      })}
      {grown.map((g, i) => (
        <group key={i}>
          <mesh position={[g.x, g.y, 0.9]} castShadow>
            <sphereGeometry args={[0.17, 18, 18]} />
            <meshBasicMaterial color="#FFFFFF" />
          </mesh>
          {/* drop stem to the ribbon floor */}
          <mesh position={[g.x, (g.y + floorY) / 2 + 0.05, 0.9]}>
            <boxGeometry args={[0.05, Math.max(0.1, g.y - floorY), 0.05]} />
            <meshBasicMaterial color={g.color} transparent opacity={0.55} />
          </mesh>
          <LabelSprite text={g.label} color={g.color} position={[Math.max(-1.25, Math.min(1.25, g.x)), labelYs[i], 0.9]} scale={[1.3, 0.34]} />
        </group>
      ))}
    </group>
  );
};
