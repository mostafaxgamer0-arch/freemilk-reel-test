// Pure deterministic motion math — ported from 3d-animator kit/lib.js.
// Every function is a pure function of its inputs (frame/t in -> value out):
// no clocks, no Math.random(), no state carried between frames. This is what
// lets Remotion render any frame alone, in any order, identically.

export const clamp01 = (x: number): number => Math.min(1, Math.max(0, x));
export const clamp = (x: number, a = 0, b = 1): number => Math.min(b, Math.max(a, x));
export const lerp = (a: number, b: number, k: number): number => a + (b - a) * k;

/** Segment progress: 0 before `a`, 1 after `b`. */
export const seg = (t: number, a: number, b: number): number =>
  b === a ? (t >= a ? 1 : 0) : clamp((t - a) / (b - a));

export const smooth = (k: number): number => k * k * (3 - 2 * k);
export const easeOut = (k: number): number => 1 - Math.pow(1 - k, 3);
export const easeInOut = (k: number): number =>
  k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2;

/** Overshoot then settle (squash, pops, landings): k in 0..1. */
export const backOut = (k: number, s = 1.70158): number =>
  1 + (s + 1) * Math.pow(k - 1, 3) + s * Math.pow(k - 1, 2);

/** Damped spring for a hit at time `a`: 0 before, wobbles, settles at 0. */
export const spring = (t: number, a: number, freq = 7, decay = 6): number =>
  t < a ? 0 : Math.sin((t - a) * freq * Math.PI * 2) * Math.exp(-(t - a) * decay);

/** Low-discrepancy Halton sequence: spreads sub-frame samples evenly. */
export const halton = (i: number, b: number): number => {
  let f = 1;
  let r = 0;
  let n = i;
  while (n > 0) {
    f /= b;
    r += f * (n % b);
    n = Math.floor(n / b);
  }
  return r;
};

/** Seeded "random": same input, same number, every render. */
export const hash = (n: number): number => {
  const s = Math.sin(n * 127.1 + 311.7) * 43758.5453;
  return s - Math.floor(s);
};

/** Cubic ease-in-out segment over a time range (pure). */
export const segEaseInOut = (t: number, a: number, b: number): number =>
  easeInOut(seg(t, a, b));

/** Frame-domain helpers (30 fps default). */
export const frameSeg = (frame: number, a: number, b: number): number =>
  seg(frame, a, b);
