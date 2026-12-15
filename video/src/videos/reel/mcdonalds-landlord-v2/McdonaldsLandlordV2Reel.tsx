import type { FC } from "react";
import { AbsoluteFill, Easing, getInputProps, interpolate, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import beatsData from "./beats.json";
import {
  CameraRig,
  DataStage,
  EditorialSlot,
  FilingHighlightCard,
  FilmGrain,
  GroundedShadow,
  LotMatrix3D,
  MotifStamp,
  PodiumCompare3D,
  RunningMotifBar,
  SourceCitation,
  SplitFlapBoard,
  StudioStage,
  TimelineStage3D,
  Vignette,
} from "../../../engine";
import type { CameraMove, DebugView, MotifState } from "../../../engine";
import { BurgerHero, ClimaxGrid, CornerParcel, DeedStack, RestaurantHero, SliceFlow } from "./ProceduralHeroes";

/* System v2.3 composition: single root canvas (absolute frames). Bright
   StudioStage procedural/.glb heroes alternate with dark DataStage beats,
   each quantitative beat using a DISTINCT data archetype (LotMatrix3D /
   PodiumCompare3D / TimelineStage3D / SplitFlapBoard / FilingHighlightCard —
   never recycled). Persistent DEED LEDGER running motif (RunningMotifBar +
   MotifStamp) advances cumulatively; the climax escalates to a 5x5 empire
   grid pullback. debugView/turntableYaw read ONLY from input props
   (--mode debug / --mode prop-check); OFF for stills/draft/final.
   Beats/words from beats.json (voice.json + storyboard.json). */

type Word = { word: string; start: number; end: number; frame: number; line: number };
type Shot = {
  id: string;
  start: number;
  end: number;
  stage: string;
  accent: string;
  kicker: string;
  headline: string;
  sub: string;
  citation: string;
  camera: string;
  dataArchetype?: string;
  motifState: number;
  subBeats: { atSec: number; word: string; action: string }[];
};

const FPS = 30;
export const DURATION_IN_FRAMES = beatsData.TIMELINE_END_FRAMES as number;
const SHOTS = beatsData.SHOTS as Shot[];
const WORDS = beatsData.WORDS as Word[];

// Mirror of art_direction.json running_motif.states (keep in sync).
const MOTIF_STATES: MotifState[] = [
  { id: "land", label: "1 · LAND" },
  { id: "building", label: "2 · BUILDING" },
  { id: "lease", label: "3 · 20-YR LEASE" },
  { id: "owned", label: "4 · OWNED" },
];
const STAMP_TEXT: Record<number, string> = { 1: "1 · LAND", 4: "2 · BLDG", 6: "3 · LEASE" };

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);
const GOLD = "#FFC72C";
const CYAN = "#37D6C2";
const INK = "#14181F";
const RED = "#C8102E";

const wordsInShot = (shot: Shot): Word[] =>
  WORDS.filter((w) => w.frame >= shot.start && w.frame < shot.end);

const isMove = (m: string): m is CameraMove =>
  m === "iso" || m === "push" || m === "orbit" || m === "drone" || m === "crash";

const darkStage = (startFrame: number) => (
  <DataStage startFrame={startFrame} columns={[]} trend={[]} accent={CYAN} />
);

/** 3D archetype per quantitative beat (idx8 podium supports SplitFlapBoard DOM). */
const archetype3D = (idx: number, startFrame: number) => {
  switch (idx) {
    case 2:
      return (
        <TimelineStage3D startFrame={startFrame} points={[
          { label: "1955", value: 0.22 }, { label: "1956", value: 0.5 },
          { label: "FRANCHISE", value: 0.78 }, { label: "20-YR", value: 0.95 },
        ]} />
      );
    case 4:
      // triggered right on the spoken "56" (~local 62f into the beat)
      return <LotMatrix3D startFrame={startFrame + 62} landPct={56} buildingsPct={80} />;
    case 5:
      return (
        <PodiumCompare3D startFrame={startFrame} podiums={[
          { value: 0.56, color: GOLD, label: "56% LAND" },
          { value: 0.8, color: CYAN, label: "80% BUILDINGS" },
        ]} />
      );
    case 7:
      return (
        <TimelineStage3D startFrame={startFrame} points={[
          { label: "2019", value: 0.35 }, { label: "2021", value: 0.52 },
          { label: "2023", value: 0.7 }, { label: "2025", value: 0.95 },
        ]} />
      );
    case 8:
      // $10.44B beat: tall gold RENT podium rises while the flap board rolls;
      // its label pops in ONLY after the roll lands (revealAtFrame, no spoiler).
      return (
        <PodiumCompare3D startFrame={startFrame} revealAtFrame={startFrame + 58} podiums={[
          { value: 1.0, color: GOLD, label: "$10.44B RENT" },
        ]} />
      );
    case 9:
      // Royalties beat (same dark stage): shorter cyan podium rises beside gold.
      return (
        <PodiumCompare3D startFrame={startFrame} podiums={[
          { value: 1.0, color: GOLD, label: "$10.44B RENT" },
          { value: 0.577, color: CYAN, label: "$6.02B ROYALTIES" },
        ]} />
      );
    case 10:
      // Rent wins: both podiums full height + golden delta bracket on the gap.
      return (
        <PodiumCompare3D startFrame={startFrame} revealAtFrame={startFrame + 40} deltaLabel="+$4.42B GAP" podiums={[
          { value: 1.0, color: GOLD, label: "$10.44B RENT" },
          { value: 0.577, color: CYAN, label: "$6.02B ROYALTIES" },
        ]} />
      );
    case 11:
      return (
        <TimelineStage3D startFrame={startFrame} points={[
          { label: "2019", value: 0.85 }, { label: "2020 DIP", value: 0.36, color: GOLD },
          { label: "2021", value: 0.72 }, { label: "HELD", value: 0.95, color: GOLD },
        ]} />
      );
    default:
      return null;
  }
};

