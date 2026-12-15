#!/usr/bin/env python3
r"""Deterministic local TTS wrapper around Kokoro ONNX.

Uses the kokoro-onnx model files already on disk at:
  D:\ai-cache\kokoro\kokoro-v1.0.onnx
  D:\ai-cache\kokoro\voices-v1.0.bin

If run under a Python interpreter lacking `kokoro_onnx` or `soundfile`,
automatically re-execs itself with the pinned Kokoro Python:
  C:\Users\Mostafa\AppData\Local\Programs\Python\Python312\python.exe

NEVER falls back to Windows SAPI / pyttsx3 (exits non-zero if Kokoro is unavailable).

CLI:
  python scripts/tts_gen.py --text-file <path> --out <wav_path> [--voice af_heart] [--speed 0.90] [--lang en-us]
  python scripts/tts_gen.py --text "..." --out <wav_path> [--voice af_heart] [--speed 0.90] [--lang en-us]

Outputs single-line JSON:
  {"out": ..., "sample_rate": ..., "duration_sec": ..., "voice": ...}

Spoken-number normalization (pre-TTS):
  $80,000 / $80000 / 80000 -> "80 thousand dollars" (or "80,000 dollars")
  $1.5M / $1.5m -> "1.5 million dollars"
  $2.3B -> "2.3 billion dollars"
  22% / 22 percent -> "22 percent"
  6% -> "6 percent"
  30 years -> "30 years"
  — (em dash) -> ", "
  – (en dash) -> ", "
  × / * -> " times "
  ÷ / / -> " divided by "
"""

import argparse
import json
import os
import re
import sys
import subprocess
from pathlib import Path

# Pinned paths
KOKORO_PYTHON = Path(r"C:\Users\Mostafa\AppData\Local\Programs\Python\Python312\python.exe")
KOKORO_MODEL = Path(r"D:\ai-cache\kokoro\kokoro-v1.0.onnx")
KOKORO_VOICES = Path(r"D:\ai-cache\kokoro\voices-v1.0.bin")


def normalize_for_tts(text: str) -> str:
    """Normalize currency, percentages, symbols for natural Kokoro speech."""
    # 0. Handle @handle -> strip @ for spoken audio
    text = re.sub(r'@(\w+)', r'\1', text)
    
    # 0.5. Spell out uppercase financial acronyms
    # IRMAA -> I-R-M-A-A, AGI -> A-G-I, etc.
    def _spell_acronym(match):
        return '-'.join(match.group(0))
    text = re.sub(
        r'\b(IRA|ETF|RMD)s\b',
        lambda m: f"{'-'.join(m.group(1))}'s",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r'\b(IRMAA|AGI|IRA|ETF|RMD|401K|401\(K\)|ROI|APY|CPI|SEC|FDIC)\b', _spell_acronym, text, flags=re.IGNORECASE)
    
    # 1. Currency: $80,000 / $80000 -> "80 thousand dollars" (or "80,000 dollars")
    # Handle millions/billions first
    def _replace_millions(match):
        num = match.group(1)
        return f"{num} million dollars"
    
    def _replace_billions(match):
        num = match.group(1)
        return f"{num} billion dollars"
    
    def _replace_thousands(match):
        num = match.group(1).replace(',', '')
        try:
            val = int(num)
            if val >= 1000:
                if val % 1000 == 0:
                    return f"{val // 1000} thousand dollars"
                else:
                    return f"{val:,} dollars"
            else:
                return f"{val} dollars"
        except ValueError:
            return f"{num} dollars"
    
    def _replace_k_suffix(match):
        num = match.group(1)
        return f"{num} thousand dollars"
    
    # $1.5M / $1.5m / $2.3B
    text = re.sub(r'\$([\d.]+)\s*[Mm]', _replace_millions, text)
    text = re.sub(r'\$([\d.]+)\s*[Bb]', _replace_billions, text)
    # $200k / $200K / $180k
    text = re.sub(r'\$([\d.]+)\s*[Kk]', _replace_k_suffix, text)
    # $80,000 / $80000 / $1,234,567
    text = re.sub(r'\$([\d,]+)', _replace_thousands, text)
    # Bare numbers that look like currency (5+ digits with commas)
    text = re.sub(r'\b(\d{1,3}(?:,\d{3})+)\b', lambda m: f"{int(m.group(1).replace(',', '')):,}", text)
    
    # 2. Split ratios: 80/20, 70/30 -> "80 20", "70 30" (not "divided by")
    text = re.sub(r'(\d+)\s*/\s*(\d+)', r'\1 \2', text)
    
    # 3. Percentages: 22% -> "22 percent"
    text = re.sub(r'(\d+(?:\.\d+)?)\s*%', r'\1 percent', text)
    
    # 4. Dashes: em dash (—) and en dash (–) -> ", "
    text = text.replace('—', ', ').replace('–', ', ')
    
    # 5. Math symbols
    text = text.replace('×', ' times ').replace('*', ' times ')
    text = text.replace('÷', ' divided by ')
    # Keep forward slash for ratios only if NOT a simple split ratio (already handled above)
    # Other slashes -> "divided by"
    text = re.sub(r'(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)', r'\1 divided by \2', text)
    
    # 6. Clean up multiple spaces
    text = re.sub(r'\s+', ' ', text)
    
    return text.strip()


