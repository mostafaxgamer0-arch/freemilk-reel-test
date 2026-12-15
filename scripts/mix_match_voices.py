#!/usr/bin/env python3
"""6 mix-and-match natural male narrator candidates STRICTLY from user's 6 refs.

Sources are ONLY the light-touch cleaned clips in D:/ai-cache/tmp/user_refs_clean/
(from scripts/prep_user_refs.py off D:/ai-cache/tmp/references by user). No Qwen
seeds, no external datasets, no downloads (HF offline, local models only).

Modes:
  python scripts/mix_match_voices.py                 # probe (if needed) + build all 6
  python scripts/mix_match_voices.py --probe-only    # -r + --prompt-wav CLI probe only
  python scripts/mix_match_voices.py --candidates 1,4 [--force-render]
  python scripts/mix_match_voices.py --custom --refs 3,4 --weights 0.6,0.4 --cfg 1.7 --style "..."
  python scripts/mix_match_voices.py --lock 1        # install winner, full re-render pipeline
All candidates: cfg 1.65-1.85, timesteps 12, natural pace target 2.30-2.75 wps
(retry seed+1 / phonetic "Son-uh-born" if >2.95 wps or Sonneborn garbled),
vocal_chain.py --natural mastering, bed mix via mix.py (~11.85 LU gap).
Transcription via stable-ts on soundfile ndarrays (PyAV file-decode workaround).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

for _k, _v in {
    "HF_HOME": r"D:\ai-cache\huggingface",
    "TMP": r"D:\ai-cache\tmp",
    "TEMP": r"D:\ai-cache\tmp",
    "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
    "HF_HUB_OFFLINE": "1",
    "TRANSFORMERS_OFFLINE": "1",
}.items():
    os.environ[_k] = _v

import numpy as np
import soundfile as sf

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))
from tts_lines_voxcpm2 import chunk_sentences, split_sentences  # noqa: E402

VOXCLI = Path(r"D:\neuro-tools\llama-cpp-omni\build\bin\voxcpm2-cli.exe")
BASELM = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-BaseLM-Q8_0.gguf")
ACOUSTIC = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-Acoustic-F16.gguf")
CLEAN_DIR = Path(r"D:\ai-cache\tmp\user_refs_clean")
CLEAN_MANIFEST = CLEAN_DIR / "manifest.json"
OUT_DIR = Path(r"D:\ai-cache\tmp\voice_mix_v2")
REFS_DIR = OUT_DIR / "refs"
RAW_DIR = OUT_DIR / "raw"
SCRIPT_TXT = REPO / "work" / "mcdonalds-landlord" / "script.txt"
WORK_DIR = REPO / "work" / "mcdonalds-landlord"
SR = 16000  # VoxCPM2 AudioVAE reference rate for v2 composites
PACE_MAX_ACCEPT = 2.95

HYPE_BANNED = ["energetic", "punchy", "lively", "youtube explainer", "commercial"]


def env() -> dict:
    e = dict(os.environ)
    e.update({"HF_HOME": r"D:\ai-cache\huggingface", "TMP": r"D:\ai-cache\tmp",
              "TEMP": r"D:\ai-cache\tmp", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
              "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    return e


def run(cmd, timeout=1800):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env())


_stable_model = None


def stable_model():
    global _stable_model
    if _stable_model is None:
        import stable_whisper
        _stable_model = stable_whisper.load_faster_whisper(
            "base.en", device="cpu", compute_type="int8", download_root="D:/ai-cache/whisper")
    return _stable_model


def transcribe_16k(path: Path) -> dict:
    """stable-ts on a soundfile-decoded ndarray (16 kHz resample if needed)."""
    x, sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    if sr != 16000:
        from scipy.signal import resample_poly
        g = np.gcd(sr, 16000)
        x = resample_poly(x, 16000 // g, sr // g).astype(np.float32)
    result = stable_model().transcribe(x, language="en", word_timestamps=True)
    words, parts = [], []
    segs = getattr(result, "segments", None) or (result if isinstance(result, list) else [])
    for seg in segs:
        seg_words = seg.get("words") if isinstance(seg, dict) else getattr(seg, "words", None)
        seg_text = seg.get("text") if isinstance(seg, dict) else getattr(seg, "text", "")
        if seg_text:
            parts.append(str(seg_text).strip())
        if seg_words:
            for w in seg_words:
                if isinstance(w, dict):
                    wt, ws_, we = w.get("word", ""), w.get("start"), w.get("end")
                else:
                    wt, ws_, we = getattr(w, "word", ""), getattr(w, "start", None), getattr(w, "end", None)
                if wt:
                    words.append({"word": str(wt).strip(),
                                  "start": round(float(ws_), 4) if ws_ is not None else None,
                                  "end": round(float(we), 4) if we is not None else None})
    transcript = " ".join(parts).strip()
    if not words and transcript:
        words = [{"word": w, "start": None, "end": None} for w in transcript.split()]
    return {"transcript": transcript, "words": words, "word_count": len(words)}


def load_clean_entries() -> dict[str, dict]:
    if not CLEAN_MANIFEST.exists():
        raise SystemExit(f"ERROR: {CLEAN_MANIFEST} missing; run scripts/prep_user_refs.py first")
    man = json.loads(CLEAN_MANIFEST.read_text(encoding="utf-8"))
    return {e["ref_label"]: e for e in man["references"]}


def wav_duration(path: Path) -> float:
    info = sf.info(str(path))
    return info.frames / float(info.samplerate)


def audio_stats(path: Path) -> dict:
    x, sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float64)
    rms = float(np.sqrt(np.mean(x ** 2) + 1e-18)) if x.size else 0.0
    return {"duration_sec": round(x.size / sr, 4) if sr else 0.0, "sr": int(sr),
            "rms_dbfs": round(20 * math.log10(rms + 1e-12), 2),
            "peak_dbfs": round(20 * math.log10(float(np.max(np.abs(x))) + 1e-12), 2) if x.size else None}


def norm_tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9'-]+", text.lower())


def sonneborn_check(transcript: str, chunk_plain: str) -> dict:
    """ASR pronunciation check for the name in a chunk that contains it."""
    if "sonneborn" not in chunk_plain.lower() and "son-uh-born" not in chunk_plain.lower():
        return {"applicable": False, "ok": None, "matched": None}
    toks = [t.strip("-'") for t in norm_tokens(transcript)]
    joined = " ".join(toks)
    accepted = {"sonneborn", "sonborn", "sonneborne", "sonnebourn", "sonnborn",
                "sunborn", "sanborn", "sonneburn", "sonaborn"}
    for t in toks:
        if t in accepted:
            return {"applicable": True, "ok": True, "matched": t}
    for pat in ("son uh born", "son born", "sonne born", "sun born", "san born"):
        if pat in joined:
            return {"applicable": True, "ok": True, "matched": pat}
    return {"applicable": True, "ok": False, "matched": None}


# ---------------------------------------------------------------- phrase segments

def phrase_segment(entry: dict, target_sec: float) -> tuple[np.ndarray, dict]:
    """Complete phrase window snapped to word boundaries (breath-inclusive tails)."""
    x, sr = sf.read(entry["clean_wav"], always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    assert sr == SR, f"{entry['clean_wav']} must be 16k, got {sr}"
    words = [w for w in entry.get("words") or [] if w.get("start") is not None and w.get("end") is not None]
    if not words:
        n = min(x.size, int(target_sec * SR))
        return x[:n], {"start_sec": 0.0, "end_sec": round(n / SR, 3), "source": "fallback_head_window",
                       "words_text": entry.get("transcript", "")[:80]}
    best = None
    for i in range(len(words)):
        for j in range(i, len(words)):
            dur = words[j]["end"] - words[i]["start"]
            if dur < max(1.2, target_sec * 0.6) or dur > target_sec * 1.35 + 0.6:
                continue
            gap_before = words[i]["start"] - words[i - 1]["end"] if i > 0 else 0.5
            gap_after = words[j + 1]["start"] - words[j]["end"] if j + 1 < len(words) else 0.5
            score = -abs(dur - target_sec) * 2.0 + min(gap_before, 0.4) * 1.5 + min(gap_after, 0.4) * 1.5
            if i > 0 and re.search(r"[.!?]['\")]*$", str(words[i - 1]["word"])):
                score += 0.3  # sentence-initial start
            if re.search(r"[.!?]['\")]*$", str(words[j]["word"])):
                score += 0.3  # sentence-final end
            if best is None or score > best[0]:
                best = (score, i, j)
    if best is None:
        words_sorted = words
        best = (0.0, 0, min(len(words_sorted) - 1, max(0, int(target_sec * 2.5))))
    _, i, j = best
    s0 = max(0, int(round((words[i]["start"] - 0.03) * SR)))
    s1 = min(x.size, int(round((words[j]["end"] + 0.10) * SR)))
    seg = x[s0:s1]
    info = {"start_sec": round(s0 / SR, 4), "end_sec": round(s1 / SR, 4),
            "duration_sec": round(seg.size / SR, 4),
            "word_index_start": i, "word_index_end": j,
            "words_text": " ".join(str(w["word"]) for w in words[i:j + 1])}
    return seg, info


def build_composite(segments: list[tuple[np.ndarray, int]], out: Path) -> Path:
    """RMS-matched segments joined by silent breath gaps (ms), 15 ms outer fades, 16 kHz."""
    segs = [np.asarray(s, dtype=np.float32) for s, _ in segments]
    rmss = [float(np.sqrt(np.mean(s.astype(np.float64) ** 2) + 1e-18)) for s in segs]
    target = float(np.exp(np.mean(np.log([max(r, 1e-9) for r in rmss])))) if rmss else 0.05
    scaled = []
    for s, r in zip(segs, rmss):
        scaled.append((s * (target / max(r, 1e-12))).astype(np.float32))
    peak = max(float(np.max(np.abs(s))) if s.size else 0.0 for s in scaled) if scaled else 0.0
    if peak > 0.89:
        scaled = [s * (0.89 / peak) for s in scaled]
    parts = []
    for k, s in enumerate(scaled):
        parts.append(s)
        if k < len(segments) - 1:
            parts.append(np.zeros(int(round(segments[k][1] / 1000 * SR)), dtype=np.float32))
    y = np.concatenate(parts).astype(np.float32) if parts else np.zeros(0, dtype=np.float32)
    n = min(y.size // 2, int(round(0.015 * SR)))
    if n > 1:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        y[:n] *= ramp
        y[-n:] *= ramp[::-1]
    out.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(out), y, SR, subtype="PCM_16")
    return out


# ---------------------------------------------------------------- VoxCPM2 render

def render_once(styled: str, plain_count_text: str, r_wav: Path | None,
                prompt_wav: Path | None, prompt_text: str | None,
                out: Path, cfg: float, seed: int, backend: str) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(VOXCLI), "-t", styled, "-o", str(out)]
    if r_wav:
        cmd += ["-r", str(r_wav)]
    if prompt_wav:
        cmd += ["--prompt-wav", str(prompt_wav), "--prompt-text", prompt_text or ""]
    cmd += ["--cfg", str(cfg), "--timesteps", "12", "--seed", str(seed)]
    if backend == "cpu":
        cmd.append("--cpu")
    cmd += [str(BASELM), str(ACOUSTIC)]
    t0 = time.time()
    try:
        r = run(cmd, timeout=1500)
        rc, stderr_tail = r.returncode, (r.stderr or "")[-800:]
    except subprocess.TimeoutExpired:
        rc, stderr_tail = -99, "TIMEOUT"
    rec = {"backend": backend, "seed": seed, "exit": rc, "elapsed_sec": round(time.time() - t0, 1),
           "stderr_tail": stderr_tail if rc != 0 else ""}
    if out.exists() and rc == 0:
        st = audio_stats(out)
        rec.update(st)
        rec["words_expected"] = len(plain_count_text.split())
        rec["wps"] = round(rec["words_expected"] / st["duration_sec"], 3) if st["duration_sec"] else None
        rec["basic_ok"] = bool(st["duration_sec"] > 0.5 and st["rms_dbfs"] > -38.0)
    else:
        rec.update({"duration_sec": None, "wps": None, "basic_ok": False})
    return rec


def render_chunk_natural(plain: str, r_wav, prompt_wav, prompt_text,
                         style: str | None, cfg: float, seed: int,
                         out: Path, force: bool = False) -> dict:
    """Retry rules: accept pace <=2.95 wps (+ Sonneborn ASR ok); else seed+1, then phonetic."""
    styled_text = f"{style}{plain}" if style else plain
    phonetic = plain.replace("Sonneborn", "Son-uh-born")
    attempts_spec = [(seed, styled_text, plain, "plain"),
                     (seed + 1, styled_text, plain, "seed+1")]
    if phonetic != plain:
        attempts_spec.append((seed + 1, f"{style}{phonetic}" if style else phonetic, plain, "phonetic_sonneborn"))
    attempts = []
    best = None  # (penalty, attempt_path, rec)
    for ai, (sd, styled, count_text, mode) in enumerate(attempts_spec, 1):
        alt = out.with_name(f"{out.stem}_a{ai}.wav")
        rec = render_once(styled, count_text, r_wav, prompt_wav, prompt_text, alt, cfg, sd, "gpu")
        if rec["exit"] != 0 or not rec.get("basic_ok"):
            rec_cpu = render_once(styled, count_text, r_wav, prompt_wav, prompt_text, alt, cfg, sd, "cpu")
            rec_cpu["gpu_failed"] = rec
            rec = rec_cpu
        sonn = {"applicable": False, "ok": None}
        transcript = ""
        if rec.get("basic_ok"):
            try:
                tr = transcribe_16k(alt)
                transcript = tr["transcript"]
            except Exception as e:
                transcript = f"<transcribe_error: {e}>"
            sonn = sonneborn_check(transcript, count_text)
        wps = rec.get("wps")
        pace_ok = bool(wps is not None and 1.6 <= wps <= PACE_MAX_ACCEPT)
        sonn_ok = (sonn["ok"] is True) or (not sonn["applicable"])
        penalty = (0 if rec.get("basic_ok") else 10.0)
        if wps is not None and wps > PACE_MAX_ACCEPT:
            penalty += (wps - PACE_MAX_ACCEPT) * 3.0
        if sonn["applicable"] and sonn["ok"] is not True:
            penalty += 2.0
        entry = {"attempt": ai, "mode": mode, "seed_used": sd, "tts_text": styled,
                 "wps": wps, "sonneborn": sonn, "transcript": transcript,
                 "pace_ok": pace_ok, "accepted": bool(rec.get("basic_ok") and pace_ok and sonn_ok),
                 "render": rec, "attempt_wav": str(alt)}
        attempts.append(entry)
        if best is None or penalty < best[0]:
            best = (penalty, alt, entry)
        print(f"    attempt{ai} {mode} seed={sd} backend={rec['backend']} wps={wps} "
              f"sonneborn={sonn} accepted={entry['accepted']}", flush=True)
        if entry["accepted"]:
            best = (penalty, alt, entry)
            break
    chosen_entry, chosen_path = best[2], best[1]
    shutil.copyfile(chosen_path, out)
    return {"out": str(out), "chosen_attempt": chosen_entry["attempt"],
            "chosen_mode": chosen_entry["mode"], "attempts": attempts,
            "accepted_strict": bool(chosen_entry["accepted"])}


# ---------------------------------------------------------------- CLI probe

def probe_cli(entries: dict[str, dict], opening: list[str]) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    help_r = run([str(VOXCLI), "--help"], timeout=180)
    help_text = ((help_r.stdout or "") + "\n" + (help_r.stderr or "")).strip()
    probe_wav = OUT_DIR / "probe_dual" / "probe_dual_clone.wav"
    probe_wav.parent.mkdir(parents=True, exist_ok=True)
    r_wav = Path(entries["ref4"]["clean_wav"])
    prompt_wav = Path(entries["ref3"]["clean_wav"])
    prompt_text = entries["ref3"]["transcript"]
    plain = opening[0]
    rec = render_once(plain, plain, r_wav, prompt_wav, prompt_text, probe_wav, 1.75, 42, "gpu")
    if rec["exit"] != 0 or not rec.get("basic_ok"):
        rec_cpu = render_once(plain, plain, r_wav, prompt_wav, prompt_text, probe_wav, 1.75, 42, "cpu")
        rec_cpu["gpu_attempt"] = rec
        rec = rec_cpu
    transcript, overlap = "", None
    if rec.get("basic_ok"):
        try:
            tr = transcribe_16k(probe_wav)
            transcript = tr["transcript"]
            exp = norm_tokens(plain)
            heard = set(norm_tokens(transcript))
            overlap = round(sum(1 for t in exp if t in heard) / max(1, len(exp)), 3)
        except Exception as e:
            transcript = f"<error: {e}>"
    supported = bool(rec.get("basic_ok") and overlap is not None and overlap >= 0.75)
    result = {
        "help_tail": help_text[-2500:],
        "dual_probe": {
            "r_wav": str(r_wav), "prompt_wav": str(prompt_wav), "prompt_text": prompt_text,
            "text": plain, "cfg": 1.75, "timesteps": 12, "seed": 42,
            "render": rec, "transcript": transcript, "expected_token_overlap": overlap,
            "probe_wav": str(probe_wav),
        },
        "r_plus_prompt_wav_supported": supported,
        "verdict": ("supported: -r + --prompt-wav/--prompt-text together produced clean matching speech"
                    if supported else
                    "NOT supported/unclean: recipes 3/5 fall back (mix3 blend / mix5 best available mode)"),
    }
    (OUT_DIR / "cli_probe.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f" probe verdict: {result['verdict']}\n  transcript={transcript!r} overlap={overlap}", flush=True)
    return result


def load_probe_cached() -> dict | None:
    p = OUT_DIR / "cli_probe.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ---------------------------------------------------------------- recipes

def check_hype(style: str | None) -> list[str]:
    if not style:
        return []
    low = style.lower()
    return [w for w in HYPE_BANNED if w in low]


def build_specs(entries: dict[str, dict], probe_supported: bool) -> list[dict]:
    specs = [
        {"num": 1, "slug": "mix_1_warm_deep_blend", "mode": "blend_r", "cfg": 1.75,
         "style": "(calm, natural 32-year-old male storyteller speaking casually to a friend, unhurried conversational pace, natural pauses and subtle breaths, warm close-mic voice)",
         "segments": [("ref3", 4.5), ("ref4", 4.5)], "gap_ms": 180},
        {"num": 2, "slug": "mix_2_deep_gravitas_blend", "mode": "blend_r", "cfg": 1.70,
         "style": "(deep, grounded male documentary narrator, slow deliberate unhurried cadence, relaxed warm tone, natural human phrasing)",
         "segments": [("ref4", 4.5), ("ref5", 4.0)], "gap_ms": 180},
        {"num": 4, "slug": "mix_4_expressive_baritone_blend", "mode": "blend_r", "cfg": 1.80,
         "style": "(conversational male podcast host letting you in on an interesting secret, relaxed unhurried pace, natural inflection, warm authentic human voice)",
         "segments": [("ref4", 5.0), ("ref0", 3.5)], "gap_ms": 180},
        {"num": 6, "slug": "mix_6_pure_ref4_hifi_plus_subtle_blend", "mode": "blend_r", "cfg": 1.65,
         "style": "(natural, unhurried male voice, casual storytelling pace, warm and real, zero announcer tone)",
         "segments": [("ref5", 3.0), ("ref3", 3.0), ("ref0", 3.0)], "gap_ms": 150},
    ]
    if probe_supported:
        specs.append({"num": 3, "slug": "mix_3_cross_timbre_cadence", "mode": "cross_clone", "cfg": 1.75,
                      "style": None, "r_ref": "ref4", "prompt_ref": "ref3",
                      "note": "-r ref4 timbre + --prompt-wav ref3 cadence, no style tag (probe-supported)"})
        specs.append({"num": 5, "slug": "mix_5_pure_ref3_hifi_continuation", "mode": "hifi", "cfg": 1.70,
                      "style": None, "r_ref": "ref3", "prompt_ref": "ref3",
                      "note": "--prompt-wav ref3 + -r ref3 (both supported), no style tag"})
    else:
        specs.append({"num": 3, "slug": "mix_3_cross_timbre_cadence", "mode": "blend_r", "cfg": 1.75,
                      "style": "(unhurried, thoughtful male narrator, slow relaxed conversational rhythm, warm natural voice)",
                      "segments": [("ref3", 5.4), ("ref4", 3.6)], "gap_ms": 180,
                      "note": "fallback blend 60/40 (dual-path not supported)"})
        specs.append({"num": 5, "slug": "mix_5_pure_ref3_hifi_continuation", "mode": "hifi", "cfg": 1.70,
                      "style": None, "r_ref": None, "prompt_ref": "ref3",
                      "note": "--prompt-wav ref3 only (dual-path not supported), no style tag"})
    specs.sort(key=lambda s: s["num"])
    for s in specs:
        s["hype_words_found"] = check_hype(s.get("style"))
        s["timesteps"] = 12
        s["seed"] = 42
    return specs


def build_refs_for_specs(specs: list[dict], entries: dict[str, dict], force: bool = False) -> dict[str, dict]:
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    setups: dict[str, dict] = {}
    for spec in specs:
        setup = {"slug": spec["slug"], "num": spec["num"], "mode": spec["mode"], "cfg": spec["cfg"],
                 "timesteps": 12, "seed": 42, "style": spec.get("style"),
                 "hype_words_found": spec["hype_words_found"]}
        if spec.get("note"):
            setup["note"] = spec["note"]
        if spec["mode"] == "blend_r":
            comp_path = REFS_DIR / f"ref_mix_{spec['num']}.wav"
            seg_infos = []
            if force or not comp_path.exists():
                seg_arrays = []
                for label, target in spec["segments"]:
                    seg, info = phrase_segment(entries[label], target)
                    seg_arrays.append((seg, spec["gap_ms"]))
                    seg_infos.append({"ref_label": label, "clean_wav": entries[label]["clean_wav"],
                                      "target_sec": target, **info})
                build_composite(seg_arrays, comp_path)
            else:
                for label, target in spec["segments"]:
                    _, info = phrase_segment(entries[label], target)
                    seg_infos.append({"ref_label": label, "clean_wav": entries[label]["clean_wav"],
                                      "target_sec": target, **info})
            setup["r_ref_wav"] = str(comp_path)
            setup["composite_duration_sec"] = round(wav_duration(comp_path), 4)
            setup["segments"] = seg_infos
            setup["gap_ms_between_segments"] = spec["gap_ms"]
        else:  # cross_clone / hifi
            setup["r_ref_label"] = spec.get("r_ref")
            setup["r_ref_wav"] = entries[spec["r_ref"]]["clean_wav"] if spec.get("r_ref") else None
            setup["prompt_ref_label"] = spec["prompt_ref"]
            setup["prompt_wav"] = entries[spec["prompt_ref"]]["clean_wav"]
            setup["prompt_text"] = entries[spec["prompt_ref"]]["transcript"]
        setups[spec["slug"]] = setup
        print(f" recipe {spec['num']} setup ready: {setup.get('r_ref_wav') or setup.get('prompt_wav')}", flush=True)
    return setups


# ---------------------------------------------------------------- mastering / mix

def measure_loudnorm(path: Path) -> dict:
    r = run(["ffmpeg", "-v", "info", "-i", str(path), "-af",
             "loudnorm=I=-14.5:TP=-1.5:LRA=8.5:print_format=json", "-f", "null", "-"], timeout=300)
    m = re.findall(r"\{\s*\"input_i\".*?\}", r.stderr or "", re.DOTALL)
    if m:
        try:
            d = json.loads(m[-1])
            return {"integrated_lufs": float(d["input_i"]), "true_peak_dbtp": float(d["input_tp"]),
                    "lra": float(d["input_lra"])}
        except Exception:
            pass
    return {"integrated_lufs": None, "true_peak_dbtp": None, "lra": None}


def master_and_mix(slug: str, chunk_paths: list[Path], beats: list[str], plain_text: str) -> dict:
    raw_dir = RAW_DIR / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    dry = OUT_DIR / f"{slug}_dry.wav"
    timings_path = raw_dir / "vocal_timings.json"
    vc_cmd = [sys.executable, str(SCRIPTS_DIR / "vocal_chain.py"), "--natural",
              "--out", str(dry), "--beats", ",".join(beats),
              "--timings-out", str(timings_path), "--verify"] + [str(p) for p in chunk_paths]
    r = run(vc_cmd, timeout=1800)
    if r.returncode != 0 or not dry.exists():
        raise RuntimeError(f"vocal_chain --natural failed for {slug} rc={r.returncode}: {(r.stderr or '')[-2000:]}")
    timings = json.loads(timings_path.read_text(encoding="utf-8"))
    dry_dur = wav_duration(dry)
    loud = measure_loudnorm(dry)

    bed_slice = raw_dir / "bed_slice.wav"
    r = run(["ffmpeg", "-v", "error", "-y", "-i", str(WORK_DIR / "bed.wav"), "-t", f"{dry_dur:.3f}",
             "-ac", "2", "-ar", "48000", "-c:a", "pcm_s24le", str(bed_slice)])
    if r.returncode != 0:
        raise RuntimeError(f"bed slice failed: {(r.stderr or '')[-1200:]}")
    empty_cues = RAW_DIR / "empty_cues.json"
    empty_cues.parent.mkdir(parents=True, exist_ok=True)
    empty_cues.write_text("[]", encoding="utf-8")
    mix_out = OUT_DIR / f"{slug}_mix.wav"
    report = raw_dir / "mix_report.json"
    mix_cmd = [sys.executable, str(SCRIPTS_DIR / "mix.py"), str(empty_cues), str(raw_dir / "sfx_empty.wav"),
               "--lib", str(WORK_DIR), "--len", f"{dry_dur:.4f}",
               "--voice", str(dry), "--bed", str(bed_slice),
               "--master-out", str(mix_out), "--report-json", str(report),
               "--bed-gap-target", "11.85"]
    r = run(mix_cmd, timeout=3600)
    mix_report = json.loads(report.read_text(encoding="utf-8")) if report.exists() else None
    if not mix_out.exists():
        raise RuntimeError(f"mix.py no output for {slug} rc={r.returncode}: {(r.stderr or '')[-1500:]}")

    result = {
        "dry_wav": str(dry), "mix_wav": str(mix_out),
        "dry_duration_sec": round(dry_dur, 4),
        "dry_lufs_vocalchain": timings.get("integrated_lufs"),
        "dry_lufs": loud["integrated_lufs"], "dry_true_peak_dbtp": loud["true_peak_dbtp"],
        "dry_lra": loud["lra"],
        "mix_duration_sec": round(wav_duration(mix_out), 4),
        "mix_lufs": mix_report.get("integrated_lufs") if mix_report else None,
        "mix_bed_gap_lu": mix_report.get("bed_vs_voice_lu") if mix_report else None,
        "mix_report": mix_report, "mix_py_exit": r.returncode,
    }
    words_expected = len(plain_text.split())
    result["words_expected"] = words_expected
    result["measured_wps"] = round(words_expected / dry_dur, 4) if dry_dur else None
    result["measured_wpm"] = round(result["measured_wps"] * 60, 1) if result["measured_wps"] else None
    try:
        tr = transcribe_16k(dry)
        result["dry_transcript"] = tr["transcript"]
        result["dry_word_count_asr"] = tr["word_count"]
        result["sonneborn_check"] = sonneborn_check(tr["transcript"], plain_text)
    except Exception as e:
        result["transcribe_error"] = str(e)
        result["sonneborn_check"] = sonneborn_check("", plain_text)
    return result


def render_candidate(spec: dict, setup: dict, chunks: list[str], opening_text: str,
                     force_render: bool = False) -> dict:
    slug = spec["slug"]
    raw_dir = RAW_DIR / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    r_wav = Path(setup["r_ref_wav"]) if setup.get("r_ref_wav") else None
    prompt_wav = Path(setup["prompt_wav"]) if setup.get("prompt_wav") else None
    prompt_text = setup.get("prompt_text")
    chunk_recs, chunk_paths = [], []
    for ci, ctext in enumerate(chunks, 1):
        out = raw_dir / f"chunk{ci}.wav"
        if out.exists() and not force_render:
            # reuse only if pace (from file duration) is within new natural bound-ish sanity
            dur = wav_duration(out)
            wps = len(ctext.split()) / dur if dur else 99
            if 1.6 <= wps <= 3.4:
                chunk_recs.append({"out": str(out), "cached": True, "cached_wps": round(wps, 3)})
                chunk_paths.append(out)
                print(f" chunk{ci} cached reuse wps={wps:.2f}", flush=True)
                continue
        print(f" rendering {slug} chunk{ci} cfg={spec['cfg']} mode={spec['mode']}...", flush=True)
        rec = render_chunk_natural(ctext, r_wav, prompt_wav, prompt_text,
                                   spec.get("style"), spec["cfg"], spec["seed"] + (ci - 1), out,
                                   force=force_render)
        chunk_recs.append(rec)
        chunk_paths.append(out)
    beats = ["flow"] * max(0, len(chunks) - 1)
    mm = master_and_mix(slug, chunk_paths, beats, opening_text)
    return {"num": spec["num"], "slug": slug, "cfg": spec["cfg"], "mode": spec["mode"],
            "style": spec.get("style"), "setup": setup, "chunks": chunk_recs,
            "chunk_texts": chunks, **mm}


# ---------------------------------------------------------------- custom

def parse_ref_labels(spec: str) -> list[str]:
    labels = []
    for tok in spec.split(","):
        tok = tok.strip().lower().replace("ref", "")
        if tok == "":
            continue
        if tok not in {"0", "1", "2", "3", "4", "5"}:
            raise SystemExit(f"ERROR: bad ref token {tok!r}; use ref numbers 0-5")
        labels.append(f"ref{tok}")
    if not labels:
        raise SystemExit("ERROR: --refs needs at least one ref number (0-5)")
    return labels


def build_custom(entries: dict[str, dict], labels: list[str], weights: list[float],
                 cfg: float, style: str | None) -> tuple[dict, dict]:
    if len(weights) != len(labels):
        raise SystemExit("ERROR: --weights must have one value per ref")
    total = sum(weights) or 1.0
    seg_arrays, seg_infos = [], []
    for label, w in zip(labels, weights):
        target = 9.0 * w / total
        seg, info = phrase_segment(entries[label], target)
        seg_arrays.append((seg, 180))
        seg_infos.append({"ref_label": label, "clean_wav": entries[label]["clean_wav"],
                          "weight": w, "target_sec": round(target, 3), **info})
    slug = "custom_" + "_".join(labels)
    comp = REFS_DIR / f"ref_{slug}.wav"
    build_composite(seg_arrays, comp)
    wrapped = None
    if style:
        wrapped = style.strip()
        if not (wrapped.startswith("(") and wrapped.endswith(")")):
            wrapped = f"({wrapped})"
    spec = {"num": None, "slug": slug, "mode": "blend_r", "cfg": cfg, "style": wrapped,
            "hype_words_found": check_hype(wrapped), "timesteps": 12, "seed": 42}
    setup = {"slug": slug, "mode": "blend_r", "cfg": cfg, "timesteps": 12, "seed": 42,
             "style": wrapped, "hype_words_found": spec["hype_words_found"],
             "r_ref_wav": str(comp), "composite_duration_sec": round(wav_duration(comp), 4),
             "segments": seg_infos, "gap_ms_between_segments": 180, "custom": True}
    return spec, setup


# ---------------------------------------------------------------- lock

def resolve_candidate(arg: str, recipes: dict) -> dict:
    a = arg.strip().lower()
    cands = recipes.get("candidates") or {}
    for slug, setup in cands.items():
        if a == str(setup.get("num")) or a == slug.lower() or a in slug.lower():
            return setup
    raise SystemExit(f"ERROR: unknown candidate {arg!r}; use 1-6 or a slug from recipes.json")


def retime_storyboard(old_voice_dur: float, new_voice_dur: float, summary: dict) -> None:
    sb_path = WORK_DIR / "storyboard.json"
    if not sb_path.exists() or old_voice_dur <= 0:
        summary["storyboard_retime"] = "skipped (no storyboard/backup voice timing)"
        return
    ratio = new_voice_dur / old_voice_dur
    if not (0.5 <= ratio <= 2.0):
        summary["storyboard_retime"] = f"skipped (implausible ratio {ratio:.3f})"
        return
    data = json.loads(sb_path.read_text(encoding="utf-8-sig"))
    ts_re = re.compile(r"\d+\.\d?s\b")
    for shot in data.get("shots", []):
        shot["startSec"] = round(float(shot["startSec"]) * ratio, 4)
        shot["endSec"] = round(float(shot["endSec"]) * ratio, 4)
        for b in shot.get("subBeats") or []:
            if isinstance(b, dict) and "atSec" in b:
                b["atSec"] = round(float(b["atSec"]) * ratio, 4)
        if shot.get("transitionOut"):
            shot["transitionOut"] = ts_re.sub(f"{shot['endSec']:.2f}s", str(shot["transitionOut"]))
    if data.get("timelineEndSec") is not None:
        data["timelineEndSec"] = round(float(data["timelineEndSec"]) * ratio, 4)
    sb_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["storyboard_retime"] = {"old_voice_sec": round(old_voice_dur, 4),
                                    "new_voice_sec": round(new_voice_dur, 4),
                                    "ratio": round(ratio, 4),
                                    "note": "proportional rescale of shot/subBeat/timelineEndSec + transitionOut stamps"}


def lock_candidate(arg: str) -> dict:
    recipes_path = OUT_DIR / "recipes.json"
    if not recipes_path.exists():
        raise SystemExit(f"ERROR: {recipes_path} missing; run the default build first")
    recipes = json.loads(recipes_path.read_text(encoding="utf-8"))
    setup = resolve_candidate(arg, recipes)
    slug, num = setup["slug"], setup["num"]
    entries = load_clean_entries()
    voices_dir = REPO / "assets" / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {"locked_candidate": slug, "num": num, "setup": setup}

    for name in ("channel_narrator_ref.wav", "channel_narrator_ref.txt", "channel_narrator_style.txt",
                 "channel_narrator_recipe.json", "channel_narrator_prompt.wav", "channel_narrator_prompt.txt"):
        src = voices_dir / name
        if src.exists():
            shutil.copyfile(src, voices_dir / f"{name}.prelock.bak")
    for name in ("voice.wav", "voice.json", "bed.wav", "storyboard.json"):
        src = WORK_DIR / name
        if src.exists():
            shutil.copyfile(src, src.with_name(f"{name}.prelock.bak"))
            summary[f"backup_{name}"] = str(src.with_name(f"{name}.prelock.bak"))

    r_src = Path(setup["r_ref_wav"]) if setup.get("r_ref_wav") else None
    if r_src is None or not r_src.exists():
        raise SystemExit(f"ERROR: recipe ref wav missing: {r_src}")
    dst_ref = voices_dir / "channel_narrator_ref.wav"
    shutil.copyfile(r_src, dst_ref)
    # ref transcript (.txt): clean manifest for clean files, else transcribe composite
    by_clean = {e["clean_wav"]: e for e in entries.values()}
    if str(r_src) in by_clean:
        ref_transcript = by_clean[str(r_src)]["transcript"]
    else:
        ref_transcript = transcribe_16k(r_src)["transcript"]
    (voices_dir / "channel_narrator_ref.txt").write_text((ref_transcript or "").strip() + "\n", encoding="utf-8")
    # style / prompt installs
    style = setup.get("style")
    dst_style = voices_dir / "channel_narrator_style.txt"
    if style:
        dst_style.write_text(style + "\n", encoding="utf-8")
    elif dst_style.exists():
        dst_style.unlink()
    prompt_args: list[str] = []
    if setup.get("prompt_wav"):
        shutil.copyfile(setup["prompt_wav"], voices_dir / "channel_narrator_prompt.wav")
        (voices_dir / "channel_narrator_prompt.txt").write_text((setup.get("prompt_text") or "") + "\n", encoding="utf-8")
        prompt_args += ["--prompt-wav", str(voices_dir / "channel_narrator_prompt.wav"),
                        "--prompt-text-file", str(voices_dir / "channel_narrator_prompt.txt")]
    (voices_dir / "channel_narrator_recipe.json").write_text(
        json.dumps({"locked_from": slug, "setup": setup}, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["channel_ref_wav"] = str(dst_ref)
    summary["channel_ref_txt"] = str(voices_dir / "channel_narrator_ref.txt")
    summary["ref_transcript"] = ref_transcript
    print(f" locked {num} ({slug}) -> {dst_ref}", flush=True)

    steps = []
    def step(name, cmd, timeout=3600, tolerate_fail=False):
        print(f" [lock] {name}...", flush=True)
        r = run(cmd, timeout=timeout)
        steps.append({"step": name, "exit": r.returncode,
                      "stdout_tail": (r.stdout or "")[-1200:], "stderr_tail": (r.stderr or "")[-1200:]})
        print(f" [lock] {name} exit={r.returncode}", flush=True)
        if r.returncode != 0 and not tolerate_fail:
            raise RuntimeError(f"lock step {name} failed rc={r.returncode}: {(r.stderr or '')[-2000:]}")
        return r

    old_voice_dur = 0.0
    bak_json = WORK_DIR / "voice.json.prelock.bak"
    if bak_json.exists():
        try:
            old_voice_dur = float(json.loads(bak_json.read_text(encoding="utf-8-sig")).get("duration_sec", 0.0))
        except Exception:
            pass
    tts_cmd = [sys.executable, str(SCRIPTS_DIR / "tts_lines_voxcpm2.py"),
               "--script", str(SCRIPT_TXT), "--out-wav", str(WORK_DIR / "voice.wav"),
               "--out-json", str(WORK_DIR / "voice.json"),
               "--ref-wav", str(dst_ref), "--ref-text", str(voices_dir / "channel_narrator_ref.txt"),
               "--cfg", str(setup["cfg"]), "--timesteps", "12", "--seed", "42",
               "--natural", "--min-wps", "1.9", "--max-wps", "2.95",
               "--chunks-dir", str(Path(r"D:\ai-cache\tmp") / f"voxcpm2_chunks_voice_lock{num}"),
               "--no-align"]
    tts_cmd += prompt_args
    if style:
        tts_cmd += ["--style-file", str(dst_style)]
    elif setup.get("prompt_wav"):
        tts_cmd += ["--no-style"]
    step("tts_lines_voxcpm2_full_render", tts_cmd, timeout=7200)
    step("align_words", [sys.executable, str(SCRIPTS_DIR / "align_words.py"),
                         "--wav", str(WORK_DIR / "voice.wav"), "--voice-json", str(WORK_DIR / "voice.json")])
    new_voice_dur = wav_duration(WORK_DIR / "voice.wav")
    retime_storyboard(old_voice_dur, new_voice_dur, summary)
    vr = step("validate_storyboard", [sys.executable, str(SCRIPTS_DIR / "validate_storyboard.py"),
                                      "--storyboard", str(WORK_DIR / "storyboard.json"),
                                      "--voice-json", str(WORK_DIR / "voice.json"),
                                      "--script", str(SCRIPT_TXT)], tolerate_fail=True)
    summary["validate_storyboard_exit"] = vr.returncode
    step("synth_bed", [sys.executable, str(SCRIPTS_DIR / "synth_bed.py"),
                       "--voice-json", str(WORK_DIR / "voice.json"), "--out", str(WORK_DIR / "bed.wav")])
    empty_cues = RAW_DIR / "empty_cues.json"
    empty_cues.parent.mkdir(parents=True, exist_ok=True)
    empty_cues.write_text("[]", encoding="utf-8")
    preview = Path(r"D:\ai-cache\tmp\mcdonalds_mix_preview.wav")
    report = Path(r"D:\ai-cache\tmp\mcdonalds_mix_preview.report.json")
    step("mix_preview", [sys.executable, str(SCRIPTS_DIR / "mix.py"), str(empty_cues),
                         str(RAW_DIR / "lock_sfx_empty.wav"), "--lib", str(WORK_DIR),
                         "--len", f"{new_voice_dur:.4f}",
                         "--voice", str(WORK_DIR / "voice.wav"), "--bed", str(WORK_DIR / "bed.wav"),
                         "--master-out", str(preview), "--report-json", str(report),
                         "--bed-gap-target", "11.85"], tolerate_fail=True)
    summary["voice_wav"] = str(WORK_DIR / "voice.wav")
    summary["voice_duration_sec"] = round(new_voice_dur, 4)
    summary["preview_wav"] = str(preview) if preview.exists() else None
    summary["steps"] = steps
    json_path = OUT_DIR / f"lock_result_{slug}.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["lock_result_json"] = str(json_path)
    print(json.dumps({k: summary.get(k) for k in ("locked_candidate", "voice_duration_sec", "preview_wav", "validate_storyboard_exit")}, indent=2))
    return summary


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description="Natural mix-and-match candidates from user's 6 refs only")
    ap.add_argument("--lock", default=None, help="Lock candidate 1-6 (or slug) and run full pipeline")
    ap.add_argument("--custom", action="store_true", help="Render a custom mix (see --refs/--weights/--cfg/--style)")
    ap.add_argument("--refs", default=None, help="Custom refs, e.g. 3,4 (ref numbers 0-5)")
    ap.add_argument("--weights", default=None, help="Custom weights, e.g. 0.6,0.4")
    ap.add_argument("--cfg", type=float, default=1.7, help="Custom CFG (default 1.7)")
    ap.add_argument("--style", default=None, help="Custom VoiceDesign prompt (parens added if missing)")
    ap.add_argument("--candidates", default="1,2,3,4,5,6", help="Candidates 1-6 to build (default all)")
    ap.add_argument("--probe-only", action="store_true")
    ap.add_argument("--skip-probe", action="store_true", help="Reuse cli_probe.json if present")
    ap.add_argument("--force-refs", action="store_true")
    ap.add_argument("--force-render", action="store_true")
    ap.add_argument("--build-only", action="store_true", help="Build refs/recipes only, do not render")
    args = ap.parse_args()

    if args.lock:
        lock_candidate(args.lock)
        return

    for p, lab in ((VOXCLI, "voxcpm2-cli"), (BASELM, "BaseLM"), (ACOUSTIC, "Acoustic"), (SCRIPT_TXT, "script")):
        if not p.exists():
            print(f"ERROR: {lab} missing: {p}", file=sys.stderr); sys.exit(1)
    entries = load_clean_entries()
    opening4 = split_sentences(SCRIPT_TXT.read_text(encoding="utf-8-sig"))[:4]
    if len(opening4) < 4:
        print(f"ERROR: expected >=4 opening sentences, got {len(opening4)}", file=sys.stderr); sys.exit(1)
    opening_text = " ".join(opening4)
    chunks = chunk_sentences(opening4)

    if args.custom:
        if not args.refs:
            print("ERROR: --custom requires --refs (e.g. --refs 3,4)", file=sys.stderr); sys.exit(1)
        labels = parse_ref_labels(args.refs)
        weights = [float(x) for x in args.weights.split(",")] if args.weights else [1.0] * len(labels)
        spec, setup = build_custom(entries, labels, weights, args.cfg, args.style)
        print(f" custom recipe: {setup}")
        if args.build_only:
            print("build-only: composite written, not rendering")
            return
        rec = render_candidate(spec, setup, chunks, opening_text, force_render=args.force_render)
        cpath = OUT_DIR / "custom_candidates.json"
        existing = json.loads(cpath.read_text(encoding="utf-8")) if cpath.exists() else {}
        existing[spec["slug"]] = rec
        cpath.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nCUSTOM DONE dry={rec['dry_wav']} mix={rec['mix_wav']} "
              f"dur={rec['dry_duration_sec']}s wpm={rec['measured_wpm']} sonneborn={rec['sonneborn_check']}")
        return

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    probe = load_probe_cached() if args.skip_probe else None
    if probe is None:
        print("=== voxcpm2-cli dual-path probe (-r + --prompt-wav) ===", flush=True)
        probe = probe_cli(entries, opening4)
    else:
        print(f" reusing cli_probe verdict: supported={probe.get('r_plus_prompt_wav_supported')}")
    if args.probe_only:
        return
    supported = bool(probe.get("r_plus_prompt_wav_supported"))

    specs = build_specs(entries, supported)
    by_num = {s["num"]: s for s in specs}
    wanted = set()
    for tok in args.candidates.split(","):
        tok = tok.strip()
        if tok:
            wanted.add(int(tok))
    wanted_specs = [by_num[n] for n in sorted(wanted) if n in by_num]

    print("=== building composite refs ===", flush=True)
    setups = build_refs_for_specs(wanted_specs, entries, force=args.force_refs)
    recipes_doc = {"probe_supported_dual_path": supported, "cli_probe": str(OUT_DIR / "cli_probe.json"),
                   "candidates": setups}
    (OUT_DIR / "recipes.json").write_text(json.dumps(recipes_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.build_only:
        print("build-only: refs + recipes.json written, not rendering")
        return

    print(f" audition text ({len(opening4)} sentences -> {len(chunks)} chunks): {chunks}", flush=True)
    results = {}
    for spec in wanted_specs:
        print(f"\n=== mix_{spec['num']} {spec['slug']} cfg={spec['cfg']} mode={spec['mode']} ===", flush=True)
        rec = render_candidate(spec, setups[spec["slug"]], chunks, opening_text, force_render=args.force_render)
        results[spec["slug"]] = rec
        print(f" -> dry={rec['dry_wav']} mix={rec['mix_wav']} dur={rec['dry_duration_sec']}s "
              f"WPM={rec['measured_wpm']} LRA={rec['dry_lra']} sonneborn={rec['sonneborn_check']}", flush=True)
        # persist incrementally so a late failure keeps earlier candidates
        partial = {"probe": probe, "candidates": results}
        (OUT_DIR / "candidates.json").write_text(json.dumps(partial, indent=2, ensure_ascii=False), encoding="utf-8")
        recipes_doc["candidates"][spec["slug"]]["render_result"] = {
            k: rec.get(k) for k in ("dry_wav", "mix_wav", "dry_duration_sec", "measured_wpm",
                                    "measured_wps", "dry_lufs", "dry_lra", "sonneborn_check",
                                    "dry_transcript")}
        (OUT_DIR / "recipes.json").write_text(json.dumps(recipes_doc, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\nDONE candidates:")
    for slug, rec in results.items():
        print(f" {rec['num']} {slug}: mix={rec['mix_wav']} dry={rec['dry_wav']} "
              f"dur={rec['dry_duration_sec']}s WPM={rec['measured_wpm']} LRA={rec['dry_lra']}")


if __name__ == "__main__":
    main()
