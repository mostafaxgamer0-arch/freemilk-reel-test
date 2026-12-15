#!/usr/bin/env python3
"""Studio broadcast vocal chain for VoxCPM2 chunked narration.

Per-chunk edge hygiene (trim dead silence at -45 dB, keep 25 ms lead-in /
40 ms decay, 10 ms fade-in / 12 ms fade-out), beat-aware stitching
(flow 65 ms / pivot 150 ms / reveal 240 ms), then a forward close-mic
broadcast filtergraph (90 Hz highpass, 170/360/3000/6800 Hz EQ + 9.5 kHz
treble air, 3.5:1 compressor) with two-pass loudnorm to -13.5 LUFS /
-1.5 dTP at 48 kHz mono.

CLI:
  python scripts/vocal_chain.py --out final.wav --beats flow,pivot,reveal \
      [--timings-out timings.json] [--verify] [--natural] chunk1.wav chunk2.wav ...
Module:
  stitch_and_master(chunk_paths, beats, out_path, timings_out=None, natural=False) -> dict

--natural: transparent podcast mastering (75 Hz HP, subtle 180 Hz warmth,
light 350 Hz cleanup, gentle 2800 Hz clarity, 1.8:1 glue compressor),
two-pass loudnorm -14.5 LUFS / LRA 8.5 at 48 kHz, breathing-room stitch gaps
(flow 140 ms / pivot 260 ms / reveal 340 ms). Defaults unchanged.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys

for _k, _v in {
    "HF_HOME": r"D:\ai-cache\huggingface",
    "XDG_CACHE_HOME": r"D:\ai-cache\xdg",
    "PIP_CACHE_DIR": r"D:\ai-cache\pip",
    "TMP": r"D:\ai-cache\tmp",
    "TEMP": r"D:\ai-cache\tmp",
    "HF_HUB_DISABLE_SYMMETRY_WARNING": "1",
    "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
}.items():
    os.environ.setdefault(_k, _v)

from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

SR = 48000
BEAT_GAPS_SEC = {"flow": 0.065, "pivot": 0.150, "reveal": 0.240}
EQ_CHAIN = (
    "highpass=f=90,"
    "equalizer=f=170:t=q:w=1.2:g=1.0,"
    "equalizer=f=360:t=q:w=1.3:g=-2.8,"
    "equalizer=f=3000:t=q:w=1.3:g=3.2,"
    "equalizer=f=6800:t=q:w=2.4:g=-1.5,"
    "treble=g=1.8:f=9500:t=q:w=0.8,"
    "acompressor=threshold=-22dB:ratio=3.5:attack=8:release=110:makeup=3"
)
NATURAL_EQ_CHAIN = (
    "highpass=f=75,"
    "equalizer=f=180:t=q:w=1.0:g=1.0,"
    "equalizer=f=350:t=q:w=1.2:g=-1.2,"
    "equalizer=f=2800:t=q:w=1.4:g=1.2,"
    "acompressor=threshold=-22dB:ratio=1.8:attack=18:release=180:makeup=1.5"
)
NATURAL_BEAT_GAPS_SEC = {"flow": 0.140, "pivot": 0.260, "reveal": 0.340}
NATURAL_LOUDNORM = {"I": -14.5, "TP": -1.5, "LRA": 8.5}


def load48(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    if sr != SR:
        g = np.gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


def trim_edges(x: np.ndarray, sr: int = SR, threshold_db: float = -45.0,
               lead_ms: float = 25.0, tail_ms: float = 40.0) -> np.ndarray:
    if x.size == 0:
        return x
    thr = 10 ** (threshold_db / 20.0)
    idx = np.flatnonzero(np.abs(x) > thr)
    if idx.size == 0:
        return x[:0]
    start = max(0, int(idx[0]) - int(round(lead_ms / 1000 * sr)))
    end = min(x.size, int(idx[-1]) + int(round(tail_ms / 1000 * sr)) + 1)
    y = x[start:end].copy()
    # 10 ms fade-in / 12 ms fade-out (click/pop seam prevention)
    n_in = min(y.size // 2, int(round(0.010 * sr)))
    n_out = min(y.size // 2, int(round(0.012 * sr)))
    if n_in > 1:
        y[:n_in] *= np.linspace(0.0, 1.0, n_in, dtype=np.float32)
    if n_out > 1:
        y[-n_out:] *= np.linspace(1.0, 0.0, n_out, dtype=np.float32)
    return y


def measure_wav(path: Path, target_lufs: float = -13.5) -> dict:
    info = sf.info(str(path))
    dur = info.frames / float(info.samplerate)
    x, _sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    peak = float(np.max(np.abs(x))) if np.size(x) else 0.0
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True)
    mi = re.search(r"Integrated loudness:\s*\n\s*I:\s*(-?[\d.]+) LUFS", p.stderr or "")
    mp = re.search(r"True peak:\s*\n\s*Peak:\s*(-?[\d.]+) dBFS", p.stderr or "")
    lufs = float(mi.group(1)) if mi else None
    tp = float(mp.group(1)) if mp else None
    return {
        "duration_sec": round(dur, 4),
        "integrated_lufs": lufs,
        "true_peak_dbtp": tp,
        "sample_peak_dbfs": round(20 * np.log10(peak + 1e-12), 2),
        "clipping": bool(peak >= 0.999),
        "loudness_ok": bool(lufs is not None and abs(lufs - target_lufs) <= 0.5),
        "peak_ok": bool(tp is not None and tp <= -1.3),
    }


def _loudnorm_chain(assembled: Path, out: Path, natural: bool = False, gain_only: bool = False) -> None:
    if gain_only:
        # Zero EQ/compression: single linear gain to -14.5 LUFS, alimiter only
        # if the gained true peak would exceed -1.5 dBTP.
        meas = subprocess.run(
            ["ffmpeg", "-v", "info", "-i", str(assembled), "-af",
             "loudnorm=I=-14.5:TP=-1.5:LRA=8.5:print_format=json", "-f", "null", "-"],
            capture_output=True, text=True)
        measured = None
        blocks = re.findall(r"\{\s*\"input_i\".*?\}", meas.stderr or "", re.DOTALL)
        if blocks:
            try:
                measured = json.loads(blocks[-1])
            except json.JSONDecodeError:
                measured = None
        gain_db = (-14.5 - float(measured["input_i"])) if measured else 0.0
        filt = f"volume={gain_db:.3f}dB"
        if measured and float(measured["input_tp"]) + gain_db > -1.5:
            filt += ",alimiter=limit=0.841393:attack=5:release=50:level=0"
        r = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-i", str(assembled), "-af", filt,
             "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s24le", str(out)],
            capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(f"vocal_chain gain-only ffmpeg failed: {(r.stderr or '')[:1500]}")
        return
    chain = NATURAL_EQ_CHAIN if natural else EQ_CHAIN
    ln = NATURAL_LOUDNORM if natural else {"I": -13.5, "TP": -1.5, "LRA": 5.5}
    meas = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(assembled), "-af",
         f"{chain},loudnorm=I={ln['I']}:TP={ln['TP']}:LRA={ln['LRA']}:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True)
    measured = None
    blocks = re.findall(r"\{\s*\"input_i\".*?\}", meas.stderr or "", re.DOTALL)
    if blocks:
        try:
            measured = json.loads(blocks[-1])
        except json.JSONDecodeError:
            measured = None
    if measured:
        filt = (
            f"{chain},loudnorm=I={ln['I']}:TP={ln['TP']}:LRA={ln['LRA']}"
            f":measured_I={measured.get('input_i')}"
            f":measured_TP={measured.get('input_tp')}"
            f":measured_LRA={measured.get('input_lra')}"
            f":measured_thresh={measured.get('input_thresh')}"
            f":offset={measured.get('target_offset')}:linear=true"
        )
    else:
        print("WARNING: loudnorm measure parse failed; single-pass fallback", file=sys.stderr)
        filt = f"{chain},loudnorm=I={ln['I']}:TP={ln['TP']}:LRA={ln['LRA']}"
    r = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(assembled), "-af", filt,
         "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s24le", str(out)],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"vocal_chain ffmpeg failed: {(r.stderr or '')[:1500]}")


def stitch_and_master(chunk_paths, beats, out_path, timings_out=None, natural: bool = False, gain_only: bool = False) -> dict:
    chunk_paths = [Path(p) for p in chunk_paths]
    if not chunk_paths:
        raise ValueError("no chunks")
    beats = list(beats or [])
    if beats and len(beats) != len(chunk_paths) - 1:
        raise ValueError(f"beats must have n-1={len(chunk_paths)-1} entries, got {len(beats)}")
    while len(beats) < len(chunk_paths) - 1:
        beats.append("flow")
    parts = [trim_edges(load48(p)) for p in chunk_paths]
    gap_map = NATURAL_BEAT_GAPS_SEC if (natural or gain_only) else BEAT_GAPS_SEC
    gaps = [int(round(gap_map.get(b, 0.140 if (natural or gain_only) else 0.090) * SR)) for b in beats]
    total = sum(p.size for p in parts) + sum(gaps)
    joined = np.zeros(total, dtype=np.float32)
    spans = []
    pos = 0
    for i, p in enumerate(parts):
        start = pos
        joined[pos:pos + p.size] += p
        pos += p.size
        end = pos
        spans.append({"index": i + 1, "path": str(chunk_paths[i]),
                      "start": round(start / SR, 4), "end": round(end / SR, 4)})
        if i < len(gaps):
            pos += gaps[i]
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pre = out_path.with_suffix(".pre_master.wav")
    sf.write(pre, joined, SR, subtype="PCM_24")
    pre_dur = joined.size / SR
    try:
        _loudnorm_chain(pre, out_path, natural=natural, gain_only=gain_only)
    finally:
        try:
            pre.unlink()
        except OSError:
            pass
    info = sf.info(str(out_path))
    final_dur = info.frames / float(info.samplerate)
    ratio = (final_dur / pre_dur) if pre_dur > 0 else 1.0
    for s in spans:
        s["start"] = round(s["start"] * ratio, 4)
        s["end"] = round(s["end"] * ratio, 4)
    target = NATURAL_LOUDNORM["I"] if (natural or gain_only) else -13.5
    metrics = measure_wav(out_path, target_lufs=target)
    result = {"out": str(out_path), "sample_rate": int(info.samplerate),
              "duration_sec": round(final_dur, 4), "beats": beats,
              "natural": bool(natural), "gain_only": bool(gain_only), "loudness_target_lufs": target,
              "chunk_spans": spans, **metrics}
    if timings_out:
        Path(timings_out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def main() -> None:
    ap = argparse.ArgumentParser(description="SM7B broadcast vocal chain (trim, beat stitch, master)")
    ap.add_argument("chunks", nargs="+", type=Path)
    ap.add_argument("--beats", default="", help="Comma-separated beat types between chunks: flow|pivot|reveal")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--timings-out", type=Path, default=None)
    ap.add_argument("--verify", action="store_true", help="Include ebur128/peak verification in output")
    ap.add_argument("--natural", action="store_true", help="Transparent podcast mastering (-14.5 LUFS/LRA 8.5, gentle EQ/comp, breathing-room gaps)")
    ap.add_argument("--gain-only", action="store_true", help="Zero EQ/compression: linear gain to -14.5 LUFS, alimiter only if TP ceiling needs it")
    args = ap.parse_args()
    beats = [b.strip().lower() for b in args.beats.split(",") if b.strip()] if args.beats else []
    result = stitch_and_master(args.chunks, beats, args.out, args.timings_out, natural=args.natural, gain_only=args.gain_only)
    if not args.verify:
        result = {k: v for k, v in result.items()
                   if k not in ("integrated_lufs", "true_peak_dbtp", "sample_peak_dbfs", "clipping", "loudness_ok", "peak_ok")}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
