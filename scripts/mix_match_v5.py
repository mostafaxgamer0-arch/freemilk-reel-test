#!/usr/bin/env python3
"""V5 zero-DSP reset: untouched raw user MP3s + single-pass continuous synthesis.

References: ONLY leading/trailing dead-air trim on a plain 16 kHz decode of
the original MP3s (no highpass/loudnorm/afftdn/dynaudnorm/pitch/spectral DSP).
Auditions: ONE voxcpm2-cli call per candidate over the full 53-word opening
block at native defaults cfg 2.0 / timesteps 10 / seed 42 (one retry seed 43
only on truncation, pace >3.05 wps, or split Sonnborn). Dry = linear gain to
-14.5 LUFS only (alimiter level=0 solely if the -1.5 dBTP ceiling needs it;
zero EQ/compression), 48 kHz mono. Lock renders the full script in long
paragraph passes (4 sentences/pass) via tts_lines_voxcpm2.py --gain-only.

Modes:
  python scripts/mix_match_v5.py --build-only
  python scripts/mix_match_v5.py [--candidates v5_1,v5_3]
  python scripts/mix_match_v5.py --lock v5_1    # or mix3
Sources: D:/ai-cache/tmp/references by user (ref3/ref4/ref0 MP3s only).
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

from mix_match_voices import measure_loudnorm, norm_tokens, retime_storyboard, transcribe_16k  # noqa: E402
from mix_match_v3 import sonneborn_check_v3  # noqa: E402
from mix_match_v4 import harmonic_median_f0, load16, render_with_fallback, winner_spelling  # noqa: E402
from prep_user_refs import estimate_f0_range  # noqa: E402
from tts_lines_voxcpm2 import split_sentences  # noqa: E402

REFS_SRC = Path(r"D:\ai-cache\tmp\references by user")
OUT_DIR = Path(r"D:\ai-cache\tmp\voice_mix_v5")
RAW_REFS_DIR = OUT_DIR / "raw_refs"
RAW_DIR = OUT_DIR / "raw"
SCRIPT_TXT = REPO / "work" / "mcdonalds-landlord" / "script.txt"
WORK_DIR = REPO / "work" / "mcdonalds-landlord"
SR = 16000
END_TRIM_AF = ("silenceremove=start_periods=1:start_silence=0.08:start_threshold=-40dB,"
               "areverse,"
               "silenceremove=start_periods=1:start_silence=0.08:start_threshold=-40dB,"
               "areverse")
SOURCES = {
    "ref3": REFS_SRC / "Voices _ ElevenLabs (3).mp3",
    "ref4": REFS_SRC / "Voices _ ElevenLabs (4).mp3",
    "ref0": REFS_SRC / "Voices _ ElevenLabs.mp3",
}
V54_STYLE = "(natural, expressive male storyteller, warm conversational tone, relaxed unhurried pace, clear genuine delivery)"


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


def apply_fades(seg: np.ndarray, fade_ms: float = 15.0) -> np.ndarray:
    out = np.array(seg, dtype=np.float32, copy=True)
    n = min(out.size // 2, int(round(fade_ms / 1000 * SR)))
    if n > 1:
        ramp = np.linspace(0.0, 1.0, n, dtype=np.float32)
        out[:n] *= ramp
        out[-n:] *= ramp[::-1]
    return out


# ---------------------------------------------------------------- raw references

def build_raw_refs(force: bool = False) -> dict[str, dict]:
    RAW_REFS_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = RAW_REFS_DIR / "manifest.json"
    if manifest_path.exists() and not force:
        man = json.loads(manifest_path.read_text(encoding="utf-8"))
        if all((RAW_REFS_DIR / f"raw_{label}.wav").exists() for label in SOURCES):
            return {e["ref_label"]: e for e in man["references"]}
    entries = []
    for label, src in SOURCES.items():
        if not src.exists():
            raise SystemExit(f"ERROR: source MP3 missing: {src}")
        print(f"[{label}] {src.name}: raw decode (end trims only)...", flush=True)
        full_tmp = RAW_REFS_DIR / f"_full_{label}.wav"
        r = run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1",
                 "-ar", str(SR), "-af", END_TRIM_AF, "-c:a", "pcm_s16le", str(full_tmp)])
        if r.returncode != 0:
            raise RuntimeError(f"raw decode failed {label}: {(r.stderr or '')[-1500:]}")
        x = load16(full_tmp)
        full_dur = x.size / SR
        tr_full = transcribe_16k(full_tmp)
        slice_info = {"sliced": False}
        final = x
        if full_dur > 10.0:
            words = [w for w in tr_full["words"] if w.get("end") is not None]
            cands = [j for j, w in enumerate(words)
                     if w["end"] <= 10.0 and re.search(r"[.!?]['\")]*$", str(w["word"]))]
            if cands:
                j = max(cands)
                cut = words[j]["end"] + 0.05
                final = apply_fades(x[:int(round(cut * SR))])
                slice_info = {"sliced": True, "slice_end_sec": round(cut, 4), "slice_word_index": j,
                              "slice_word": words[j]["word"],
                              "note": "last natural sentence pause <=10.0s by word timestamps"}
            else:
                slice_info = {"sliced": False, "note": "no sentence pause <=10.0s found; kept full decode"}
        out_wav = RAW_REFS_DIR / f"raw_{label}.wav"
        sf.write(str(out_wav), np.asarray(final, dtype=np.float32), SR, subtype="PCM_16")
        tr = transcribe_16k(out_wav)
        dur = final.size / SR
        restr = estimate_f0_range(final, 75.0, 260.0)
        entry = {
            "ref_label": label, "source_file": str(src), "source_name": src.name,
            "raw_wav": str(out_wav), "sample_rate": SR,
            "filter_chain": END_TRIM_AF,
            "filters_note": "ONLY leading/trailing dead-air trim; no highpass/loudnorm/afftdn/dynaudnorm/pitch/tempo DSP",
            "full_trimmed_duration_sec": round(full_dur, 4),
            "duration_sec": round(dur, 4),
            "slice": slice_info,
            "transcript": tr["transcript"], "words": tr["words"], "word_count": tr["word_count"],
            "wpm": round(tr["word_count"] / dur * 60, 1) if tr["word_count"] and dur else None,
            "median_f0_75_260_hz": restr["median_f0_hz"], "f0_iqr_75_260_hz": restr.get("f0_iqr_hz"),
            "median_f0_harmonic_hz": harmonic_median_f0(final),
        }
        entries.append(entry)
        print(f"  full={full_dur:.2f}s final={dur:.2f}s sliced={slice_info['sliced']} "
              f"F0={restr['median_f0_hz']}Hz harm={entry['median_f0_harmonic_hz']}Hz WPM={entry['wpm']}", flush=True)
        print(f"  transcript: {tr['transcript']!r}", flush=True)
    manifest = {"sources_dir": str(REFS_SRC), "output_dir": str(RAW_REFS_DIR),
                "filter_chain": END_TRIM_AF,
                "note": "Zero DSP beyond end trims; transcripts stable-ts verbatim on final raw WAVs.",
                "references": entries}
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return {e["ref_label"]: e for e in entries}


def load_raw_entries() -> dict[str, dict]:
    mp = RAW_REFS_DIR / "manifest.json"
    if not mp.exists():
        return build_raw_refs()
    man = json.loads(mp.read_text(encoding="utf-8"))
    return {e["ref_label"]: e for e in man["references"]}


# ---------------------------------------------------------------- setups

def build_setups(raw: dict[str, dict]) -> dict[str, dict]:
    def rw(label): return raw[label]["raw_wav"]
    def rt(label): return raw[label]["transcript"]
    setups = {
        "v5_1_mix3_raw_singlepass": {
            "num": 1, "slug": "v5_1_mix3_raw_singlepass", "cfg": 2.0, "timesteps": 10,
            "style": None, "r_ref_wav": rw("ref4"), "prompt_wav": rw("ref3"), "prompt_text": rt("ref3")},
        "v5_2_flipped_ref3_x_ref4": {
            "num": 2, "slug": "v5_2_flipped_ref3_x_ref4", "cfg": 2.0, "timesteps": 10,
            "style": None, "r_ref_wav": rw("ref3"), "prompt_wav": rw("ref4"), "prompt_text": rt("ref4")},
        "v5_3_ref3_x_ref0_expressive": {
            "num": 3, "slug": "v5_3_ref3_x_ref0_expressive", "cfg": 2.0, "timesteps": 10,
            "style": None, "r_ref_wav": rw("ref3"), "prompt_wav": rw("ref0"), "prompt_text": rt("ref0")},
        "v5_4_ref3_controllable_expressive": {
            "num": 4, "slug": "v5_4_ref3_controllable_expressive", "cfg": 2.0, "timesteps": 10,
            "style": V54_STYLE, "r_ref_wav": rw("ref3"), "prompt_wav": None, "prompt_text": None},
        "mix3": {
            "num": None, "slug": "mix3", "cfg": 2.0, "timesteps": 10,
            "style": None, "r_ref_wav": rw("ref4"), "prompt_wav": rw("ref3"), "prompt_text": rt("ref3"),
            "note": "v5 flagship Mix3 (raw single-pass recipe) + Sonnborn override"},
    }
    return setups


# ---------------------------------------------------------------- single-pass render + gain-only dry

def render_singlepass(plain: str, setup: dict, out: Path, winner: str) -> dict:
    attempts, best = [], None
    specs = [(42, winner), (43, "Sunborn" if winner != "Sunborn" else winner)]
    for ai, (seed, spelling) in enumerate(specs, 1):
        tts_text = re.sub(r"\bSonneborn\b", spelling, plain)
        styled = f"{setup['style']}{tts_text}" if setup.get("style") else tts_text
        alt = out.with_name(f"{out.stem}_a{ai}.wav")
        rec = render_with_fallback(styled, plain,
                                   Path(setup["r_ref_wav"]),
                                   Path(setup["prompt_wav"]) if setup.get("prompt_wav") else None,
                                   setup.get("prompt_text"), alt, 2.0, 10, seed)
        transcript, tail_ok = "", False
        if rec.get("basic_ok"):
            try:
                transcript = transcribe_16k(alt)["transcript"]
                tail_ok = "buildings" in norm_tokens(transcript)
            except Exception as e:
                transcript = f"<transcribe_error: {e}>"
        sonn = sonneborn_check_v3(transcript, plain)
        wps = rec.get("wps")
        pace_ok = bool(wps is not None and wps <= 3.05)
        sonn_ok = (sonn["ok"] is True) or (not sonn["applicable"])
        accepted = bool(rec.get("basic_ok") and tail_ok and pace_ok and sonn_ok)
        penalty = (0 if rec.get("basic_ok") else 10.0)
        if not tail_ok:
            penalty += 2.0
        if wps is not None and wps > 3.05:
            penalty += (wps - 3.05) * 3.0
        if sonn["applicable"] and sonn["ok"] is not True:
            penalty += 2.0
        entry = {"attempt": ai, "seed_used": seed, "spelling": spelling, "tts_text": styled,
                 "wps": wps, "tail_sentence4_ok": tail_ok, "sonneborn": sonn,
                 "transcript": transcript, "accepted": accepted, "render": rec, "attempt_wav": str(alt)}
        attempts.append(entry)
        print(f"    attempt{ai} seed={seed} spelling={spelling} backend={rec['backend']} wps={wps} "
              f"tail4={tail_ok} sonneborn={sonn} accepted={accepted}", flush=True)
        if best is None or penalty < best[0]:
            best = (penalty, alt, entry)
        if accepted:
            best = (penalty, alt, entry)
            break
    shutil.copyfile(best[1], out)
    return {"out": str(out), "chosen_attempt": best[2]["attempt"], "attempts": attempts,
            "accepted_strict": bool(best[2]["accepted"])}


def gain_only_dry(singlepass: Path, slug: str) -> dict:
    raw_dir = RAW_DIR / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    tmp48 = raw_dir / "singlepass_48k.wav"
    r = run(["ffmpeg", "-v", "error", "-y", "-i", str(singlepass), "-vn", "-ac", "1",
             "-ar", "48000", "-c:a", "pcm_s24le", str(tmp48)])
    if r.returncode != 0:
        raise RuntimeError(f"48k convert failed: {(r.stderr or '')[-1200:]}")
    loud = measure_loudnorm(tmp48)
    if loud["integrated_lufs"] is None:
        raise RuntimeError(f"loudnorm measure failed for {slug}")
    gain = -14.5 - loud["integrated_lufs"]
    need_alim = loud["true_peak_dbtp"] is not None and (loud["true_peak_dbtp"] + gain > -1.5)
    filt = f"volume={gain:.3f}dB"
    if need_alim:
        filt += ",alimiter=limit=0.841393:attack=5:release=50:level=0"
    dry = OUT_DIR / f"{slug}_dry.wav"
    r = run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp48), "-af", filt,
             "-ar", "48000", "-ac", "1", "-c:a", "pcm_s24le", str(dry)])
    if r.returncode != 0:
        raise RuntimeError(f"gain-only dry failed: {(r.stderr or '')[-1500:]}")
    loud2 = measure_loudnorm(dry)
    return {"dry_wav": str(dry), "gain_db": round(gain, 3), "alimiter_used": bool(need_alim),
            "source_lufs": loud["integrated_lufs"], "source_true_peak_dbtp": loud["true_peak_dbtp"],
            "source_lra": loud["lra"],
            "dry_lufs": loud2["integrated_lufs"], "dry_true_peak_dbtp": loud2["true_peak_dbtp"],
            "dry_lra": loud2["lra"], "dry_duration_sec": round(wav_duration(dry), 4)}


def mix_candidate(slug: str, dry: Path) -> dict:
    raw_dir = RAW_DIR / slug
    dry_dur = wav_duration(dry)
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
    return {"mix_wav": str(mix_out), "mix_duration_sec": round(wav_duration(mix_out), 4),
            "mix_lufs": mix_report.get("integrated_lufs") if mix_report else None,
            "mix_bed_gap_lu": mix_report.get("bed_vs_voice_lu") if mix_report else None,
            "mix_gates": mix_report.get("gates") if mix_report else None,
            "mix_pass": mix_report.get("pass") if mix_report else None,
            "mix_report": mix_report, "mix_py_exit": r.returncode}


def render_all_v5(setups: dict, opening_text: str, winner: str, wanted: list[str], force_render: bool) -> dict:
    results = {}
    for slug in wanted:
        setup = setups[slug]
        print(f"\n=== {slug} cfg=2.0 ts=10 style={setup.get('style')} ===", flush=True)
        raw_dir = RAW_DIR / slug
        raw_dir.mkdir(parents=True, exist_ok=True)
        single = raw_dir / "singlepass.wav"
        if single.exists() and not force_render:
            sp_rec = {"out": str(single), "cached": True}
            print(f" singlepass cached: {single} ({wav_duration(single):.2f}s)", flush=True)
        else:
            sp_rec = render_singlepass(opening_text, setup, single, winner)
        gd = gain_only_dry(single, slug)
        mx = mix_candidate(slug, Path(gd["dry_wav"]))
        entry = {"slug": slug, "num": setup.get("num"), "cfg": 2.0, "timesteps": 10,
                 "style": setup.get("style"), "setup": setup, "singlepass": sp_rec, **gd, **mx}
        dur = gd["dry_duration_sec"]
        entry["measured_wps"] = round(len(opening_text.split()) / dur, 4) if dur else None
        entry["measured_wpm"] = round(entry["measured_wps"] * 60, 1) if entry["measured_wps"] else None
        try:
            tr = transcribe_16k(Path(gd["dry_wav"]))
            entry["dry_transcript"] = tr["transcript"]
            entry["sonneborn_check"] = sonneborn_check_v3(tr["transcript"], opening_text)
            if setup.get("style"):
                script_words = set(norm_tokens(opening_text))
                style_words = {w for w in norm_tokens(setup["style"]) if len(w) > 3} - script_words
                entry["style_words_spoken"] = sorted(style_words & set(norm_tokens(tr["transcript"])))
            else:
                entry["style_words_spoken"] = []
        except Exception as e:
            entry["transcribe_error"] = str(e)
            entry["sonneborn_check"] = sonneborn_check_v3("", opening_text)
            entry["style_words_spoken"] = None
        results[slug] = entry
        print(f" -> dry={gd['dry_wav']} dur={dur}s WPM={entry['measured_wpm']} LUFS={gd['dry_lufs']} "
              f"LRA={gd['dry_lra']} gain={gd['gain_db']}dB alim={gd['alimiter_used']} "
              f"sonneborn={entry['sonneborn_check']} leak={entry.get('style_words_spoken')}", flush=True)
        (OUT_DIR / "candidates.json").write_text(
            json.dumps({"pronunciation_winner": winner, "candidates": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    return results


# ---------------------------------------------------------------- lock

def lock_v5(arg: str) -> dict:
    raw = load_raw_entries()
    recipes_path = OUT_DIR / "recipes.json"
    if recipes_path.exists():
        setups = json.loads(recipes_path.read_text(encoding="utf-8")).get("setups") or {}
    else:
        setups = build_setups(raw)
    winner = winner_spelling()
    a = arg.strip().lower()
    setup = None
    for slug, s in setups.items():
        if a in (slug.lower(), str(s.get("num")), f"v5_{s.get('num')}") or slug.lower().startswith(a):
            setup = s
            break
    if setup is None and a == "mix3":
        setup = setups.get("mix3")
    if setup is None:
        raise SystemExit(f"ERROR: unknown lock target {arg!r}; use v5_1..v5_4 or mix3")
    slug = setup["slug"]
    voices_dir = REPO / "assets" / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {"locked_candidate": slug, "setup": setup,
                     "pronunciation_overrides": {"Sonneborn": winner},
                     "finish": "gain_only_zero_eq_compression",
                     "paragraph_passes": {"sentences_per_chunk": 4, "chunk_max_chars": 1200}}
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
    prompt_args: list[str] = []
    if setup.get("prompt_wav"):
        shutil.copyfile(setup["prompt_wav"], voices_dir / "channel_narrator_prompt.wav")
        (voices_dir / "channel_narrator_prompt.txt").write_text((setup.get("prompt_text") or "") + "\n", encoding="utf-8")
        prompt_args += ["--prompt-wav", str(voices_dir / "channel_narrator_prompt.wav"),
                        "--prompt-text-file", str(voices_dir / "channel_narrator_prompt.txt")]
    by_raw = {e["raw_wav"]: e for e in raw.values()}
    if str(setup["r_ref_wav"]) in by_raw:
        ref_transcript = by_raw[str(setup["r_ref_wav"])]["transcript"]
    else:
        ref_transcript = transcribe_16k(Path(setup["r_ref_wav"]))["transcript"]
    (voices_dir / "channel_narrator_ref.txt").write_text((ref_transcript or "").strip() + "\n", encoding="utf-8")
    dst_style = voices_dir / "channel_narrator_style.txt"
    if setup.get("style"):
        dst_style.write_text(setup["style"] + "\n", encoding="utf-8")
    elif dst_style.exists():
        dst_style.unlink()
    recipe_doc = {"locked_from": slug, "r_wav": "channel_narrator_ref.wav",
                  "prompt_wav": "channel_narrator_prompt.wav" if setup.get("prompt_wav") else None,
                  "prompt_text": setup.get("prompt_text"), "cfg": 2.0, "timesteps": 10,
                  "style": setup.get("style"), "no_style": not bool(setup.get("style")),
                  "finish": "gain_only_zero_eq_compression",
                  "paragraph_passes": {"sentences_per_chunk": 4, "chunk_max_chars": 1200},
                  "pronunciation_overrides": {"Sonneborn": winner}, "setup": setup}
    (voices_dir / "channel_narrator_recipe.json").write_text(
        json.dumps(recipe_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["channel_recipe_json"] = str(voices_dir / "channel_narrator_recipe.json")
    print(f" locked {slug} -> assets/voices/ (gain-only paragraph passes)", flush=True)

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
               "--cfg", "2.0", "--timesteps", "10", "--seed", "42",
               "--gain-only", "--sentences-per-chunk", "4", "--chunk-max-chars", "1200",
               "--min-wps", "1.9", "--max-wps", "3.05",
               "--chunks-dir", str(Path(r"D:\ai-cache\tmp") / f"voxcpm2_chunks_voice_lock_{slug}"),
               "--no-align"]
    tts_cmd += prompt_args
    if setup.get("style"):
        tts_cmd += ["--style-file", str(dst_style)]
    else:
        tts_cmd += ["--no-style"]
    step("tts_lines_voxcpm2_full_render_paragraph_gainonly", tts_cmd, timeout=7200)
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
    ap = argparse.ArgumentParser(description="V5 zero-DSP raw single-pass candidates")
    ap.add_argument("--lock", default=None, help="Lock v5_1..v5_4 or mix3")
    ap.add_argument("--build-only", action="store_true", help="Build raw refs only")
    ap.add_argument("--candidates", default="v5_1,v5_2,v5_3,v5_4", help="Comma list v5_1..v5_4 (or 1,2,3,4)")
    ap.add_argument("--force-refs", action="store_true")
    ap.add_argument("--force-render", action="store_true")
    args = ap.parse_args()

    if args.lock:
        lock_v5(args.lock)
        return
    for p, lab in ((SCRIPT_TXT, "script"),):
        if not p.exists():
            print(f"ERROR: {lab} missing: {p}", file=sys.stderr); sys.exit(1)
    print("=== decoding raw untouched references (end trims only) ===", flush=True)
    raw = build_raw_refs(force=args.force_refs)
    setups = build_setups(raw)
    winner = winner_spelling()
    (OUT_DIR / "recipes.json").write_text(json.dumps(
        {"pronunciation_winner": winner, "setups": setups,
         "raw_refs_manifest": str(RAW_REFS_DIR / "manifest.json")}, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.build_only:
        print("build-only: raw refs + manifest + recipes written")
        return
    opening4 = split_sentences(SCRIPT_TXT.read_text(encoding="utf-8-sig"))[:4]
    if len(opening4) < 4:
        print(f"ERROR: expected >=4 opening sentences, got {len(opening4)}", file=sys.stderr); sys.exit(1)
    opening_text = " ".join(opening4)
    slug_by_key = {}
    for slug, s in setups.items():
        if s.get("num"):
            slug_by_key[f"v5_{s['num']}"] = slug
            slug_by_key[str(s["num"])] = slug
            slug_by_key[slug] = slug
    wanted = []
    for tok in args.candidates.split(","):
        tok = tok.strip().lower()
        if tok and tok in slug_by_key:
            wanted.append(slug_by_key[tok])
    print(f" audition block ({len(opening4)} sentences, {len(opening_text.split())} words, single pass): {opening_text}", flush=True)
    results = render_all_v5(setups, opening_text, winner, wanted, force_render=args.force_render)
    print("\nDONE:")
    for slug, rec in results.items():
        print(f" {slug}: mix={rec['mix_wav']} dry={rec['dry_wav']}")


if __name__ == "__main__":
    main()
