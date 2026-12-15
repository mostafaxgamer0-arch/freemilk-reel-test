import type { FC, ReactNode } from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Sequence,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { DURATION_IN_FRAMES, FPS, SHOTS, VO_LINES } from "./beats";

const NAVY = "#0B0E14";
const CREAM = "#F7EEDD";
const AMBER = "#FFB300";
const CYAN = "#37D6C2";
const INK = "#14181F";
const FONT = "'Inter', 'Segoe UI', system-ui, sans-serif";
const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const expo = Easing.out(Easing.exp);

/* ---------------------------------- atoms ---------------------------------- */

const BlurWords: FC<{
  text: string;
  delay?: number;
  size?: number;
  color?: string;
  weight?: number;
  align?: "center" | "left";
}> = ({ text, delay = 0, size = 74, color = CREAM, weight = 800, align = "center" }) => {
  const frame = useCurrentFrame();
  return (
    <div
      style={{
        fontFamily: FONT,
        fontSize: size,
        fontWeight: weight,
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

const Kicker: FC<{ text: string; delay?: number; color?: string }> = ({
  text,
  delay = 0,
  color = AMBER,
}) => {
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

const Caption: FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      position: "absolute",
      left: 90,
      right: 90,
      bottom: 118,
      textAlign: "center",
      fontFamily: FONT,
      fontSize: 33,
      lineHeight: 1.35,
      color: "rgba(247,238,221,0.72)",
      fontWeight: 500,
    }}
  >
    {text}
  </div>
);

const Stamp: FC<{
  text: string;
  delay: number;
  color?: string;
  size?: number;
  rotate?: number;
  sub?: string;
}> = ({ text, delay, color = CYAN, size = 54, rotate = -11, sub }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: frame - delay, fps, config: { damping: 14, mass: 0.7 } });
  const o = interpolate(frame - delay, [0, 4], [0, 1], clamp);
  if (frame < delay) return null;
  return (
    <div
      style={{
        transform: `rotate(${rotate}deg) scale(${0.6 + 0.4 * s})`,
        opacity: o,
        border: `5px solid ${color}`,
        borderRadius: 14,
        color,
        padding: "10px 22px",
        fontFamily: FONT,
        fontWeight: 900,
        fontSize: size,
        letterSpacing: "0.02em",
        textAlign: "center",
        textTransform: "uppercase",
        background: "rgba(11,14,20,0.35)",
      }}
    >
      {text}
      {sub ? (
        <div style={{ fontSize: size * 0.42, letterSpacing: "0.18em" }}>{sub}</div>
      ) : null}
    </div>
  );
};

const Bokeh: FC = () => {
  const frame = useCurrentFrame();
  const drift = Math.sin(frame / 47) * 10;
  const seats = [18, 30, 68, 82, 12, 88, 44, 58];
  return (
    <AbsoluteFill style={{ overflow: "hidden" }}>
      {seats.map((x, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: `${x}%`,
            top: `${22 + ((i * 37) % 52)}%`,
            width: 150,
            height: 210,
            borderRadius: 46,
            background: i % 3 === 0 ? "rgba(55,214,194,0.10)" : "rgba(255,179,0,0.10)",
            filter: "blur(16px)",
            transform: `translateY(${drift * (i % 3 === 0 ? 1 : -1)}px)`,
          }}
        />
      ))}
      {Array.from({ length: 16 }).map((_, i) => (
        <div
          key={i}
          style={{
            position: "absolute",
            left: `${8 + ((i * 61) % 84)}%`,
            top: `${12 + ((i * 43) % 70)}%`,
            width: 10,
            height: 10,
            borderRadius: 999,
            background: i % 4 === 0 ? CYAN : AMBER,
            opacity: 0.5,
            filter: "blur(2px)",
          }}
        />
      ))}
    </AbsoluteFill>
  );
};

