import type { FC, ReactNode } from "react";
import {
  AbsoluteFill,
  Easing,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import beatsData from "./beats.json";

/* Beats are the single source of truth (generated from voice.json +
   storyboard.json by gen_mcd_beats.py). Duration = voice frames exactly. */
const FPS = 30;
const DURATION_IN_FRAMES = beatsData.TIMELINE_END_FRAMES as number;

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
  heroSubject: string;
  subBeats: { atSec: number; word: string; action: string }[];
  voLines: string[];
};

const SHOTS = beatsData.SHOTS as Shot[];
const WORDS = beatsData.WORDS as Word[];

const NAVY = "#0B0E1A";
const CREAM = "#F7EEDD";
const GOLD = "#FFC72C";
const CYAN = "#37D6C2";
const INK = "#14181F";
const FONT = "'Inter', 'Segoe UI', system-ui, sans-serif";

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

/* ---------------- background stages (luminance alternates by act) ---------------- */

const StageBackdrop: FC<{ variant: "dark" | "mid" | "light" }> = ({ variant }) => {
  const frame = useCurrentFrame();
  const drift = Math.sin(frame / 47) * 8;
  const bg =
    variant === "light"
      ? "linear-gradient(180deg,#182036 0%,#232c46 55%,#2b3550 100%)"
      : variant === "mid"
        ? "linear-gradient(180deg,#0d1222 0%,#131a2e 60%,#18223c 100%)"
        : "linear-gradient(180deg,#070a12 0%,#0B0E1A 55%,#101728 100%)";
  const grid = variant === "light" ? "rgba(247,238,221,0.16)" : "rgba(55,214,194,0.13)";
  return (
    <AbsoluteFill style={{ background: bg, overflow: "hidden" }}>
      {/* dashed data grid floor */}
      <div
        style={{
          position: "absolute",
          left: -80,
          right: -80,
          bottom: 300,
          height: 520,
          transform: "perspective(900px) rotateX(62deg)",
          transformOrigin: "50% 100%",
          backgroundImage: `linear-gradient(${grid} 2px, transparent 2px), linear-gradient(90deg, ${grid} 2px, transparent 2px)`,
          backgroundSize: "72px 72px",
          opacity: variant === "dark" ? 0.5 : 0.8,
        }}
      />
      {/* soft bokeh seats */}
      {[14, 26, 62, 78, 38, 54].map((x, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: `${x}%`,
            top: `${20 + ((i * 37) % 46)}%`,
            width: 140,
            height: 196,
            borderRadius: 44,
            background: i % 3 === 0 ? "rgba(55,214,194,0.10)" : "rgba(255,199,44,0.10)",
            filter: "blur(16px)",
            transform: `translateY(${drift * (i % 2 === 0 ? 1 : -1)}px)`,
          }}
        />
      ))}
      {Array.from({ length: 14 }).map((_, i) => (
        <div
          key={`p${i}`}
          style={{
            position: "absolute",
            left: `${8 + ((i * 61) % 84)}%`,
            top: `${12 + ((i * 43) % 70)}%`,
            width: 9,
            height: 9,
            borderRadius: 999,
            background: i % 4 === 0 ? CYAN : GOLD,
            opacity: 0.45,
            filter: "blur(2px)",
          }}
        />
      ))}
    </AbsoluteFill>
  );
};

/* ---------------- parcel (2.5D pseudo-3D diorama, tilt/parallax) ---------------- */

