#!/usr/bin/env python3
"""Procedural dynamic music bed generator (numpy + scipy + soundfile).

Generates an original structural bed matched to a voice.json timeline:
dark sub pulse, tension drop-silence with tick, half-time groove, harmonic
lift, payoff hit + ringing tail. Output is 48 kHz stereo, peak-normalized
to -3.0 dBFS, exact length = remotion_frames_30fps/30 (+ --tail seconds).

Usage:
  python scripts/synth_bed.py --voice-json work/<slug>/voice.json \
      [--cues bed_cues.json] --out bed.wav [--seed 7] [--tail 1.0]

Default arc (no --cues), inferred from line count/durations:
  L1 pulse -> L2 drop_silence -> middle lines half_time ->
  second-to-last lift -> last line payoff_hit + ring_tail over the end cadence.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

SR = 48000


def _lp(x: np.ndarray, f: float) -> np.ndarray:
    """Low-pass a mono or stereo array; always returns channels-last 2D."""
    x2 = x[:, None] if x.ndim == 1 else x
    y = sosfilt(butter(2, f / (SR / 2), "low", output="sos"), x2, axis=0)
    return y[:, 0] if x.ndim == 1 else y


def _env(n: int, a: float, d: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-t / d)


def _tone(freq: float, n: int, f2: float | None = None) -> np.ndarray:
    ph = 2 * np.pi * np.cumsum(np.linspace(freq, f2 or freq, n)) / SR
    return np.sin(ph)


def _pulse(n: int, bpm: float, root: float = 55.0) -> np.ndarray:
    """Dark sub-bass rhythmic pulse, low-passed below speech fundamentals."""
    x = np.zeros(n)
    hits = int(n * bpm / 60.0) + 1
    beat = int(SR * 60.0 / bpm)
    for i in range(hits):
        s = i * beat
        if s >= n:
            break
        m = min(int(0.22 * SR), n - s)
        x[s:s + m] += _tone(root, m, root * 0.6) * _env(m, 0.004, 0.09)
    return _lp(x, 240.0)


def _tick_bed(n: int, bpm: float, rng: np.random.Generator) -> np.ndarray:
    """Near-silence tick pulse, BOUNDED (System v2.2): the dead-air portion is
    capped at 2.0s (inside the 1.2-2.6s per-event dropout budget); any longer
    cue span re-enters musically with the half-time groove after a 0.3s fade,
    so active underscore covers >=72% of the reel instead of dead air."""
    cap = min(n, int(2.0 * SR))
    x = np.zeros(n)
    beat = int(SR * 60.0 / bpm)
    seg = int(0.03 * SR)
    for s in range(0, cap - seg, beat):
        x[s:s + seg] += rng.standard_normal(seg) * _env(seg, 0.001, 0.008) * 0.35
    if n > cap:
        tail = _half_time(n - cap)
        fade = np.linspace(0.0, 1.0, min(n - cap, int(0.3 * SR)))
        tail[:len(fade)] *= fade
        x[cap:] += tail
        out = min(cap, int(0.15 * SR))
        if out > 0:
            x[cap - out:cap] *= np.linspace(1.0, 0.25, out)
    return x


def _half_time(n: int, root: float = 65.4, bpm: float | None = None) -> np.ndarray:
    """Half-time groove: sparse low hits + soft harmonic wash."""
    x = np.zeros(n)
    beat = int(SR * (120.0 / bpm if bpm else 1.2))
    for s in range(0, n, beat):
        m = min(int(0.4 * SR), n - s)
        if m <= 0:
            break
        x[s:s + m] += _tone(root, m, root * 0.7) * _env(m, 0.006, 0.16)
    wash = (_tone(root * 2, n) + 0.5 * _tone(root * 3.01, n)) * 0.06
    fade = np.minimum(np.minimum(np.arange(n), n - np.arange(n)) / (0.3 * SR), 1.0)
    return _lp(x * 0.8 + wash * fade, 900.0)


def _lift(n: int, root: float = 65.4) -> np.ndarray:
    """Harmonic lift: rising chord tones without a hard attack."""
    t = np.arange(n) / SR
    ramp = np.linspace(0.0, 1.0, n) ** 1.5
    x = (np.sin(2 * np.pi * root * t) * 0.4
         + np.sin(2 * np.pi * root * 1.5 * t) * 0.3
         + np.sin(2 * np.pi * root * 2 * t) * 0.25) * ramp
    return _lp(x, 1400.0)


def _payoff(n: int, tail_s: float) -> np.ndarray:
    """Low-end impact + resonant ringing decay tail."""
    x = _tone(58, n, 36) * _env(n, 0.002, 0.35) * 0.9
    x += _tone(116, n, 116) * _env(n, 0.003, tail_s * 0.8) * 0.35
    x += _tone(174, n, 174) * _env(n, 0.005, tail_s * 0.6) * 0.2
    o = np.zeros(n)
    o[:] = x
    return _lp(o, 800.0)


def _default_arc(lines: list[dict]) -> list[dict]:
    n = len(lines)
    cues: list[dict] = []

    def at(i: int) -> dict:
        ln = lines[i]
        return {"start": float(ln["start"]), "end": float(ln["end"])}

    if n >= 1:
        cues.append({"type": "pulse", **at(0)})
    if n >= 2:
        cues.append({"type": "drop_silence", **at(1)})
    mid = list(range(2, max(2, n - 2)))
    for i in mid:
        cues.append({"type": "half_time", **at(i)})
    if n >= 3:
        cues.append({"type": "lift", **at(n - 2)})
    if n >= 2:
        cues.append({"type": "payoff_hit", **at(n - 1)})
    if n >= 1:
        cues.append({"type": "ring_tail", "start": float(lines[-1]["end"])})
    return cues


def _tape_stop(n: int, bpm: float, rng: np.random.Generator) -> np.ndarray:
    """Tape-stop: pitched-down chirp into dead silence + sparse clock ticks.
    BOUNDED (System v2.2): silence portion capped at 2.0s per event (budget
    1.2-2.6s); longer spans re-enter with the half-time groove (0.3s fade)."""
    cap = min(n, int(2.0 * SR))
    x = np.zeros(n)
    stop = min(cap, int(0.55 * SR))
    x[:stop] += _tone(220, stop, 30) * _env(stop, 0.002, 0.5) * 0.6
    beat = int(SR * 60.0 / bpm)
    seg = int(0.03 * SR)
    for s in range(stop, cap - seg, beat):
        x[s:s + seg] += rng.standard_normal(seg) * _env(seg, 0.001, 0.008) * 0.3
    if n > cap:
        tail = _half_time(n - cap)
        fade = np.linspace(0.0, 1.0, min(n - cap, int(0.3 * SR)))
        tail[:len(fade)] *= fade
        x[cap:] += tail
        out = min(cap, int(0.15 * SR))
        if out > 0:
            x[cap - out:cap] *= np.linspace(1.0, 0.3, out)
    return x


def _crash_drop(n: int, root: float = 55.0, bpm: float = 96.0) -> np.ndarray:
    """Full beat entry on the anchor word: sub hit + rapid pulse train fades in."""
    x = _tone(root, n, root * 0.7) * _env(n, 0.002, 0.18) * 0.9
    beat = int(SR * 60.0 / bpm)
    for s in range(0, n, beat):
        m = min(int(0.18 * SR), n - s)
        if m <= 0:
            break
        x[s:s + m] += _tone(root * 2, m, root * 1.4) * _env(m, 0.004, 0.07) * 0.7
    return _lp(x, 300.0)


def _varispeed_down(n: int, root: float = 65.4) -> np.ndarray:
    """Dramatic slow-down/freeze: descending tones with lengthening gaps."""
    x = np.zeros(n)
    pos = 0
    freq = root * 2.0
    while pos < n:
        m = min(int(0.35 * SR), n - pos)
        if m <= 0:
            break
        x[pos:pos + m] += _tone(freq, m, freq * 0.94) * _env(m, 0.005, 0.2) * 0.55
        freq *= 0.94
        pos += m + int(0.12 * SR * (1.0 + pos / max(1, n)))
    return _lp(x, 1200.0)


def _key_lift(n: int, root: float = 65.4) -> np.ndarray:
    """Final-act elevation: +1 semitone harmonic lift over a sustained pedal."""
    up = root * (2 ** (1.0 / 12.0))
    t = np.arange(n) / SR
    ramp = np.linspace(0.0, 1.0, n) ** 1.3
    x = (np.sin(2 * np.pi * root * t) * 0.3
         + np.sin(2 * np.pi * up * t) * 0.3
         + np.sin(2 * np.pi * up * 1.5 * t) * 0.22) * ramp
    return _lp(x, 1500.0)


def _pad(n: int, root: float = 55.0) -> np.ndarray:
    """Continuous warm underscore pad (System v2.2): a low harmonic wash under
    every groove segment so active music audibly covers the reel (no dead air
    between sparse pulse hits). Edge-faded to avoid cue-boundary clicks."""
    if n <= 0:
        return np.zeros(0)
    t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * root * t) * 0.5
         + np.sin(2 * np.pi * root * 1.5 * t) * 0.28
         + np.sin(2 * np.pi * root * 2.0 * t) * 0.18) * 0.34
    fi = min(n, int(0.3 * SR))
    x[:fi] *= np.linspace(0.0, 1.0, fi)
    x[-fi:] *= np.linspace(1.0, 0.0, fi)
    return _lp(x, 850.0)


def _assay_percussion(n: int, bpm: float, rng: np.random.Generator, gain: float) -> np.ndarray:
    x = np.zeros(n)
    eighth = SR * 30.0 / bpm
    for i in range(int(n / eighth) + 1):
        start = round(i * eighth)
        m = min(n - start, int(SR * 0.039))
        if m <= 0:
            break
        noise = _lp(rng.standard_normal(m), 900.0)
        x[start:start + m] += gain * (1.0 if i % 4 == 2 else 0.26) * noise * _env(m, 0.003, 0.009)
    return x


def render_segment(kind: str, n: int, rng: np.random.Generator, tail_s: float,
                   bpm: float | None = None) -> np.ndarray:
    if n <= 0 or kind == "silence":
        return np.zeros((max(n, 0), 2))
    if kind == "pulse":
        mono = _pulse(n, bpm or 92.0)
    elif kind == "drop_silence":
        mono = _tick_bed(n, 120.0, rng) * 0.25
    elif kind == "tape_stop_silence":
        mono = _tape_stop(n, 120.0, rng)
    elif kind == "crash_drop":
        mono = _crash_drop(n, bpm=bpm or 96.0)
    elif kind in ("counter_pulse", "climax") and bpm is not None:
        mono = 0.54 * _pulse(n, bpm, 55.0) + 0.28 * _half_time(n, 55.0, bpm)
        if kind == "climax":
            mono += 0.24 * _key_lift(n, 55.0)
    elif kind == "varispeed_down":
        mono = _varispeed_down(n)
    elif kind == "key_lift":
        mono = _key_lift(n)
    elif kind == "half_time":
        mono = _half_time(n, bpm=bpm)
    elif kind == "lift":
        mono = _lift(n)
    elif kind in ("payoff_hit", "ring_tail"):
        mono = _payoff(n, tail_s)
    else:
        mono = np.zeros(n)
    # continuous pad underlay on every non-silence segment (v2.2 active-bed fix);
    # tape_stop/drop_silence heads stay truly sparse by design (bounded 2.0s).
    if kind not in ("tape_stop_silence", "drop_silence"):
        mono = mono + _pad(n, root=55.0 if kind in ("pulse", "crash_drop") else 65.4)
    if bpm is not None:
        if kind in ("pulse", "crash_drop", "counter_pulse", "climax"):
            mono += _assay_percussion(n, bpm, rng, 0.13 if kind == "climax" else 0.085)
        # Edge fade each authored segment so true-silence boundaries never click.
        edge = min(n // 2, int(SR * (0.28 if kind == "ring_tail" else 0.045)))
        if edge:
            ramp = np.linspace(0, 1, edge)
            mono[:edge] *= ramp
            mono[-edge:] *= ramp[::-1]
    return np.stack([mono, mono], axis=1)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice-json", type=Path, required=True)
    ap.add_argument("--cues", type=Path, default=None, help="Optional bed_cues.json; default arc inferred if omitted")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--tail", type=float, default=1.0, help="Extra tail seconds after voice end")
    args = ap.parse_args()

    vj = json.loads(args.voice_json.read_text(encoding="utf-8-sig"))
    lines = vj.get("lines", [])
    frames30 = int(vj.get("remotion_frames_30fps", 0))
    voice_frames_s = frames30 / 30.0 if frames30 else float(vj.get("duration_sec", 0.0))
    total_s = voice_frames_s + args.tail
    bpm = None

    if args.cues and args.cues.exists():
        cues = json.loads(args.cues.read_text(encoding="utf-8-sig"))
        if isinstance(cues, dict):
            if cues.get("profile") == "mcdonalds-v4" and args.voice_json.parent.name == "mcdonalds-v4":
                total_s = float(cues["timelineEndSec"])
                bpm = float(cues["tempo"]["bpm"])
                if total_s != 70.0 or not 40 <= bpm <= 240:
                    ap.error("invalid mcdonalds-v4 timeline length or BPM")
            cues = cues.get("cues", [])
    else:
        cues = _default_arc(lines)
    total_n = int(round(total_s * SR))
    if bpm is not None:
        cursor = 0.0
        allowed = {"pulse", "crash_drop", "half_time", "counter_pulse", "key_lift", "climax", "ring_tail", "silence"}
        for cue in cues:
            s0, s1 = float(cue["start"]), float(cue["end"])
            if cue["type"] not in allowed or not cursor == s0 < s1 <= total_s:
                ap.error("v4 bed cues must be ordered, contiguous and in range")
            cursor = s1
        rests = [cue for cue in cues if cue["type"] == "silence"]
        if (len(rests) != 2 or any(c["end"] - c["start"] > 2.0 for c in rests)
                or not cues or cues[-1]["type"] != "ring_tail" or cursor != 69.8):
            ap.error("v4 bed needs two bounded dropouts and a ring resolve at 69.80s")

    # System v2.2 bound: max 2 true-silence events per reel; any further
    # tape_stop_silence/drop_silence cues are converted to half_time groove.
    _silence_seen = 0
    for cue in cues:
        if str(cue.get("type", "")) in ("tape_stop_silence", "drop_silence", "silence"):
            _silence_seen += 1
            if _silence_seen > 2:
                cue["type"] = "half_time"

    rng = np.random.default_rng(args.seed)
    bed = np.zeros((total_n, 2), dtype=np.float64)
    for cue in cues:
        kind = str(cue.get("type", "pulse"))
        s0 = float(cue.get("start", 0.0))
        s1 = float(cue.get("end", total_s)) if kind != "ring_tail" or bpm is not None else total_s
        i0 = max(0, int(round(s0 * SR)))
        i1 = min(total_n, int(round(s1 * SR)))
        if i1 <= i0:
            continue
        tail_s = total_s - voice_frames_s if bpm is not None else args.tail
        seg = render_segment(kind, i1 - i0, rng, tail_s, bpm)
        bed[i0:i1] += seg

    # Gentle overall fade in/out, then peak-normalize to exactly -3.0 dBFS.
    fi = int(0.15 * SR)
    if fi > 0:
        bed[:fi] *= np.linspace(0, 1, fi)[:, None]
        bed[-fi:] *= np.linspace(1, 0, fi)[:, None]
    peak = float(np.abs(bed).max())
    if peak > 1e-12:
        bed *= (10 ** (-3.0 / 20.0)) / peak

    args.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(args.out, bed.astype(np.float32), SR, subtype="PCM_24")
    print(json.dumps({
        "out": str(args.out), "sample_rate": SR, "duration_sec": round(total_n / SR, 3),
        "peak_dbfs": -3.0, "cues": len(cues), "seed": args.seed,
        "silence_events": _silence_seen,
        "silence_bounded": "tape_stop/drop_silence dead air capped at 2.0s per event (budget 1.2-2.6s, max 2/reel); longer spans re-enter on half_time groove",
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
