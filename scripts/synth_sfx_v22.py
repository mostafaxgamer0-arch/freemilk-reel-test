#!/usr/bin/env python3
"""System v2.2 curated SFX bank generator -> assets/sfx/ (offline, synthesized).

8 genuinely distinct, organic, warmly filtered foley families x 3 seeded
variants each (pitch x0.94/1.00/1.06 + low-pass variation):
  whoosh_soft, whoosh_tight, thud_architectural, paper_flip, stamp_lock,
  chime_data, riser_subtle, ticker_click (ultra-quiet).
Every sample gets a gentle 1.2-3.8 kHz speech-band carve (-5 dB) baked in so
SFX never fights the narrator. 48 kHz mono PCM16 WAVs (mix.py upmixes).

Usage: python scripts/synth_sfx_v22.py [--out assets/sfx] [--seed 22]
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt, sosfiltfilt

SR = 48000


def _lp(x: np.ndarray, f: float) -> np.ndarray:
    return sosfilt(butter(2, f / (SR / 2), "low", output="sos"), x)


def _band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    return sosfilt(butter(2, [lo / (SR / 2), hi / (SR / 2)], "band", output="sos"), x)


def _carve(x: np.ndarray, dip_db: float = 5.0) -> np.ndarray:
    """Gentle -dip_db across 1.2-3.8 kHz speech band (zero-phase recombine)."""
    band = sosfiltfilt(butter(2, [1200 / (SR / 2), 3800 / (SR / 2)], "band", output="sos"), x)
    g = 10 ** (-dip_db / 20.0)
    return x - band * (1.0 - g)


def _env(n: int, a: float, d: float) -> np.ndarray:
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-t / d)


def _tone(freq: float, n: int, f2: float | None = None) -> np.ndarray:
    ph = 2 * np.pi * np.cumsum(np.linspace(freq, f2 or freq, n)) / SR
    return np.sin(ph)


def _whoosh(dur: float, lo: float, hi: float, seed: int, lp: float) -> np.ndarray:
    n = int(dur * SR)
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(n)
    seg = int(0.03 * SR)
    y = np.zeros(n)
    for i in range(0, n - seg, seg):
        u = i / max(1, n)
        f = lo + (hi - lo) * np.sin(np.pi * u)
        m = min(seg * 2, n - i)
        y[i:i + m] += _band(x[i:i + m], max(f * 0.6, 60), min(f * 1.5, 16000)) * np.hanning(m)
    y *= np.sin(np.pi * np.arange(n) / n) ** 2
    return _lp(y, lp)


def gen(family: str, variant: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed * 100 + variant)
    pf = (0.94, 1.0, 1.06)[variant]          # seeded pitch ladder ±6%
    lf = (0.85, 1.0, 1.12)[variant]          # low-pass variation
    if family == "whoosh_soft":
        x = _whoosh(0.48, 350 * pf, 1900 * pf, seed + variant, 3600 * lf)
    elif family == "whoosh_tight":
        x = _whoosh(0.22, 900 * pf, 3300 * pf, seed + 7 + variant, 5400 * lf)
    elif family == "thud_architectural":
        n = int(0.38 * SR)
        x = _tone(115 * pf, n, 42) * _env(n, 0.003, 0.11) * 0.95
        x += _lp(rng.standard_normal(n) * _env(n, 0.001, 0.03), 320 * lf) * 0.5
        x = _lp(x, 420 * lf)
    elif family == "paper_flip":
        n = int(0.3 * SR)
        x = _band(rng.standard_normal(n), 1700 * pf, 8200 * lf)
        flap = np.sin(np.pi * np.arange(n) / n) ** 1.5
        dip = 1.0 - 0.55 * np.exp(-((np.arange(n) / n - 0.48) ** 2) / 0.004)
        x = x * flap * dip * _env(n, 0.002, 0.5)
        x = _lp(x, 7200 * lf)
    elif family == "stamp_lock":
        n = int(0.32 * SR)
        click = _band(rng.standard_normal(n), 2200 * pf, 7800) * _env(n, 0.0006, 0.012) * 0.9
        thud = _tone(185 * pf, n, 68) * _env(n, 0.002, 0.09) * 0.8
        x = _lp(click + thud, 4600 * lf)
    elif family == "chime_data":
        n = int(0.55 * SR)
        t = np.arange(n) / SR
        base = 659.25 * pf
        x = (np.sin(2 * np.pi * base * t)
             + 0.45 * np.sin(2 * np.pi * base * 1.5 * t)
             + 0.22 * np.sin(2 * np.pi * base * 2.02 * t)) * _env(n, 0.004, 0.22) * 0.6
        x = _lp(x, 4100 * lf)
    elif family == "riser_subtle":
        n = int(0.85 * SR)
        x = _tone(210 * pf, n, 430 * pf) * _env(n, 0.25, 0.55) * 0.5
        x += _band(rng.standard_normal(n), 700 * pf, 2600) * np.linspace(0, 1, n) ** 2 * 0.22
        x = _lp(x, 3100 * lf)
    elif family == "ticker_click":
        n = int(0.045 * SR)
        x = _band(rng.standard_normal(n), 2900 * pf, 8600) * _env(n, 0.0004, 0.006)
        x = _lp(x, 9000 * lf) * 0.8
    else:
        raise ValueError(family)
    x = _carve(x)
    peak = float(np.abs(x).max())
    if peak > 1e-9:
        x = x / peak * (10 ** (-6.0 / 20.0))  # -6 dBFS headroom per sample
    return x.astype(np.float32)


FAMILIES = ["whoosh_soft", "whoosh_tight", "thud_architectural", "paper_flip",
            "stamp_lock", "chime_data", "riser_subtle", "ticker_click"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path("assets/sfx"))
    ap.add_argument("--seed", type=int, default=22)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    written = []
    for fam in FAMILIES:
        for v in range(3):
            name = f"{fam}_0{v + 1}.wav"
            sf.write(args.out / name, gen(fam, v, args.seed), SR, subtype="PCM_16")
            written.append(name)
    print(f"wrote {len(written)} files to {args.out}: " + ", ".join(written))


if __name__ == "__main__":
    main()
