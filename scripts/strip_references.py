#!/usr/bin/env python3
"""Strip user voice references to pure, dry, silence-free vocal-timbre cores.

For each input in a references folder: FFmpeg pre-clean (48k mono, 95 Hz
highpass, 13.5 kHz lowpass, afftdn, aggressive silenceremove, dynaudnorm,
loudnorm -16 LUFS), then isolate the purest core window (5.5-8.5 s, scored
by RMS stability + 1.5-4 kHz / 100-350 Hz presence ratio) with 15 ms fades,
measure acoustic DNA (median voiced F0, F0 IQR, speaking rate via stable-ts,
spectral brightness) and assign roles deepest / brightest / most_expressive /
fastest_crisp. Writes stripped WAVs + manifest.json.

Usage:
  python scripts/strip_references.py [--in "D:/ai-cache/tmp/references by user"] \
      [--out D:/ai-cache/tmp/stripped_refs] [--no-transcribe]
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
from pathlib import Path

for _k, _v in {
    "HF_HOME": r"D:\ai-cache\huggingface",
    "XDG_CACHE_HOME": r"D:\ai-cache\xdg",
    "PIP_CACHE_DIR": r"D:\ai-cache\pip",
    "TMP": r"D:\ai-cache\tmp",
    "TEMP": r"D:\ai-cache\tmp",
    "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
}.items():
    os.environ.setdefault(_k, _v)

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

SR = 48000
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".mp4", ".mkv", ".mov", ".webm"}
PRECLEAN_AF = (
    "highpass=f=95,lowpass=f=13500,afftdn=nf=-25:tn=1,"
    "silenceremove=start_periods=1:start_silence=0.05:start_threshold=-40dB:"
    "stop_periods=-1:stop_duration=0.18:stop_threshold=-40dB,"
    "dynaudnorm=f=120:g=11:p=0.9,loudnorm=I=-16:TP=-1.5:LRA=5"
)


def run(cmd, timeout=900):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"command failed ({r.returncode}): {' '.join(map(str, cmd[:6]))}...\n{(r.stderr or '')[-2000:]}")
    return r


def probe_duration(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "json", str(path)])
    return float(json.loads(r.stdout)["format"]["duration"])


def preclean(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1",
         "-ar", str(SR), "-af", PRECLEAN_AF, "-c:a", "pcm_s24le", str(dst)])


def load_mono(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    if sr != SR:
        g = np.gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


def band_energy_db(seg: np.ndarray, sr: int = SR) -> tuple[float, float]:
    """Welch-ish band energies: presence 1.5-4k vs mud 100-350 Hz (dB each)."""
    if seg.size < 2048:
        seg = np.pad(seg, (0, 2048 - seg.size))
    win = np.hanning(2048).astype(np.float32)
    acc = np.zeros(1025)
    cnt = 0
    for i in range(0, max(1, seg.size - 2047), 1024):
        frame = seg[i:i + 2048]
        if frame.size < 2048:
            frame = np.pad(frame, (0, 2048 - frame.size))
        acc += np.abs(np.fft.rfft(frame * win)) ** 2
        cnt += 1
    psd = acc / max(1, cnt)
    freqs = np.fft.rfftfreq(2048, 1.0 / sr)
    def band(lo, hi):
        m = (freqs >= lo) & (freqs < hi)
        return float(np.sum(psd[m]))
    pres = band(1500, 4000)
    mud = band(100, 350)
    return (10 * math.log10(pres + 1e-18), 10 * math.log10(mud + 1e-18))


def frame_rms(seg: np.ndarray, frame_ms: float = 50.0) -> np.ndarray:
    n = max(1, int(round(frame_ms / 1000 * SR)))
    nf = seg.size // n
    if nf == 0:
        return np.array([float(np.sqrt(np.mean(seg ** 2) + 1e-18))])
    frames = seg[:nf * n].reshape(nf, n)
    return np.sqrt(np.mean(frames.astype(np.float64) ** 2, axis=1) + 1e-18)


def score_window(seg: np.ndarray) -> dict:
    rms = frame_rms(seg)
    mean_rms = float(np.mean(rms)) if rms.size else 0.0
    cv = float(np.std(rms) / mean_rms) if mean_rms > 1e-12 else 9.9
    peak_rms = float(np.max(rms)) if rms.size else 1e-12
    voiced_frac = float(np.mean(rms > max(peak_rms * 0.18, 1e-5))) if rms.size else 0.0
    pres_db, mud_db = band_energy_db(seg)
    presence_ratio_db = pres_db - mud_db
    clip_frac = float(np.mean(np.abs(seg) >= 0.999)) if seg.size else 0.0
    # Higher is cleaner: presence + voiced coverage, penalize instability/clipping.
    score = presence_ratio_db + 6.0 * voiced_frac - 10.0 * min(cv, 2.0) - 200.0 * clip_frac
    return {
        "score": round(score, 4),
        "presence_ratio_db": round(presence_ratio_db, 3),
        "presence_band_db": round(pres_db, 3),
        "mud_band_db": round(mud_db, 3),
        "rms_cv": round(cv, 4),
        "voiced_fraction": round(voiced_frac, 4),
        "window_rms_dbfs": round(20 * math.log10(mean_rms + 1e-12), 2),
        "clipping_fraction": clip_frac,
    }


def best_window(x: np.ndarray, length_sec: float, step_sec: float = 0.25) -> dict:
    total = x.size / SR
    L = min(length_sec, total)
    n = int(round(L * SR))
    step = max(1, int(round(step_sec * SR)))
    starts = list(range(0, max(1, x.size - n + 1), step))
    if starts[-1] != x.size - n:
        starts.append(max(0, x.size - n))
    best = None
    for s in starts:
        seg = x[s:s + n]
        if seg.size < n:
            seg = np.pad(seg, (0, n - seg.size))
        m = score_window(seg)
        if best is None or m["score"] > best["metrics"]["score"]:
            best = {"start_sec": round(s / SR, 4), "end_sec": round((s + n) / SR, 4),
                    "duration_sec": round(n / SR, 4), "metrics": m}
    return best


def apply_fades(seg: np.ndarray, fade_ms: float = 15.0) -> np.ndarray:
    out = np.array(seg, dtype=np.float32, copy=True)
    n = min(out.size // 2, int(round(fade_ms / 1000 * SR)))
    if n > 1:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        out[:n] *= ramp
        out[-n:] *= ramp[::-1]
    return out


def estimate_f0(x: np.ndarray) -> dict:
    """Autocorrelation F0 per 40 ms frame (hop 20 ms) at 16 kHz, voiced-only stats."""
    sr16 = 16000
    g = np.gcd(SR, sr16)
    y = resample_poly(x, sr16 // g, SR // g).astype(np.float32)
    frame = int(0.040 * sr16)
    hop = int(0.020 * sr16)
    lo = int(sr16 / 320)   # 320 Hz max
    hi = int(sr16 / 70)    # 70 Hz min
    f0s, voiced = [], 0
    total = 0
    peak = float(np.max(np.abs(y))) if y.size else 0.0
    for i in range(0, max(0, y.size - frame), hop):
        seg = y[i:i + frame].astype(np.float64)
        total += 1
        rms = float(np.sqrt(np.mean(seg ** 2) + 1e-18))
        if rms < max(peak * 0.08, 1e-4):
            continue
        seg = seg - np.mean(seg)
        seg = seg * np.hanning(frame)
        corr = np.correlate(seg, seg, mode="full")[frame - 1:]
        if corr[0] <= 1e-12:
            continue
        corr = corr / corr[0]
        seg_corr = corr[lo:hi + 1]
        if seg_corr.size == 0:
            continue
        k = int(np.argmax(seg_corr)) + lo
        if corr[k] < 0.35:
            continue
        # parabolic interpolation around peak
        shift = 0.0
        if 0 < k < corr.size - 1:
            a, b, c = corr[k - 1], corr[k], corr[k + 1]
            denom = (a - 2 * b + c)
            if denom != 0:
                shift = 0.5 * (a - c) / denom
        f0s.append(sr16 / (k + shift))
        voiced += 1
    if not f0s:
        return {"median_f0_hz": None, "f0_iqr_hz": None, "voiced_frames": 0,
                "total_frames": total, "voiced_fraction_f0": 0.0}
    arr = np.array(f0s)
    return {
        "median_f0_hz": round(float(np.median(arr)), 2),
        "f0_iqr_hz": round(float(np.percentile(arr, 75) - np.percentile(arr, 25)), 2),
        "f0_p25_hz": round(float(np.percentile(arr, 25)), 2),
        "f0_p75_hz": round(float(np.percentile(arr, 75)), 2),
        "voiced_frames": int(voiced),
        "total_frames": int(total),
        "voiced_fraction_f0": round(voiced / max(1, total), 4),
    }


def transcribe_words(path: Path, model) -> dict:
    """stable-ts (faster-whisper) transcription; returns text + word count.

    Audio is decoded here (soundfile -> 16 kHz float32 ndarray) and passed as
    an array: passing a file path hits faster-whisper's PyAV decode, which is
    broken in this env (av.open() rejects metadata_errors=...).
    """
    x, sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    if sr != 16000:
        g = np.gcd(sr, 16000)
        x = resample_poly(x, 16000 // g, sr // g).astype(np.float32)
    result = None
    errors = []
    for kwargs in ({"language": "en", "word_timestamps": True},
                   {"language": "en"},
                   {}):
        try:
            result = model.transcribe(x, **kwargs)
            break
        except TypeError as e:
            errors.append(str(e))
            continue
    if result is None:
        raise RuntimeError(f"stable-ts transcribe failed: {errors}")
    words = []
    text_parts = []
    segs = getattr(result, "segments", None) or (result if isinstance(result, list) else [])
    for seg in segs:
        seg_words = seg.get("words") if isinstance(seg, dict) else getattr(seg, "words", None)
        seg_text = seg.get("text") if isinstance(seg, dict) else getattr(seg, "text", "")
        if seg_text:
            text_parts.append(str(seg_text).strip())
        if seg_words:
            for w in seg_words:
                wt = w.get("word") if isinstance(w, dict) else getattr(w, "word", "")
                if wt:
                    words.append(str(wt).strip())
    if not words and hasattr(result, "all_words"):
        try:
            for w in result.all_words:
                wt = w.get("word") if isinstance(w, dict) else getattr(w, "word", "")
                if wt:
                    words.append(str(wt).strip())
        except Exception:
            pass
    transcript = " ".join(text_parts).strip()
    if not words and transcript:
        words = transcript.split()
    return {"transcript": transcript, "word_count": len(words), "words": words}


def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    return s or "ref"


def main() -> None:
    ap = argparse.ArgumentParser(description="Strip references to pure vocal-timbre cores")
    ap.add_argument("--in", dest="in_dir", type=Path, default=Path(r"D:\ai-cache\tmp\references by user"))
    ap.add_argument("--out", dest="out_dir", type=Path, default=Path(r"D:\ai-cache\tmp\stripped_refs"))
    ap.add_argument("--no-transcribe", action="store_true", help="Skip stable-ts speaking-rate measurement")
    ap.add_argument("--align-model", default="base.en")
    args = ap.parse_args()

    if not args.in_dir.exists():
        print(f"ERROR: input dir not found: {args.in_dir}", file=sys.stderr)
        sys.exit(1)
    files = sorted([p for p in args.in_dir.iterdir()
                    if p.is_file() and p.suffix.lower() in AUDIO_EXTS])
    if not files:
        print(f"ERROR: no audio/video references in {args.in_dir}", file=sys.stderr)
        sys.exit(1)
    print(f"found {len(files)} reference(s)")
    for f in files:
        print(f"  {f.name}")

    args.out_dir.mkdir(parents=True, exist_ok=True)
    cleaned_dir = args.out_dir / "_cleaned_full"
    cleaned_dir.mkdir(parents=True, exist_ok=True)

    model = None
    if not args.no_transcribe:
        try:
            import stable_whisper
            model = stable_whisper.load_faster_whisper(
                args.align_model, device="cpu", compute_type="int8",
                download_root="D:/ai-cache/whisper")
            print(f"stable-ts model loaded: {args.align_model}")
        except Exception as e:
            print(f"WARNING: stable-ts load failed ({e}); speaking rates will be null", file=sys.stderr)
            model = None

    entries = []
    for idx, src in enumerate(files, 1):
        stem_slug = slugify(src.stem)
        cleaned = cleaned_dir / f"{stem_slug}_cleaned.wav"
        print(f"[{idx}/{len(files)}] {src.name}: pre-cleaning...", flush=True)
        orig_dur = probe_duration(src)
        preclean(src, cleaned)
        x = load_mono(cleaned)
        cleaned_dur = x.size / SR
        # Core window: aim 8.0 s when available (spec band 5.5-8.5 s), else all cleaned speech.
        target_len = min(8.0, cleaned_dur) if cleaned_dur >= 5.5 else cleaned_dur
        win = best_window(x, target_len)
        s0 = int(round(win["start_sec"] * SR))
        s1 = int(round(win["end_sec"] * SR))
        core = apply_fades(x[s0:s1])
        out_wav = args.out_dir / f"stripped_{idx:02d}_{stem_slug}.wav"
        sf.write(str(out_wav), core, SR, subtype="PCM_16")

        # cleanest 4.2 s sub-window inside the extracted core (for splicing)
        sub = best_window(core, min(4.2, core.size / SR))
        f0 = estimate_f0(core)
        pres_db, mud_db = band_energy_db(core)
        brightness_db = round(pres_db - mud_db, 3)

        transcript, word_count, wps = "", None, None
        transcribe_error = None
        if model is not None:
            try:
                tr = transcribe_words(out_wav, model)
                transcript, word_count = tr["transcript"], tr["word_count"]
                wps = round(word_count / (core.size / SR), 4) if core.size else None
            except Exception as e:
                transcribe_error = str(e)
                print(f"  WARNING transcribe failed for {src.name}: {e}", file=sys.stderr)

        rms_db = round(20 * math.log10(float(np.sqrt(np.mean(core.astype(np.float64) ** 2)) + 1e-12)), 2) if core.size else None
        entry = {
            "index": idx,
            "source_file": str(src),
            "source_name": src.name,
            "stripped_wav": str(out_wav),
            "cleaned_full_wav": str(cleaned),
            "original_duration_sec": round(orig_dur, 4),
            "cleaned_duration_sec": round(cleaned_dur, 4),
            "stripped_duration_sec": round(core.size / SR, 4),
            "core_window": win,
            "cleanest_4_2s_window": sub,
            "median_f0_hz": f0["median_f0_hz"],
            "f0_iqr_hz": f0["f0_iqr_hz"],
            "f0_p25_hz": f0.get("f0_p25_hz"),
            "f0_p75_hz": f0.get("f0_p75_hz"),
            "voiced_fraction_f0": f0["voiced_fraction_f0"],
            "spectral_brightness_db": brightness_db,
            "presence_band_db": round(pres_db, 3),
            "mud_band_db": round(mud_db, 3),
            "speaking_rate_wps": wps,
            "word_count": word_count,
            "transcript": transcript,
            "transcribe_error": transcribe_error,
            "core_rms_dbfs": rms_db,
            "roles": [],
        }
        entries.append(entry)
        print(f"  orig={orig_dur:.2f}s cleaned={cleaned_dur:.2f}s core={core.size/SR:.2f}s@{win['start_sec']:.2f}s "
              f"F0={entry['median_f0_hz']}Hz IQR={entry['f0_iqr_hz']}Hz bright={brightness_db}dB wps={wps}", flush=True)

    # --- Reference quality score (for picking the single top user ref; NOT a candidate ranking) ---
    for e in entries:
        m = e["core_window"]["metrics"]
        wps = e["speaking_rate_wps"]
        wps_pen = abs(wps - 3.1) * 2.0 if wps is not None else 1.5
        q = (m["presence_ratio_db"] * 0.5 + m["voiced_fraction"] * 10.0
             - min(m["rms_cv"], 2.0) * 15.0 - wps_pen - 200.0 * m["clipping_fraction"])
        e["ref_quality_score"] = round(q, 4)
    ranked = sorted(entries, key=lambda e: e["ref_quality_score"], reverse=True)
    for rank, e in enumerate(ranked, 1):
        e["ref_quality_rank"] = rank
    top_ref = ranked[0] if ranked else None

    # --- Roles ---
    def pick(key, reverse):
        vals = [e for e in entries if e.get(key) is not None]
        if not vals:
            return None
        return (max if reverse else min)(vals, key=lambda e: e[key])

    deepest = pick("median_f0_hz", reverse=False)
    brightest = pick("spectral_brightness_db", reverse=True)
    most_expr = pick("f0_iqr_hz", reverse=True)
    in_range = [e for e in entries if e["speaking_rate_wps"] is not None and 2.7 <= e["speaking_rate_wps"] <= 3.6]
    fastest = max(in_range, key=lambda e: e["speaking_rate_wps"]) if in_range else pick("speaking_rate_wps", reverse=True)
    fastest_in_range = fastest in in_range if fastest else False
    roles_map = {
        "deepest": deepest["stripped_wav"] if deepest else None,
        "brightest": brightest["stripped_wav"] if brightest else None,
        "most_expressive": most_expr["stripped_wav"] if most_expr else None,
        "fastest_crisp": fastest["stripped_wav"] if fastest else None,
    }
    for role, wav in (("deepest", deepest), ("brightest", brightest),
                      ("most_expressive", most_expr), ("fastest_crisp", fastest)):
        if wav:
            wav["roles"].append(role)

    manifest = {
        "input_dir": str(args.in_dir),
        "output_dir": str(args.out_dir),
        "sample_rate": SR,
        "preclean_filterchain": PRECLEAN_AF,
        "core_window_target_sec": "min(8.0, cleaned) when cleaned>=5.5s else full cleaned (spec band 5.5-8.5s)",
        "roles": {k: {"stripped_wav": v,
                      "source_name": next((e["source_name"] for e in entries if e["stripped_wav"] == v), None)}
                  if v else None for k, v in roles_map.items()},
        "fastest_crisp_in_2_7_3_6_wps_range": bool(fastest_in_range),
        "top_ref_by_quality": {
            "stripped_wav": top_ref["stripped_wav"] if top_ref else None,
            "source_name": top_ref["source_name"] if top_ref else None,
            "ref_quality_score": top_ref["ref_quality_score"] if top_ref else None,
            "note": "ref_quality_score = 0.5*presence_dB + 10*voiced_fraction - 15*RMS_CV - |wps-3.1|*2 - 200*clip_fraction",
        },
        "references": entries,
    }
    manifest_path = args.out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDONE manifest={manifest_path}")
    print(f" roles: deepest={roles_map['deepest']} brightest={roles_map['brightest']} "
          f"most_expressive={roles_map['most_expressive']} fastest_crisp={roles_map['fastest_crisp']} "
          f"(in_range={fastest_in_range})")
    print(f" top_ref={top_ref['stripped_wav'] if top_ref else None}")


if __name__ == "__main__":
    main()