const BoardingPass: FC<{
  dim?: number;
  rotate?: number;
  children?: ReactNode;
  width?: number;
}> = ({ dim = 1, rotate = -4, children, width = 880 }) => (
  <div
    style={{
      width,
      height: width * 0.56,
      background: `linear-gradient(135deg,#FFF6E3 0%,${CREAM} 55%,#EFE0C4 100%)`,
      borderRadius: 30,
      opacity: dim,
      transform: `rotate(${rotate}deg)`,
      boxShadow: "0 42px 90px rgba(0,0,0,0.55)",
      position: "relative",
      overflow: "hidden",
      fontFamily: FONT,
      color: INK,
    }}
  >
    <div style={{ position: "absolute", top: 34, left: 40, right: 300 }}>
      <div style={{ fontSize: 30, letterSpacing: "0.3em", fontWeight: 700, color: "#8A7A5C" }}>
        BOARDING PASS · BANK LEDGER
      </div>
      <div style={{ fontSize: 62, fontWeight: 900, marginTop: 18, letterSpacing: "-0.02em" }}>
        GATE → BANK
      </div>
      <div style={{ fontSize: 34, marginTop: 14, color: "#5C5546", fontWeight: 600 }}>
        Passenger&nbsp;&nbsp;<b style={{ color: INK }}>YOU / CARDHOLDER</b>
      </div>
      <div style={{ display: "flex", gap: 8, marginTop: 42 }}>
        {Array.from({ length: 26 }).map((_, i) => (
          <div key={i} style={{ width: i % 3 === 0 ? 5 : 11, height: 54, background: INK, opacity: 0.75 }} />
        ))}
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
        fontSize: 27,
        letterSpacing: "0.14em",
      }}
    >
      STUB
      <div style={{ fontSize: 24, marginTop: 10, letterSpacing: "0.05em" }}>MILES ·· PAID ·· CASH</div>
    </div>
    {children}
  </div>
);

const ExitSquash: FC<{ dur: number; children: ReactNode }> = ({ dur, children }) => {
  const frame = useCurrentFrame();
  const local = dur - frame;
  const s = local <= 8 ? interpolate(local, [0, 8], [0.92, 1], clamp) : 1;
  return <div style={{ transform: `scale(${s})`, width: "100%", height: "100%" }}>{children}</div>;
};

const HeadlineBlock: FC<{ kicker: string; l1: string; l2?: string; d1?: number; d2?: number }> = ({
  kicker,
  l1,
  l2,
  d1 = 8,
  d2 = 48,
}) => (
  <div style={{ position: "absolute", top: 150, left: 70, right: 70 }}>
    <Kicker text={kicker} delay={d1} />
    <div style={{ marginTop: 26 }}>
      <BlurWords text={l1} delay={d1 + 6} size={80} />
      {l2 ? (
        <div style={{ marginTop: 6 }}>
          <BlurWords text={l2} delay={d2} size={80} color={AMBER} />
        </div>
      ) : null}
    </div>
  </div>
);

/* ---------------------------------- shots ---------------------------------- */

