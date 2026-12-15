import type { FC } from "react";
import { useMemo } from "react";
import { useCurrentFrame } from "remotion";
import { useThree } from "@react-three/fiber";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

/**
 * StudioStage (System v2.2) — bright architectural cyclorama for physical
 * maquette beats. `variant="white"` (default) is a crisp warm-white studio:
 * #F3F1EB seamless + matching fog, hemisphere sky/ground fill, soft 3-point
 * key/fill/rim, shadow-receiving floor with a dashed architectural grid.
 * Double-ACES is prevented by forcing NoToneMapping + sRGB output here
 * (R3F's default ACES stack must never grade twice / go muddy).
 * 100% useCurrentFrame()-driven; no useFrame/Math.random/Date.now.
 * `tone` is the legacy alias for `variant` (back-compat).
 */

export const NoToneMappingGrade: FC = () => {
  const gl = useThree((s) => s.gl);
  useMemo(() => {
    gl.toneMapping = THREE.NoToneMapping;
    gl.outputColorSpace = THREE.SRGBColorSpace;
  }, [gl]);
  return null;
};

/**
 * EnvRoom (System v2.3) — offline PBR reflections: Three's built-in
 * RoomEnvironment baked through PMREMGenerator into `scene.environment`
 * (zero HDRI downloads). Applied during render (pure function of mount
 * inputs) so stills capture it reliably. Per-material `envMapIntensity`
 * lives in looks.ts FAM families.
 */
export const EnvRoom: FC = () => {
  const gl = useThree((s) => s.gl);
  const scene = useThree((s) => s.scene);
  useMemo(() => {
    const pmrem = new THREE.PMREMGenerator(gl);
    const tex = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = tex;
    // Global IBL trim so the bright cyclorama does not clip to paper white
    // (per-material envMapIntensity in looks.ts does the rest of the shaping).
    (scene as THREE.Scene & { environmentIntensity?: number }).environmentIntensity = 0.42;
    return tex;
  }, [gl, scene]);
  return null;
};

const makeRadialFadeTexture = (edgeColor: string): THREE.CanvasTexture => {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 512;
  const g = c.getContext("2d")!;
  const grad = g.createRadialGradient(256, 256, 90, 256, 256, 256);
  grad.addColorStop(0, "rgba(0,0,0,0)");
  grad.addColorStop(0.55, "rgba(0,0,0,0)");
  grad.addColorStop(1, edgeColor);
  g.fillStyle = grad;
  g.fillRect(0, 0, 512, 512);
  const tex = new THREE.CanvasTexture(c);
  tex.colorSpace = THREE.SRGBColorSpace;
  return tex;
};

const makeContactShadowTexture = (): THREE.CanvasTexture => {
  const c = document.createElement("canvas");
  c.width = 256;
  c.height = 256;
  const g = c.getContext("2d")!;
  const grad = g.createRadialGradient(128, 128, 10, 128, 128, 128);
  grad.addColorStop(0, "rgba(20,18,12,0.42)");
  grad.addColorStop(0.6, "rgba(20,18,12,0.22)");
  grad.addColorStop(1, "rgba(20,18,12,0)");
  g.fillStyle = grad;
  g.fillRect(0, 0, 256, 256);
  return new THREE.CanvasTexture(c);
};

/**
 * GroundedShadow (System v2.3) — soft radial contact shadow anchoring a hero
 * plinth/prop to the floor. Place at floor level under the hero group.
 */
export const GroundedShadow: FC<{
  size?: [number, number];
  position?: [number, number, number];
  opacity?: number;
}> = ({ size = [5.6, 4.8], position = [0, 0, 0], opacity = 1 }) => {
  const tex = useMemo(makeContactShadowTexture, []);
  return (
    <mesh position={position} rotation={[-Math.PI / 2, 0, 0]} renderOrder={2}>
      <planeGeometry args={size} />
      <meshBasicMaterial map={tex} transparent opacity={opacity} depthWrite={false} />
    </mesh>
  );
};

