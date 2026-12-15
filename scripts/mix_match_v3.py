#!/usr/bin/env python3
"""V3 surgical Mix3 x Mix4 hybrids: pure dual-path cross-cloning, --no-style.

Sources ONLY D:/ai-cache/tmp/user_refs_clean/clean_3.wav (ref3), clean_4.wav
(ref4), clean_6.wav (ref0). Every candidate: -r timbre + --prompt-wav cadence
+ exact --prompt-text, cfg 1.65-1.75, timesteps 12, NO style tag. "Sonneborn"
is fixed at TTS-input level by the single-word override in
tts_lines_voxcpm2.py PRONUNCIATION_OVERRIDES (script.txt untouched); the
winning spelling is probe-verified here (pronunciation_probe.json).

Modes:
  python scripts/mix_match_v3.py --probe-only   # Sonneborn spelling probe
  python scripts/mix_match_v3.py                # build refs + render v3_1..v3_4
  python scripts/mix_match_v3.py --lock v3_2    # or mix3 (fallback flagship)
Outputs: D:/ai-cache/tmp/voice_mix_v3/{slug}_{dry,mix}.wav, refs/, recipes.json
"""
from __future__ import annotations

import argparse
import json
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

from mix_match_voices import (  # noqa: E402
    build_composite,
    load_clean_entries,
    measure_loudnorm,
    norm_tokens,
    phrase_segment,
    render_once,
    retime_storyboard,
    transcribe_16k,
)
from tts_lines_voxcpm2 import PRONUNCIATION_OVERRIDES, chunk_sentences, split_sentences  # noqa: E402

VOXCLI = Path(r"D:\neuro-tools\llama-cpp-omni\build\bin\voxcpm2-cli.exe")
BASELM = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-BaseLM-Q8_0.gguf")
ACOUSTIC = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-Acoustic-F16.gguf")
CLEAN_DIR = Path(r"D:\ai-cache\tmp\user_refs_clean")
OUT_DIR = Path(r"D:\ai-cache\tmp\voice_mix_v3")
REFS_DIR = OUT_DIR / "refs"
RAW_DIR = OUT_DIR / "raw"
SCRIPT_TXT = REPO / "work" / "mcdonalds-landlord" / "script.txt"
WORK_DIR = REPO / "work" / "mcdonalds-landlord"
SR = 16000
SINGLE_TOKEN_OK = {"sonnborn", "sunborn", "sonneborn", "sonnebourn", "sonborn",
                   "sonneborne", "sunborne", "sonaborn", "sonneburn"}


def env() -> dict:
    e = dict(os.environ)
    e.update({"HF_HOME": r"D:\ai-cache\huggingface", "TMP": r"D:\ai-cache\tmp",
              "TEMP": r"D:\ai-cache\tmp", "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
              "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"})
    return e


def run(cmd, timeout=1800):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env())


def wav_duration(path: Path) -> float:
    info = sf.info(str(path))
    return info.frames / float(info.samplerate)


def sonneborn_check_v3(transcript: str, plain: str) -> dict:
    """Strict v3 check: name must ASR-transcribe as ONE accepted token."""
    if "sonneborn" not in plain.lower():
        return {"applicable": False, "ok": None, "matched": None}
    toks = [t.strip("-'") for t in norm_tokens(transcript)]
    for t in toks:
        if t in SINGLE_TOKEN_OK:
            return {"applicable": True, "ok": True, "matched": t}
    return {"applicable": True, "ok": False, "matched": None}


def apply_winner_override(text: str, winner: str) -> str:
    return re.sub(r"\bSonneborn\b", winner, text)


def get_winner_spelling() -> str:
    p = OUT_DIR / "pronunciation_probe.json"
    if p.exists():
        try:
            w = json.loads(p.read_text(encoding="utf-8")).get("winner")
            if w:
                return w
        except Exception:
            pass
    return PRONUNCIATION_OVERRIDES.get("Sonneborn", "Sonnborn")


# ---------------------------------------------------------------- pronunciation probe