const GoldBar: FC<{ local: number }> = ({ local }) => {
  const k = interpolate(local, [10, 58], [0, 1], { ...clamp, easing: expo });
  const h = 0.3 + 2.7 * k;
  return (
    <group position={[1.85, 0.28, 0.55]}>
      <mesh position={[0, h / 2, 0]} castShadow receiveShadow>
        <boxGeometry args={[0.68, h, 0.68]} />
        <meshStandardMaterial color={GOLD} emissive={GOLD} emissiveIntensity={0.45} roughness={0.3} metalness={0.35} envMapIntensity={0.9} />
      </mesh>
      <mesh position={[0, h + 0.09, 0]}>
        <boxGeometry args={[0.78, 0.12, 0.78]} />
        <meshBasicMaterial color={GOLD} />
      </mesh>
    </group>
  );
};

const studioHeroFor = (idx: number, local: number) => {
  switch (idx) {
    case 0:
      return <BurgerHero local={local} />;
    case 3:
      return <SliceFlow local={local} />;
    case 6:
    case 12:
      return <DeedStack local={local} />;
    case 10:
      return (<><CornerParcel /><RestaurantHero /><GoldBar local={local} /></>);
    case 13:
      return <ClimaxGrid local={local} />;
    default:
      return (<><CornerParcel /><RestaurantHero /></>);
  }
};

const shadowSize = (idx: number): [number, number] => {
  if (idx === 13) return [7.6, 7.2];
  if (idx === 6 || idx === 12) return [4.0, 4.6];
  if (idx === 3) return [4.8, 3.2];
  if (idx === 0) return [5.4, 4.6];
  return [6.0, 5.0];
};

