import type { FC } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";

/**
 * EditorialOverlay — 2D DOM/SVG motion-graphics layer rendered AFTER
 * <ThreeCanvas>. NEVER karaoke subtitle pills: word-by-word kinetic hook
 * builder, sparse key-word punch supers (1-4 words), split-flap counter,
 * scrolling document card, odometer ticker, micro source citations,
 * deterministic SVG film grain (<=5%) + vignette.
 * All motion derives from useCurrentFrame() + voice.json word onsets.
 * System v2.2 law: NO blur on readable text (motionBlur is reserved for
 * <TransitionSeries.Transition> cuts only), and ONE exclusive typography
 * slot per beat — use <EditorialSlot> so KineticWords and PunchSuper can
 * never render overlapping/duplicate words in the same beat.
 */

export type WordTiming = { word: string; start: number; end: number; frame: number };

const FONT = "'Inter', 'Segoe UI', system-ui, sans-serif";
const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

export const KineticWords: FC<{
  words: WordTiming[];
  baseFrame?: number;
  size?: number;
  color?: string;
}> = ({ words, baseFrame = 0, size = 74, color = "#f7eedd" }) => {
  const frame = useCurrentFrame();
  return (
    <div style={{ fontFamily: FONT, fontSize: size, fontWeight: 800, color, letterSpacing: "-0.03em", lineHeight: 1.08, textAlign: "center" }}>
      {words.map((w, i) => {
        // Word-onset locked (voice.json frames); falls back to a 2f stagger
        // only when a caller supplies words without measured onsets.
        const onset = typeof w.frame === "number" ? w.frame : baseFrame + i * 2;
        const local = frame - onset;
        const o = interpolate(local, [0, 12], [0, 1], { ...clamp, easing: expo });
        const y = interpolate(local, [0, 12], [18, 0], { ...clamp, easing: expo });
        return (
          <span
            key={i}
            style={{ display: "inline-block", opacity: o, transform: `translateY(${y}px)`, marginRight: "0.28em" }}
          >
            {w.word}
          </span>
        );
      })}
    </div>
  );
};

export const PunchSuper: FC<{
  text: string;
  atFrame: number;
  size?: number;
  color?: string;
}> = ({ text, atFrame, size = 96, color = "#ffc72c" }) => {
  const frame = useCurrentFrame();
  const local = frame - atFrame;
  const o = interpolate(local, [0, 12], [0, 1], { ...clamp, easing: expo });
  const y = interpolate(local, [0, 12], [24, 0], { ...clamp, easing: expo });
  if (local < 0) return null;
  return (
    <div
      style={{
        fontFamily: FONT,
        fontSize: size,
        fontWeight: 900,
        color,
        letterSpacing: "-0.02em",
        textAlign: "center",
        opacity: o,
        transform: `translateY(${y}px)`,
      }}
    >
      {text}
    </div>
  );
};

export const SplitFlapCounter: FC<{
  value: number;
  decimals?: number;
  prefix?: string;
  suffix?: string;
  fromFrame: number;
  toFrame: number;
  size?: number;
}> = ({ value, decimals = 1, prefix = "", suffix = "", fromFrame, toFrame, size = 84 }) => {
  const frame = useCurrentFrame();
  const cur = interpolate(frame, [fromFrame, toFrame], [0, value], { ...clamp, easing: expo });
  const shown = cur.toFixed(decimals);
  // per-digit mechanical flip: each digit rolls in on a 3-frame stencil
  return (
    <div style={{ display: "flex", fontFamily: FONT, fontWeight: 900, fontSize: size, color: "#f7eedd", letterSpacing: "0.02em" }}>
      {prefix ? <span style={{ color: "#ffc72c" }}>{prefix}</span> : null}
      {shown.split("").map((ch, i) => {
        const flip = interpolate(frame, [fromFrame + i * 3, fromFrame + i * 3 + 3], [0, 1], clamp);
        return (
          <span
            key={i}
            style={{
              display: "inline-block",
              minWidth: "0.62em",
              textAlign: "center",
              transform: `rotateX(${(1 - flip) * 70}deg)`,
              opacity: 0.35 + 0.65 * flip,
            }}
          >
            {ch}
          </span>
        );
      })}
      {suffix ? <span style={{ color: "#37d6c2" }}>{suffix}</span> : null}
    </div>
  );
};

