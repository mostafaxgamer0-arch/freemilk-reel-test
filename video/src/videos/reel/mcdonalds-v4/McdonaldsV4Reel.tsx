import type { FC } from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { ThreeCanvas } from "@remotion/three";
import { EditorialSlot, FilmGrain, RunningMotifBar, SourceCitation, type MotifState } from "../../../engine";
import { BEATS, DURATION_IN_FRAMES, atFrame, beatAt, motif, palette } from "./beats";
import { Bench, V4Camera } from "./Stage";
import { ShotScene } from "./Scenes";

export { DURATION_IN_FRAMES };

const INK = "#1F2328";
const STATES: MotifState[] = motif.map((label, i) => ({ id: `stage${i + 1}`, label }));
const STEP = new Map(BEATS.map((b): [string, number] => [
  b.id, b.startSec < 6.72 ? 0 : b.startSec < 27.4911 ? 1 : b.startSec < 46.9675 ? 2 : 3,
]));
const CARD_TITLE = "NOT A BURGER BUSINESS";

// The final card is a passive centered lockup; the camera itself never parks.
const EndLockup: FC<{ title: string }> = ({ title }) => (
  <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", top: 520, bottom: undefined, height: 340 }}>
    <div style={{ fontFamily: "'Inter','Segoe UI',system-ui,sans-serif", color: INK, textAlign: "center", letterSpacing: "-0.02em", fontSize: 54, fontWeight: 700 }}>
      SAVE THIS.
      <div style={{ marginTop: 16, fontSize: 27, letterSpacing: "0.14em", color: "#76540B" }}>{title} · FY2025 10-K</div>
    </div>
  </AbsoluteFill>
);

export const McdonaldsV4Reel: FC<{ debugView?: "full" | "hero" | "macro"; turntableYaw?: number }> = ({ debugView, turntableYaw }) => {
  const frame = useCurrentFrame();
  const beat = beatAt(frame);
  const finalCard = frame >= atFrame(68.8);
  const compact = beat.headline.length > 16;
  const cite = beat.citation;
  const citation = cite && /[$%]/.test(beat.headline) && beat.id !== "b09" && beat.id !== "b15" ? cite : null;
  return (
    <AbsoluteFill style={{ backgroundColor: palette.ceramic }}>
      <ThreeCanvas width={1080} height={1920} shadows>
        <V4Camera beat={beat} debugView={debugView} turntableYaw={turntableYaw} />
        <Bench beat={beat} />
        <ShotScene beat={beat} frame={frame} />
      </ThreeCanvas>
      <div style={{ position: "absolute", top: 180, left: 60, right: 60, display: "flex", justifyContent: "center" }}>
        <RunningMotifBar states={STATES} activeIndex={STEP.get(beat.id) ?? 3} tone="onLight" surface="light" />
      </div>
      <div style={{ position: "absolute", top: 304, left: 75, right: 75 }}>
        <EditorialSlot mode="punch" kicker={beat.eyebrow} text={beat.headline} atFrame={beat.startFrame} size={compact ? 58 : 80} color={INK} kickerColor="#8A5D0A" />
      </div>
      {citation ? (
        <div style={{ position: "absolute", top: 1404, left: 60, right: 60 }}>
          <SourceCitation text={citation.toUpperCase()} atFrame={beat.startFrame + 8} backing />
        </div>
      ) : null}
      {finalCard ? <EndLockup title={CARD_TITLE} /> : null}
      <FilmGrain opacity={0.035} />
    </AbsoluteFill>
  );
};
