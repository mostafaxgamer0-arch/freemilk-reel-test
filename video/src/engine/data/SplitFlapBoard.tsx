import type { FC } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";

const FONT = "'Inter', 'Segoe UI', system-ui, sans-serif";
const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

export type FlapFigure = {
  value: number;
  prefix?: string;
  decimals?: number;
  suffix?: string;
  label: string;
  accent: string;
};

const Digit: FC<{ ch: string; delay: number; frame: number; color: string }> = ({ ch, delay, frame, color }) => {
  const flip = interpolate(frame - delay, [0, 5], [0, 1], { ...clamp, easing: expo });
  return (
    <span
      style={{
        display: "inline-block",
        minWidth: "0.6em",
        textAlign: "center",
        position: "relative",
        color,
        transform: `rotateX(${(1 - flip) * 72}deg)`,
        opacity: 0.3 + 0.7 * flip,
      }}
    >
      {ch}
      <span
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: "50%",
          height: 2,
          background: "rgba(0,0,0,0.55)",
        }}
      />
    </span>
  );
};

const Panel: FC<{ fig: FlapFigure; fromFrame: number; delay: number }> = ({ fig, fromFrame, delay }) => {
  const frame = useCurrentFrame();
  const cur = interpolate(frame, [fromFrame + delay, fromFrame + delay + 46], [0, fig.value], {
    ...clamp,
    easing: expo,
  });
  const shown = cur.toFixed(fig.decimals ?? 2);
  const settle = interpolate(frame - (fromFrame + delay), [0, 18], [0, 1], { ...clamp, easing: expo });
  return (
    <div
      style={{
        background: "linear-gradient(180deg,#141A26,#0D1119)",
        border: `3px solid ${fig.accent}`,
        borderRadius: 20,
        padding: "30px 38px 24px",
        textAlign: "center",
        boxShadow: `0 18px 44px rgba(0,0,0,0.5), inset 0 0 0 1px rgba(255,255,255,0.08)`,
        transform: `translateY(${(1 - settle) * 26}px)`,
        opacity: 0.25 + 0.75 * settle,
      }}
    >
      <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 96, letterSpacing: "0.02em", lineHeight: 1, display: "flex", justifyContent: "center" }}>
        {fig.prefix ? <span style={{ color: fig.accent }}>{fig.prefix}</span> : null}
        {shown.split("").map((ch, i) => (
          <Digit key={i} ch={ch} delay={fromFrame + delay + i * 3} frame={frame} color="#F7EEDD" />
        ))}
        {fig.suffix ? <span style={{ color: fig.accent }}>{fig.suffix}</span> : null}
      </div>
      <div style={{ fontFamily: FONT, marginTop: 14, fontSize: 30, fontWeight: 800, letterSpacing: "0.24em", color: fig.accent }}>
        {fig.label}
      </div>
    </div>
  );
};

/**
 * SplitFlapBoard (System v2.3) — Headline Dollar/Metric Reveals archetype:
 * a high-craft editorial mechanical split-flap board for bold side-by-side
 * figures ($10.44B RENT vs $6.02B ROYALTIES). Digit flips stagger from
 * `startFrame` (+10f), split-line + settle lift, brass/cyan panel rims.
 * DOM (renders after the canvas) — pair with PodiumCompare3D behind it.
 */
export const SplitFlapBoard: FC<{
  startFrame?: number;
  left: FlapFigure;
  right: FlapFigure;
}> = ({ startFrame = 0, left, right }) => {
  const fromFrame = startFrame + 10;
  return (
    <div style={{ display: "flex", gap: 30, justifyContent: "center", fontFamily: FONT }}>
      <Panel fig={left} fromFrame={fromFrame} delay={0} />
      <Panel fig={right} fromFrame={fromFrame} delay={7} />
    </div>
  );
};
