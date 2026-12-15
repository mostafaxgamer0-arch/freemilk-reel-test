import type { FC } from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";

const FONT = "'Inter', 'Segoe UI', system-ui, sans-serif";
const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

export type FilingRow = { label: string; value: string };

/**
 * FilingHighlightCard (System v2.3) — Documentary Proof archetype: a
 * subtly 3D-tilted editorial filing/document sheet with realistic table
 * rows and an animated warm-gold highlighter sweep that locks onto the
 * exact cited line item. Micro source footer is built in.
 * Deterministic: card settle + sweep are pure functions of the frame.
 */
export const FilingHighlightCard: FC<{
  /** absolute shot-start frame */
  startFrame?: number;
  title?: string;
  subtitle?: string;
  rows: FilingRow[];
  highlightIndex?: number;
  sourceLine?: string;
  width?: number;
}> = ({
  startFrame = 0,
  title = "McDONALD'S CORPORATION",
  subtitle = "Form 10-K · FY2025 excerpt",
  rows,
  highlightIndex = 0,
  sourceLine = "SOURCE · McDONALD'S FY2025 FORM 10-K (SEC)",
  width = 800,
}) => {
  const frame = useCurrentFrame();
  const local = frame - (startFrame + 14);
  const settle = interpolate(local, [0, 22], [0, 1], { ...clamp, easing: expo });
  const sweep = interpolate(local, [24, 52], [0, 100], { ...clamp, easing: Easing.inOut(Easing.ease) });
  const tilt = interpolate(local, [0, 22], [7, 3.5], { ...clamp, easing: expo });
  return (
    <div
      style={{
        width,
        background: "linear-gradient(180deg,#FBF7EC,#F3EDDA)",
        color: "#1B1E24",
        borderRadius: 14,
        boxShadow: "0 24px 60px rgba(0,0,0,0.45)",
        padding: "30px 38px 24px",
        fontFamily: FONT,
        transform: `perspective(980px) rotateX(${tilt}deg) rotateZ(-1.1deg) translateY(${(1 - settle) * 30}px)`,
        opacity: 0.2 + 0.8 * settle,
      }}
    >
      <div style={{ fontSize: 21, fontWeight: 800, letterSpacing: "0.2em" }}>{title}</div>
      <div style={{ fontSize: 25, fontWeight: 700, marginTop: 4 }}>{subtitle}</div>
      <div style={{ height: 3, background: "#C9A227", margin: "14px 0 10px", borderRadius: 2 }} />
      {rows.map((r, i) => {
        const hl = i === highlightIndex;
        return (
          <div
            key={i}
            style={{
              position: "relative",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "baseline",
              padding: "9px 10px",
              borderBottom: "1px dashed rgba(27,30,36,0.35)",
              fontSize: 26,
            }}
          >
            {hl ? (
              <div
                style={{
                  position: "absolute",
                  top: 5,
                  bottom: 5,
                  left: -6,
                  width: `${sweep}%`,
                  background: "rgba(255,199,44,0.5)",
                  borderRadius: 6,
                }}
              />
            ) : null}
            <span style={{ position: "relative", fontWeight: hl ? 800 : 600 }}>{r.label}</span>
            <span style={{ position: "relative", fontWeight: 800, fontVariantNumeric: "tabular-nums" }}>{r.value}</span>
          </div>
        );
      })}
      <div style={{ marginTop: 14, fontSize: 19, fontWeight: 700, letterSpacing: "0.16em", color: "rgba(27,30,36,0.62)" }}>
        {sourceLine}
      </div>
    </div>
  );
};