const Parcel: FC<{
  children?: ReactNode;
  rotate?: number;
  barGold?: number; // 0..1
  barGrey?: number; // 0..1
  ring?: number; // 0..1 lease ring sweep
  outline?: string; // outline color when filled
  width?: number;
}> = ({ children, rotate = -4, barGold = 0, barGrey = 0, ring = 0, outline, width = 880 }) => {
  const frame = useCurrentFrame();
  const bob = Math.sin(frame / 39) * 4;
  const line = outline ? `3px solid ${outline}` : "none";
  return (
    <div
      style={{
        width,
        height: width * 0.56,
        transform: `perspective(1200px) rotateX(8deg) rotateZ(${rotate}deg) translateY(${bob}px)`,
        position: "relative",
        fontFamily: FONT,
        color: INK,
      }}
    >
      {/* shadow slab (depth) */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          top: 26,
          borderRadius: 30,
          background: "rgba(0,0,0,0.45)",
          filter: "blur(10px)",
        }}
      />
      {/* lot platform */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          borderRadius: 30,
          background: "linear-gradient(135deg,#FFF6E3 0%,#F7EEDD 55%,#EFE0C4 100%)",
          boxShadow: "0 42px 90px rgba(0,0,0,0.55)",
          overflow: "hidden",
          border: line,
        }}
      >
        <div style={{ position: "absolute", top: 34, left: 40, right: 300 }}>
          <div style={{ fontSize: 28, letterSpacing: "0.3em", fontWeight: 700, color: "#8A7A5C" }}>
            CORNER LOT · LEASE LEDGER
          </div>
          <div style={{ fontSize: 60, fontWeight: 900, marginTop: 16, letterSpacing: "-0.02em" }}>
            LOT 1956
          </div>
          <div style={{ fontSize: 32, marginTop: 12, color: "#5C5546", fontWeight: 600 }}>
            Operator&nbsp;&nbsp;<b style={{ color: INK }}>FRANCHISEE</b>
          </div>
          {/* rent bars */}
          <div style={{ marginTop: 34, display: "flex", flexDirection: "column", gap: 10, width: 460 }}>
            <div style={{ height: 26, borderRadius: 8, background: "rgba(20,24,31,0.12)", overflow: "hidden" }}>
              <div style={{ width: `${barGold * 100}%`, height: "100%", background: GOLD }} />
            </div>
            <div style={{ height: 26, borderRadius: 8, background: "rgba(20,24,31,0.12)", overflow: "hidden" }}>
              <div style={{ width: `${barGrey * 100}%`, height: "100%", background: "#9AA3B2" }} />
            </div>
          </div>
        </div>
        {/* perforation + stub */}
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            right: width * 0.26,
            borderLeft: "4px dashed rgba(20,24,31,0.45)",
          }}
        />
        <div
          style={{
            position: "absolute",
            top: 34,
            right: 36,
            width: width * 0.2,
            textAlign: "center",
            color: "#5C5546",
            fontWeight: 700,
            fontSize: 26,
            letterSpacing: "0.14em",
          }}
        >
          LEASE
          <div style={{ fontSize: 23, marginTop: 10, letterSpacing: "0.05em" }}>RENT ·· ROYALTY</div>
        </div>
        {children}
      </div>
      {/* lease ring (20-year sweep) */}
      {ring > 0 ? (
        <svg
          viewBox="0 0 100 100"
          style={{ position: "absolute", inset: -34, width: width + 68, height: width * 0.56 + 68, pointerEvents: "none" }}
        >
          <circle cx="50" cy="50" r="46" fill="none" stroke="rgba(255,199,44,0.25)" strokeWidth="2.5" />
          <circle
            cx="50"
            cy="50"
            r="46"
            fill="none"
            stroke={GOLD}
            strokeWidth="4"
            strokeLinecap="round"
            strokeDasharray={`${ring * 289} 289`}
            transform="rotate(-90 50 50)"
          />
        </svg>
      ) : null}
    </div>
  );
};

/* ---------------- kinetic type (blurred rise, no scale pops) ---------------- */

const BlurWords: FC<{
  text: string;
  delay?: number;
  size?: number;
  color?: string;
  align?: "center" | "left";
}> = ({ text, delay = 0, size = 76, color = CREAM, align = "center" }) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        fontFamily: FONT,
        fontSize: size,
        fontWeight: 800,
        color,
        letterSpacing: "-0.03em",
        lineHeight: 1.08,
        textAlign: align,
      }}
    >
      {text.split(" ").map((w, i) => {
        const local = frame - delay - i * 2;
        const o = interpolate(local, [0, 14], [0, 1], { ...clamp, easing: expo });
        const y = interpolate(local, [0, 14], [20, 0], { ...clamp, easing: expo });
        const b = interpolate(local, [0, 14], [12, 0], clamp);
        return (
          <span
            key={i}
            style={{
              display: "inline-block",
              opacity: o,
              transform: `translateY(${y}px)`,
              filter: `blur(${b}px)`,
              marginRight: "0.28em",
            }}
          >
            {w}
          </span>
        );
      })}
    </div>
  );
};