const Shot1: FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const fly = spring({ frame, fps, config: { damping: 16, mass: 0.9 } });
  const y = interpolate(fly, [0, 1], [640, 0]);
  const rot = interpolate(fly, [0, 1], [-13, -4]);
  return (
    <ExitSquash dur={165}>
      <AbsoluteFill>
        <Bokeh />
        <HeadlineBlock kicker="WHEN FLYING STOPPED" l1="Miles." l2="Not planes." d1={96} d2={128} />
        <div
          style={{
            position: "absolute",
            top: 560,
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
            transform: `translateY(${y}px) rotate(${rot - -4}deg)`,
          }}
        >
          <div style={{ transform: `rotate(${rot}deg)` }}>
            <BoardingPass rotate={0}>
              <div style={{ position: "absolute", right: 40, bottom: 42 }}>
                <Stamp text="$10B against miles" delay={100} />
              </div>
            </BoardingPass>
          </div>
        </div>
        <Caption text={VO_LINES[0]} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

const Shot2: FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const rise = spring({ frame: frame - 44, fps, config: { damping: 15, mass: 0.8 } });
  const y = interpolate(rise, [0, 1], [520, 0]);
  const dim = interpolate(frame, [30, 60], [1, 0.45], clamp);
  return (
    <ExitSquash dur={94}>
      <AbsoluteFill>
        <Bokeh />
        <HeadlineBlock kicker="YOU WEREN'T THE CUSTOMER" l1="Your card was." d1={52} />
        <div style={{ position: "absolute", top: 620, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <BoardingPass dim={dim} rotate={-6} width={820} />
        </div>
        <div
          style={{
            position: "absolute",
            top: 760,
            left: 0,
            right: 0,
            display: "flex",
            justifyContent: "center",
            transform: `translateY(${y}px)`,
          }}
        >
          <div
            style={{
              width: 760,
              height: 470,
              borderRadius: 36,
              background: "linear-gradient(135deg,#1B2230,#0E141F 60%,#243044)",
              border: "2px solid rgba(55,214,194,0.55)",
              boxShadow: "0 40px 90px rgba(0,0,0,0.6)",
              padding: 44,
              fontFamily: FONT,
              color: CREAM,
            }}
          >
            <div style={{ width: 96, height: 68, borderRadius: 12, background: `linear-gradient(135deg,${AMBER},#FFD35C)` }} />
            <div style={{ fontSize: 40, fontWeight: 800, marginTop: 54, letterSpacing: "0.06em" }}>YOUR CARD</div>
            <div style={{ fontSize: 30, color: "rgba(247,238,221,0.65)", marginTop: 14, letterSpacing: "0.22em" }}>
              ···· ···· ···· 2025
            </div>
            <div style={{ fontSize: 28, color: CYAN, marginTop: 26, fontWeight: 700 }}>THE ONE THEY WERE CHASING</div>
          </div>
        </div>
        <Caption text={VO_LINES[1]} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

const Shot3: FC = () => {
  const frame = useCurrentFrame();
  const count = interpolate(frame, [18, 105], [0, 8.2], { ...clamp, easing: expo });
  const stampBounce = frame >= 112 ? 1 + 0.08 * Math.exp(-(frame - 112) / 10) * Math.sin((frame - 112) / 3) : 1;
  return (
    <ExitSquash dur={201}>
      <AbsoluteFill>
        <Bokeh />
        <HeadlineBlock kicker="DELTA · 2025" l1="Amex paid Delta" l2="$8.2 billion" d1={8} d2={78} />
        <div style={{ position: "absolute", top: 640, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <BoardingPass rotate={-3}>
            <div style={{ position: "absolute", left: 44, bottom: 40, fontFamily: FONT }}>
              <div style={{ fontSize: 26, letterSpacing: "0.24em", color: "#8A7A5C", fontWeight: 700 }}>CARD PARTNERSHIP LEDGER</div>
              <div style={{ fontSize: 92, fontWeight: 900, color: INK }}>${count.toFixed(1)}B</div>
            </div>
            <div style={{ position: "absolute", right: 120, bottom: 44, transform: `scale(${stampBounce})` }}>
              <Stamp text="Paid" delay={112} size={64} />
            </div>
          </BoardingPass>
        </div>
        {Array.from({ length: 20 }).map((_, i) => {
          const fall = interpolate((frame + i * 13) % 95, [0, 95], [-40, 520], clamp);
          return (
            <div
              key={i}
              style={{
                position: "absolute",
                left: `${18 + ((i * 67) % 64)}%`,
                top: 480 + fall,
                width: 14,
                height: 14,
                borderRadius: 999,
                background: CYAN,
                opacity: 0.75,
              }}
            />
          );
        })}
        <Caption text={VO_LINES[2]} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

const Shot4: FC = () => {
  const frame = useCurrentFrame();
  const lineW = interpolate(frame, [30, 135], [0, 640], { ...clamp, easing: expo });
  return (
    <ExitSquash dur={188}>
      <AbsoluteFill>
        <Bokeh />
        <HeadlineBlock kicker="AMERICAN · SAME YEAR" l1="$6.2 billion" l2="in loyalty cash" d1={8} d2={62} />
        <div style={{ position: "absolute", top: 650, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
          <BoardingPass rotate={3}>
            <div style={{ position: "absolute", left: 44, bottom: 52, fontFamily: FONT }}>
              <div style={{ fontSize: 24, letterSpacing: "0.22em", color: "#8A7A5C", fontWeight: 700 }}>LOYALTY CASH LEDGER</div>
              <div style={{ width: lineW, height: 16, background: CYAN, borderRadius: 99, marginTop: 18 }} />
              <div style={{ width: 640, height: 3, background: "rgba(20,24,31,0.25)", marginTop: -9 }} />
            </div>
            <div style={{ position: "absolute", right: 44, bottom: 52 }}>
              <Stamp text="$6.2B" delay={66} color={AMBER} size={58} />
            </div>
            <div style={{ position: "absolute", right: 230, bottom: 150 }}>
              <Stamp text="Your spend" delay={138} color={CYAN} size={34} rotate={7} />
            </div>
          </BoardingPass>
        </div>
        <Caption text={VO_LINES[3]} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

const Shot5: FC = () => {
  const frame = useCurrentFrame();
  const tip = interpolate(frame, [55, 130], [-6, 11], { ...clamp, easing: expo });
  const pinS = interpolate(frame, [82, 96], [0.4, 1], clamp);
  const tagSwing = frame > 150 ? Math.sin((frame - 150) / 9) * Math.exp(-(frame - 150) / 38) * 10 : 0;
  return (
    <ExitSquash dur={243}>
      <AbsoluteFill>
        <Bokeh />
        <HeadlineBlock kicker="UNITED · 2020" l1="$6.8B borrowed" l2="~$22B value" d1={8} d2={120} />
        {/* balance scale */}
        <div style={{ position: "absolute", top: 720, left: 190, right: 190, height: 620 }}>
          <div style={{ position: "absolute", left: "50%", top: 30, width: 14, height: 430, marginLeft: -7, background: "#3A4356", borderRadius: 99 }} />
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: 44,
              height: 14,
              background: "#4A5568",
              borderRadius: 99,
              transform: `rotate(${tip}deg)`,
              transformOrigin: "50% 50%",
            }}
          />
          {/* loan weights (left pan) */}
          <div style={{ position: "absolute", left: 40, top: 150 - tip * 5 }}>
            {[0, 1, 2].map((i) => (
              <div
                key={i}
                style={{
                  width: 240 - i * 24,
                  height: 66,
                  marginBottom: 10,
                  marginLeft: i * 12,
                  borderRadius: 12,
                  background: i === 0 ? AMBER : "#8A6D1F",
                  color: INK,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  fontFamily: FONT,
                  fontWeight: 900,
                  fontSize: 32,
                  opacity: interpolate(frame, [36 + i * 16, 48 + i * 16], [0, 1], clamp),
                  transform: `translateY(${interpolate(frame, [36 + i * 16, 52 + i * 16], [60, 0], clamp)}px)`,
                }}
              >
                {i === 0 ? "$6.8B LOAN" : "·"}
              </div>
            ))}
          </div>
          {/* value tag (right pan) */}
          <div
            style={{
              position: "absolute",
              right: 40,
              top: 150 + tip * 5,
              width: 290,
              padding: "20px 18px",
              borderRadius: 16,
              background: CREAM,
              color: INK,
              fontFamily: FONT,
              fontWeight: 900,
              fontSize: 38,
              textAlign: "center",
              transform: `rotate(${tagSwing}deg) scale(${frame >= 130 ? 1 + 0.1 * Math.exp(-(frame - 130) / 12) * Math.sin((frame - 130) / 4) : 1})`,
              opacity: interpolate(frame, [130, 145], [0, 1], clamp),
            }}
          >
            ~$22B VALUE
            <div style={{ fontSize: 22, fontWeight: 700, color: "#8A7A5C", letterSpacing: "0.16em" }}>MILEAGEPLUS</div>
          </div>
          {/* collateral pin through mini pass */}
          <div
            style={{
              position: "absolute",
              left: 90,
              top: 430,
              transform: `scale(${pinS})`,
              opacity: interpolate(frame, [82, 96], [0, 1], clamp),
            }}
          >
            <BoardingPass width={420} rotate={-3}>
              <div
                style={{
                  position: "absolute",
                  left: "50%",
                  top: -18,
                  width: 22,
                  height: 300,
                  marginLeft: -11,
                  borderRadius: 999,
                  background: CYAN,
                }}
              />
            </BoardingPass>
          </div>
          <div style={{ position: "absolute", left: "50%", bottom: -40, width: 300, height: 18, marginLeft: -150, background: "#3A4356", borderRadius: 99 }} />
        </div>
        <Caption text={VO_LINES[4]} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

const IconBubble: FC<{ label: string; glyph: ReactNode; onAt: number; color: string }> = ({
  label,
  glyph,
  onAt,
  color,
}) => {
  const frame = useCurrentFrame();
  const o = interpolate(frame, [onAt, onAt + 14], [0.28, 1], clamp);
  const s = interpolate(frame, [onAt, onAt + 14], [0.85, 1], clamp);
  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14, opacity: o, transform: `scale(${s})` }}>
      <div
        style={{
          width: 190,
          height: 190,
          borderRadius: 999,
          border: `5px solid ${color}`,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          background: "rgba(247,238,221,0.95)",
          boxShadow: frame >= onAt ? `0 0 ${26 + 10 * Math.sin((frame - onAt) / 6)}px ${color}` : "none",
          transform: frame > onAt && frame < onAt + 18 ? `scale(${1 + 0.06 * Math.sin((frame - onAt) / 3)})` : "scale(1)",
        }}
      >
        {glyph}
      </div>
      <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 32, color: CREAM, letterSpacing: "0.14em" }}>{label}</div>
    </div>
  );
};

const Shot6: FC = () => {
  const frame = useCurrentFrame();
  const swipeX = interpolate(frame, [14, 56], [-430, 430], { ...clamp, easing: expo });
  const cashH = interpolate(frame, [118, 148], [18, 120], { ...clamp, easing: expo });
  const pushIn = interpolate(frame, [0, 110], [1, 1.16], clamp);
  const drift = frame * 0.35;
  return (
    <ExitSquash dur={171}>
      <AbsoluteFill>
        <Bokeh />
        <HeadlineBlock kicker="THE LOOP, EVERY DAY" l1="You swipe." l2="Bank pays today." d1={8} d2={96} />
        <div style={{ position: "absolute", top: 660, left: 0, right: 0, display: "flex", justifyContent: "center", transform: `scale(${pushIn}) translateX(${-drift}px) translateY(${drift * 0.4}px)` }}>
          <BoardingPass rotate={-2}>
            {/* swipe groove */}
            <div style={{ position: "absolute", left: 60, right: 270, top: "58%", height: 18, borderRadius: 99, background: "rgba(20,24,31,0.28)" }} />
            <div
              style={{
                position: "absolute",
                left: "38%",
                top: "46%",
                width: 250,
                height: 150,
                borderRadius: 18,
                background: "linear-gradient(135deg,#2A3448,#141B28)",
                border: "2px solid rgba(55,214,194,0.6)",
                transform: `translateX(${swipeX}px) rotate(4deg)`,
                boxShadow: "0 18px 40px rgba(0,0,0,0.4)",
              }}
            />
          </BoardingPass>
        </div>
        <div style={{ position: "absolute", top: 1250, left: 150, right: 150, display: "flex", justifyContent: "center", gap: 70 }}>
          <IconBubble
            onAt={40}
            color={AMBER}
            label="YOU SWIPE"
            glyph={
              <div style={{ width: 74, height: 52, borderRadius: 10, border: "6px solid #14181F", position: "relative" }}>
                <div style={{ position: "absolute", left: 0, top: 10, width: "100%", height: 8, background: "#14181F" }} />
              </div>
            }
          />
          <IconBubble
            onAt={78}
            color={CYAN}
            label="BANK BUYS"
            glyph={
              <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 52, color: "#14181F" }}>$</div>
            }
          />
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 14, opacity: interpolate(frame, [118, 132], [0.28, 1], clamp) }}>
            <div style={{ width: 190, height: 190, borderRadius: 999, border: `5px solid ${CYAN}`, background: "rgba(247,238,221,0.95)", display: "flex", alignItems: "flex-end", justifyContent: "center", overflow: "hidden", boxShadow: frame >= 118 ? `0 0 ${26 + 10 * Math.sin((frame - 118) / 6)}px ${CYAN}` : "none", transform: frame > 118 && frame < 136 ? `scale(${1 + 0.06 * Math.sin((frame - 118) / 3)})` : "scale(1)" }}>
              <div style={{ width: 104, height: cashH * 1.25, background: AMBER, borderRadius: "8px 8px 0 0" }} />
            </div>
            <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 32, color: CREAM, letterSpacing: "0.14em" }}>CASH TODAY</div>
          </div>
        </div>
        <Caption text={VO_LINES[5]} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

const Shot7: FC = () => {
  const frame = useCurrentFrame();
  const tear = interpolate(frame, [18, 62], [0, 1], { ...clamp, easing: expo });
  const pushIn = interpolate(frame, [0, 110], [1, 1.2], clamp);
  const drift7 = frame * 0.3;
  return (
    <ExitSquash dur={164}>
      <AbsoluteFill>
        <Bokeh />
        <HeadlineBlock kicker="MONTHS LATER" l1="…a seat beside" l2="strangers" d1={8} d2={84} />
        {/* seat map */}
        <div
          style={{
            position: "absolute",
            top: 640,
            right: 150,
            transform: `scale(${pushIn})`,
            transformOrigin: "100% 0%",
            width: 430,
            padding: 30,
            borderRadius: 26,
            background: "rgba(247,238,221,0.08)",
            border: "2px solid rgba(247,238,221,0.22)",
          }}
        >
          <div style={{ fontFamily: FONT, color: CREAM, fontWeight: 800, letterSpacing: "0.2em", fontSize: 26, marginBottom: 18 }}>
            SEAT MAP
          </div>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(6, 52px)", gap: 14 }}>
            {Array.from({ length: 24 }).map((_, i) => {
              const on = interpolate(frame, [58 + i * 2, 66 + i * 2], [0, 1], clamp);
              const taken = i % 5 === 2;
              return (
                <div
                  key={i}
                  style={{
                    width: 58,
                    height: 58,
                    borderRadius: 15,
                    background: taken ? "rgba(247,238,221,0.38)" : AMBER,
                    opacity: 0.25 + 0.75 * on,
                    transform: `scale(${0.6 + 0.5 * on})`,
                    boxShadow: on >= 1 ? `0 0 12px ${taken ? "rgba(247,238,221,0.5)" : AMBER}` : "none",
                  }}
                />
              );
            })}
          </div>
        </div>
        {/* tearing stub */}
        <div style={{ position: "absolute", top: 700, left: 70, transform: `rotate(${-4 - tear * 13}deg) translateY(${tear * 120 + drift7 * 0.4}px) translateX(${-drift7}px) scale(${pushIn})`, transformOrigin: "0% 0%" }}>
          <BoardingPass width={560} rotate={0}>
            <div
              style={{
                position: "absolute",
                right: 26,
                bottom: 30,
                fontFamily: FONT,
                fontWeight: 900,
                color: AMBER,
                fontSize: 34,
                opacity: tear,
              }}
            >
              REDEEMED
            </div>
          </BoardingPass>
        </div>
        {/* window lights chase */}
        <div style={{ position: "absolute", left: 90, right: 90, bottom: 300, display: "flex", justifyContent: "space-between" }}>
          {Array.from({ length: 9 }).map((_, i) => (
            <div
              key={i}
              style={{
                width: 26,
                height: 26,
                borderRadius: 999,
                background: CYAN,
                boxShadow: interpolate(frame, [104 + i * 7, 116 + i * 7], [0.15, 1], clamp) >= 1 ? "0 0 18px #37D6C2" : "none",
                opacity: interpolate(frame, [104 + i * 7, 116 + i * 7], [0.15, 1], clamp),
              }}
            />
          ))}
        </div>
        <Caption text={VO_LINES[6]} />
      </AbsoluteFill>
    </ExitSquash>
  );
};

const Shot8: FC = () => {
  const frame = useCurrentFrame();
  const seal = interpolate(frame, [96, 112], [0, 1], clamp);
  return (
    <AbsoluteFill>
      <Bokeh />
      <div style={{ position: "absolute", top: 150, left: 120, right: 120 }}>
        <Kicker text="SAVE THIS BEFORE YOUR NEXT CARD SIGNUP" delay={104} />
      </div>
      <div style={{ position: "absolute", top: 430, left: 0, right: 0, display: "flex", justifyContent: "center" }}>
        <BoardingPass rotate={0} width={900}>
          <div style={{ position: "absolute", left: 44, top: 330, display: "flex", gap: 10, opacity: 0.6 }}>
            {["$10B", "$8.2B", "$6.2B", "COLLATERAL"].map((t) => (
              <span key={t} style={{ border: "3px solid rgba(20,24,31,0.6)", borderRadius: 10, padding: "4px 10px", fontFamily: FONT, fontWeight: 800, fontSize: 20, color: "rgba(20,24,31,0.75)", whiteSpace: "nowrap" }}>
                {t}
              </span>
            ))}
          </div>
          {/* bookmark seal */}
          <div
            style={{
              position: "absolute",
              right: 46,
              bottom: 34,
              width: 92,
              height: 150,
              background: AMBER,
              clipPath: "polygon(0 0,100% 0,100% 100%,50% 78%,0 100%)",
              opacity: seal,
              transform: `scale(${0.6 + 0.4 * seal})`,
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
        </BoardingPass>
      </div>
      <div style={{ position: "absolute", top: 1080, left: 130, right: 130 }}>
        <BlurWords text="The plane is the storefront," delay={12} size={66} />
        <div style={{ marginTop: 8 }}>
          <BlurWords text="and the miles are the bank." delay={72} size={66} color={AMBER} />
        </div>
      </div>
      <Caption text={VO_LINES[7]} />
    </AbsoluteFill>
  );
};

/* ---------------------------------- root ---------------------------------- */

const SCENES: FC[] = [Shot1, Shot2, Shot3, Shot4, Shot5, Shot6, Shot7, Shot8];

export const AirlineBanksReel: FC = () => {
  const frame = useCurrentFrame();
  // ONE continuous camera: expo-out opening drift into a gentle push, never
  // reversing; clamped at shot-8 start so the end card arrives flat (no drift).
  const camScale = interpolate(frame, [0, 1228], [1.0, 1.13], { ...clamp, easing: expo });
  const camX = interpolate(frame, [0, 1228], [0, -34], clamp);
  const camY = interpolate(frame, [0, 1228], [0, 46], clamp);
  return (
    <AbsoluteFill style={{ backgroundColor: NAVY, fontFamily: FONT }}>
      <Audio src={staticFile("audio/airline-banks/mixed.wav")} />
      <div
        style={{
          position: "absolute",
          inset: -70,
          transform: `scale(${camScale}) translate(${camX}px, ${camY}px)`,
        }}
      >
        {SHOTS.map((s, i) => {
          const Scene = SCENES[i];
          return (
            <Sequence key={s.id} from={s.start} durationInFrames={s.end - s.start}>
              <Scene />
            </Sequence>
          );
        })}
      </div>
      {/* vignette */}
      <AbsoluteFill
        style={{
          pointerEvents: "none",
          background: "radial-gradient(ellipse at center, transparent 52%, rgba(0,0,0,0.5) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

export { DURATION_IN_FRAMES, FPS };