export const McdonaldsLandlordV2Reel: FC<{ debugView?: DebugView; turntableYaw?: number }> = (props) => {
  const frame = useCurrentFrame();
  // debugView/turntableYaw ONLY via input props (--mode debug / --mode prop-check);
  // undefined = OFF (stills/draft/final). Read props + getInputProps() channel.
  const ip = getInputProps<{ debugView?: DebugView; turntableYaw?: number }>();
  const dbgRaw = props.debugView ?? ip?.debugView;
  const debugView: DebugView | undefined =
    dbgRaw === "full" || dbgRaw === "hero" || dbgRaw === "macro" ? dbgRaw : undefined;
  const yawRaw = props.turntableYaw ?? ip?.turntableYaw;
  const yawDeg = typeof yawRaw === "number" && Number.isFinite(yawRaw) ? yawRaw : undefined;

  const found = SHOTS.findIndex((s) => frame >= s.start && frame < s.end);
  const idx = found >= 0 ? found : SHOTS.length - 1;
  const shot = SHOTS[idx];
  const local = Math.max(0, frame - shot.start);
  const dur = Math.max(30, shot.end - shot.start);
  const isData = shot.stage === "data";
  const move: CameraMove = isMove(shot.camera) ? shot.camera : "iso";
  const wordsHere = wordsInShot(shot);
  const isFinal = idx === SHOTS.length - 1;
  const stampText = STAMP_TEXT[idx];
  // v2.4 VO-safe stage-switch transition: 4f scale-momentum anticipation +
  // directional wipe overlay. Duration-preserving (pure overlay/scale, the
  // timeline never shifts, so voice sync cannot drift).
  const switchFrames = SHOTS.filter((s, i) => i > 0 && s.stage !== SHOTS[i - 1].stage).map((s) => s.start);
  let camScale = 1;
  let wipeLeft: number | null = null;
  for (const sw of switchFrames) {
    const d = frame - sw;
    if (d >= -4 && d <= 8) {
      camScale = 1 + 0.03 * (1 - Math.abs(d) / 8);
      wipeLeft = -25 + ((d + 4) / 12) * 140;
    }
  }

  return (
    <AbsoluteFill style={{ backgroundColor: isData ? "#0F1420" : "#F3F1EB" }}>
      <div style={{ position: "absolute", inset: 0, transform: `scale(${camScale})` }}>
      <ThreeCanvas width={1080} height={1920} shadows>
        <CameraRig move={move} durationFrames={isFinal ? dur + 42 : dur} startFrame={shot.start} fov={36} lookAtY={-0.8} debugView={debugView} yawDeg={yawDeg} />
        {isData ? (
          <>
            {darkStage(shot.start)}
            {archetype3D(idx, shot.start)}
          </>
        ) : idx === 7 ? (
          <>
            <StudioStage variant="white" />
            {archetype3D(idx, shot.start)}
          </>
        ) : (
          <>
            <StudioStage variant="white" />
            <group position={[0, -2.2, 0]}>
              <GroundedShadow position={[0, 0.03, 0.2]} size={shadowSize(idx)} />
              {studioHeroFor(idx, local)}
            </group>
          </>
        )}
      </ThreeCanvas>
      </div>
      {wipeLeft !== null ? (
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            width: 180,
            left: `${wipeLeft}%`,
            transform: "skewX(-12deg)",
            background: "linear-gradient(90deg, rgba(255,199,44,0), rgba(255,199,44,0.5), rgba(255,199,44,0))",
            pointerEvents: "none",
          }}
        />
      ) : null}

      {/* ONE exclusive typography slot per beat: kinetic (opening) XOR punch */}
      <div style={{ position: "absolute", top: 202, left: 85, right: 85 }}>
        {idx === 0 ? (
          <EditorialSlot mode="kinetic" words={wordsHere.slice(0, 10)} baseFrame={shot.start} size={64} color={INK} />
        ) : (
          <EditorialSlot
            mode="punch"
            kicker={shot.kicker}
            text={shot.headline}
            atFrame={shot.start + 10}
            size={90}
            color={isData ? GOLD : INK}
            kickerColor={isData ? CYAN : RED}
          />
        )}
      </div>

      {/* persistent evolving running motif (upper safe-zone corner) */}
      {idx >= 1 ? (
        <div style={{ position: "absolute", top: 492, right: 64 }}>
          <RunningMotifBar states={MOTIF_STATES} activeIndex={shot.motifState} surface={isData ? "dark" : "light"} />
        </div>
      ) : null}

      {/* milestone stamps as each deed-ledger pillar lands */}
      {stampText ? (
        <div style={{ position: "absolute", top: 430, left: 105 }}>
          <MotifStamp text={stampText} stampFrame={shot.start + 26} size={118} />
        </div>
      ) : null}

      {/* Beat 9 ($10.44B spoken): split-flap board over the podiums */}
      {idx === 8 ? (
        <div style={{ position: "absolute", top: 585, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <SplitFlapBoard
            startFrame={shot.start}
            left={{ value: 10.44, prefix: "$", decimals: 2, suffix: "B", label: "RENT", accent: GOLD }}
            right={{ value: 6.02, prefix: "$", decimals: 2, suffix: "B", label: "ROYALTIES", accent: CYAN }}
          />
        </div>
      ) : null}

      {/* Beat 12 (2020): filing proof card over the timeline dip */}
      {idx === 11 ? (
        <div style={{ position: "absolute", top: 1005, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <FilingHighlightCard
            startFrame={shot.start}
            width={800}
            highlightIndex={4}
            rows={[
              { label: "Rent income — FY2025", value: "$10,442M" },
              { label: "Royalties — FY2025", value: "$6,018M" },
              { label: "Land owned · consolidated mkts", value: "56%" },
              { label: "Buildings owned", value: "80%" },
              { label: "2020 rent", value: "DEFERRED — leases held" },
            ]}
          />
        </div>
      ) : null}

      {/* 2020 freeze-frame stamp slamming onto the filing sheet (signature beat) */}
      {idx === 11 ? (
        <div style={{ position: "absolute", top: 1145, right: 100 }}>
          <MotifStamp text="2020 DEFERRED" stampFrame={shot.start + 38} size={152} />
        </div>
      ) : null}

      {/* Rent-wins delta board rolls the +$4.42B gap (podium bracket behind) */}
      {idx === 10 ? (
        <div style={{ position: "absolute", top: 560, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <SplitFlapBoard
            startFrame={shot.start}
            left={{ value: 4.42, prefix: "+$", decimals: 2, suffix: "B", label: "THE GAP", accent: GOLD }}
            right={{ value: 10.44, prefix: "$", decimals: 2, suffix: "B", label: "RENT WINS", accent: GOLD }}
          />
        </div>
      ) : null}

      {/* Climax OWNED medallion is physical 3D (ClimaxGrid) — no DOM sticker */}

      {/* No double footer: FilingHighlightCard carries its own source footer */}
      {idx !== 11 ? (
        <div style={{ position: "absolute", top: 1465, left: 85, right: 85 }}>
          <SourceCitation
            text={`SOURCE · ${shot.citation.toUpperCase()}`}
            atFrame={shot.start + 18}
            color={"rgba(247,238,221,0.92)"}
            backing
          />
        </div>
      ) : null}

      {isData ? (<><FilmGrain opacity={0.04} /><Vignette /></>) : null}
    </AbsoluteFill>
  );
};

export { FPS };
