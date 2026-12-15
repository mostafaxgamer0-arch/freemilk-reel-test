#!/usr/bin/env python3
"""Light-touch prep of the user's 6 voice references (breaths/cadence preserved).

Per file: FFmpeg trims ONLY leading/trailing dead air + gentle highpass=75 +
loudnorm -18 LUFS (NO afftdn, NO dynaudnorm, NO internal silenceremove),
resampled to 16 kHz mono PCM16. Length capped to 6.0-10.0 s only at a detected
natural pause (never mid-word), 15 ms edge fades. Verbatim stable-ts
transcription (soundfile -> 16 kHz ndarray workaround) with word timestamps,
plus raw and 75-260 Hz restricted autocorrelation F0 (octave check).

Outputs: D:/ai-cache/tmp/user_refs_clean/clean_1.wav .. clean_6.wav + manifest.json
Mapping: clean_1=(1)/ref1, clean_2=(2)/ref2, clean_3=(3)/ref3, clean_4=(4)/ref4,
         clean_5=(5)/ref5, clean_6=unnumbered/ref0.

Usage: python scripts/prep_user_refs.py [--in DIR] [--out DIR]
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
    "TMP": r"D:\ai-cache\tmp",
    "TEMP": r"D:\ai-cache\tmp",
    "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
    "HF_HUB_OFFLINE": "1",
}.items():
    os.environ[_k] = _v

import numpy as np
import soundfile as sf

SR = 16000
AUDIO_EXTS = {".wav", ".mp3", ".m4a", ".flac", ".ogg", ".aac", ".mp4", ".mkv", ".mov", ".webm"}
# End trims only: start silenceremove + reversed start silenceremove. Mid-clip
# breaths/pauses are untouched (no stop_periods silenceremove).
LIGHT_AF = (
    "highpass=f=75,"
    "silenceremove=start_periods=1:start_silence=0.08:start_threshold=-40dB,"
    "areverse,"
    "silenceremove=start_periods=1:start_silence=0.08:start_threshold=-40dB,"
    "areverse,"
    "loudnorm=I=-18:TP=-2:LRA=9"
)


def run(cmd, timeout=600):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError(f"failed rc={r.returncode}: {' '.join(map(str, cmd[:5]))}...\n{(r.stderr or '')[-2000:]}")
    return r


def probe_duration(path: Path) -> float:
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
    return float(json.loads(r.stdout)["format"]["duration"])


def ref_label(src: Path) -> tuple[str, int]:
    """(ref_label, clean_index): numbered files ref1..ref5->clean_1..5, unnumbered ref0->clean_6."""
    m = re.search(r"\((\d+)\)\s*$", src.stem.strip())
    if m:
        n = int(m.group(1))
        return f"ref{n}", n
    return "ref0", 6


def find_pause_ends(x: np.ndarray, min_gap_sec: float = 0.15) -> list[float]:
    """End times (sec) of silence runs >= min_gap_sec (10 ms frames, -40 dB rel peak frame)."""
    frame = int(0.010 * SR)
    nf = x.size // frame
    if nf == 0:
        return []
    rms = np.sqrt(np.mean(x[:nf * frame].reshape(nf, frame).astype(np.float64) ** 2, axis=1) + 1e-18)
    thr = float(np.max(rms)) * 10 ** (-40 / 20)
    ends, run_start = [], None
    for i, v in enumerate(rms):
        if v <= thr:
            if run_start is None:
                run_start = i
        else:
            if run_start is not None and (i - run_start) * 0.010 >= min_gap_sec:
                ends.append(round(i * 0.010, 3))
            run_start = None
    if run_start is not None and (nf - run_start) * 0.010 >= min_gap_sec:
        ends.append(round(nf * 0.010, 3))
    return ends


def cap_at_pause(x: np.ndarray) -> tuple[np.ndarray, dict]:
    dur = x.size / SR
    info = {"full_trimmed_duration_sec": round(dur, 4), "capped": False, "cap_note": ""}
    if dur <= 10.0:
        info["cap_note"] = "within 6.0-10.0s window (or shorter than 6.0s source; kept whole, no padding)" if dur < 6.0 else "within 6.0-10.0s; kept whole"
        return x, info
    ends = [e for e in find_pause_ends(x) if 6.0 <= e <= 10.0]
    if ends:
        cut = max(ends)
        info.update({"capped": True, "cap_end_sec": cut,
                     "cap_note": f"trimmed at natural pause end {cut}s (latest pause within 6.0-10.0s)"})
        return x[:int(round(cut * SR))], info
    info.update({"capped": False, "cap_end_sec": 10.0,
                 "cap_note": "no >=0.15s pause inside 6.0-10.0s; hard-capped at 10.0s (fallback)"})
    return x[:int(round(10.0 * SR))], info


def apply_fades(seg: np.ndarray, fade_ms: float = 15.0) -> np.ndarray:
    out = np.array(seg, dtype=np.float32, copy=True)
    n = min(out.size // 2, int(round(fade_ms / 1000 * SR)))
    if n > 1:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        out[:n] *= ramp
        out[-n:] *= ramp[::-1]
    return out


def estimate_f0_range(x: np.ndarray, fmin: float, fmax: float) -> dict:
    """Autocorrelation F0 at native 16 kHz, lag restricted to [fmin, fmax]."""
    frame = int(0.040 * SR)
    hop = int(0.020 * SR)
    lo = max(2, int(SR / fmax))
    hi = min(frame - 2, int(SR / fmin))
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    f0s, total = [], 0
    for i in range(0, max(0, x.size - frame), hop):
        seg = x[i:i + frame].astype(np.float64)
        total += 1
        rms = float(np.sqrt(np.mean(seg ** 2) + 1e-18))
        if rms < max(peak * 0.08, 1e-4):
            continue
        seg = (seg - np.mean(seg)) * np.hanning(frame)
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
        shift = 0.0
        if 0 < k < corr.size - 1:
            a, b, c = corr[k - 1], corr[k], corr[k + 1]
            denom = a - 2 * b + c
            if denom != 0:
                shift = 0.5 * (a - c) / denom
        f0s.append(SR / (k + shift))
    if not f0s:
        return {"median_f0_hz": None, "f0_iqr_hz": None, "voiced_frames": 0, "total_frames": total}
    arr = np.array(f0s)
    return {
        "median_f0_hz": round(float(np.median(arr)), 2),
        "f0_iqr_hz": round(float(np.percentile(arr, 75) - np.percentile(arr, 25)), 2),
        "f0_p25_hz": round(float(np.percentile(arr, 25)), 2),
        "f0_p75_hz": round(float(np.percentile(arr, 75)), 2),
        "voiced_frames": int(len(f0s)),
        "total_frames": int(total),
    }


def transcribe_words(path: Path, model) -> dict:
    """stable-ts via soundfile ndarray (16 kHz native; avoids PyAV file decode)."""
    x, sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    assert sr == SR, f"clean clip must be 16k, got {sr}"
    result = model.transcribe(x, language="en", word_timestamps=True)
    words, text_parts = [], []
    segs = getattr(result, "segments", None) or (result if isinstance(result, list) else [])
    for seg in segs:
        seg_words = seg.get("words") if isinstance(seg, dict) else getattr(seg, "words", None)
        seg_text = seg.get("text") if isinstance(seg, dict) else getattr(seg, "text", "")
        if seg_text:
            text_parts.append(str(seg_text).strip())
        if seg_words:
            for w in seg_words:
                if isinstance(w, dict):
                    wt, ws_, we = w.get("word", ""), w.get("start"), w.get("end")
                else:
                    wt, ws_, we = getattr(w, "word", ""), getattr(w, "start", None), getattr(w, "end", None)
                if wt and ws_ is not None and we is not None:
                    words.append({"word": str(wt).strip(), "start": round(float(ws_), 4), "end": round(float(we), 4)})
    transcript = " ".join(text_parts).strip()
    if not words and transcript:
        words = [{"word": w, "start": None, "end": None} for w in transcript.split()]
    return {"transcript": transcript, "words": words, "word_count": len(words)}


def main() -> None:
    ap = argparse.ArgumentParser(description="Light-touch user reference prep (16 kHz, breaths preserved)")
    ap.add_argument("--in", dest="in_dir", type=Path, default=Path(r"D:\ai-cache\tmp\references by user"))
    ap.add_argument("--out", dest="out_dir", type=Path, default=Path(r"D:\ai-cache\tmp\user_refs_clean"))
    ap.add_argument("--no-transcribe", action="store_true")
    ap.add_argument("--align-model", default="base.en")
    args = ap.parse_args()

    if not args.in_dir.exists():
        print(f"ERROR: input dir missing: {args.in_dir}", file=sys.stderr); sys.exit(1)
    files = sorted([p for p in args.in_dir.iterdir() if p.is_file() and p.suffix.lower() in AUDIO_EXTS])
    if len(files) != 6:
        print(f"WARNING: expected 6 user refs, found {len(files)}", file=sys.stderr)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    full_dir = args.out_dir / "_full16k"
    full_dir.mkdir(parents=True, exist_ok=True)

    model = None
    if not args.no_transcribe:
        import stable_whisper
        model = stable_whisper.load_faster_whisper(
            args.align_model, device="cpu", compute_type="int8", download_root="D:/ai-cache/whisper")
        print(f"stable-ts loaded: {args.align_model}", flush=True)

    entries = []
    for src in files:
        label, clean_idx = ref_label(src)
        slug = re.sub(r"[^a-z0-9]+", "_", src.stem.lower()).strip("_")
        print(f"[{label} clean_{clean_idx}] {src.name}", flush=True)
        orig_dur = probe_duration(src)
        full = full_dir / f"{slug}_full16k.wav"
        run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1",
             "-ar", str(SR), "-af", LIGHT_AF, "-c:a", "pcm_s16le", str(full)])
        x, sr = sf.read(str(full), always_2d=False)
        if getattr(x, "ndim", 1) > 1:
            x = x.mean(axis=1)
        x = np.asarray(x, dtype=np.float32)
        assert sr == SR
        capped, cap_info = cap_at_pause(x)
        seg = apply_fades(capped)
        out_wav = args.out_dir / f"clean_{clean_idx}.wav"
        sf.write(str(out_wav), seg, SR, subtype="PCM_16")
        dur = seg.size / SR

        raw_f0 = estimate_f0_range(seg, 70.0, 320.0)
        restr_f0 = estimate_f0_range(seg, 75.0, 260.0)
        ratio = None
        if raw_f0["median_f0_hz"] and restr_f0["median_f0_hz"]:
            ratio = round(raw_f0["median_f0_hz"] / restr_f0["median_f0_hz"], 3)

        tr = {"transcript": "", "words": [], "word_count": None}
        tr_err = None
        if model is not None:
            try:
                tr = transcribe_words(out_wav, model)
            except Exception as e:
                tr_err = str(e)
                print(f"  WARNING transcribe failed: {e}", file=sys.stderr)
        wps = round(tr["word_count"] / dur, 4) if tr["word_count"] else None
        entry = {
            "ref_label": label,
            "clean_index": clean_idx,
            "clean_wav": str(out_wav),
            "source_file": str(src),
            "source_name": src.name,
            "original_duration_sec": round(orig_dur, 4),
            "clean_duration_sec": round(dur, 4),
            "sample_rate": SR,
            **cap_info,
            "transcript": tr["transcript"],
            "words": tr["words"],
            "word_count": tr["word_count"],
            "transcribe_error": tr_err,
            "speaking_rate_wps": wps,
            "wpm": round(wps * 60, 1) if wps else None,
            "f0_raw_70_320": raw_f0,
            "f0_restricted_75_260": restr_f0,
            "median_f0_raw_hz": raw_f0["median_f0_hz"],
            "median_f0_75_260_hz": restr_f0["median_f0_hz"],
            "f0_raw_over_restricted_ratio": ratio,
            "octave_doubling_suspected": bool(ratio and ratio > 1.6),
        }
        entries.append(entry)
        print(f"  orig={orig_dur:.2f}s full={cap_info['full_trimmed_duration_sec']}s clean={dur:.2f}s "
              f"F0raw={raw_f0['median_f0_hz']} F0[75-260]={restr_f0['median_f0_hz']} ratio={ratio} "
              f"wpm={entry['wpm']} words={tr['word_count']}", flush=True)
        print(f"  transcript: {tr['transcript']!r}", flush=True)

    entries.sort(key=lambda e: e["clean_index"])
    manifest = {
        "input_dir": str(args.in_dir),
        "output_dir": str(args.out_dir),
        "sample_rate": SR,
        "filter_chain": LIGHT_AF,
        "notes": "End trims only; no afftdn/dynaudnorm/internal silenceremove. Mid-clip breaths/pauses preserved.",
        "mapping": {e["ref_label"]: {"clean_wav": e["clean_wav"], "source_name": e["source_name"]} for e in entries},
        "references": entries,
    }
    mp = args.out_dir / "manifest.json"
    mp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDONE manifest={mp}")
    for e in entries:
        print(f" {e['ref_label']} clean_{e['clean_index']}.wav {e['clean_duration_sec']}s "
              f"F0raw={e['median_f0_raw_hz']} F0[75-260]={e['median_f0_75_260_hz']} "
              f"octave_suspected={e['octave_doubling_suspected']} WPM={e['wpm']}")


if __name__ == "__main__":
    main()
