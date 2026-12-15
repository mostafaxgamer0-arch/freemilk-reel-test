import type { FC } from "react";
import { useMemo } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import {
  BEATS,
  DURATION_IN_FRAMES,
  HOOK_WORDS,
  findWordFrame,
  type BeatDef,
} from "./beats";
import { HeroBurgerTray, HeroBrassRentClock, HeroCornerDiner, HeroNotaryStamp, HeroSlot, MiniCar } from "./Heroes";
import {
  CameraRig,
  DataStage,
  FilmGrain,
  FilingHighlightCard,
  KineticWords,
  LotMatrix3D,
  PodiumCompare3D,
  PunchSuper,
  RunningMotifBar,
  SourceCitation,
  SplitFlapBoard,
  StudioStage,
  TimelineStage3D,
  Vignette,
  backOut,
  easeOut,
  hash,
  makeLabelTexture,
  seg,
  type DebugView,
  type MotifState,
} from "../../../engine";

export { DURATION_IN_FRAMES };

const FLOOR = -2.2;
const BRASS = "#C99A3B";
const INK_DARK = "#161B22";
const INK_LIGHT = "#F2ECE1";
const MOTIF_STATES: MotifState[] = [
  { id: "traffic", label: "01 TRAFFIC" },
  { id: "franchised", label: "02 FRANCHISED" },
  { id: "minimum", label: "03 MINIMUM DUE" },
  { id: "lock", label: "04 20-YR LOCK" },
];
const clamp01 = (x: number) => Math.min(1, Math.max(0, x));
const FONT = "'Inter', 'Segoe UI', system-ui, sans-serif";

const beatAt = (frame: number): BeatDef => {
  for (const b of BEATS) if (frame >= b.startFrame && frame < b.endFrame) return b;
  return BEATS[BEATS.length - 1];
};
const isLightStage = (stage: string) => stage === "studio" || stage === "studio_macro";
const headlineSize = (text: string) => (text.length > 20 ? 54 : text.length > 13 ? 68 : 88);

/* ---------------- 3D beat scenes ---------------- */

const RainStreaks: FC<{ local: number }> = ({ local }) => {
  const items = useMemo(
    () =>
      Array.from({ length: 42 }, (_, i) => ({
        x: -4.5 + hash(i + 3) * 9,
        z: -2.5 + hash(i + 31) * 5.5,
        off: hash(i + 57) * 6,
        len: 0.35 + hash(i + 91) * 0.4,
      })),
    [],
  );
  return (
    <group>
      {items.map((r, i) => {
        const y = FLOOR + 0.4 + (((r.off - local * 0.11) % 6) + 6) % 6;
        return (
          <mesh key={i} position={[r.x, y, r.z]}>
            <boxGeometry args={[0.022, r.len, 0.022]} />
            <meshBasicMaterial color="#9FC3DE" transparent opacity={0.5} />
          </mesh>
        );
      })}
    </group>
  );
};