def probe_pronunciation(entries: dict, opening: list[str]) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    probe_dir = OUT_DIR / "probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    sentence = next((s for s in opening if "Sonneborn" in s), opening[1])
    r_wav = Path(entries["ref4"]["clean_wav"])
    prompt_wav = Path(entries["ref3"]["clean_wav"])
    prompt_text = entries["ref3"]["transcript"]
    attempts = []
    winner = None
    for spelling in ("Sonnborn", "Sunborn"):
        text = sentence.replace("Sonneborn", spelling)
        out = probe_dir / f"probe_{spelling}.wav"
        rec = render_once(text, text, r_wav, prompt_wav, prompt_text, out, 1.70, 42, "gpu")
        if rec["exit"] != 0 or not rec.get("basic_ok"):
            rec_cpu = render_once(text, text, r_wav, prompt_wav, prompt_text, out, 1.70, 42, "cpu")
            rec_cpu["gpu_attempt"] = rec
            rec = rec_cpu
        transcript = ""
        if rec.get("basic_ok"):
            try:
                transcript = transcribe_16k(out)["transcript"]
            except Exception as e:
                transcript = f"<transcribe_error: {e}>"
        chk = sonneborn_check_v3(transcript, sentence)
        entry = {"spelling_tested": spelling, "tts_text": text, "cfg": 1.70, "timesteps": 12,
                 "seed": 42, "render": rec, "transcript": transcript, "sonneborn_check": chk,
                 "probe_wav": str(out)}
        attempts.append(entry)
        print(f" probe {spelling}: exit={rec['exit']} wps={rec.get('wps')} check={chk} "
              f"transcript={transcript!r}", flush=True)
        if chk["ok"]:
            winner = spelling
            break
    result = {"sentence": sentence, "flags": "-r clean_4 --prompt-wav clean_3 --prompt-text <ref3> --cfg 1.70 --timesteps 12 (no style)",
              "attempts": attempts, "winner": winner,
              "tts_lines_override_map_current": PRONUNCIATION_OVERRIDES,
              "note": "script.txt untouched; override applies only to TTS input text in tts_lines_voxcpm2.py"}
    (OUT_DIR / "pronunciation_probe.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f" winner: {winner}", flush=True)
    return result


# ---------------------------------------------------------------- segments / composites

def first_phrase_segment(entry: dict, target_sec: float) -> tuple[np.ndarray, dict]:
    """Opening phrase from word 0 to the sentence boundary closest to target (never mid-word)."""
    x, sr = sf.read(entry["clean_wav"], always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    assert sr == SR, f"{entry['clean_wav']} must be 16k"
    words = [w for w in entry.get("words") or [] if w.get("start") is not None and w.get("end") is not None]
    if not words:
        n = min(x.size, int(target_sec * SR))
        return x[:n], {"start_sec": 0.0, "end_sec": round(n / SR, 3), "source": "fallback_head", "words_text": ""}
    # Sentence-boundary ends ONLY (complete clauses; never mid-sentence).
    cands = []
    for j, w in enumerate(words):
        if not (re.search(r"[.!?]['\")]*$", str(w["word"])) or j == len(words) - 1):
            continue
        dur = w["end"] - words[0]["start"]
        cands.append((abs(dur - target_sec), j, dur))
    if not cands:
        cands = [(abs(words[-1]["end"] - words[0]["start"] - target_sec), len(words) - 1,
                  words[-1]["end"] - words[0]["start"])]
    cands.sort()
    j = cands[0][1]
    s0 = max(0, int(round((words[0]["start"] - 0.03) * SR)))
    s1 = min(x.size, int(round((words[j]["end"] + 0.10) * SR)))
    seg = x[s0:s1]
    return seg, {"start_sec": round(s0 / SR, 4), "end_sec": round(s1 / SR, 4),
                 "duration_sec": round(seg.size / SR, 4), "word_index_start": 0, "word_index_end": j,
                 "words_text": " ".join(str(w["word"]) for w in words[:j + 1]),
                 "source": "first_phrase_sentence_boundary"}


def extract_segment(entry: dict, target_sec: float, mode: str) -> tuple[np.ndarray, dict]:
    if mode == "first":
        return first_phrase_segment(entry, target_sec)
    return phrase_segment(entry, target_sec)


def build_prompt_composite(name: str, seg_specs: list[tuple[str, float, str]],
                           entries: dict, force: bool = False) -> tuple[Path, str, dict]:
    """Splice prompt segments at word boundaries (180ms gaps), ASR-verify prompt-text."""
    wav = REFS_DIR / f"prompt_{name}.wav"
    sidecar = REFS_DIR / f"prompt_{name}.json"
    if wav.exists() and sidecar.exists() and not force:
        meta = json.loads(sidecar.read_text(encoding="utf-8"))
        return wav, meta["prompt_text"], meta
    seg_arrays, seg_infos, manifest_words = [], [], []
    for label, target, mode in seg_specs:
        seg, info = extract_segment(entries[label], target, mode)
        seg_arrays.append((seg, 180))
        seg_infos.append({"ref_label": label, "mode": mode, "target_sec": target,
                          "clean_wav": entries[label]["clean_wav"], **info})
        manifest_words.append(info.get("words_text", ""))
    build_composite(seg_arrays, wav)
    manifest_concat = " ".join(manifest_words).strip()
    asr_text = transcribe_16k(wav)["transcript"].strip()
    # prompt-text = exact verbatim manifest words of the sliced segments;
    # composite ASR is the re-verification record (its rare mishears on splice
    # heads, e.g. optimism->extremism, do not override the spoken words).
    meta = {"prompt_wav": str(wav), "prompt_text": manifest_concat,
            "manifest_concat_text": manifest_concat,
            "asr_verified_text": asr_text,
            "segments": seg_infos, "gap_ms": 180,
            "duration_sec": round(wav_duration(wav), 4)}
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    sidecar.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return wav, manifest_concat, meta


def build_timbre_composite(name: str, seg_specs: list[tuple[str, float, str]],
                           entries: dict, force: bool = False) -> tuple[Path, dict]:
    wav = REFS_DIR / f"timbre_{name}.wav"
    seg_infos = []
    if force or not wav.exists():
        seg_arrays = []
        for label, target, mode in seg_specs:
            seg, info = extract_segment(entries[label], target, mode)
            seg_arrays.append((seg, 180))
            seg_infos.append({"ref_label": label, "mode": mode, "target_sec": target,
                              "clean_wav": entries[label]["clean_wav"], **info})
        build_composite(seg_arrays, wav)
    else:
        for label, target, mode in seg_specs:
            _, info = extract_segment(entries[label], target, mode)
            seg_infos.append({"ref_label": label, "mode": mode, "target_sec": target,
                              "clean_wav": entries[label]["clean_wav"], **info})
    return wav, {"timbre_wav": str(wav), "duration_sec": round(wav_duration(wav), 4),
                 "segments": seg_infos, "gap_ms": 180}


def build_setups(entries: dict, force_refs: bool = False) -> dict[str, dict]:
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    c3 = Path(entries["ref3"]["clean_wav"]); c4 = Path(entries["ref4"]["clean_wav"]); c6 = Path(entries["ref0"]["clean_wav"])
    t3 = entries["ref3"]["transcript"]; t0 = entries["ref0"]["transcript"]; t4 = entries["ref4"]["transcript"]
    setups: dict[str, dict] = {}

    timbre1, timbre1_info = build_timbre_composite(
        "v3_1", [("ref4", 5.8, "first"), ("ref0", 2.6, "first")], entries, force=force_refs)
    setups["v3_1_mix3_cadence_mix4_timbre"] = {
        "num": 1, "slug": "v3_1_mix3_cadence_mix4_timbre", "cfg": 1.70, "timesteps": 12, "seed": 42,
        "style": None, "no_style": True, "mode": "dual_path",
        "r_ref_wav": str(timbre1), "timbre_composite": timbre1_info,
        "prompt_wav": str(c3), "prompt_text": t3, "prompt_source": "pure clean_3 full transcript"}

    setups["v3_2_ref4_deep_x_ref0_expressive"] = {
        "num": 2, "slug": "v3_2_ref4_deep_x_ref0_expressive", "cfg": 1.75, "timesteps": 12, "seed": 42,
        "style": None, "no_style": True, "mode": "dual_path",
        "r_ref_wav": str(c4), "prompt_wav": str(c6), "prompt_text": t0,
        "prompt_source": "pure clean_6 full transcript"}

    p33_wav, p33_text, p33_meta = build_prompt_composite(
        "v3_3", [("ref3", 4.5, "best"), ("ref0", 4.0, "best")], entries, force=force_refs)
    setups["v3_3_ref4_deep_x_ref3_ref0_hybrid_cadence"] = {
        "num": 3, "slug": "v3_3_ref4_deep_x_ref3_ref0_hybrid_cadence", "cfg": 1.70, "timesteps": 12, "seed": 42,
        "style": None, "no_style": True, "mode": "dual_path",
        "r_ref_wav": str(c4), "prompt_wav": str(p33_wav), "prompt_text": p33_text,
        "prompt_composite": p33_meta}

    p34_wav, p34_text, p34_meta = build_prompt_composite(
        "v3_4", [("ref4", 4.0, "first"), ("ref3", 5.0, "best")], entries, force=force_refs)
    setups["v3_4_deeper_mix3_gravitas"] = {
        "num": 4, "slug": "v3_4_deeper_mix3_gravitas", "cfg": 1.65, "timesteps": 12, "seed": 42,
        "style": None, "no_style": True, "mode": "dual_path",
        "r_ref_wav": str(c4), "prompt_wav": str(p34_wav), "prompt_text": p34_text,
        "prompt_composite": p34_meta,
        "note": "optional +1.0dB@150Hz warmth on dry NOT applied (conditional; no objective mud check)"}

    setups["mix3"] = {
        "num": None, "slug": "mix3", "cfg": 1.75, "timesteps": 12, "seed": 42,
        "style": None, "no_style": True, "mode": "dual_path_fallback_flagship",
        "r_ref_wav": str(c4), "prompt_wav": str(c3), "prompt_text": t3,
        "prompt_source": "pure clean_3 full transcript (original v2 Mix 3 recipe + Sonneborn override)"}
    return setups


# ---------------------------------------------------------------- rendering

def render_chunk_v3(plain: str, r_wav: Path, prompt_wav: Path, prompt_text: str,
                    cfg: float, seed: int, out: Path, winner: str, force: bool = False) -> dict:
    tts_text = apply_winner_override(plain, winner)
    attempts, best = [], None
    for ai, sd in enumerate((seed, seed + 1), 1):
        alt = out.with_name(f"{out.stem}_a{ai}.wav")
        rec = render_once(tts_text, plain, r_wav, prompt_wav, prompt_text, alt, cfg, sd, "gpu")
        if rec["exit"] != 0 or not rec.get("basic_ok"):
            rec_cpu = render_once(tts_text, plain, r_wav, prompt_wav, prompt_text, alt, cfg, sd, "cpu")
            rec_cpu["gpu_attempt"] = rec
            rec = rec_cpu
        transcript = ""
        if rec.get("basic_ok"):
            try:
                transcript = transcribe_16k(alt)["transcript"]
            except Exception as e:
                transcript = f"<transcribe_error: {e}>"
        sonn = sonneborn_check_v3(transcript, plain)
        wps = rec.get("wps")
        pace_ok = bool(wps is not None and 1.6 <= wps <= 2.95)
        sonn_ok = (sonn["ok"] is True) or (not sonn["applicable"])
        accepted = bool(rec.get("basic_ok") and pace_ok and sonn_ok)
        penalty = (0 if rec.get("basic_ok") else 10.0)
        if wps is not None and wps > 2.95:
            penalty += (wps - 2.95) * 3.0
        if sonn["applicable"] and sonn["ok"] is not True:
            penalty += 2.0
        entry = {"attempt": ai, "seed_used": sd, "tts_text": tts_text, "wps": wps,
                 "sonneborn": sonn, "transcript": transcript, "accepted": accepted,
                 "render": rec, "attempt_wav": str(alt)}
        attempts.append(entry)
        print(f"    attempt{ai} seed={sd} backend={rec['backend']} wps={wps} sonneborn={sonn} accepted={accepted}", flush=True)
        if best is None or penalty < best[0]:
            best = (penalty, alt, entry)
        if accepted:
            best = (penalty, alt, entry)
            break
    shutil.copyfile(best[1], out)
    return {"out": str(out), "chosen_attempt": best[2]["attempt"], "attempts": attempts,
            "accepted_strict": bool(best[2]["accepted"])}


def master_and_mix_v3(slug: str, chunk_paths: list[Path], beats: list[str], plain_text: str, winner: str) -> dict:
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
        "pronunciation_tts_spelling": winner,
    }
    words_expected = len(plain_text.split())
    result["words_expected"] = words_expected
    result["measured_wps"] = round(words_expected / dry_dur, 4) if dry_dur else None
    result["measured_wpm"] = round(result["measured_wps"] * 60, 1) if result["measured_wps"] else None
    try:
        tr = transcribe_16k(dry)
        result["dry_transcript"] = tr["transcript"]
        result["sonneborn_check"] = sonneborn_check_v3(tr["transcript"], plain_text)
    except Exception as e:
        result["transcribe_error"] = str(e)
        result["sonneborn_check"] = sonneborn_check_v3("", plain_text)
    return result


def render_all(setups: dict, chunks: list[str], opening_text: str, winner: str,
               wanted_slugs: list[str], force_render: bool) -> dict:
    results = {}
    for slug in wanted_slugs:
        setup = setups[slug]
        print(f"\n=== {slug} cfg={setup['cfg']} r={setup['r_ref_wav']} prompt={setup['prompt_wav']} ===", flush=True)
        raw_dir = RAW_DIR / slug
        raw_dir.mkdir(parents=True, exist_ok=True)
        chunk_recs, chunk_paths = [], []
        for ci, ctext in enumerate(chunks, 1):
            out = raw_dir / f"chunk{ci}.wav"
            if out.exists() and not force_render:
                dur = wav_duration(out)
                wps = len(ctext.split()) / dur if dur else 99
                if 1.6 <= wps <= 3.4:
                    chunk_recs.append({"out": str(out), "cached": True, "cached_wps": round(wps, 3)})
                    chunk_paths.append(out)
                    continue
            rec = render_chunk_v3(ctext, Path(setup["r_ref_wav"]), Path(setup["prompt_wav"]),
                                  setup["prompt_text"], setup["cfg"], 42 + (ci - 1), out, winner)
            chunk_recs.append(rec)
            chunk_paths.append(out)
        beats = ["flow"] * max(0, len(chunks) - 1)
        mm = master_and_mix_v3(slug, chunk_paths, beats, opening_text, winner)
        entry = {"slug": slug, "num": setup.get("num"), "cfg": setup["cfg"], "setup": setup,
                 "chunks": chunk_recs, "chunk_texts": chunks, **mm}
        results[slug] = entry
        print(f" -> dry={mm['dry_wav']} mix={mm['mix_wav']} dur={mm['dry_duration_sec']}s "
              f"WPM={mm['measured_wpm']} LUFS={mm['dry_lufs']} LRA={mm['dry_lra']} sonneborn={mm['sonneborn_check']}", flush=True)
        (OUT_DIR / "candidates.json").write_text(
            json.dumps({"pronunciation_winner": winner, "candidates": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    return results


# ---------------------------------------------------------------- lock

def lock_v3(arg: str) -> dict:
    entries = load_clean_entries()
    recipes_path = OUT_DIR / "recipes.json"
    if recipes_path.exists():
        setups = json.loads(recipes_path.read_text(encoding="utf-8")).get("candidates") or {}
    else:
        setups = build_setups(entries)
    winner = get_winner_spelling()
    a = arg.strip().lower()
    setup = None
    for slug, s in setups.items():
        if a in (slug.lower(), str(s.get("num")), f"v3_{s.get('num')}") or slug.lower().startswith(a):
            setup = s
            break
    if setup is None and a == "mix3":
        setup = setups.get("mix3")
    if setup is None:
        raise SystemExit(f"ERROR: unknown lock target {arg!r}; use v3_1..v3_4 or mix3")
    slug = setup["slug"]
    voices_dir = REPO / "assets" / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {"locked_candidate": slug, "setup": setup,
                     "pronunciation_overrides": {"Sonneborn": winner}, "no_style": True}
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

    shutil.copyfile(setup["r_ref_wav"], voices_dir / "channel_narrator_ref.wav")
    shutil.copyfile(setup["prompt_wav"], voices_dir / "channel_narrator_prompt.wav")
    (voices_dir / "channel_narrator_prompt.txt").write_text((setup["prompt_text"] or "") + "\n", encoding="utf-8")
    by_clean = {e["clean_wav"]: e for e in entries.values()}
    if str(setup["r_ref_wav"]) in by_clean:
        ref_transcript = by_clean[str(setup["r_ref_wav"])]["transcript"]
    else:
        ref_transcript = transcribe_16k(Path(setup["r_ref_wav"]))["transcript"]
    (voices_dir / "channel_narrator_ref.txt").write_text((ref_transcript or "").strip() + "\n", encoding="utf-8")
    style_path = voices_dir / "channel_narrator_style.txt"
    if style_path.exists():
        style_path.unlink()  # --no-style lock: no stale style file
    recipe_doc = {"locked_from": slug, "r_wav": "channel_narrator_ref.wav",
                  "prompt_wav": "channel_narrator_prompt.wav", "prompt_text": setup["prompt_text"],
                  "cfg": setup["cfg"], "timesteps": 12, "no_style": True,
                  "pronunciation_overrides": {"Sonneborn": winner}, "setup": setup}
    (voices_dir / "channel_narrator_recipe.json").write_text(
        json.dumps(recipe_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["channel_recipe_json"] = str(voices_dir / "channel_narrator_recipe.json")
    print(f" locked {slug} (cfg {setup['cfg']}, Sonneborn->{winner}) -> assets/voices/", flush=True)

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
               "--ref-wav", str(voices_dir / "channel_narrator_ref.wav"),
               "--ref-text", str(voices_dir / "channel_narrator_ref.txt"),
               "--prompt-wav", str(voices_dir / "channel_narrator_prompt.wav"),
               "--prompt-text-file", str(voices_dir / "channel_narrator_prompt.txt"),
               "--cfg", str(setup["cfg"]), "--timesteps", "12", "--seed", "42",
               "--no-style", "--natural", "--min-wps", "1.9", "--max-wps", "2.95",
               "--chunks-dir", str(Path(r"D:\ai-cache\tmp") / f"voxcpm2_chunks_voice_lock_{slug}"),
               "--no-align"]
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
    summary["validate_storyboard_pass"] = (vr.returncode == 0)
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
    gates = None
    if report.exists():
        try:
            gates = json.loads(report.read_text(encoding="utf-8")).get("gates")
        except Exception:
            pass
    summary["mix_gates_5"] = gates
    summary["mix_gates_all_pass"] = bool(gates and all(gates.values()))
    summary["voice_wav"] = str(WORK_DIR / "voice.wav")
    summary["voice_duration_sec"] = round(new_voice_dur, 4)
    summary["preview_wav"] = str(preview) if preview.exists() else None
    summary["steps"] = steps
    json_path = OUT_DIR / f"lock_result_{slug}.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["lock_result_json"] = str(json_path)
    print(json.dumps({k: summary.get(k) for k in ("locked_candidate", "voice_duration_sec", "preview_wav",
                                                  "validate_storyboard_pass", "mix_gates_all_pass")}, indent=2))
    return summary


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description="V3 Mix3xMix4 dual-path hybrids (--no-style, Sonneborn-fixed)")
    ap.add_argument("--lock", default=None, help="Lock v3_1..v3_4 or mix3")
    ap.add_argument("--probe-only", action="store_true", help="Sonneborn pronunciation probe only")
    ap.add_argument("--build-only", action="store_true", help="Build refs/recipes only")
    ap.add_argument("--candidates", default="v3_1,v3_2,v3_3,v3_4", help="Comma list v3_1..v3_4 (or 1,2,3,4)")
    ap.add_argument("--force-refs", action="store_true")
    ap.add_argument("--force-render", action="store_true")
    ap.add_argument("--skip-probe", action="store_true")
    args = ap.parse_args()

    if args.lock:
        lock_v3(args.lock)
        return
    for p, lab in ((VOXCLI, "voxcpm2-cli"), (BASELM, "BaseLM"), (ACOUSTIC, "Acoustic"), (SCRIPT_TXT, "script")):
        if not p.exists():
            print(f"ERROR: {lab} missing: {p}", file=sys.stderr); sys.exit(1)
    entries = load_clean_entries()
    opening4 = split_sentences(SCRIPT_TXT.read_text(encoding="utf-8-sig"))[:4]
    if len(opening4) < 4:
        print(f"ERROR: expected >=4 opening sentences, got {len(opening4)}", file=sys.stderr); sys.exit(1)

    probe_path = OUT_DIR / "pronunciation_probe.json"
    if args.probe_only or (not args.skip_probe and not probe_path.exists()):
        print("=== Sonneborn pronunciation probe (Mix3 flags, cfg 1.70) ===", flush=True)
        probe_pronunciation(entries, opening4)
        if args.probe_only:
            return
    winner = get_winner_spelling()
    print(f" pronunciation winner spelling: Sonneborn -> {winner} (tts_lines map: {PRONUNCIATION_OVERRIDES})", flush=True)

    setups = build_setups(entries, force_refs=args.force_refs)
    wanted = []
    slug_by_key = {}
    for slug, s in setups.items():
        if s.get("num"):
            slug_by_key[f"v3_{s['num']}"] = slug
            slug_by_key[str(s["num"])] = slug
            slug_by_key[slug] = slug
    for tok in args.candidates.split(","):
        tok = tok.strip().lower()
        if tok and tok in slug_by_key:
            wanted.append(slug_by_key[tok])
    recipes_doc = {"pronunciation_winner": winner,
                   "pronunciation_overrides": {"Sonneborn": winner},
                   "candidates": setups}
    (OUT_DIR / "recipes.json").write_text(json.dumps(recipes_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print("=== refs/recipes written ===")
    for slug in wanted:
        s = setups[slug]
        print(f" {slug}: -r={s['r_ref_wav']} prompt={s['prompt_wav']} cfg={s['cfg']}")
        print(f"   prompt_text: {s['prompt_text'][:110]}")
    if args.build_only:
        print("build-only: not rendering")
        return

    chunks = chunk_sentences(opening4)
    opening_text = " ".join(opening4)
    print(f" audition text ({len(opening4)} sentences -> {len(chunks)} chunks)", flush=True)
    results = render_all(setups, chunks, opening_text, winner, wanted, force_render=args.force_render)
    for slug in wanted:  # merge render results back into recipes.json
        rec = results[slug]
        setups[slug]["render_result"] = {k: rec.get(k) for k in (
            "dry_wav", "mix_wav", "dry_duration_sec", "measured_wpm", "measured_wps",
            "dry_lufs", "dry_lra", "sonneborn_check", "dry_transcript")}
    (OUT_DIR / "recipes.json").write_text(json.dumps(recipes_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nDONE:")
    for slug, rec in results.items():
        print(f" {slug}: mix={rec['mix_wav']} dry={rec['dry_wav']}")


if __name__ == "__main__":
    main()
