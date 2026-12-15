#!/usr/bin/env python3
"""Per-chunk VoxCPM2-GGUF narration with exact line timings (Hi-Fi cloning).

Drop-in companion to scripts/tts_lines_qwen.py: same output contract
(voice.wav + voice.json with lines[] + automatic align_words.py words[]),
but synthesis is chunked voxcpm2-cli reference cloning (`-r` + parenthesized
style control, probe-verified Case A) from one locked commercial-safe male
reference (assets/voices/channel_narrator_ref.*), stitched/mastered by
scripts/vocal_chain.py (forward broadcast chain).

Usage:
  python scripts/tts_lines_voxcpm2.py --script work/<slug>/script.txt \
      --out-wav work/<slug>/voice.wav --out-json work/<slug>/voice.json \
      [--seed 42] [--cfg 2.0] [--timesteps 12] [--no-align]

Aliases matching tts_lines_kokoro.py: --text-file (= --script),
--out (= --out-wav), --timings (= --out-json).
"""
from __future__ import annotations

import argparse
import difflib
import json
import os
import re
import subprocess
import sys
import time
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

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
VOXCLI = Path(r"D:\neuro-tools\llama-cpp-omni\build\bin\voxcpm2-cli.exe")
BASELM = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-BaseLM-Q8_0.gguf")
ACOUSTIC = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-Acoustic-F16.gguf")
DEFAULT_REF_WAV = REPO / "assets" / "voices" / "channel_narrator_ref.wav"
DEFAULT_REF_TXT = REPO / "assets" / "voices" / "channel_narrator_ref.txt"
# Probe-verified (Case A): parenthesized style is parsed as control, not spoken.
STYLE_HOOK = "(confident, energetic male business explainer, bright forward vocal projection, crisp engaging pace)"
STYLE_CONTEXT = "(clear, engaging male narrator, warm conversational projection, lively modern explainer pace)"
# TTS-input-only pronunciation overrides (script.txt / display text untouched).
# Single-word phonetic spellings verified by ASR probe (see pronunciation_probe.json).
PRONUNCIATION_OVERRIDES = {"Sonneborn": "Sonnborn"}


def apply_pronunciation_overrides(text: str) -> str:
    out = text
    for src, dst in PRONUNCIATION_OVERRIDES.items():
        out = re.sub(r"\b" + re.escape(src) + r"\b", dst, out)
    return out


def sculpt_prosody(text: str) -> str:
    """TTS-input-only punctuation prosody (script.txt/display text untouched).

    Ellipsis before a contrast pivot ("Except ...") for dramatic weight, and a
    comma pause before a revealed statistic ("... land, and 80 percent ...").
    Attached punctuation keeps the spoken word count unchanged.
    """
    out = re.sub(r"\s+(Except)\b", r" ...\1", text)
    out = re.sub(r"\s+and\s+(?=\d)", ", and ", out)
    return out


def split_sentences(text: str) -> list[str]:
    protected = re.sub(r"(\d)\.(\d)", r"\1<DEC>\2", text.replace("\n", " "))
    sents = [m.group(0).strip().replace("<DEC>", ".")
             for m in re.finditer(r"[^.!?]+[.!?]", protected) if m.group(0).strip()]
    return sents


def chunk_sentences(sents: list[str], max_chars: int = 210, max_per: int = 2):
    chunks, cur = [], []
    for s in sents:
        if cur and (len(cur) >= max_per or len(" ".join(cur + [s])) > max_chars):
            chunks.append(" ".join(cur)); cur = []
        cur.append(s)
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def beat_after(chunk_text: str, next_text: str | None) -> str:
    if next_text:
        head = next_text.lstrip()
        for cue in ("But ", "Except ", "Here's ", "Which means "):
            if head.startswith(cue):
                return "pivot"
    if "$" in chunk_text or "%" in chunk_text or re.search(r"\d", chunk_text):
        return "reveal"
    return "flow"


