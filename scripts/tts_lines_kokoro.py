#!/usr/bin/env python3
"""Per-line Kokoro narration with exact line timings.

The whole-file wrapper lets Kokoro choose pauses, which makes per-beat
alignment a guess. This helper synthesizes one line at a time, trims each
line's edge silence, joins them with configurable gaps (including optional
longer section pauses), and records the exact start time of every line so
Remotion beats can be locked to the voice.

Usage:
  python scripts/tts_lines_kokoro.py --text-file work/r.txt --out work/v.wav \
      --timings work/v.json [--speed 1.15] [--gap 0.26] \
      [--section-after 1,2,12,20] [--section-gap 0.40] [--voice af_heart]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tts_gen import KOKORO_MODEL, KOKORO_VOICES, normalize_for_tts  # noqa: E402

SR = 44100


def trim(samples: np.ndarray, threshold: float = 0.006, margin: float = 0.02) -> np.ndarray:
    if samples.size == 0:
        return samples
    env = np.abs(samples)
    idx = np.where(env > threshold)[0]
    if idx.size == 0:
        return samples[:0]
    start = max(0, idx[0] - int(margin * SR))
    end = min(samples.size, idx[-1] + int(margin * SR))
    return samples[start:end]


def fade(samples: np.ndarray, ms: float = 8.0) -> np.ndarray:
    n = max(1, int(SR * ms / 1000))
    if samples.size < 2 * n:
        return samples
    out = samples.copy()
    ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
    out[:n] *= ramp
    out[-n:] *= ramp[::-1]
    return out


def parse_section_after(spec: str) -> set[int]:
    if not spec.strip():
        return set()
    return {int(tok.strip()) for tok in spec.split(",") if tok.strip()}


def fix_phonemes(phonemes: str) -> str:
    # Prevent espeak unstressed article schwa on attributive "I-R-A <noun>"
    return phonemes.replace("aɪˈɑːɹɹɐ", "aɪˈɑːɹɹˈeɪ")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text-file", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--timings", type=Path, required=True)
    ap.add_argument("--speed", type=float, default=1.15)
    ap.add_argument("--gap", type=float, default=0.26)
    ap.add_argument("--section-after", type=str, default="", help="Comma-separated 1-based line indices followed by --section-gap")
    ap.add_argument("--section-gap", type=float, default=0.40)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--lang", default="en-us")
    ap.add_argument("--no-align", action="store_true", help="Skip stable-ts forced word alignment (words[] )")
    ap.add_argument("--align-model", default="base.en", help="faster-whisper model for forced alignment")
    args = ap.parse_args()

    from kokoro_onnx import Kokoro
    import soundfile as sf

    lines = [ln.strip() for ln in args.text_file.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    section_after = parse_section_after(args.section_after)
    kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))

    gap_samples = int(round(SR * args.gap))
    section_gap_samples = int(round(SR * args.section_gap))
    gap = np.zeros(gap_samples, dtype=np.float32)
    section_gap = np.zeros(section_gap_samples, dtype=np.float32)

    pieces: list[np.ndarray] = []
    timings = []
    cursor_samples = 0

    for i, line in enumerate(lines):
        line_no = i + 1
        spoken = normalize_for_tts(line)
        phonemes = fix_phonemes(kokoro.tokenizer.phonemize(spoken, lang=args.lang))
        samples, sr = kokoro.create(
            phonemes,
            voice=args.voice,
            speed=args.speed,
            lang=args.lang,
            is_phonemes=True,
        )
        samples = np.asarray(samples, dtype=np.float32)
        if sr != SR:
            n = int(round(samples.size * SR / sr))
            samples = np.interp(np.linspace(0, samples.size - 1, n), np.arange(samples.size), samples).astype(np.float32)
        samples = fade(trim(samples))
        after_gap_sec = 0.0
        if i < len(lines) - 1:
            after_gap_sec = args.section_gap if line_no in section_after else args.gap
        timings.append({
            "index": line_no,
            "text": line,
            "phonemes": phonemes,
            "start": round(cursor_samples / SR, 4),
            "duration": round(samples.size / SR, 4),
            "end": round((cursor_samples + samples.size) / SR, 4),
            "gap_after": after_gap_sec,
        })
        pieces.append(samples)
        cursor_samples += samples.size
        if i < len(lines) - 1:
            if line_no in section_after:
                pieces.append(section_gap)
                cursor_samples += section_gap_samples
            else:
                pieces.append(gap)
                cursor_samples += gap_samples

    out = np.zeros(cursor_samples, dtype=np.float32)
    pos = 0
    for p in pieces:
        out[pos : pos + p.size] += p
        pos += p.size

    args.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(args.out, out, SR, subtype="PCM_24")
    payload = {
        "out": str(args.out),
        "sample_rate": SR,
        "duration_sec": round(out.size / SR, 4),
        "remotion_frames_30fps": int(round(out.size / SR * 30)),
        "speed": args.speed,
        "gap": args.gap,
        "section_after": sorted(section_after),
        "section_gap": args.section_gap,
        "lines": timings,
    }
    args.timings.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    # Word-level forced alignment (default on; --no-align to skip). Fail-soft:
    # alignment problems must never lose the locked line timings.
    if not args.no_align:
        try:
            from align_words import align_file

            payload, wc = align_file(args.out, payload, args.align_model)
            args.timings.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            payload["_word_count"] = wc
        except Exception as exc:  # noqa: BLE001
            print(f"WARNING: word alignment skipped ({exc})", file=sys.stderr)

    print(json.dumps({k: payload[k] for k in ("out", "duration_sec", "remotion_frames_30fps")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