const Kicker: FC<{ text: string; delay?: number; color?: string }> = ({ text, delay = 0, color = GOLD }) => {
  const frame = useCurrentFrame();
  const o = interpolate(frame - delay, [0, 16], [0, 1], clamp);
  const y = interpolate(frame - delay, [0, 16], [14, 0], clamp);
  return (
    <div
      style={{
        fontFamily: FONT,
        fontSize: 34,
        fontWeight: 700,
        letterSpacing: "0.34em",
        color,
        opacity: o,
        transform: `translateY(${y}px)`,
        textAlign: "center",
      }}
    >
      {text}
    </div>
  );
};

/* Word-onset caption: current spoken word highlights gold; sits in safe zone. */
const WordCaption: FC<{ words: Word[]; maxSize?: number }> = ({ words, maxSize = 30 }) => {
  const frame = useCurrentFrame();
  const active = words.find((w) => frame >= w.frame - 2 && frame < w.frame + 26) ?? null;
  const shown = active ? active.word : words.length ? words[words.length - 1].word : "";
  const o = interpolate(frame, [0, 8], [0, 1], clamp);
  return (
    <div
      style={{
        position: "absolute",
        top: 500,
        left: 170,
        right: 170,
        textAlign: "center",
        opacity: o,
        fontFamily: FONT,
      }}
    >
      <span
        style={{
          display: "inline-block",
          background: "rgba(7,10,18,0.72)",
          border: `2px solid ${GOLD}`,
          borderRadius: 999,
          padding: "10px 26px",
          color: GOLD,
          fontWeight: 800,
          fontSize: maxSize,
          letterSpacing: "0.04em",
          textTransform: "uppercase",
          maxWidth: "100%",
          overflow: "hidden",
          whiteSpace: "nowrap",
          textOverflow: "clip",
        }}
      >
        {shown}
      </span>
    </div>
  );
};

const SourceTag: FC<{ text: string; delay?: number }> = ({ text, delay = 20 }) => {
  const frame = useCurrentFrame();
  const o = interpolate(frame - delay, [0, 14], [0, 1], clamp);
  return (
    <div
      style={{
        position: "absolute",
        top: 1490,
        left: 0,
        right: 0,
        textAlign: "center",
        opacity: o,
        fontFamily: FONT,
        fontSize: 24,
        letterSpacing: "0.18em",
        color: "rgba(247,238,221,0.85)",
        fontWeight: 700,
      }}
    >
      {text}
    </div>
  );
};

const wordsInShot = (shot: Shot): Word[] =>
  WORDS.filter((w) => w.frame >= shot.start && w.frame < shot.end);

function shotLocal(shot: Shot, frame: number) {
  return frame - shot.start;
}

/* ---------------- shot pieces ---------------- */

const ExitSquash: FC<{ dur: number; children: ReactNode }> = ({ dur, children }) => {
  const frame = useCurrentFrame();
  const local = dur - frame;
  const s = local <= 8 ? interpolate(local, [0, 8], [0.92, 1], clamp) : 1;
  return <div style={{ transform: `scale(${s})`, width: "100%", height: "100%" }}>{children}</div>;
};

const HeadlineBlock: FC<{ shot: Shot }> = ({ shot }) => (
  <div style={{ position: "absolute", top: 200, left: 120, right: 120 }}>
    <Kicker text={shot.kicker} delay={6} color={shot.accent} />
    <div style={{ marginTop: 22 }}>
      <BlurWords text={shot.headline} delay={12} size={72} />
    </div>
    {shot.sub ? (
      <div style={{ marginTop: 10 }}>
        <BlurWords text={shot.sub} delay={30} size={34} color="rgba(247,238,221,0.82)" />
      </div>
    ) : null}
  </div>
);

