#!/usr/bin/env python3
"""Per-line Qwen3-TTS (1.7B CustomVoice) narration with exact line timings.

Drop-in replacement for scripts/tts_lines_kokoro.py with the same output
contract (voice.wav + voice.json, lines[] with word-level `words[]` after
automatic `scripts/align_words.py`), backed by the Prism-downloaded local
model at D:\\ai-cache\\models\\Qwen3-TTS-12Hz-1.7B-CustomVoice.

Usage:
  python scripts/tts_lines_qwen.py --script work/<slug>/script.txt \
      --out-wav work/<slug>/voice.wav --out-json work/<slug>/voice.json \
      [--speaker Ryan] [--language English] \
      [--direction work/<slug>/voice_direction.json] \
      [--default-instruct "..."] [--seed 42] [--no-align]

Aliases matching tts_lines_kokoro.py are also accepted:
  --text-file (= --script), --out (= --out-wav), --timings (= --out-json)

voice_direction.json formats (any of):
  {"lines": [{"line": 1, "instruct": "...", "gap_after": 0.4}, ...]}
  [{"instruct": "...", "gap_after": 0.4}, ...]          # positional, 1-based
  {"1": {"instruct": "...", "gap_after": 0.4}, ...}

Auto-re-execs under D:\\neuro-tools\\qwen3-tts\\.venv\\Scripts\\python.exe
with HF_HOME=D:\\ai-cache\\huggingface. Word alignment always runs via the
main pinned Python 3.12 (scripts/align_words.py subprocess) so words[]
frame onsets stay identical to the Kokoro pipeline.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# --- D: caches first, before any heavy imports -----------------------------
os.environ.setdefault("HF_HOME", r"D:\ai-cache\huggingface")
os.environ.setdefault("XDG_CACHE_HOME", r"D:\ai-cache\xdg")
os.environ.setdefault("PIP_CACHE_DIR", r"D:\ai-cache\pip")
os.environ.setdefault("TORCH_HOME", r"D:\ai-cache\torch")
os.environ.setdefault("TEMP", r"D:\ai-cache\tmp")
os.environ.setdefault("TMP", r"D:\ai-cache\tmp")

VENV_PYTHON = Path(r"D:\neuro-tools\qwen3-tts\.venv\Scripts\python.exe")
MAIN_PYTHON = Path(r"C:\Users\Mostafa\AppData\Local\Programs\Python\Python312\python.exe")
DEFAULT_MODEL = Path(r"D:\ai-cache\models\Qwen3-TTS-12Hz-1.7B-CustomVoice")
SR_OUT = 44100


def _ensure_venv() -> None:
    """Re-exec under the isolated Qwen venv if not already there."""
    if os.environ.get("QWEN_TTS_REEXEC") == "1":
        return
    try:
        current = Path(sys.executable).resolve()
    except OSError:
        return
    if VENV_PYTHON.exists() and current == VENV_PYTHON.resolve():
        return
    if not VENV_PYTHON.exists():
        print(
            f"ERROR: Qwen venv python not found at {VENV_PYTHON}; "
            "create it per INSTRUCTIONS Phase 2 (Step 3) before running.",
            file=sys.stderr,
        )
        sys.exit(1)
    env = dict(os.environ)
    env["QWEN_TTS_REEXEC"] = "1"
    env.setdefault("HF_HOME", r"D:\ai-cache\huggingface")
    env.setdefault("XDG_CACHE_HOME", r"D:\ai-cache\xdg")
    env.setdefault("PIP_CACHE_DIR", r"D:\ai-cache\pip")
    env.setdefault("TORCH_HOME", r"D:\ai-cache\torch")
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONUNBUFFERED", "1")
    cmd = [str(VENV_PYTHON), str(Path(__file__).resolve())] + sys.argv[1:]
    result = subprocess.run(cmd, env=env)
    sys.exit(result.returncode)


def _load_direction(path: Path | None, script_path: Path) -> dict[int, dict]:
    """Parse voice_direction.json (flexible shapes) -> {1-based line: {...}}."""
    candidates: list[Path] = []
    if path:
        candidates.append(path)
    else:
        candidates.append(script_path.parent / "voice_direction.json")
    for cand in candidates:
        if cand and cand.exists():
            raw = json.loads(cand.read_text(encoding="utf-8-sig"))
            out: dict[int, dict] = {}
            entries = raw.get("lines", raw) if isinstance(raw, dict) else raw
            if isinstance(entries, dict):
                for k, v in entries.items():
                    if isinstance(v, dict):
                        try:
                            out[int(k)] = v
                        except ValueError:
                            pass
            elif isinstance(entries, list):
                for i, v in enumerate(entries):
                    if isinstance(v, dict):
                        ln = int(v.get("line", v.get("index", i + 1)))
                        out[ln] = v
            return out
    return {}


def _trim(samples, sr: int, threshold: float = 0.006, margin_sec: float = 0.02):
    import numpy as np

    if samples.size == 0:
        return samples
    idx = np.where(np.abs(samples) > threshold)[0]
    if idx.size == 0:
        return samples[:0]
    m = int(margin_sec * sr)
    start = max(0, int(idx[0]) - m)
    end = min(samples.size, int(idx[-1]) + m)
    return samples[start:end]


def _fade(samples, sr: int, ms: float = 8.0):
    import numpy as np

    n = max(1, int(sr * ms / 1000))
    if samples.size < 2 * n:
        return samples
    out = samples.copy()
    ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
    out[:n] *= ramp
    out[-n:] *= ramp[::-1]
    return out


def _loudnorm_two_pass(src_wav: Path, dst_wav: Path) -> float:
    """Two-pass FFmpeg loudnorm to -14.0 LUFS / -1.5 dBTP, 44100 Hz mono s24.

    Returns duration ratio (out_sec / in_sec) so callers can rescale timings.
    """
    import soundfile as sf

    info_in = sf.info(str(src_wav))
    in_sec = info_in.frames / float(info_in.samplerate)
    meas = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(src_wav), "-af",
         "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, timeout=300,
    )
    m = re.search(r"\{\s*\"input_i\".*?\}", meas.stderr or "", re.DOTALL)
    measured = None
    if m:
        try:
            measured = json.loads(m.group(0))
        except json.JSONDecodeError:
            measured = None
    if measured:
        filt = (
            "loudnorm=I=-14:TP=-1.5:LRA=11"
            f":measured_I={measured.get('input_i')}"
            f":measured_TP={measured.get('input_tp')}"
            f":measured_LRA={measured.get('input_lra')}"
            f":measured_thresh={measured.get('input_thresh')}"
            f":offset={measured.get('target_offset')}"
            ":linear=true"
        )
    else:
        print("WARNING: loudnorm measure parse failed, single-pass fallback", file=sys.stderr)
        filt = "loudnorm=I=-14:TP=-1.5:LRA=11"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", str(src_wav), "-af", filt,
           "-ar", str(SR_OUT), "-ac", "1", "-c:a", "pcm_s24le", str(dst_wav)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"loudnorm pass2 failed: {r.stderr[:2000]}")
    info_out = sf.info(str(dst_wav))
    out_sec = info_out.frames / float(info_out.samplerate)
    return (out_sec / in_sec) if in_sec > 0 else 1.0


def _generate(model, text: str, speaker: str, language: str, instruct: str, seed: int):
    """Call generate_custom_voice tolerating signature variations."""
    import inspect

    fn = getattr(model, "generate_custom_voice", None)
    if fn is None:
        raise RuntimeError("model has no generate_custom_voice()")
    sig = inspect.signature(fn)
    kwargs: dict = {}
    params = sig.parameters
    if "text" in params:
        kwargs["text"] = text
    if "speaker" in params:
        kwargs["speaker"] = speaker
    if "language" in params:
        kwargs["language"] = language
    if "instruct" in params and instruct:
        kwargs["instruct"] = instruct
    if not kwargs:
        # positional fallback (text, speaker, language, instruct)
        args = [text, speaker, language] + ([instruct] if instruct else [])
        return fn(*args)
    return fn(**kwargs)


def main() -> None:
    _ensure_venv()

    ap = argparse.ArgumentParser(description="Qwen3-TTS per-line narrator (Kokoro-contract compatible)")
    ap.add_argument("--script", "--text-file", dest="script", type=Path, required=True)
    ap.add_argument("--out-wav", "--out", dest="out_wav", type=Path, required=True)
    ap.add_argument("--out-json", "--timings", dest="out_json", type=Path, required=True)
    ap.add_argument("--speaker", default="Ryan")
    ap.add_argument("--language", default="English")
    ap.add_argument("--direction", type=Path, default=None,
                    help="voice_direction.json with per-line instruct + gap_after")
    ap.add_argument("--default-instruct", default="")
    ap.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--gap", type=float, default=0.26, help="default gap_after (s) when direction omits it")
    ap.add_argument("--no-align", action="store_true", help="Skip stable-ts forced word alignment (words[])")
    ap.add_argument("--align-model", default="base.en")
    args = ap.parse_args()

    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    try:
        from tts_gen import normalize_for_tts  # reuse Kokoro currency/dash rules
    except Exception:
        def normalize_for_tts(t: str) -> str:  # noqa: F811
            return t.replace("—", ", ").replace("–", ", ").strip()

    if not args.script.exists():
        print(f"ERROR: script not found: {args.script}", file=sys.stderr)
        sys.exit(1)
    lines = [ln.strip() for ln in args.script.read_text(encoding="utf-8-sig").splitlines() if ln.strip()]
    if not lines:
        print("ERROR: empty script", file=sys.stderr)
        sys.exit(1)

    direction = _load_direction(args.direction, args.script)

    local_only = args.model.exists()
    load_kwargs: dict = {"local_files_only": bool(local_only)}
    if torch.cuda.is_available():
        load_kwargs["device_map"] = "cuda:0"
    model = None
    last_exc = None
    for dtype_name, dtype in (("bfloat16", torch.bfloat16), ("float16", torch.float16)):
        for attn in ("sdpa", None):
            kw = dict(load_kwargs)
            kw["dtype"] = dtype
            if attn:
                kw["attn_implementation"] = attn
            try:
                model = Qwen3TTSModel.from_pretrained(str(args.model), **kw)
                print(f"loaded Qwen3TTSModel dtype={dtype_name} attn={attn} local_files_only={local_only}", file=sys.stderr)
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                print(f"WARNING: load failed dtype={dtype_name} attn={attn}: {exc}", file=sys.stderr)
        if model is not None:
            break
    if model is None:
        print(f"ERROR: could not load Qwen3TTSModel from {args.model}: {last_exc}", file=sys.stderr)
        sys.exit(1)

    supported_speakers = []
    supported_languages = []
    try:
        supported_speakers = list(model.get_supported_speakers() or [])
    except Exception:
        pass
    try:
        supported_languages = list(model.get_supported_languages() or [])
    except Exception:
        pass
    if supported_speakers and args.speaker.lower() not in [str(s).lower() for s in supported_speakers]:
        print(f"WARNING: speaker {args.speaker!r} not in supported {supported_speakers}", file=sys.stderr)

    pieces: list[np.ndarray] = []
    timings: list[dict] = []
    cursor = 0  # samples at native SR
    native_sr: int | None = None

    for i, line in enumerate(lines):
        line_no = i + 1
        d = direction.get(line_no, {})
        instruct = str(d.get("instruct") or args.default_instruct or "").strip()
        gap_after = float(d.get("gap_after", args.gap)) if i < len(lines) - 1 else 0.0

        torch.manual_seed(args.seed + i)
        try:
            torch.cuda.manual_seed_all(args.seed + i)
        except Exception:
            pass
        spoken = normalize_for_tts(line)
        result = _generate(model, spoken, args.speaker, args.language, instruct, args.seed + i)
        if isinstance(result, tuple) and len(result) == 2:
            wavs, sr = result
            samples = wavs[0] if isinstance(wavs, (list, tuple)) else wavs
        else:
            samples, sr = result, 24000  # defensive fallback, corrected below if possible
            if hasattr(result, "sample_rate"):
                sr = int(result.sample_rate)
        samples = np.asarray(samples, dtype=np.float32).reshape(-1)
        sr = int(sr)
        if native_sr is None:
            native_sr = sr
        elif sr != native_sr:
            n = int(round(samples.size * native_sr / sr))
            samples = np.interp(np.linspace(0, samples.size - 1, n),
                                  np.arange(samples.size), samples).astype(np.float32)
            sr = native_sr
        samples = _fade(_trim(samples, sr), sr)
        if samples.size == 0:
            print(f"ERROR: empty audio for line {line_no}", file=sys.stderr)
            sys.exit(1)

        timings.append({
            "index": line_no,
            "text": line,
            "instruct": instruct,
            "speaker": args.speaker,
            "language": args.language,
            "start": round(cursor / sr, 4),
            "duration": round(samples.size / sr, 4),
            "end": round((cursor + samples.size) / sr, 4),
            "gap_after": round(gap_after, 4),
        })
        pieces.append(samples)
        cursor += samples.size
        if i < len(lines) - 1 and gap_after > 0:
            gap = np.zeros(int(round(sr * gap_after)), dtype=np.float32)
            pieces.append(gap)
            cursor += gap.size

    assert native_sr is not None
    joined = np.zeros(cursor, dtype=np.float32)
    pos = 0
    for p in pieces:
        joined[pos:pos + p.size] += p
        pos += p.size

    args.out_wav.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    pre_wav = args.out_wav.with_suffix(".pre_loudnorm.wav")
    sf.write(pre_wav, joined, native_sr, subtype="PCM_24")
    try:
        ratio = _loudnorm_two_pass(pre_wav, args.out_wav)
    finally:
        try:
            pre_wav.unlink()
        except OSError:
            pass
    if abs(ratio - 1.0) > 0.001:
        for t in timings:
            t["start"] = round(t["start"] * ratio, 4)
            t["duration"] = round(t["duration"] * ratio, 4)
            t["end"] = round(t["end"] * ratio, 4)
            t["gap_after"] = round(t["gap_after"] * ratio, 4)

    info = sf.info(str(args.out_wav))
    duration_sec = info.frames / float(info.samplerate)
    payload = {
        "out": str(args.out_wav),
        "engine": "qwen3-tts-1.7b-customvoice",
        "model": str(args.model),
        "speaker": args.speaker,
        "language": args.language,
        "supported_speakers": supported_speakers,
        "supported_languages": supported_languages,
        "seed": args.seed,
        "sample_rate": int(info.samplerate),
        "duration_sec": round(duration_sec, 4),
        "remotion_frames_30fps": int(round(duration_sec * 30)),
        "gap": args.gap,
        "lines": timings,
    }
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if not args.no_align:
        main_py = MAIN_PYTHON if MAIN_PYTHON.exists() else Path(sys.executable)
        align_script = Path(__file__).resolve().parent / "align_words.py"
        env = dict(os.environ)
        env.setdefault("HF_HOME", r"D:\ai-cache\huggingface")
        env.setdefault("XDG_CACHE_HOME", r"D:\ai-cache\xdg")
        env.setdefault("PIP_CACHE_DIR", r"D:\ai-cache\pip")
        env.setdefault("TORCH_HOME", r"D:\ai-cache\torch")
        cmd = [str(main_py), str(align_script), "--wav", str(args.out_wav),
               "--voice-json", str(args.out_json), "--model", args.align_model]
        r = subprocess.run(cmd, capture_output=True, text=True, env=env)
        if r.returncode != 0:
            print(f"WARNING: word alignment failed (rc={r.returncode}): {r.stderr[-2000:]}", file=sys.stderr)
        else:
            print(r.stdout.strip())
            try:
                payload = json.loads(args.out_json.read_text(encoding="utf-8"))
            except Exception:
                pass

    print(json.dumps({k: payload[k] for k in ("out", "duration_sec", "remotion_frames_30fps")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
