#!/usr/bin/env python3
"""Forced word alignment for voice.json (zero ASR drift on Kokoro text).

Slices voice.wav per voice.json line, runs stable-ts forced alignment with
the exact script text, offsets timestamps to absolute seconds, clamps to
the line span, enforces monotonic non-overlapping word spans, and attaches
``words: [{word, start, end, frame}]`` (frame = round(start*30)) to each
line plus top-level ``word_count`` / ``alignment_method``.

Usage:
  python scripts/align_words.py --wav work/<slug>/voice.wav \
      --voice-json work/<slug>/voice.json [--out-json <out.json>] [--model base.en]

All caches stay on D:\\ai-cache\\ (HF_HOME / XDG_CACHE_HOME / PIP_CACHE_DIR
pinned below; model download_root=D:/ai-cache/whisper).
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("HF_HOME", r"D:\ai-cache\hf")
os.environ.setdefault("XDG_CACHE_HOME", r"D:\ai-cache\xdg")
os.environ.setdefault("PIP_CACHE_DIR", r"D:\ai-cache\pip")
os.environ.setdefault("TEMP", r"D:\ai-cache\tmp")
os.environ.setdefault("TMP", r"D:\ai-cache\tmp")


def _load_model(model_name: str):
    import stable_whisper

    return stable_whisper.load_faster_whisper(
        model_name, device="cpu", compute_type="int8",
        download_root="D:/ai-cache/whisper",
    )


def _decode_16k(wav_path: Path):
    """soundfile decode -> mono float32 @16 kHz ndarray (stable-ts input).

    Passing a decoded 16 kHz ndarray avoids the PyAV metadata_errors crash
    that file-path inputs trigger on this stack; stable-ts anchoring on
    arrays is handled by slicing per line with exact local t=0 offsets.
    """
    import numpy as np
    import soundfile as sf

    samples, sr = sf.read(str(wav_path), always_2d=False, dtype="float32")
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    target = 16000
    if sr != target:
        n_out = int(round(len(samples) * target / sr))
        samples = np.interp(
            np.linspace(0, len(samples) - 1, n_out),
            np.arange(len(samples)), samples,
        ).astype("float32")
        sr = target
    return samples, sr


def _snap_rms(samples, sr: int, words: list[dict], line_start: float, window_s: float = 0.08) -> list[dict]:
    """Snap word starts onto true 10 ms acoustic onsets (level_curve port).

    Computes a 10 ms RMS curve (dBFS) over the line slice, then for each
    word start searches ±window for the largest upward level step (onset),
    moving the start there while preserving strict monotonicity and
    non-zero spans. Deterministic; operates on the decoded 16 kHz array.
    """
    import math

    import numpy as np

    if not words or samples.size == 0:
        return words
    hop = max(1, int(round(0.010 * sr)))  # 10 ms hop
    mono = np.asarray(samples, dtype=np.float64)
    n_frames = max(1, len(mono) // hop)
    rms = np.empty(n_frames)
    for i in range(n_frames):
        seg = mono[i * hop:(i + 1) * hop]
        rms[i] = 20 * math.log10(math.sqrt(float(np.mean(seg ** 2)) if seg.size else 0.0) + 1e-6)
    # perceived onset step: positive delta over a 30 ms look-ahead
    look = max(1, int(round(0.03 / 0.010)))
    step = np.zeros(n_frames)
    step[:-look] = rms[look:] - rms[:-look]
    out = []
    prev_start = line_start
    for w in words:
        rel = float(w["start"]) - line_start
        center = int(round(rel / 0.010))
        lo = max(0, center - int(round(window_s / 0.010)))
        hi = min(n_frames - 1, center + int(round(window_s / 0.010)))
        if hi > lo:
            best = lo + int(np.argmax(step[lo:hi + 1]))
            new_rel = best * 0.010
        else:
            new_rel = rel
        new_start = line_start + new_rel
        # preserve monotonicity + positive span vs previous word end
        if new_start < prev_start:
            new_start = prev_start
        dur = max(0.01, float(w["end"]) - float(w["start"]))
        new_end = new_start + dur
        out.append({**w, "start": round(new_start, 4), "end": round(new_end, 4),
                    "frame": int(round(new_start * 30))})
        prev_start = new_end
    return out


def align_file(wav_path: Path, voice_json: dict, model_name: str, snap_rms: bool = True) -> tuple[dict, int]:
    samples, sr = _decode_16k(wav_path)
    model = _load_model(model_name)
    word_count = 0
    for line in voice_json.get("lines", []):
        start = float(line["start"]); end = float(line["end"])
        text = str(line.get("text", "")).strip()
        i0 = max(0, int(round(start * sr))); i1 = min(len(samples), int(round(end * sr)))
        seg = samples[i0:i1].astype("float32", copy=True)
        if seg.size == 0 or not text:
            line["words"] = []
            continue
        try:
            result = model.align(seg, text, language="en", suppress_silence=True)
        except Exception:
            line["words"] = []
            continue
        # stable-ts: WhisperResult.segments[].words -> WordTiming objects.
        words_raw = []
        for _rseg in (getattr(result, "segments", None) or []):
            seg_words = _rseg.get("words") if isinstance(_rseg, dict) else getattr(_rseg, "words", None)
            if seg_words:
                words_raw.extend(seg_words)
        if not words_raw and hasattr(result, "all_words"):
            try:
                words_raw = list(result.all_words)
            except Exception:
                words_raw = []
        words: list[dict] = []
        prev_end = start
        for w in words_raw:
            # Slice-file alignment returns LOCAL timestamps; offset to absolute.
            ws = start + float(getattr(w, "start", 0.0) or 0.0)
            we = start + float(getattr(w, "end", ws) or ws)
            ws = min(max(ws, start), end)
            we = min(max(we, ws), end)
            if ws < prev_end:
                ws = prev_end
            if we < ws:
                we = ws
            word_text = str(getattr(w, "word", "")).strip()
            if not word_text:
                continue
            words.append({
                "word": word_text,
                "start": round(ws, 4),
                "end": round(we, 4),
                "frame": int(round(ws * 30)),
            })
            prev_end = we
        # Repair zero-length spans (aligner edge clamps): borrow a minimum
        # 30 ms span from the FOLLOWING gap (next word's start) or line end,
        # then re-assert strict monotonicity by nudging overlaps left.
        for j, wd in enumerate(words):
            if wd["end"] <= wd["start"]:
                room_end = words[j + 1]["start"] if j + 1 < len(words) else end
                wd["end"] = round(min(room_end, wd["start"] + 0.03), 4)
                if wd["end"] <= wd["start"]:
                    wd["end"] = round(min(end, wd["start"] + 0.001), 4)
        for j in range(1, len(words)):
            if words[j]["start"] < words[j - 1]["end"]:
                words[j]["start"] = words[j - 1]["end"]
                words[j]["frame"] = int(round(words[j]["start"] * 30))
                if words[j]["end"] < words[j]["start"]:
                    words[j]["end"] = min(end, words[j]["start"] + 0.001)
        if snap_rms and words:
            words = _snap_rms(seg, sr, words, start)
            # re-assert line bounds + monotonicity after snapping
            for j, wd in enumerate(words):
                wd["start"] = min(max(float(wd["start"]), start), end)
                if wd["end"] <= wd["start"]:
                    wd["end"] = min(end, wd["start"] + 0.03)
                wd["frame"] = int(round(wd["start"] * 30))
            for j in range(1, len(words)):
                if words[j]["start"] < words[j - 1]["end"]:
                    words[j]["start"] = words[j - 1]["end"]
                    words[j]["frame"] = int(round(words[j]["start"] * 30))
        line["words"] = words
        word_count += len(words)
    voice_json["word_count"] = word_count
    voice_json["alignment_method"] = (
        f"stable_ts forced alignment (faster-whisper {model_name}, cpu/int8, "
        "exact Kokoro text, suppress_silence)"
    )
    return voice_json, word_count


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--wav", type=Path, required=True)
    ap.add_argument("--voice-json", type=Path, required=True)
    ap.add_argument("--out-json", type=Path, default=None)
    ap.add_argument("--model", default="base.en")
    ap.add_argument("--snap-rms", action=argparse.BooleanOptionalAction, default=True,
                    help="Snap word starts onto 10 ms RMS acoustic onsets (±80 ms), default on")
    args = ap.parse_args()

    data = json.loads(args.voice_json.read_text(encoding="utf-8-sig"))
    data, count = align_file(args.wav, data, args.model, snap_rms=args.snap_rms)
    out = args.out_json or args.voice_json
    out.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"out": str(out), "word_count": count,
                      "alignment_method": data.get("alignment_method")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