const Beat3D: FC<{ beat: BeatDef; frame: number; useGlb: boolean }> = ({ beat, frame, useGlb }) => {
  const local = frame - beat.startFrame;
  const dur = Math.max(1, beat.endFrame - beat.startFrame);
  const p = clamp01(local / dur);
  switch (beat.id) {
    case "B01": {
      const carK = easeOut(seg(local, 0, 82));
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="iso" fov={40} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 0]}>
            <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_corner_diner.glb" targetSize={3.6}>
              <HeroCornerDiner carK={carK} />
            </HeroSlot>
          </group>
        </>
      );
    }
    case "B02": {
      const slideK = easeOut(seg(local, 0, 42));
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="push" fov={40} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 0]}>
            <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_corner_diner.glb" targetSize={3.6}>
              <HeroCornerDiner carK={1} />
            </HeroSlot>
            {/* payment meter sliding from foundation front, coins seat on meter top */}
            <group position={[-0.9 + slideK * 1.9, 0.52, 1.55 + slideK * 0.55]}>
              <mesh position={[0, 0.25, 0]} castShadow receiveShadow>
                <boxGeometry args={[1.7, 0.5, 0.75]} />
                <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.32} envMapIntensity={1.35} />
              </mesh>
              <mesh position={[0, 0.52, 0]}>
                <boxGeometry args={[1.78, 0.06, 0.82]} />
                <meshStandardMaterial color="#8A6520" metalness={0.86} roughness={0.35} envMapIntensity={1.3} />
              </mesh>
              {([-0.5, 0, 0.5] as number[]).map((cx, i) => {
                const k = backOut(seg(local, 26 + i * 13, 46 + i * 13));
                const y = 0.58 + (1 - clamp01(k)) * 1.15;
                return (
                  <group key={i} position={[cx, y, 0]} rotation={[0, local * 0.05 + i, 0]}>
                    <mesh castShadow>
                      <cylinderGeometry args={[0.24, 0.24, 0.07, 28]} />
                      <meshStandardMaterial color="#E3B655" metalness={0.9} roughness={0.25} envMapIntensity={1.4} />
                    </mesh>
                  </group>
                );
              })}
            </group>
          </group>
        </>
      );
    }
    case "B03": {
      const becauseFrame = findWordFrame("because", beat.startSec, beat.endSec);
      const invK = easeOut(seg(frame, becauseFrame, becauseFrame + 26));
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="push" fov={38} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 1.6]}>
            <mesh position={[0, 1.0, -0.4]} receiveShadow castShadow>
              <boxGeometry args={[7.5, 0.4, 3.4]} />
              <meshStandardMaterial color="#E9DFC9" roughness={0.84} envMapIntensity={0.5} />
            </mesh>
            <mesh position={[0, 0.55, -0.4]} receiveShadow>
              <boxGeometry args={[7.5, 0.5, 3.4]} />
              <meshStandardMaterial color="#D8C9A6" roughness={0.88} />
            </mesh>
            {([-0.9, 0, 0.9] as number[]).map((iz, i) => (
              <mesh
                key={`inv${iz}`}
                position={[-1.6 + i * 1.7, 1.2 + invK * 0.85, iz - 0.9]}
                rotation={[-0.28 * invK, 0, (i - 1) * 0.07]}
                castShadow
              >
                <boxGeometry args={[1.15, 0.8, 0.04]} />
                <meshStandardMaterial color="#F7F1DF" roughness={0.7} emissive="#FFF3D6" emissiveIntensity={0.12 * invK} />
              </mesh>
            ))}
            {([0, 1, 2] as number[]).map((i) => {
              const gx = easeOut(seg(local, i * 16, dur - 8)) * 4.6 - 2.6;
              return (
                <group key={`tray${i}`} position={[gx, 1.2, -0.55 + i * 0.62]} scale={[1.55, 1.55, 1.55]}>
                  <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_burger_tray.glb" targetSize={1.3}>
                    <HeroBurgerTray />
                  </HeroSlot>
                </group>
              );
            })}
          </group>
        </>
      );
    }
    case "B04": {
      const menuTex = useMemo(() => makeLabelTexture("MENU", "#4B7FA3"), []);
      return (
        <>
          <StudioStage variant="dark" gridColor="#4B7FA3" />
          <CameraRig move="orbit" fov={40} startFrame={beat.startFrame} durationFrames={dur} />
          <mesh position={[0, FLOOR + 0.03, 0.4]} receiveShadow>
            <boxGeometry args={[11, 0.05, 8]} />
            <meshStandardMaterial color="#1C2632" roughness={0.18} metalness={0.12} envMapIntensity={1.2} />
          </mesh>
          <group position={[-0.7, FLOOR, -0.5]} scale={[0.92, 0.92, 0.92]}>
            <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_corner_diner.glb" targetSize={3.6}>
              <HeroCornerDiner carK={0} lit={0.75} />
            </HeroSlot>
          </group>
          <group position={[2.5, FLOOR, 1.4]}>
            <mesh position={[0, 0.65, 0]} castShadow>
              <cylinderGeometry args={[0.07, 0.1, 1.3, 12]} />
              <meshStandardMaterial color="#3A4656" roughness={0.4} metalness={0.6} />
            </mesh>
            <mesh position={[0, 1.5, 0]} castShadow>
              <boxGeometry args={[0.85, 0.6, 0.12]} />
              <meshStandardMaterial color="#FFCE7A" emissive="#FFCE7A" emissiveIntensity={0.9} roughness={0.4} />
            </mesh>
            <mesh position={[0, 1.5, 0.07]}>
              <planeGeometry args={[0.75, 0.48]} />
              <meshBasicMaterial map={menuTex} transparent />
            </mesh>
          </group>
          <RainStreaks local={frame} />
        </>
      );
    }
    case "B05": {
      const clocksFrame = findWordFrame("clocks", beat.startSec, beat.endSec);
      const dropK = seg(frame, clocksFrame, clocksFrame + 12);
      const warmK = easeOut(seg(frame, clocksFrame, clocksFrame + 24));
      return (
        <>
          <StudioStage variant="dark" gridColor="#4B7FA3" />
          <CameraRig move="push" fov={38} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 0.8]}>
            <mesh position={[0, 1.7, -1.2]} receiveShadow castShadow>
              <boxGeometry args={[5.6, 3.4, 0.5]} />
              <meshStandardMaterial color="#33404F" roughness={0.72} envMapIntensity={0.5} />
            </mesh>
            {([-1.5, 0, 1.5] as number[]).map((wx) => (
              <group key={`ww${wx}`} position={[wx, 2.0, -0.92]}>
                <mesh>
                  <boxGeometry args={[1.15, 1.5, 0.1]} />
                  <meshStandardMaterial color="#1C2632" roughness={0.35} metalness={0.3} />
                </mesh>
                <mesh position={[0, 0, 0.06]}>
                  <planeGeometry args={[0.95, 1.28]} />
                  <meshStandardMaterial color="#FFCE7A" emissive="#FFCE7A" emissiveIntensity={0.35 + 0.75 * warmK} roughness={0.4} />
                </mesh>
              </group>
            ))}
            <mesh position={[0, 0.95, -0.7]} castShadow>
              <boxGeometry args={[4.6, 0.85, 0.7]} />
              <meshStandardMaterial color="#5A4632" roughness={0.7} />
            </mesh>
            {/* brass punch slot + card dropping onto slotTopY */}
            <group position={[2.05, 1.55, -0.8]}>
              <mesh castShadow>
                <boxGeometry args={[0.72, 0.95, 0.12]} />
                <meshStandardMaterial color="#8A6520" metalness={0.86} roughness={0.32} envMapIntensity={1.3} />
              </mesh>
              <mesh position={[0, 0.28, 0.07]}>
                <boxGeometry args={[0.38, 0.08, 0.05]} />
                <meshStandardMaterial color="#14181E" roughness={0.6} />
              </mesh>
              <mesh position={[0, 0.28 + (1 - dropK * dropK) * 0.85, 0.1]} rotation={[0, 0, (1 - dropK) * 0.18]} castShadow>
                <boxGeometry args={[0.32, 0.52, 0.03]} />
                <meshStandardMaterial color="#F2ECE1" roughness={0.6} emissive="#FFCE7A" emissiveIntensity={0.15 * warmK} />
              </mesh>
            </group>
            <pointLight position={[0, 2.1, 0.6]} intensity={6 + 16 * warmK} distance={12} color="#FFCE7A" />
          </group>
          <RainStreaks local={frame} />
        </>
      );
    }
    case "B06": {
      return (
        <>
          <DataStage columns={[]} trend={[]} accent={BRASS} floorY={FLOOR} startFrame={beat.startFrame} />
          <CameraRig move="push" fov={38} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, -0.6]}>
            {/* wireframe diner outline behind clock */}
            <group position={[0, 1.5, -1.7]} scale={[1.5, 1.5, 1.5]}>
              <mesh position={[0, 0, 0]}>
                <boxGeometry args={[3.4, 0.06, 0.06]} />
                <meshBasicMaterial color="#4B7FA3" transparent opacity={0.75} />
              </mesh>
              <mesh position={[-1.7, -0.8, 0]}>
                <boxGeometry args={[0.06, 1.6, 0.06]} />
                <meshBasicMaterial color="#4B7FA3" transparent opacity={0.75} />
              </mesh>
              <mesh position={[1.7, -0.8, 0]}>
                <boxGeometry args={[0.06, 1.6, 0.06]} />
                <meshBasicMaterial color="#4B7FA3" transparent opacity={0.75} />
              </mesh>
              <mesh position={[-1.05, 0.38, 0]} rotation={[0, 0, 0.6]}>
                <boxGeometry args={[1.5, 0.06, 0.06]} />
                <meshBasicMaterial color="#4B7FA3" transparent opacity={0.75} />
              </mesh>
              <mesh position={[1.05, 0.38, 0]} rotation={[0, 0, -0.6]}>
                <boxGeometry args={[1.5, 0.06, 0.06]} />
                <meshBasicMaterial color="#4B7FA3" transparent opacity={0.75} />
              </mesh>
            </group>
            <group scale={[1.12, 1.12, 1.12]}>
              <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_brass_rent_clock.glb" targetSize={1.6}>
                <HeroBrassRentClock localFrame={Math.max(0, local)} />
              </HeroSlot>
            </group>
            <spotLight position={[0, 6, 3]} angle={0.55} penumbra={0.7} intensity={160} distance={30} color="#FFE9B0" />
          </group>
        </>
      );
    }
    case "B07": {
      return (
        <>
          <DataStage columns={[]} trend={[]} accent={BRASS} floorY={FLOOR} startFrame={beat.startFrame} />
          <CameraRig move="drone" fov={36} startFrame={beat.startFrame} durationFrames={dur} />
          <LotMatrix3D startFrame={beat.startFrame} landPct={95} buildingsPct={95} floorY={FLOOR} landLabel="MOST FRANCHISED" buildingsLabel="45,356 TOTAL" />
        </>
      );
    }
    case "B08": {
      const deedTex = useMemo(() => makeLabelTexture("LANDLORD", BRASS), []);
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="drone" fov={38} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 0.4]}>
            <mesh position={[0, 0.28, 0]} receiveShadow castShadow>
              <boxGeometry args={[5.2, 0.55, 3.2]} />
              <meshStandardMaterial color="#E9DFC9" roughness={0.84} envMapIntensity={0.5} />
            </mesh>
            <group position={[-1.5, 0.56, 0.2]} scale={[1.35, 1.35, 1.35]}>
              <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_burger_tray.glb" targetSize={1.3}>
                <HeroBurgerTray />
              </HeroSlot>
            </group>
            <mesh position={[1.5, 1.35, -0.3]} castShadow>
              <boxGeometry args={[0.38, 1.6, 0.38]} />
              <meshStandardMaterial color="#CBB98F" roughness={0.8} />
            </mesh>
            <mesh position={[1.5, 2.25, -0.3]} receiveShadow castShadow>
              <boxGeometry args={[2.4, 0.3, 1.7]} />
              <meshStandardMaterial color="#DCCFB2" roughness={0.84} envMapIntensity={0.5} />
            </mesh>
            <group position={[1.5, 2.72, -0.3]} rotation={[0, frame * 0.012, 0]}>
              <mesh castShadow>
                <boxGeometry args={[1.7, 0.62, 0.22]} />
                <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.3} envMapIntensity={1.35} emissive="#8A6520" emissiveIntensity={0.3} />
              </mesh>
              <mesh position={[0, 0, 0.12]}>
                <planeGeometry args={[1.5, 0.42]} />
                <meshBasicMaterial map={deedTex} transparent />
              </mesh>
            </group>
          </group>
        </>
      );
    }
    case "B09": {
      const ownFrame = findWordFrame("ownership", beat.startSec, beat.endSec);
      const hingeK = clamp01(backOut(seg(frame, ownFrame, ownFrame + 26)));
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="orbit" fov={38} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 0]}>
            <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_corner_diner.glb" targetSize={3.6}>
              <HeroCornerDiner hingeK={hingeK} carK={0.4 + p * 0.3} />
            </HeroSlot>
          </group>
        </>
      );
    }
    case "B10": {
      const minsFrame = findWordFrame("minimums", beat.startSec, beat.endSec);
      const impact = minsFrame - 2;
      const deedTop = FLOOR + 1.08;
      let stampY: number;
      if (frame < impact - 10) {
        stampY = deedTop + 2.3 + Math.sin(frame / 7) * 0.07;
      } else if (frame < impact) {
        const k = clamp01((frame - (impact - 10)) / 10);
        stampY = deedTop + 2.3 * (1 - k * k) + Math.sin(frame / 7) * 0.02 * (1 - k);
      } else {
        const f = frame - impact;
        stampY = deedTop + Math.exp(-f / 16) * Math.abs(Math.sin(f / 5.5)) * 0.3;
      }
      const glowK = easeOut(seg(frame, impact, impact + 10));
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="crash" fov={36} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 1.2]}>
            <mesh position={[0, 0.68, 0]} receiveShadow castShadow>
              <boxGeometry args={[6.2, 0.45, 4.2]} />
              <meshStandardMaterial color="#E9DFC9" roughness={0.84} envMapIntensity={0.5} />
            </mesh>
            <group position={[0, 0.9, 0]}>
              <mesh position={[0, 0.09, 0]} castShadow receiveShadow>
                <boxGeometry args={[4.6, 0.18, 3.0]} />
                <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.32} envMapIntensity={1.35} emissive={BRASS} emissiveIntensity={0.15 + 0.45 * glowK} />
              </mesh>
            </group>
            <group position={[0, stampY - FLOOR, 0.15]} scale={[1.5, 1.5, 1.5]}>
              <HeroSlot useGlb={useGlb} glbSrc="props/mcdonalds-landlord-v3/hero_notary_stamp.glb" targetSize={1.1}>
                <HeroNotaryStamp />
              </HeroSlot>
              {/* stamp origin is block bottom; kneeling offset keeps contact at deedTop after scale */}
            </group>
          </group>
        </>
      );
    }
    case "B11": {
      return (
        <>
          <DataStage columns={[]} trend={[]} accent={BRASS} floorY={FLOOR} startFrame={beat.startFrame} />
          <CameraRig move="push" fov={36} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, -0.5]}>
            <mesh position={[0, 0.5, 0]} receiveShadow castShadow>
              <boxGeometry args={[5.4, 1.0, 2.2]} />
              <meshStandardMaterial color="#141A26" roughness={0.8} envMapIntensity={0.4} />
            </mesh>
            <mesh position={[0, 1.03, 0]}>
              <boxGeometry args={[5.4, 0.07, 2.2]} />
              <meshBasicMaterial color={BRASS} />
            </mesh>
          </group>
        </>
      );
    }
    case "B12": {
      return (
        <>
          <DataStage columns={[]} trend={[]} accent={BRASS} floorY={FLOOR} startFrame={beat.startFrame} />
          <CameraRig move="orbit" fov={36} startFrame={beat.startFrame} durationFrames={dur} />
          <PodiumCompare3D
            startFrame={beat.startFrame}
            floorY={FLOOR}
            revealAtFrame={beat.startFrame + 56}
            podiums={[
              { value: 0.387, color: BRASS, label: "$10.4B RENT" },
              { value: 1, color: "#F2ECE1", label: "$26.9B REVENUE" },
            ]}
          />
        </>
      );
    }
    case "B13": {
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="push" fov={36} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 0.6]} rotation={[0, (p - 0.5) * 0.16, 0]}>
            <mesh position={[0, 0.35, 0]} receiveShadow castShadow>
              <boxGeometry args={[6.4, 0.7, 4.4]} />
              <meshStandardMaterial color="#E9DFC9" roughness={0.84} envMapIntensity={0.5} />
            </mesh>
            <mesh position={[-1.7 + p * 3.4, 0.82, 1.55]} rotation={[Math.PI / 2 - 0.08, 0, 0.5]} castShadow>
              <cylinderGeometry args={[0.05, 0.08, 1.3, 12]} />
              <meshStandardMaterial color={BRASS} metalness={0.86} roughness={0.3} envMapIntensity={1.3} />
            </mesh>
          </group>
        </>
      );
    }
    case "B14": {
      const soFrame = findWordFrame("so", beat.startSec, beat.endSec);
      const washK = easeOut(seg(frame, soFrame, soFrame + 20));
      return (
        <>
          <DataStage columns={[]} trend={[]} accent={BRASS} floorY={FLOOR} startFrame={beat.startFrame} />
          <CameraRig move="orbit" fov={36} startFrame={beat.startFrame} durationFrames={dur} />
          <TimelineStage3D
            startFrame={beat.startFrame}
            floorY={FLOOR}
            accent={BRASS}
            points={[
              { label: "YR 01", value: 0.15, color: BRASS },
              { label: "YR 05", value: 0.36, color: BRASS },
              { label: "YR 10", value: 0.56, color: BRASS },
              { label: "YR 15", value: 0.78, color: BRASS },
              { label: "YR 20", value: 1, color: BRASS },
            ]}
          />
          <mesh position={[0, FLOOR + 0.55, 1.9]} rotation={[-0.5, 0, 0]}>
            <planeGeometry args={[5.2, 1.1]} />
            <meshBasicMaterial color="#4B7FA3" transparent opacity={0.34 * washK} depthWrite={false} />
          </mesh>
        </>
      );
    }
    case "B15": {
      const roadTex = useMemo(() => makeLabelTexture("LAND PAYS BILLS", BRASS), []);
      const lots = Array.from({ length: 9 }, (_, i) => ({
        x: ((i % 3) - 1) * 2.7,
        z: (Math.floor(i / 3) - 1) * 2.5 - 0.4,
        i,
      }));
      return (
        <>
          <StudioStage variant="dark" gridColor={BRASS} />
          <CameraRig move="drone" fov={42} startFrame={beat.startFrame} durationFrames={dur} />
          <group position={[0, FLOOR, 0]} scale={[0.74, 0.74, 0.74]}>
            <mesh position={[0, 0.05, -0.4]} receiveShadow>
              <boxGeometry args={[9.5, 0.1, 8.5]} />
              <meshStandardMaterial color="#18212B" roughness={0.6} envMapIntensity={0.6} />
            </mesh>
            {lots.map((lot) => {
              const k = easeOut(seg(local, lot.i * 9, lot.i * 9 + 34));
              return (
                <group key={lot.i} position={[lot.x, 0.1, lot.z]}>
                  <mesh position={[0, 0.08, 0]} receiveShadow castShadow>
                    <boxGeometry args={[2.3, 0.16, 2.1]} />
                    <meshStandardMaterial color={BRASS} metalness={0.8} roughness={0.35} envMapIntensity={1.3} emissive={BRASS} emissiveIntensity={0.55 * k} />
                  </mesh>
                  <mesh position={[0, 0.58, 0]} castShadow>
                    <boxGeometry args={[1.55, 0.85, 1.15]} />
                    <meshStandardMaterial color="#5B6B78" roughness={0.7} envMapIntensity={0.5} />
                  </mesh>
                  <mesh position={[0, 1.08, 0]} castShadow>
                    <boxGeometry args={[1.7, 0.22, 1.3]} />
                    <meshStandardMaterial color="#7E1D1D" roughness={0.55} />
                  </mesh>
                  <mesh position={[0, 0.62, 0.59]}>
                    <planeGeometry args={[1.1, 0.4]} />
                    <meshStandardMaterial color="#FFCE7A" emissive="#FFCE7A" emissiveIntensity={0.18 + 0.2 * k} />
                  </mesh>
                </group>
              );
            })}
            <mesh position={[0, 0.26, 3.1]} rotation={[-Math.PI / 2, 0, 0]}>
              <planeGeometry args={[5.4, 1.15]} />
              <meshBasicMaterial map={roadTex} transparent opacity={0.35 + 0.65 * easeOut(seg(local, 40, 80))} />
            </mesh>
          </group>
        </>
      );
    }
    default:
      return (
        <>
          <StudioStage variant="white" />
          <CameraRig move="iso" fov={40} startFrame={beat.startFrame} durationFrames={dur} />
        </>
      );
  }
};