export const OdometerTicker: FC<{
  values: number[];
  framePerValue?: number;
  fromFrame?: number;
  size?: number;
}> = ({ values, framePerValue = 18, fromFrame = 0, size = 64 }) => {
  const frame = useCurrentFrame();
  const slot = Math.max(0, Math.floor((frame - fromFrame) / framePerValue));
  const v = values[Math.min(slot, values.length - 1)] ?? 0;
  const roll = interpolate((frame - fromFrame) % framePerValue, [0, 6], [0, 1], { ...clamp, easing: expo });
  return (
    <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: size, color: "#f7eedd", overflow: "hidden", height: size * 1.2 }}>
      <div style={{ transform: `translateY(${(1 - roll) * -size * 0.6}px)`, opacity: 0.4 + 0.6 * roll }}>
        {v.toFixed(1)}
      </div>
    </div>
  );
};

export const SourceCitation: FC<{
  text: string;
  atFrame?: number;
  color?: string;
  /** System v2.3: subtle high-contrast matte backing pill so citations stay
   *  legible over floor grids/3D (citation-safe margin). */
  backing?: boolean;
}> = ({ text, atFrame = 24, color = "rgba(247,238,221,0.85)", backing = false }) => {
  const frame = useCurrentFrame();
  const o = interpolate(frame - atFrame, [0, 14], [0, 1], clamp);
  return (
    <div style={{ textAlign: "center" }}>
      <div
        style={{
          display: "inline-block",
          fontFamily: FONT,
          fontSize: 24,
          letterSpacing: "0.18em",
          color,
          fontWeight: 700,
          textAlign: "center",
          opacity: o,
          padding: backing ? "7px 16px" : 0,
          borderRadius: backing ? 10 : 0,
          background: backing ? "rgba(12,15,22,0.62)" : "transparent",
        }}
      >
        {text}
      </div>
    </div>
  );
};

/** Running motif milestone spec (art_direction.json `running_motif.states`). */
export type MotifState = { id: string; label: string };

/**
 * RunningMotifBar (System v2.3) — persistent evolving motif indicator
 * (GTA-style milestone fill): completed states stamp in solid brass, the
 * current state pulses, future states stay dim. Driven by the mandatory
 * `running_motif` spec (>= 3 cumulative states) in art_direction.json.
 * `tone`: "onDark" = light text for dark stages; "onLight" = ink for the
 * white cyclorama. Position it inside the safe zone (upper corner).
 */
export const RunningMotifBar: FC<{
  states: MotifState[];
  activeIndex: number;
  tone?: "onDark" | "onLight";
  /** v2.4 surface contrast lock: "light" = bright studio bg (charcoal text on
   *  tinted matte pill + 1px hairline); "dark" = dark stage. Defaults from tone. */
  surface?: "light" | "dark";
}> = ({ states, activeIndex, tone = "onDark", surface }) => {
  const frame = useCurrentFrame();
  const onLight = surface ? surface === "light" : tone === "onLight";
  const pulse = 0.78 + 0.22 * Math.sin(frame / 9);
  return (
    <div style={{ display: "flex", gap: 10, fontFamily: FONT, alignItems: "center" }}>
      {states.map((s, i) => {
        const done = i < activeIndex;
        const current = i === activeIndex;
        const futureStyle = onLight
          ? { border: "1px solid rgba(20,24,32,0.55)", background: "rgba(20,24,32,0.09)", color: "#2B2F36" }
          : { border: "2px solid rgba(247,238,221,0.35)", background: "rgba(12,15,22,0.28)", color: "rgba(247,238,221,0.55)" };
        return (
          <div
            key={s.id}
            style={{
              padding: "7px 13px",
              borderRadius: 999,
              fontSize: 20,
              fontWeight: 800,
              letterSpacing: "0.12em",
              ...(done || current
                ? {
                    border: "2px solid #C9A227",
                    background: done ? "#C9A227" : onLight ? "rgba(201,162,39,0.28)" : "rgba(12,15,22,0.28)",
                    color: done ? "#14181F" : onLight ? "#14181F" : "#E8C65A",
                  }
                : futureStyle),
              opacity: current ? pulse : 1,
              whiteSpace: "nowrap",
            }}
          >
            {s.label}
          </div>
        );
      })}
    </div>
  );
};