const ShotStage: FC<{ shot: Shot; index: number }> = ({ shot, index }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const local = shotLocal(shot, frame);
  const fly = spring({ frame: Math.max(0, local - 4), fps, config: { damping: 18, mass: 0.9 } });
  const endCard = index === SHOTS.length - 1;
  const riseY = endCard ? interpolate(local, [0, 34], [140, 0], { ...clamp, easing: expo }) : interpolate(fly, [0, 1], [520, 0], clamp);
  const rot = endCard ? 0 : interpolate(local, [0, 40], [-10, -3], { ...clamp, easing: expo });

  const gold = interpolate(local, [20, 70], [0, 1], { ...clamp, easing: expo });
  const grey = interpolate(local, [110, 160], [0, 0.58], { ...clamp, easing: expo });
  const ring = interpolate(local, [30, 130], [0, 1], { ...clamp, easing: expo });

  // S5b royalties punch / S7 payoff: seal only on the final shot (max 1 seal).
  const isFinal = index === SHOTS.length - 1;
  const stampO = isFinal ? interpolate(local, [150, 162], [0, 1], clamp) : 0;

  return (
    <ExitSquash dur={shot.end - shot.start}>
      <AbsoluteFill>
        <StageBackdrop variant={(shot.stage as "dark" | "mid" | "light") ?? "dark"} />
        <HeadlineBlock shot={shot} />
        <div
          style={{
            position: "absolute",
            top: 580,
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
            transform: `translateY(${riseY}px)`,
          }}
        >
          <div style={{ transform: `rotate(${rot}deg)` }}>
            <Parcel barGold={gold} barGrey={grey} ring={index >= 3 && index <= 4 ? ring : 0} outline={index >= 2 ? CYAN : undefined} width={index === 8 ? 900 : 860}>
              {isFinal ? (
                <div
                  style={{
                    position: "absolute",
                    right: 46,
                    bottom: 34,
                    width: 92,
                    height: 150,
                    background: GOLD,
                    clipPath: "polygon(0 0,100% 0,100% 100%,50% 78%,0 100%)",
                    opacity: stampO,
                    transform: `scale(${0.6 + 0.4 * stampO})`,
                    display: "flex",
                    alignItems: "flex-start",
                    justifyContent: "center",
                    paddingTop: 16,
                    fontFamily: FONT,
                    fontWeight: 900,
                    fontSize: 25,
                    color: INK,
                  }}
                >
                  SAVE
                </div>
              ) : null}
            </Parcel>
          </div>
        </div>
        <WordCaption words={wordsInShot(shot)} />
        <SourceTag text="SOURCE · MCDONALD'S FY2025 10-K (SEC, FILED FEB 24 2026)" delay={24} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

/* ---------------- root ---------------- */

export const McdonaldsLandlordReel: FC = () => {
  const frame = useCurrentFrame();
  const fontUrl = staticFile("fonts/Inter-Variable.ttf");
  // Camera continuity lives in each shot's spring fly-in + parcel parallax
  // (no root-level drift: QA showed it cropping the parcel off-frame).
  void frame;
  return (
    <AbsoluteFill style={{ backgroundColor: NAVY, fontFamily: FONT }}>
      <style>{`@font-face{font-family:'Inter';src:url('${fontUrl}') format('truetype');font-weight:100 900;font-style:normal;font-display:swap;}`}</style>
      {/* NOTE: rendered muted; audio_master.wav is muxed externally (bit-clean). */}
      <div style={{ position: "absolute", inset: 0 }}>
        {SHOTS.map((s, i) => (
          <Sequence key={s.id} from={s.start} durationInFrames={s.end - s.start}>
            <ShotStage shot={s} index={i} />
          </Sequence>
        ))}
      </div>
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          background:
            "radial-gradient(ellipse at center, transparent 52%, rgba(0,0,0,0.5) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export { DURATION_IN_FRAMES, FPS };