def _ensure_kokoro_env() -> None:
    """Re-exec under the pinned Kokoro Python if needed."""
    # Check if we're already running under the correct Python
    current_python = Path(sys.executable).resolve()
    target_python = KOKORO_PYTHON.resolve()

    if current_python == target_python:
        return

    # Check if kokoro_onnx and soundfile are available
    try:
        import kokoro_onnx  # noqa: F401
        import soundfile  # noqa: F401
        return  # Available, no need to re-exec
    except ImportError:
        pass

    # Re-exec under the pinned Python
    if not KOKORO_PYTHON.exists():
        print(f"ERROR: Kokoro Python not found at {KOKORO_PYTHON}", file=sys.stderr)
        sys.exit(1)

    # Pass all arguments to the re-exec
    cmd = [str(KOKORO_PYTHON), __file__] + sys.argv[1:]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False)
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        sys.exit(result.returncode)
    except Exception as e:
        print(f"ERROR: Failed to re-exec under Kokoro Python: {e}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    _ensure_kokoro_env()

    # Now we should be under the correct Python with kokoro_onnx available
    try:
        import numpy as np
        import soundfile as sf
        from kokoro_onnx import Kokoro
    except ImportError as e:
        print(f"ERROR: Required dependency not available: {e}", file=sys.stderr)
        sys.exit(1)

    # Verify model files exist
    if not KOKORO_MODEL.exists():
        print(f"ERROR: Kokoro model not found at {KOKORO_MODEL}", file=sys.stderr)
        sys.exit(1)
    if not KOKORO_VOICES.exists():
        print(f"ERROR: Kokoro voices not found at {KOKORO_VOICES}", file=sys.stderr)
        sys.exit(1)

    ap = argparse.ArgumentParser(description="Local Kokoro TTS generator")
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument("--text-file", type=Path, help="Path to text file containing the script")
    group.add_argument("--text", type=str, help="Direct text input for quick tests")
    ap.add_argument("--out", type=Path, required=True, help="Output WAV file path")
    ap.add_argument("--voice", type=str, default="af_heart", help="Voice name (default: af_heart, use am_adam for male finance/tech authority)")
    ap.add_argument("--speed", type=float, default=0.90, help="Speech speed multiplier (default: 0.90, range 0.88-0.90)")
    ap.add_argument("--lang", type=str, default="en-us", help="Language code (default: en-us)")

    args = ap.parse_args()

    # Read text input
    if args.text_file:
        if not args.text_file.exists():
            print(f"ERROR: Text file not found: {args.text_file}", file=sys.stderr)
            sys.exit(1)
        text = args.text_file.read_text(encoding="utf-8").strip()
    else:
        text = args.text.strip()

    if not text:
        print("ERROR: Empty text input", file=sys.stderr)
        sys.exit(1)

    # Normalize for TTS (currency, percentages, symbols)
    text = normalize_for_tts(text)

    # Ensure output directory exists
    args.out.parent.mkdir(parents=True, exist_ok=True)

    # Generate audio
    try:
        kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
        samples, sr = kokoro.create(text, voice=args.voice, speed=args.speed, lang=args.lang)
    except Exception as e:
        print(f"ERROR: Kokoro TTS generation failed: {e}", file=sys.stderr)
        sys.exit(1)

    # Write initial WAV via soundfile
    try:
        samples = np.asarray(samples, dtype=np.float32)
        sf.write(args.out, samples, sr, subtype="PCM_24")
    except Exception as e:
        print(f"ERROR: Failed to write WAV: {e}", file=sys.stderr)
        sys.exit(1)

    # Post-generation audio normalization: loudnorm to -14 LUFS + silence trim >180ms
    try:
        norm_filter = (
            "silenceremove=stop_periods=-1:stop_duration=0.18:stop_threshold=-40dB,"
            "loudnorm=I=-14:TP=-1.5:LRA=7,"
            "aformat=channel_layouts=mono:sample_rates=44100"
        )
        norm_cmd = [
            "ffmpeg", "-v", "error", "-y",
            "-i", str(args.out),
            "-af", norm_filter,
            str(args.out),
        ]
        result = subprocess.run(norm_cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"WARNING: Audio normalization failed: {result.stderr}", file=sys.stderr)
    except Exception as e:
        print(f"WARNING: Audio normalization failed: {e}", file=sys.stderr)

    # Probe exact duration after normalization
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=duration",
        "-of", "csv=p=0",
        str(args.out),
    ]
    probe_result = subprocess.run(probe_cmd, capture_output=True, text=True)
    if probe_result.returncode != 0:
        duration_sec = len(samples) / sr
    else:
        try:
            duration_sec = float(probe_result.stdout.strip())
        except ValueError:
            duration_sec = len(samples) / sr

    # Output JSON
    result = {
        "out": str(args.out),
        "sample_rate": 44100,
        "duration_sec": round(duration_sec, 3),
        "voice": args.voice,
    }
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()