/* ---------------- DOM editorial overlay ---------------- */

const BeatOverlay: FC<{ beat: BeatDef; frame: number }> = ({ beat, frame }) => {
  const light = isLightStage(beat.stage);
  const ink = light ? INK_DARK : INK_LIGHT;
  const eyebrowColor = light ? "#8A6520" : BRASS;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", fontFamily: FONT }}>
      {beat.id !== "B01" ? (
        <div style={{ position: "absolute", top: 190, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <RunningMotifBar states={MOTIF_STATES} activeIndex={beat.motifState} surface={light ? "light" : "dark"} />
        </div>
      ) : null}
      {beat.id === "B01" ? (
        <div style={{ position: "absolute", top: 265, left: 70, right: 70 }}>
          <KineticWords
            words={HOOK_WORDS.map((w) => ({ word: w.word, start: w.start, end: w.start + 0.3, frame: w.frame }))}
            size={60}
            color={INK_DARK}
          />
        </div>
      ) : (
        <div style={{ position: "absolute", top: 255, left: 60, right: 60, textAlign: "center" }}>
          <div style={{ fontSize: 29, fontWeight: 800, letterSpacing: "0.32em", color: eyebrowColor }}>{beat.kicker}</div>
          <div style={{ marginTop: 10 }}>
            <PunchSuper text={beat.headline} atFrame={beat.startFrame + 6} size={headlineSize(beat.headline)} color={ink} />
          </div>
        </div>
      )}
      {beat.id === "B11" ? (
        <div style={{ position: "absolute", top: 610, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <SplitFlapBoard
            startFrame={beat.startFrame}
            left={{ value: 10.4, prefix: "$", decimals: 1, suffix: "B", label: "RENT", accent: BRASS }}
            right={{ value: 2025, decimals: 0, label: "YEAR", accent: BRASS }}
          />
        </div>
      ) : null}
      {beat.id === "B13" ? (
        <div style={{ position: "absolute", top: 420, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <FilingHighlightCard
            startFrame={beat.startFrame - 28}
            title="McDONALD'S CORPORATION"
            subtitle="Future minimum rent payments · conventional franchise arrangements"
            rows={[
              { label: "Total future minimum rent", value: "$31,451M" },
              { label: "Due in 2026", value: "$3,045M" },
              { label: "Owned sites", value: "$15,843M" },
              { label: "Leased sites", value: "$15,608M" },
            ]}
            highlightIndex={frame < findWordFrame("including", beat.startSec, beat.endSec) ? 0 : 1}
            sourceLine="SOURCE · McDONALD'S FY2025 FORM 10-K (SEC)"
            width={800}
          />
        </div>
      ) : null}
      {beat.citation && beat.id !== "B13" ? (
        <div style={{ position: "absolute", top: 1405, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <SourceCitation text="SOURCE · McDONALD'S FY2025 10-K" atFrame={beat.startFrame + 18} backing />
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

const EndCard: FC = () => (
  <AbsoluteFill style={{ backgroundColor: "#0D151C", fontFamily: FONT }}>
    <div style={{ flex: 1, display: "flex", alignItems: "center", justifyContent: "center" }}>
      <div style={{ textAlign: "center", padding: "56px 64px", border: `3px solid ${BRASS}`, borderRadius: 18, maxWidth: 880 }}>
        <div style={{ fontSize: 30, fontWeight: 800, letterSpacing: "0.34em", color: BRASS }}>MCDONALD'S LANDLORD</div>
        <div style={{ fontSize: 84, fontWeight: 900, lineHeight: 1.08, color: INK_LIGHT, marginTop: 22 }}>WHO OWNS THE BUILDING?</div>
        <div style={{ fontSize: 30, fontWeight: 800, letterSpacing: "0.3em", color: BRASS, marginTop: 26 }}>SAVE &amp; SHARE</div>
      </div>
    </div>
  </AbsoluteFill>
);

export const McdonaldsLandlordV3Reel: FC<{ debugView?: DebugView; turntableYaw?: number; heroGlb?: boolean }> = ({
  debugView,
  turntableYaw,
  heroGlb,
}) => {
  const frame = useCurrentFrame();
  const beat = beatAt(frame);
  const isEndCard = frame >= beat.endFrame && beat.id === "B15";
  if (debugView) {
    return (
      <AbsoluteFill>
        <ThreeCanvas width={1080} height={1920} shadows>
          <StudioStage variant="white" />
          <CameraRig debugView={debugView} yawDeg={turntableYaw} fov={35} />
          <group position={[-3.4, FLOOR, 0]} scale={[0.62, 0.62, 0.62]}>
            <HeroCornerDiner carK={0.5} />
          </group>
          <group position={[-1.1, FLOOR + 0.4, 0.6]} scale={[1.15, 1.15, 1.15]}>
            <HeroBurgerTray />
          </group>
          <group position={[1.2, FLOOR, 0]} scale={[0.72, 0.72, 0.72]}>
            <HeroBrassRentClock localFrame={frame} />
          </group>
          <group position={[3.3, FLOOR + 0.5, 0.4]} scale={[1.1, 1.1, 1.1]}>
            <HeroNotaryStamp />
          </group>
          <group position={[2.2, FLOOR, 1.6]} scale={[0.7, 0.7, 0.7]}>
            <MiniCar />
          </group>
        </ThreeCanvas>
      </AbsoluteFill>
    );
  }
  if (isEndCard) {
    return (
      <AbsoluteFill>
        <EndCard />
        <FilmGrain opacity={0.03} />
      </AbsoluteFill>
    );
  }
  return (
    <AbsoluteFill style={{ backgroundColor: "#0D151C" }}>
      <ThreeCanvas width={1080} height={1920} shadows>
        <Beat3D beat={beat} frame={frame} useGlb={!!heroGlb} />
      </ThreeCanvas>
      <BeatOverlay beat={beat} frame={frame} />
      <FilmGrain opacity={0.045} />
      <Vignette />
    </AbsoluteFill>
  );
};
