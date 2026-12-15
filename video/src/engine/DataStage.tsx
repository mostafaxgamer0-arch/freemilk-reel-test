import type { FC } from "react";
import { useMemo } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import * as THREE from "three";
import { EnvRoom, NoToneMappingGrade } from "./StudioStage";

/**
 * DataStage (System v2.2) — high-contrast dark slate editorial stage that is
 * unmistakably distinct from the bright StudioStage cyclorama:
 * #0F1420 ground, glowing 3D comparison columns with canvas-texture numeric
 * labels, subtle floor grid, neon trend line + milestone markers.
 * Deterministic: everything derives from useCurrentFrame().
 */

const makeLabelTexture = (text: string, color: string): THREE.CanvasTexture => {
  const c = document.createElement("canvas");
  c.width = 640;
  c.height = 160;
  const g = c.getContext("2d")!;
  g.clearRect(0, 0, 640, 160);
  g.fillStyle = "rgba(10,14,24,0.72)";
  g.beginPath();
  g.roundRect(6, 6, 628, 148, 22);
  g.fill();
  g.strokeStyle = color;
  g.lineWidth = 5;
  g.stroke();
  g.fillStyle = "#FFFFFF";
  g.font = "800 58px Inter, Arial, sans-serif";
  g.textAlign = "center";
  g.textBaseline = "middle";
  g.fillText(text, 320, 82);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
};

export const DataStage: FC<{
  columns?: { value: number; color: string; label?: string }[];
  labels?: string[];
  trend?: number[]; // normalized 0..1 points
  trendLabel?: string;
  accent?: string;
  floorY?: number;
  /** Shot start frame (absolute) so grow/trend animations are per-beat local. */
  startFrame?: number;
}> = ({
  columns = [
    { value: 0.85, color: "#FFC72C" },
    { value: 0.5, color: "#37D6C2" },
  ],
  labels,
  trend = [0.2, 0.45, 0.38, 0.8, 1.0],
  trendLabel,
  accent = "#37D6C2",
  floorY = -2.2,
  startFrame = 0,
}) => {
  const frame = useCurrentFrame() - startFrame;
  const grow = interpolate(frame, [6, 54], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.exp),
  });
  const trendProg = interpolate(frame, [18, 90], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.exp),
  });
  const maxH = 2.9;
  const linePts = trend.map((v, i) => {
    const x = -3.4 + (i / Math.max(1, trend.length - 1)) * 6.8;
    const y = floorY + 0.6 + v * maxH * trendProg;
    return [x, y, 0.9] as const;
  });
  const labelMemos = useMemo(
    () =>
      columns.map((c, i) => {
        const text = c.label ?? labels?.[i] ?? "";
        return text ? makeLabelTexture(text, c.color) : null;
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [columns.map((c) => c.label).join("|"), (labels ?? []).join("|")],
  );
  const trendTex = useMemo(
    () => (trendLabel ? makeLabelTexture(trendLabel, accent) : null),
    [trendLabel, accent],
  );
  return (
    <group>
      <NoToneMappingGrade />
      <EnvRoom />
      <color attach="background" args={["#0F1420"]} />
      <fog attach="fog" args={["#0F1420", 14, 34]} />
      {/* subtle floor grid, clearly darker/cooler than StudioStage */}
      {Array.from({ length: 13 }).map((_, i) => (
        <mesh key={`dx${i}`} position={[-9 + i * 1.5, floorY + 0.01, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <planeGeometry args={[0.04, 20]} />
          <meshBasicMaterial color={accent} transparent opacity={0.32} />
        </mesh>
      ))}
      {Array.from({ length: 13 }).map((_, i) => (
        <mesh key={`dz${i}`} position={[0, floorY + 0.01, -7.5 + i * 1.5]} rotation={[-Math.PI / 2, 0, Math.PI / 2]}>
          <planeGeometry args={[0.04, 20]} />
          <meshBasicMaterial color={accent} transparent opacity={0.32} />
        </mesh>
      ))}
      {/* glowing comparison columns + numeric labels */}
      {columns.map((c, i) => {
        const h = Math.max(0.05, c.value * maxH * grow);
        // 9:16-safe spacing: labels must stay inside the ~4.4-unit visible width
        const x = -1.35 + i * 2.7;
        const tex = labelMemos[i];
        return (
          <group key={i}>
            <mesh position={[x, floorY + h / 2, -1.4]} castShadow receiveShadow>
              <boxGeometry args={[1.3, h, 1.3]} />
              <meshStandardMaterial
                color={c.color}
                emissive={c.color}
                emissiveIntensity={0.65}
                roughness={0.32}
                metalness={0.12}
              />
            </mesh>
            <mesh position={[x, floorY + h + 0.08, -1.4]}>
              <boxGeometry args={[1.48, 0.14, 1.48]} />
              <meshBasicMaterial color={c.color} />
            </mesh>
            {tex ? (
              <sprite position={[x, floorY + h + 0.5, -1.4]} scale={[2.1, 0.52, 1]}>
                <spriteMaterial map={tex} transparent depthWrite={false} />
              </sprite>
            ) : null}
          </group>
        );
      })}
      {/* neon trend line + milestone markers */}
      {linePts.slice(1).map((p, i) => {
        const a = linePts[i];
        const len = Math.hypot(p[0] - a[0], p[1] - a[1]);
        const ang = Math.atan2(p[1] - a[1], p[0] - a[0]);
        return (
          <mesh key={`seg${i}`} position={[(a[0] + p[0]) / 2, (a[1] + p[1]) / 2, p[2]]} rotation={[0, 0, ang]}>
            <boxGeometry args={[len, 0.09, 0.09]} />
            <meshBasicMaterial color={accent} />
          </mesh>
        );
      })}
      {linePts.map((p, i) => (
        <mesh key={`mk${i}`} position={p}>
          <sphereGeometry args={[0.17, 18, 18]} />
          <meshBasicMaterial color="#FFFFFF" />
        </mesh>
      ))}
      {trendTex ? (
        <sprite
          position={[
            Math.min(linePts[linePts.length - 1][0] - 1.2, 1.1),
            Math.min(linePts[linePts.length - 1][1] + 0.5, floorY + 3.3),
            0.9,
          ]}
          scale={[2.1, 0.52, 1]}
        >
          <spriteMaterial map={trendTex} transparent depthWrite={false} />
        </sprite>
      ) : null}
      <hemisphereLight args={["#3A4A6B", "#0B0F18", 0.7]} />
      <ambientLight intensity={0.35} />
      <directionalLight position={[5, 9, 7]} intensity={1.7} castShadow />
      <pointLight position={[0, 3, 6]} intensity={14} distance={26} color={accent} />
    </group>
  );
};