const makeGridTexture = (line: string, bg: string): THREE.CanvasTexture => {
  const c = document.createElement("canvas");
  c.width = 512;
  c.height = 512;
  const g = c.getContext("2d")!;
  g.fillStyle = bg;
  g.fillRect(0, 0, 512, 512);
  g.strokeStyle = line;
  g.lineWidth = 3;
  g.setLineDash([18, 12]);
  for (let i = 0; i <= 512; i += 64) {
    g.beginPath(); g.moveTo(i, 0); g.lineTo(i, 512); g.stroke();
    g.beginPath(); g.moveTo(0, i); g.lineTo(512, i); g.stroke();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(6, 6);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.anisotropy = 4;
  return tex;
};

export const StudioStage: FC<{
  variant?: "white" | "dark" | "sunset";
  tone?: "white" | "dark" | "sunset";
  gridColor?: string;
  floorY?: number;
}> = ({ variant, tone, gridColor, floorY = -2.2 }) => {
  const frame = useCurrentFrame();
  void frame; // deterministic: stage geometry is static; motion lives in heroes
  const mode = variant ?? tone ?? "white";
  const isWhite = mode === "white";
  const bg = mode === "white" ? "#F3F1EB" : mode === "sunset" ? "#2A1E2E" : "#0B0E1A";
  const floorColor = isWhite ? "#F7F5F0" : mode === "sunset" ? "#241826" : "#141A2C";
  const wallColor = isWhite ? "#F3F1EB" : mode === "sunset" ? "#2A1E2E" : "#0D1220";
  const gridTex = useMemo(
    () => (isWhite ? makeGridTexture(gridColor ?? "#B9B2A2", "#F7F5F0") : null),
    [isWhite, gridColor],
  );
  const fadeTex = useMemo(
    () => (isWhite ? makeRadialFadeTexture("#F3F1EB") : null),
    [isWhite],
  );
  return (
    <group>
      <NoToneMappingGrade />
      <EnvRoom />
      <color attach="background" args={[bg]} />
      <fog attach="fog" args={[bg, 16, 38]} />
      {/* shadow-receiving floor (dashed architectural grid texture on white) */}
      <mesh position={[0, floorY, 0]} rotation={[-Math.PI / 2, 0, 0]} receiveShadow>
        <planeGeometry args={[40, 40]} />
        {isWhite && gridTex ? (
          <meshStandardMaterial map={gridTex} color="#FFFFFF" roughness={0.95} metalness={0} envMapIntensity={0.4} />
        ) : (
          <meshStandardMaterial color={floorColor} roughness={0.95} metalness={0} envMapIntensity={0.35} />
        )}
      </mesh>
      {/* citation-safe radial fade: grid dissolves toward edges/lower safe zone
          so dashes never collide with the bottom source citation */}
      {isWhite && fadeTex ? (
        <mesh position={[0, floorY + 0.015, 2.5]} rotation={[-Math.PI / 2, 0, 0]} renderOrder={1}>
          <planeGeometry args={[30, 30]} />
          <meshBasicMaterial map={fadeTex} transparent depthWrite={false} opacity={0.92} />
        </mesh>
      ) : null}
      {/* curved-feel back wall (cyclorama sweep approximation) */}
      <mesh position={[0, floorY + 8, -9]} rotation={[0.3, 0, 0]} receiveShadow>
        <planeGeometry args={[40, 18]} />
        <meshStandardMaterial color={wallColor} roughness={1} metalness={0} />
      </mesh>
      {/* non-white variants keep the legacy line grid */}
      {!isWhite &&
        Array.from({ length: 13 }).map((_, i) => (
          <mesh key={`gx${i}`} position={[-9 + i * 1.5, floorY + 0.01, 0]} rotation={[-Math.PI / 2, 0, 0]}>
            <planeGeometry args={[0.035, 24]} />
            <meshBasicMaterial color={gridColor ?? "rgba(55,214,194,0.35)"} transparent opacity={0.5} />
          </mesh>
        ))}
      {!isWhite &&
        Array.from({ length: 13 }).map((_, i) => (
          <mesh key={`gz${i}`} position={[0, floorY + 0.01, -9 + i * 1.5]} rotation={[-Math.PI / 2, 0, Math.PI / 2]}>
            <planeGeometry args={[0.035, 24]} />
            <meshBasicMaterial color={gridColor ?? "rgba(55,214,194,0.35)"} transparent opacity={0.5} />
          </mesh>
        ))}
      {/* 3-point studio lighting: hemisphere fill + key/fill/rim */}
      <hemisphereLight args={[isWhite ? "#FFFFFF" : "#8FA3C7", isWhite ? "#D8D2C4" : "#1A2030", isWhite ? 0.55 : 0.5]} />
      <ambientLight intensity={isWhite ? 0.16 : 0.3} />
      <directionalLight
        position={[6, 10, 6]}
        intensity={isWhite ? 1.8 : 1.8}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-camera-left={-7}
        shadow-camera-right={7}
        shadow-camera-top={7}
        shadow-camera-bottom={-7}
        shadow-bias={-0.0002}
        shadow-normalBias={0.03}
      />
      <directionalLight position={[-7, 4, 3]} intensity={isWhite ? 0.55 : 0.7} color={isWhite ? "#DFE8FF" : "#37D6C2"} />
      <directionalLight position={[0, 6, -8]} intensity={isWhite ? 0.8 : 0.5} color={isWhite ? "#FFE9C4" : "#FFC72C"} />
    </group>
  );
};
