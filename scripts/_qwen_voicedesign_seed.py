#!/usr/bin/env python3
"""One-off Qwen3-TTS VoiceDesign seed generator (run under the Qwen venv).

Usage (venv python):
  python _qwen_voicedesign_seed.py --model <VoiceDesign model dir> --out seed.wav \
      --text "..." --instruct "..." [--language English] [--seed 42]
Local files only; no downloads.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

for _k, _v in {
    "HF_HOME": r"D:\ai-cache\huggingface",
    "TMP": r"D:\ai-cache\tmp",
    "TEMP": r"D:\ai-cache\tmp",
    "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
}.items():
    os.environ.setdefault(_k, _v)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--instruct", required=True)
    ap.add_argument("--language", default="English")
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    import inspect

    import numpy as np
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel

    torch.manual_seed(args.seed)
    try:
        torch.cuda.manual_seed_all(args.seed)
    except Exception:
        pass

    load_kwargs: dict = {"local_files_only": True}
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
                print(f"loaded Qwen3TTSModel dtype={dtype_name} attn={attn}", file=sys.stderr, flush=True)
                break
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                print(f"load failed dtype={dtype_name} attn={attn}: {exc}", file=sys.stderr, flush=True)
        if model is not None:
            break
    if model is None:
        print(f"ERROR: could not load model: {last_exc}", file=sys.stderr)
        sys.exit(1)

    fn = model.generate_voice_design
    sig = inspect.signature(fn)
    kwargs: dict = {}
    if "text" in sig.parameters:
        kwargs["text"] = args.text
    if "instruct" in sig.parameters:
        kwargs["instruct"] = args.instruct
    if "language" in sig.parameters:
        kwargs["language"] = args.language
    if kwargs:
        wavs, sr = fn(**kwargs)
    else:
        wavs, sr = fn(args.text, args.instruct, args.language)

    samples = wavs[0] if isinstance(wavs, (list, tuple)) else wavs
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    sr = int(sr)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(args.out), samples, sr, subtype="PCM_16")
    print(f"wrote {args.out} sr={sr} dur={samples.size / sr:.2f}s", flush=True)


if __name__ == "__main__":
    main()