/**
 * MotifStamp (System v2.3) — a brass seal that stamps in (scale 1.5→1,
 * expo settle) when a motif milestone lands. Deterministic from
 * useCurrentFrame; renders nothing before `stampFrame`.
 */
export const MotifStamp: FC<{
  text: string;
  stampFrame: number;
  size?: number;
  color?: string;
}> = ({ text, stampFrame, size = 130, color = "#C9A227" }) => {
  const frame = useCurrentFrame();
  const local = frame - stampFrame;
  if (local < 0) return null;
  const o = interpolate(local, [0, 6], [0, 1], clamp);
  const sc = interpolate(local, [0, 11], [1.5, 1], { ...clamp, easing: expo });
  return (
    <div
      style={{
        width: size,
        height: size,
        borderRadius: "50%",
        border: `4px double ${color}`,
        background: "rgba(201,162,39,0.92)",
        color: "#14181F",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        textAlign: "center",
        fontFamily: FONT,
        fontWeight: 900,
        fontSize: size * 0.21,
        letterSpacing: "0.06em",
        lineHeight: 1.1,
        padding: size * 0.08,
        opacity: o,
        transform: `scale(${sc}) rotate(-8deg)`,
        boxShadow: "0 10px 28px rgba(20,16,4,0.35)",
      }}
    >
      {text}
    </div>
  );
};

/**
 * EditorialSlot — the SINGLE exclusive typography slot for one beat.
 * mode="kinetic" renders KineticWords only; mode="punch" renders the
 * kicker + PunchSuper only. The two can never co-render, so duplicate or
 * overlapping captions are structurally impossible. No blur on text.
 */
export const EditorialSlot: FC<{
  mode: "kinetic" | "punch";
  words?: WordTiming[];
  baseFrame?: number;
  text?: string;
  atFrame?: number;
  kicker?: string;
  size?: number;
  color?: string;
  kickerColor?: string;
}> = ({ mode, words, baseFrame = 0, text = "", atFrame = 0, kicker, size, color, kickerColor }) => {
  const frame = useCurrentFrame();
  if (mode === "kinetic") {
    return <KineticWords words={words ?? []} baseFrame={baseFrame} size={size ?? 74} color={color ?? "#f7eedd"} />;
  }
  const ko = interpolate(frame - atFrame, [0, 12], [0, 1], { ...clamp, easing: expo });
  return (
    <div style={{ textAlign: "center", fontFamily: FONT }}>
      {kicker ? (
        <div
          style={{
            fontSize: 30,
            fontWeight: 800,
            letterSpacing: "0.22em",
            color: kickerColor ?? "#ffc72c",
            opacity: ko,
            marginBottom: 14,
          }}
        >
          {kicker}
        </div>
      ) : null}
      <PunchSuper text={text} atFrame={atFrame} size={size ?? 96} color={color ?? "#ffc72c"} />
    </div>
  );
};

/** Deterministic SVG film grain: seeded pseudo-noise pattern, <=5% opacity. */
export const FilmGrain: FC<{ opacity?: number }> = ({ opacity = 0.045 }) => {
  const frame = useCurrentFrame();
  const shift = (frame % 7) * 3;
  return (
    <svg
      width="100%"
      height="100%"
      style={{ position: "absolute", inset: 0, opacity, pointerEvents: "none" }}
      aria-hidden
    >
      <defs>
        <filter id="engine-grain">
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed={frame % 11} stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
      </defs>
      <rect width="100%" height="100%" filter="url(#engine-grain)" transform={`translate(${shift} ${shift})`} />
    </svg>
  );
};

export const Vignette: FC = () => (
  <div
    style={{
      position: "absolute",
      inset: 0,
      pointerEvents: "none",
      background: "radial-gradient(ellipse at center, transparent 56%, rgba(0,0,0,0.42) 100%)",
    }}
  />
);