def chunk_is_valid(path: Path, text: str, min_wps: float = 2.4, max_wps: float = 4.0) -> tuple[bool, str]:
    if not path.exists() or path.stat().st_size < 1000:
        return False, "missing/empty wav"
    try:
        x, sr = sf.read(str(path), always_2d=False)
    except Exception as e:
        return False, f"unreadable wav: {e}"
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    dur = x.size / sr if sr else 0
    if dur <= 0:
        return False, "zero duration"
    wps = len(text.split()) / dur
    rms_db = 20 * np.log10(float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)) + 1e-12))
    if not (min_wps <= wps <= max_wps):
        return False, f"wps {wps:.2f} outside {min_wps}-{max_wps} (dur {dur:.2f}s)"
    if rms_db <= -38.0:
        return False, f"rms {rms_db:.1f} dBFS <= -38"
    return True, f"dur={dur:.2f}s wps={wps:.2f} rms={rms_db:.1f}dBFS"


def norm_tok(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def expand_chunks_to_sentences(aligned: dict, chunks: list[str], chunk_sents: list[list[str]]) -> list[dict]:
    """Partition aligned chunk words into sentence lines by token matching."""
    out_lines = []
    for ci, line in enumerate(aligned.get("lines", [])):
        words = line.get("words") or []
        sents = chunk_sents[ci]
        ref_toks = []
        tok_sent = []
        for si, s in enumerate(sents):
            for w in s.split():
                ref_toks.append(norm_tok(w)); tok_sent.append(si)
        hyp_toks = [norm_tok(str(w.get("word", ""))) for w in words]
        assign = [None] * len(words)
        sm = difflib.SequenceMatcher(a=ref_toks, b=hyp_toks, autojunk=False)
        for ai, bi, size in sm.get_matching_blocks():
            for k in range(size):
                if bi + k < len(assign):
                    assign[bi + k] = tok_sent[ai + k]
        # unmatched words: proportional position fallback
        last = 0
        for i in range(len(words)):
            if assign[i] is None:
                ref_pos = int(i * len(ref_toks) / max(1, len(words)))
                assign[i] = tok_sent[min(ref_pos, len(tok_sent) - 1)] if tok_sent else 0
                last = assign[i]
        for si, s in enumerate(sents):
            ws = [w for w, a in zip(words, assign) if a == si]
            if ws:
                start, end = float(ws[0]["start"]), float(ws[-1]["end"])
            else:
                start, end = float(line["start"]), float(line["end"])
            out_lines.append({
                "index": len(out_lines) + 1, "text": s,
                "start": round(start, 4), "duration": round(end - start, 4),
                "end": round(end, 4), "gap_after": 0.0, "words": ws,
            })
    for i in range(len(out_lines) - 1):
        out_lines[i]["gap_after"] = round(max(0.0, out_lines[i + 1]["start"] - out_lines[i]["end"]), 4)
    return out_lines


def main() -> None:
    ap = argparse.ArgumentParser(description="VoxCPM2-GGUF per-chunk cloned narrator (Qwen-contract compatible)")
    ap.add_argument("--script", "--text-file", dest="script", type=Path, required=True)
    ap.add_argument("--out-wav", "--out", dest="out_wav", type=Path, required=True)
    ap.add_argument("--out-json", "--timings", dest="out_json", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--cfg", type=float, default=2.2)
    ap.add_argument("--timesteps", type=int, default=12)
    ap.add_argument("--ref-wav", type=Path, default=DEFAULT_REF_WAV)
    ap.add_argument("--ref-text", type=Path, default=DEFAULT_REF_TXT)
    ap.add_argument("--voxcpm2-cli", type=Path, default=VOXCLI, dest="cli")
    ap.add_argument("--baselm", type=Path, default=BASELM)
    ap.add_argument("--acoustic", type=Path, default=ACOUSTIC)
    ap.add_argument("--style-file", type=Path, default=None,
                    help="Optional file whose text (a parenthesized VoiceDesign prompt) overrides the built-in chunk styles")
    ap.add_argument("--prompt-wav", type=Path, default=None,
                    help="Optional ultimate-cloning prompt WAV (combined with -r ref wav when given)")
    ap.add_argument("--prompt-text", default=None, help="Transcript of --prompt-wav")
    ap.add_argument("--prompt-text-file", type=Path, default=None, help="File containing transcript of --prompt-wav")
    ap.add_argument("--no-style", action="store_true", help="Send plain text with no parenthesized style (pure prompt-continuation modes)")
    ap.add_argument("--natural", action="store_true", help="Pass --natural to vocal_chain.py (transparent podcast mastering)")
    ap.add_argument("--prosody-sculpt", action="store_true", help="Apply TTS-input punctuation prosody sculpting (ellipsis pivot + reveal comma)")
    ap.add_argument("--gain-only", action="store_true", help="Pass --gain-only to vocal_chain.py (zero EQ/compression finish)")
    ap.add_argument("--sentences-per-chunk", type=int, default=2, help="Sentences per synthesis pass (default 2; use 4 for long paragraph passes)")
    ap.add_argument("--chunk-max-chars", type=int, default=210, help="Max chars per synthesis pass (default 210)")
    ap.add_argument("--min-wps", type=float, default=2.4, help="Chunk validity lower pace bound (default 2.4)")
    ap.add_argument("--max-wps", type=float, default=4.0, help="Chunk validity upper pace bound (default 4.0)")
    ap.add_argument("--chunks-dir", type=Path, default=None)
    ap.add_argument("--no-align", action="store_true", help="Skip align_words.py (voice.json keeps chunk lines)")
    ap.add_argument("--align-model", default="base.en")
    args = ap.parse_args()

    for p, lab in ((args.script, "script"), (args.ref_wav, "ref wav"), (args.ref_text, "ref text"),
                   (args.cli, "voxcpm2-cli"), (args.baselm, "BaseLM GGUF"), (args.acoustic, "Acoustic GGUF")):
        if not p.exists():
            print(f"ERROR: {lab} not found: {p}", file=sys.stderr); sys.exit(1)
    prompt_text = None
    if args.prompt_wav:
        if not args.prompt_wav.exists():
            print(f"ERROR: prompt wav not found: {args.prompt_wav}", file=sys.stderr); sys.exit(1)
        if args.prompt_text_file:
            prompt_text = args.prompt_text_file.read_text(encoding="utf-8").strip()
        elif args.prompt_text:
            prompt_text = args.prompt_text.strip()
        if not prompt_text:
            print("ERROR: --prompt-wav requires --prompt-text or --prompt-text-file", file=sys.stderr); sys.exit(1)
    ref_text = args.ref_text.read_text(encoding="utf-8").strip()
    text = args.script.read_text(encoding="utf-8-sig")
    sents = split_sentences(text)
    if not sents:
        print("ERROR: no sentences in script", file=sys.stderr); sys.exit(1)
    chunks = chunk_sentences(sents, max_chars=args.chunk_max_chars, max_per=args.sentences_per_chunk)
    chunk_sents: list[list[str]] = []
    _idx = 0
    for c in chunks:
        n = len(split_sentences(c)); chunk_sents.append(sents[_idx:_idx + n]); _idx += n
    beats = [beat_after(chunks[i], chunks[i + 1] if i + 1 < len(chunks) else None) for i in range(len(chunks) - 1)]
    print(f"sentences={len(sents)} chunks={len(chunks)} beats={beats}", flush=True)
    for i, c in enumerate(chunks):
        print(f" chunk{i+1} ({len(c)} chars, {len(c.split())} words): {c}", flush=True)

    chunks_dir = args.chunks_dir or (Path(r"D:\ai-cache\tmp") / f"voxcpm2_chunks_{args.out_wav.stem}")
    chunks_dir.mkdir(parents=True, exist_ok=True)
    style_override = None
    if args.style_file:
        style_override = args.style_file.read_text(encoding="utf-8").strip() or None

    def chunk_style(ci: int, ctext: str) -> str:
        # --style-file (locked candidate prompt) wins for every chunk.
        if style_override:
            return style_override
        if args.no_style:
            return ""
        # Hook (first chunk) / stat-reveal chunks get the energetic style;
        # context chunks get the warm conversational style (probe Case A).
        if ci == 1 or re.search(r"\d|\$|%|percent|billion", ctext, re.IGNORECASE):
            return STYLE_HOOK
        return STYLE_CONTEXT

    def chunk_rms_db(path: Path) -> float:
        x, _sr = sf.read(str(path), always_2d=False)
        if getattr(x, "ndim", 1) > 1:
            x = x.mean(axis=1)
        return float(20 * np.log10(float(np.sqrt(np.mean(np.asarray(x, dtype=np.float64) ** 2)) + 1e-12)))

    def generate_chunk(ci: int, ctext: str, raw: Path, seed: int) -> bool:
        ctext_tts = apply_pronunciation_overrides(ctext)
        if args.prosody_sculpt:
            ctext_tts = sculpt_prosody(ctext_tts)
        styled = f"{chunk_style(ci, ctext)}{ctext_tts}"
        cmd = [str(args.cli), "-t", styled, "-o", str(raw),
               "-r", str(args.ref_wav)]
        if args.prompt_wav:
            cmd += ["--prompt-wav", str(args.prompt_wav), "--prompt-text", prompt_text]
        cmd += ["--cfg", str(args.cfg), "--timesteps", str(args.timesteps),
                "--seed", str(seed), "--cpu", str(args.baselm), str(args.acoustic)]
        t0 = time.time()
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=7200)
        ok, why = chunk_is_valid(raw, ctext, args.min_wps, args.max_wps) if raw.exists() else (False, "no output")
        print(f" chunk{ci} seed={seed} exit={r.returncode} {time.time()-t0:.0f}s valid={ok} ({why})", flush=True)
        if r.returncode != 0:
            print(f"  stderr tail: {(r.stderr or '')[-1200:]}", flush=True)
        return ok

    chunk_paths = []
    chunk_seeds: dict[int, int] = {}
    chunk_styles: list[str] = []
    for ci, ctext in enumerate(chunks, 1):
        raw = chunks_dir / f"chunk{ci}.wav"
        chunk_styles.append(chunk_style(ci, ctext))
        need_gen = True
        if raw.exists():
            # Cached chunks were generated in prompt-continuation mode; only
            # reuse them when the chunks dir is the -r style cache (fresh dir
            # per out-stem in practice). Validate strictly either way.
            ok, why = chunk_is_valid(raw, ctext, args.min_wps, args.max_wps)
            print(f" chunk{ci} existing valid={ok} ({why})", flush=True)
            need_gen = not ok
            if not need_gen:
                chunk_seeds[ci] = args.seed
        if need_gen:
            done = False
            for attempt, seed in enumerate((args.seed, args.seed + 1)):
                if attempt:
                    print(f" chunk{ci} retry seed={seed}", flush=True)
                if generate_chunk(ci, ctext, raw, seed):
                    chunk_seeds[ci] = seed; done = True; break
                chunk_seeds[ci] = seed
            if not done and not raw.exists():
                print(f"ERROR: chunk{ci} generation failed twice", file=sys.stderr); sys.exit(2)
            if not done:
                print(f"WARNING: chunk{ci} still invalid after retry, keeping last output", file=sys.stderr)
        chunk_paths.append(raw)

    # Median-relative RMS energy check: regenerate dull/quiet outliers once.
    if len(chunk_paths) >= 3:
        rms_vals = [chunk_rms_db(p) for p in chunk_paths]
        med_rms = float(np.median(rms_vals))
        print(f" chunk RMS dBFS {[round(v,1) for v in rms_vals]} median={med_rms:.1f}", flush=True)
        for ci, (raw, rv) in enumerate(zip(chunk_paths, rms_vals), 1):
            if rv < med_rms - 8.0:
                seed = chunk_seeds.get(ci, args.seed) + 1
                print(f" chunk{ci} dull/quiet outlier rms={rv:.1f} (median {med_rms:.1f}); retry seed={seed}", flush=True)
                tmp_raw = chunks_dir / f"chunk{ci}.retry.wav"
                if generate_chunk(ci, chunks[ci - 1], tmp_raw, seed):
                    tmp_raw.replace(raw); chunk_seeds[ci] = seed
                    print(f" chunk{ci} replaced with retry (rms={chunk_rms_db(raw):.1f})", flush=True)
                else:
                    print(f"WARNING: chunk{ci} retry not better; keeping original", file=sys.stderr)
                    try: tmp_raw.unlink()
                    except OSError: pass

    args.out_wav.parent.mkdir(parents=True, exist_ok=True)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    timings_path = chunks_dir / "vocal_timings.json"
    vc_cmd = [sys.executable, str(SCRIPTS_DIR / "vocal_chain.py"),
              "--out", str(args.out_wav), "--beats", ",".join(beats),
              "--timings-out", str(timings_path), "--verify"]
    if args.gain_only:
        vc_cmd.append("--gain-only")
    elif args.natural:
        vc_cmd.append("--natural")
    vc_cmd += [str(p) for p in chunk_paths]
    env = dict(os.environ)
    r = subprocess.run(vc_cmd, capture_output=True, text=True, env=env, timeout=1800)
    print(r.stdout[-3000:] if r.stdout else "")
    if r.returncode != 0:
        print(f"ERROR vocal_chain failed: {(r.stderr or '')[-2000:]}", file=sys.stderr); sys.exit(3)
    timings = json.loads(timings_path.read_text(encoding="utf-8"))
    info = sf.info(str(args.out_wav))
    duration_sec = info.frames / float(info.samplerate)

    chunk_lines = []
    spans = timings["chunk_spans"]
    for i, (ctext, sp) in enumerate(zip(chunks, spans)):
        gap_after = round(spans[i + 1]["start"] - sp["end"], 4) if i + 1 < len(spans) else 0.0
        chunk_lines.append({"index": i + 1, "text": ctext, "start": sp["start"],
                            "duration": round(sp["end"] - sp["start"], 4), "end": sp["end"],
                            "gap_after": max(0.0, gap_after)})
    payload = {
        "out": str(args.out_wav), "engine": "voxcpm2-gguf-clone",
        "model": str(args.baselm), "acoustic": str(args.acoustic),
        "ref_wav": str(args.ref_wav), "ref_text": ref_text,
        "clone_mode": ("-r + --prompt-wav continuation" if args.prompt_wav else "-r + parenthesized style control (probe Case A)"),
        "prompt_wav": str(args.prompt_wav) if args.prompt_wav else None,
        "prompt_text": prompt_text,
        "natural_mastering": bool(args.natural),
        "pronunciation_overrides": PRONUNCIATION_OVERRIDES,
        "prosody_sculpt": bool(args.prosody_sculpt),
        "gain_only_mastering": bool(args.gain_only),
        "sentences_per_chunk": args.sentences_per_chunk,
        "chunk_styles": chunk_styles, "chunk_seeds": {str(k): v for k, v in chunk_seeds.items()},
        "seed": args.seed, "cfg": args.cfg, "timesteps": args.timesteps,
        "beats": beats, "sample_rate": int(info.samplerate),
        "duration_sec": round(duration_sec, 4),
        "remotion_frames_30fps": int(round(duration_sec * 30)),
        "lines": chunk_lines,
    }
    args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if not args.no_align:
        al_cmd = [sys.executable, str(SCRIPTS_DIR / "align_words.py"),
                  "--wav", str(args.out_wav), "--voice-json", str(args.out_json),
                  "--model", args.align_model]
        r = subprocess.run(al_cmd, capture_output=True, text=True, env=env, timeout=3600)
        if r.returncode != 0:
            print(f"WARNING: align_words failed (rc={r.returncode}): {(r.stderr or '')[-1500:]}", file=sys.stderr)
        else:
            print(r.stdout.strip(), flush=True)
            aligned = json.loads(args.out_json.read_text(encoding="utf-8"))
            payload["lines"] = expand_chunks_to_sentences(aligned, chunks, chunk_sents)
            payload["word_count"] = aligned.get("word_count", sum(len(l.get("words") or []) for l in payload["lines"]))
            payload["alignment_method"] = aligned.get("alignment_method")
            args.out_json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    print(json.dumps({"out": str(args.out_wav), "duration_sec": payload["duration_sec"],
                      "remotion_frames_30fps": payload["remotion_frames_30fps"],
                      "word_count": payload.get("word_count")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
