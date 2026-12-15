#!/usr/bin/env python3
"""Build 4 hybrid VoiceDesign narrator candidates from stripped references.

Pipeline: (1) probe VoxCPM2 controllable cloning (-r + parenthesized style,
stable-ts verifies the style is not spoken); (2) build composite reference
WAVs in D:/ai-cache/tmp/voice_candidates/refs/ (spliced role segments +
Qwen3-TTS VoiceDesign seed fusion for candidate 3); (3) render the opening
3 sentences of work/mcdonalds-landlord/script.txt per candidate via
voxcpm2-cli (-r + style, chunked like tts_lines_voxcpm2.py), master dry
vocals through scripts/vocal_chain.py (-13.5 LUFS), and mix over a bed slice
via scripts/mix.py master mode (~11.85 LU bed gap, ducked).

Usage:
  python scripts/mix_voice_design.py [--candidates 1,3] [--skip-probe] [--force-render]
  python scripts/mix_voice_design.py --lock <1|2|3|4|name>
      Copies ref_candidate_X.wav + its style prompt to assets/voices/
      (channel_narrator_ref.wav/.txt + channel_narrator_style.txt), re-renders
      the full work/mcdonalds-landlord voice (tts_lines_voxcpm2.py
      --style-file), then align_words.py, validate_storyboard.py,
      synth_bed.py, mix.py -> D:/ai-cache/tmp/mcdonalds_mix_preview.wav
Run scripts/strip_references.py first (needs stripped_refs/manifest.json).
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
    "XDG_CACHE_HOME": r"D:\ai-cache\xdg",
    "PIP_CACHE_DIR": r"D:\ai-cache\pip",
    "TMP": r"D:\ai-cache\tmp",
    "TEMP": r"D:\ai-cache\tmp",
    "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
}.items():
    os.environ.setdefault(_k, _v)
    os.environ[_k] = _v

import numpy as np
import soundfile as sf

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

import strip_references as strip_mod  # noqa: E402
from vocal_chain import trim_edges  # noqa: E402
from tts_lines_voxcpm2 import chunk_is_valid, chunk_sentences, split_sentences  # noqa: E402

VOXCLI = Path(r"D:\neuro-tools\llama-cpp-omni\build\bin\voxcpm2-cli.exe")
BASELM = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-BaseLM-Q8_0.gguf")
ACOUSTIC = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-Acoustic-F16.gguf")
QWEN_VENV_PY = Path(r"D:\neuro-tools\qwen3-tts\.venv\Scripts\python.exe")
QWEN_VD_MODEL = Path(r"D:\ai-cache\models\Qwen3-TTS-12Hz-1.7B-VoiceDesign")
STRIPPED_DIR = Path(r"D:\ai-cache\tmp\stripped_refs")
OUT_DIR = Path(r"D:\ai-cache\tmp\voice_candidates")
REFS_DIR = OUT_DIR / "refs"
RAW_DIR = OUT_DIR / "raw"
SCRIPT_TXT = REPO / "work" / "mcdonalds-landlord" / "script.txt"
WORK_DIR = REPO / "work" / "mcdonalds-landlord"
SR = 48000

QWEN_SEED_TEXT = ("Welcome back to the show. Today we are breaking down the simple "
                  "idea behind one of America's smartest business models.")
QWEN_SEED_INSTRUCT = ("A confident, articulate 30-year-old American male podcast host "
                      "with a warm baritone-tenor voice, close-mic studio presence, "
                      "bright clear diction, and an energetic, curious storytelling cadence.")

CANDIDATES = [
    {
        "num": 1, "slug": "candidate_1_authority_hybrid",
        "style": "(confident 32-year-old male business documentary narrator, deep resonant chest voice, crisp close-mic studio projection, engaging lively pace)",
        "cfg": 2.2, "timesteps": 12, "seed": 42,
        "recipe": "deepest 4.2s + brightest 4.2s splice (25ms crossfade) + VoiceDesign",
    },
    {
        "num": 2, "slug": "candidate_2_energetic_storyteller",
        "style": "(charismatic young male YouTube explainer, sharp conversational energy, warm upfront vocal projection, punchy dynamic cadence)",
        "cfg": 2.2, "timesteps": 12, "seed": 42,
        "recipe": "most_expressive 4.2s + fastest_crisp 4.2s splice (25ms crossfade) + VoiceDesign",
    },
    {
        "num": 3, "slug": "candidate_3_qwen_vd_user_fusion",
        "style": "(assured, engaging male finance explainer, clear projected studio voice, natural conversational rhythm)",
        "cfg": 2.2, "timesteps": 12, "seed": 42,
        "recipe": "Qwen3-TTS VoiceDesign seed 4.5s + top user ref 4.5s splice (25ms crossfade) + VoiceDesign",
    },
    {
        "num": 4, "slug": "candidate_4_pure_top_ref_plus_vd",
        "style": "(energetic, authoritative male host revealing an insider business secret, close-mic clarity, crisp confident delivery)",
        "cfg": 2.3, "timesteps": 12, "seed": 42,
        "recipe": "single top stripped user ref (pure core, no splice) + VoiceDesign",
    },
]

_stable_model = None


def env() -> dict:
    e = dict(os.environ)
    e.update({
        "HF_HOME": r"D:\ai-cache\huggingface",
        "TMP": r"D:\ai-cache\tmp",
        "TEMP": r"D:\ai-cache\tmp",
        "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
    })
    return e


def run(cmd, timeout=1800, capture=True):
    return subprocess.run(cmd, capture_output=capture, text=True, timeout=timeout, env=env())


def stable_model():
    global _stable_model
    if _stable_model is None:
        import stable_whisper
        _stable_model = stable_whisper.load_faster_whisper(
            "base.en", device="cpu", compute_type="int8",
            download_root="D:/ai-cache/whisper")
    return _stable_model


def transcribe(path: Path) -> dict:
    return strip_mod.transcribe_words(path, stable_model())


def wav_duration(path: Path) -> float:
    info = sf.info(str(path))
    return info.frames / float(info.samplerate)


def rms_match(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    ra = float(np.sqrt(np.mean(a.astype(np.float64) ** 2) + 1e-18))
    rb = float(np.sqrt(np.mean(b.astype(np.float64) ** 2) + 1e-18))
    target = np.sqrt(0.5 * (ra ** 2 + rb ** 2)) or 1e-6
    a2 = (a * (target / max(ra, 1e-12))).astype(np.float32)
    b2 = (b * (target / max(rb, 1e-12))).astype(np.float32)
    peak = max(float(np.max(np.abs(a2))) if a2.size else 0.0,
               float(np.max(np.abs(b2))) if b2.size else 0.0)
    if peak > 0.89:
        s = 0.89 / peak
        a2, b2 = a2 * s, b2 * s
    return a2, b2


def splice_segments(seg_a: np.ndarray, seg_b: np.ndarray, crossfade_ms: float = 25.0) -> np.ndarray:
    a, b = rms_match(np.asarray(seg_a, dtype=np.float32), np.asarray(seg_b, dtype=np.float32))
    cf = min(a.size // 2, b.size // 2, int(round(crossfade_ms / 1000 * SR)))
    if cf <= 1:
        return np.concatenate([a, b]).astype(np.float32)
    t = np.linspace(0.0, np.pi / 2, cf, dtype=np.float32)
    mix = a[-cf:] * np.cos(t) + b[:cf] * np.sin(t)
    return np.concatenate([a[:-cf], mix, b[cf:]]).astype(np.float32)


def segment_from_manifest(entry: dict, seconds: float) -> tuple[np.ndarray, dict]:
    """Cleanest window of a stripped ref: manifest 4.2s window when seconds==4.2, else scored."""
    x = strip_mod.load_mono(Path(entry["stripped_wav"]))
    if abs(seconds - 4.2) < 1e-9 and entry.get("cleanest_4_2s_window"):
        w = entry["cleanest_4_2s_window"]
        s0 = int(round(w["start_sec"] * SR)); s1 = int(round(w["end_sec"] * SR))
        if s1 <= x.size and (s1 - s0) >= int(3.5 * SR):
            return x[s0:s1], {"start_sec": w["start_sec"], "end_sec": w["end_sec"],
                              "source": "manifest cleanest_4_2s_window"}
    win = strip_mod.best_window(x, min(seconds, x.size / SR))
    s0 = int(round(win["start_sec"] * SR)); s1 = int(round(win["end_sec"] * SR))
    return x[s0:s1], {"start_sec": win["start_sec"], "end_sec": win["end_sec"], "source": "scored best_window"}


def write_ref(seg: np.ndarray, out: Path) -> Path:
    out.parent.mkdir(parents=True, exist_ok=True)
    y = trim_edges(np.asarray(seg, dtype=np.float32))  # zero trailing silence, 10/12ms fades
    sf.write(str(out), y, SR, subtype="PCM_16")
    return out


def entry_by_role(manifest: dict, role: str) -> dict:
    wav = manifest["roles"][role]["stripped_wav"]
    for e in manifest["references"]:
        if e["stripped_wav"] == wav:
            return e
    raise RuntimeError(f"role {role} not in manifest references")


def ensure_qwen_seed() -> Path:
    raw = REFS_DIR / "qwen_vd_seed_raw.wav"
    if raw.exists() and raw.stat().st_size > 1000:
        return raw
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    print(" generating Qwen3-TTS VoiceDesign seed (venv)...", flush=True)
    cmd = [str(QWEN_VENV_PY), str(SCRIPTS_DIR / "_qwen_voicedesign_seed.py"),
           "--model", str(QWEN_VD_MODEL), "--out", str(raw),
           "--text", QWEN_SEED_TEXT, "--instruct", QWEN_SEED_INSTRUCT,
           "--language", "English", "--seed", "42"]
    r = run(cmd, timeout=1800)
    print((r.stdout or "")[-1500:])
    if r.returncode != 0 or not raw.exists():
        raise RuntimeError(f"Qwen VoiceDesign seed failed rc={r.returncode}: {(r.stderr or '')[-2000:]}")
    return raw


def strip_qwen_seed_segment(seconds: float = 4.5) -> tuple[np.ndarray, dict]:
    raw = ensure_qwen_seed()
    cleaned = REFS_DIR / "qwen_vd_seed_cleaned.wav"
    if not cleaned.exists():
        r = run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vn", "-ac", "1",
                 "-ar", str(SR), "-af", strip_mod.PRECLEAN_AF,
                 "-c:a", "pcm_s24le", str(cleaned)])
        if r.returncode != 0:
            raise RuntimeError(f"seed preclean failed: {(r.stderr or '')[-1500:]}")
    x = strip_mod.load_mono(cleaned)
    win = strip_mod.best_window(x, min(seconds, x.size / SR))
    s0 = int(round(win["start_sec"] * SR)); s1 = int(round(win["end_sec"] * SR))
    return x[s0:s1], {"source_wav": str(cleaned), "start_sec": win["start_sec"],
                      "end_sec": win["end_sec"], "metrics": win["metrics"]}


def build_refs(manifest: dict, force: bool = False) -> dict:
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    by_ref = {}
    for e in manifest["references"]:
        by_ref[Path(e["stripped_wav"])] = e
    top_entry = by_ref[Path(manifest["top_ref_by_quality"]["stripped_wav"])]

    def cached_ref(num: int) -> Path | None:
        p = REFS_DIR / f"ref_candidate_{num}.wav"
        return p if (p.exists() and not force) else None

    comp: dict[int, dict] = {}

    p = cached_ref(1)
    if p is None:
        a_entry, b_entry = entry_by_role(manifest, "deepest"), entry_by_role(manifest, "brightest")
        sa, ia = segment_from_manifest(a_entry, 4.2)
        sb, ib = segment_from_manifest(b_entry, 4.2)
        p = write_ref(splice_segments(sa, sb), REFS_DIR / "ref_candidate_1.wav")
        comp[1] = {"segments": [
            {"role": "deepest", "source_name": a_entry["source_name"], "stripped_wav": a_entry["stripped_wav"], **ia, "duration_sec": round(sa.size / SR, 3)},
            {"role": "brightest", "source_name": b_entry["source_name"], "stripped_wav": b_entry["stripped_wav"], **ib, "duration_sec": round(sb.size / SR, 3)},
        ], "crossfade_ms": 25}
    by_ref[1] = p

    p = cached_ref(2)
    if p is None:
        a_entry, b_entry = entry_by_role(manifest, "most_expressive"), entry_by_role(manifest, "fastest_crisp")
        sa, ia = segment_from_manifest(a_entry, 4.2)
        sb, ib = segment_from_manifest(b_entry, 4.2)
        p = write_ref(splice_segments(sa, sb), REFS_DIR / "ref_candidate_2.wav")
        comp[2] = {"segments": [
            {"role": "most_expressive", "source_name": a_entry["source_name"], "stripped_wav": a_entry["stripped_wav"], **ia, "duration_sec": round(sa.size / SR, 3)},
            {"role": "fastest_crisp", "source_name": b_entry["source_name"], "stripped_wav": b_entry["stripped_wav"], **ib, "duration_sec": round(sb.size / SR, 3)},
        ], "crossfade_ms": 25}
    by_ref[2] = p

    p = cached_ref(3)
    if p is None:
        seed_seg, seed_info = strip_qwen_seed_segment(4.5)
        top_seg, top_info = segment_from_manifest(top_entry, 4.5)
        p = write_ref(splice_segments(seed_seg, top_seg), REFS_DIR / "ref_candidate_3.wav")
        comp[3] = {"segments": [
            {"role": "qwen_voicedesign_seed", **seed_info, "duration_sec": round(seed_seg.size / SR, 3)},
            {"role": "top_user_ref", "source_name": top_entry["source_name"],
             "stripped_wav": top_entry["stripped_wav"], **top_info, "duration_sec": round(top_seg.size / SR, 3)},
        ], "crossfade_ms": 25, "qwen_seed_text": QWEN_SEED_TEXT, "qwen_seed_instruct": QWEN_SEED_INSTRUCT}
    by_ref[3] = p

    p = cached_ref(4)
    if p is None:
        x = strip_mod.load_mono(Path(top_entry["stripped_wav"]))
        p = write_ref(x, REFS_DIR / "ref_candidate_4.wav")
        comp[4] = {"segments": [
            {"role": "top_user_ref_pure_core", "source_name": top_entry["source_name"],
             "stripped_wav": top_entry["stripped_wav"], "start_sec": 0.0,
             "end_sec": round(x.size / SR, 4), "duration_sec": round(x.size / SR, 3),
             "note": "full stripped core (7.69s available; 8.0s target capped by cleaned length)"},
        ]}
    by_ref[4] = p

    for num in (1, 2, 3, 4):
        print(f" ref_candidate_{num}: {by_ref[num]} ({wav_duration(by_ref[num]):.2f}s)")
    return {"refs": {str(k): str(v) for k, v in by_ref.items() if isinstance(k, int)},
            "composition": {str(k): v for k, v in comp.items()}}


def render_voxcpm_once(styled: str, plain: str, ref: Path, out: Path,
                       cfg: float, timesteps: int, seed: int, backend: str) -> tuple[bool, str]:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(VOXCLI), "-t", styled, "-o", str(out), "-r", str(ref),
           "--cfg", str(cfg), "--timesteps", str(timesteps), "--seed", str(seed)]
    if backend == "cpu":
        cmd.append("--cpu")
    cmd += [str(BASELM), str(ACOUSTIC)]
    t0 = time.time()
    try:
        r = run(cmd, timeout=1500)
    except subprocess.TimeoutExpired:
        return False, f"{backend} seed={seed} TIMEOUT after {time.time()-t0:.0f}s"
    ok, why = chunk_is_valid(out, plain) if out.exists() else (False, "no output")
    tail = (r.stderr or "")[-600:].replace("\n", " ")
    return ok, f"{backend} seed={seed} rc={r.returncode} {time.time()-t0:.0f}s valid={ok} ({why}) {tail if r.returncode else ''}"


def render_chunk(styled: str, plain: str, ref: Path, out: Path,
                 cfg: float, timesteps: int, seed: int, force: bool = False) -> dict:
    if out.exists() and not force:
        ok, why = chunk_is_valid(out, plain)
        if ok:
            return {"out": str(out), "attempts": [f"cached valid ({why})"], "cached": True}
        print(f"  existing {out.name} invalid ({why}); re-rendering", flush=True)
    attempts = []
    for backend in ("gpu", "cpu"):
        for sd in (seed, seed + 1):
            ok, msg = render_voxcpm_once(styled, plain, ref, out, cfg, timesteps, sd, backend)
            attempts.append(msg)
            print(f"  {msg}", flush=True)
            if ok:
                return {"out": str(out), "attempts": attempts, "cached": False, "backend": backend, "seed_used": sd}
    return {"out": str(out), "attempts": attempts, "cached": False, "failed": True}


def run_probe(manifest: dict, opening3: list[str]) -> dict:
    probe_dir = OUT_DIR / "probe"
    probe_dir.mkdir(parents=True, exist_ok=True)
    for p in (VOXCLI, BASELM, ACOUSTIC):
        if not p.exists():
            raise RuntimeError(f"missing VoxCPM2 asset: {p}")
    top_wav = Path(manifest["top_ref_by_quality"]["stripped_wav"])
    style = "(confident, energetic male explainer, crisp projected voice)"
    plain = opening3[0]
    styled = f"{style}{plain}"
    out = probe_dir / "probe_controllable_cloning.wav"
    rec = render_chunk(styled, plain, top_wav, out, cfg=2.2, timesteps=12, seed=42, force=True)
    result: dict = {"style_prompt": style, "plain_text": plain, "ref_wav": str(top_wav),
                    "probe_wav": str(out), "render": rec}
    if out.exists():
        try:
            tr = transcribe(out)
            result["transcript"] = tr["transcript"]
            result["word_count"] = tr["word_count"]
            script_words = set(re.findall(r"[a-z0-9']+", " ".join(opening3).lower()))
            style_words = {w for w in re.findall(r"[a-z0-9']+", style.lower()) if len(w) > 3} - script_words
            heard = set(re.findall(r"[a-z0-9']+", tr["transcript"].lower()))
            leaked = sorted(style_words & heard)
            result["style_words_spoken"] = leaked
            result["duration_sec"] = round(wav_duration(out), 3)
            result["verdict"] = ("Case A confirmed: style NOT spoken" if not leaked
                                 else f"STYLE LEAKED: {leaked}")
        except Exception as e:
            result["transcribe_error"] = str(e)
            result["verdict"] = "transcription_error"
    else:
        result["verdict"] = "render_failed"
    (probe_dir / "probe_result.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f" probe verdict: {result.get('verdict')} transcript={result.get('transcript')!r}", flush=True)
    return result


def master_and_mix(candidate: dict, chunk_paths: list[Path], beats: list[str]) -> dict:
    slug = candidate["slug"]
    raw_dir = RAW_DIR / slug
    raw_dir.mkdir(parents=True, exist_ok=True)
    dry = OUT_DIR / f"{slug}_dry.wav"
    timings_path = raw_dir / "vocal_timings.json"
    vc_cmd = [sys.executable, str(SCRIPTS_DIR / "vocal_chain.py"), "--out", str(dry),
              "--beats", ",".join(beats), "--timings-out", str(timings_path), "--verify"] + [str(p) for p in chunk_paths]
    r = run(vc_cmd, timeout=1800)
    if r.returncode != 0 or not dry.exists():
        raise RuntimeError(f"vocal_chain failed for {slug} rc={r.returncode}: {(r.stderr or '')[-2000:]}")
    timings = json.loads(timings_path.read_text(encoding="utf-8"))
    dry_dur = wav_duration(dry)

    # Bed slice: same opening slice of the mcdonalds-landlord bed, matching dry length.
    bed_slice = raw_dir / "bed_slice.wav"
    bed_src = WORK_DIR / "bed.wav"
    r = run(["ffmpeg", "-v", "error", "-y", "-i", str(bed_src), "-t", f"{dry_dur:.3f}",
             "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s24le", str(bed_slice)])
    if r.returncode != 0:
        raise RuntimeError(f"bed slice failed: {(r.stderr or '')[-1200:]}")

    empty_cues = RAW_DIR / "empty_cues.json"
    empty_cues.parent.mkdir(parents=True, exist_ok=True)
    empty_cues.write_text("[]", encoding="utf-8")
    mix_out = OUT_DIR / f"{slug}_mix.wav"
    sfx_tmp = raw_dir / "sfx_empty.wav"
    report = raw_dir / "mix_report.json"
    mix_cmd = [sys.executable, str(SCRIPTS_DIR / "mix.py"), str(empty_cues), str(sfx_tmp),
               "--lib", str(WORK_DIR), "--len", f"{dry_dur:.4f}",
               "--voice", str(dry), "--bed", str(bed_slice),
               "--master-out", str(mix_out), "--report-json", str(report),
               "--bed-gap-target", "11.85"]
    r = run(mix_cmd, timeout=3600)
    mix_report = None
    if report.exists():
        try:
            mix_report = json.loads(report.read_text(encoding="utf-8"))
        except Exception:
            pass
    if not mix_out.exists():
        raise RuntimeError(f"mix.py produced no output for {slug} rc={r.returncode}: {(r.stderr or '')[-2000:]} {(r.stdout or '')[-1000:]}")
    return {
        "dry_wav": str(dry), "mix_wav": str(mix_out),
        "dry_duration_sec": round(dry_dur, 4),
        "dry_lufs": timings.get("integrated_lufs"), "dry_true_peak_dbtp": timings.get("true_peak_dbtp"),
        "mix_duration_sec": round(wav_duration(mix_out), 4),
        "mix_report": mix_report, "mix_py_exit": r.returncode,
        "bed_slice": str(bed_slice),
    }


def leak_check(transcript: str, style: str, script_text: str) -> list[str]:
    script_words = set(re.findall(r"[a-z0-9']+", script_text.lower()))
    style_words = {w for w in re.findall(r"[a-z0-9']+", style.lower()) if len(w) > 3} - script_words
    heard = set(re.findall(r"[a-z0-9']+", transcript.lower()))
    return sorted(style_words & heard)


def build_candidates(manifest: dict, ref_info: dict, opening3: list[str], wanted: set[int], force_render: bool) -> dict:
    chunks = chunk_sentences(opening3)
    beats = ["flow"] * max(0, len(chunks) - 1)
    print(f" audition text ({len(opening3)} sentences -> {len(chunks)} chunks): {chunks}")
    results = {}
    for cand in CANDIDATES:
        if cand["num"] not in wanted:
            continue
        slug = cand["slug"]
        ref = Path(ref_info["refs"][str(cand["num"])])
        raw_dir = RAW_DIR / slug
        raw_dir.mkdir(parents=True, exist_ok=True)
        print(f"\n=== candidate {cand['num']}: {slug} cfg={cand['cfg']} ref={ref} ===", flush=True)
        chunk_recs, chunk_paths = [], []
        for ci, ctext in enumerate(chunks, 1):
            styled = f"{cand['style']}{ctext}"
            out = raw_dir / f"chunk{ci}.wav"
            rec = render_chunk(styled, ctext, ref, out, cfg=cand["cfg"], timesteps=cand["timesteps"],
                               seed=cand["seed"] + (ci - 1), force=force_render)
            chunk_recs.append(rec)
            if rec.get("failed"):
                raise RuntimeError(f"{slug} chunk{ci} render failed after gpu/cpu x seeds: {rec['attempts']}")
            chunk_paths.append(out)
            print(f" chunk{ci} dur={wav_duration(out):.2f}s text={ctext!r}", flush=True)
        mm = master_and_mix(cand, chunk_paths, beats)
        entry = {
            "num": cand["num"], "slug": slug, "recipe": cand["recipe"],
            "style_prompt": cand["style"], "cfg": cand["cfg"], "timesteps": cand["timesteps"],
            "seed": cand["seed"], "ref_wav": str(ref),
            "ref_composition": ref_info["composition"].get(str(cand["num"])),
            "chunks": chunk_recs, "chunk_texts": chunks, **mm,
        }
        # sanity transcription + style-leak check
        try:
            tr = transcribe(Path(mm["dry_wav"]))
            entry["dry_transcript"] = tr["transcript"]
            entry["dry_word_count"] = tr["word_count"]
            entry["style_words_spoken"] = leak_check(tr["transcript"], cand["style"], " ".join(opening3))
        except Exception as e:
            entry["transcribe_error"] = str(e)
        results[str(cand["num"])] = entry
        print(f" -> dry {mm['dry_wav']} ({mm['dry_duration_sec']}s, {mm['dry_lufs']} LUFS) mix {mm['mix_wav']}", flush=True)
        if entry.get("style_words_spoken"):
            print(f" WARNING style words spoken: {entry['style_words_spoken']}", flush=True)
    return results


def resolve_candidate(arg: str) -> dict:
    a = arg.strip().lower()
    for c in CANDIDATES:
        if a == str(c["num"]) or a == c["slug"].lower() or a in c["slug"].lower():
            return c
    raise SystemExit(f"ERROR: unknown candidate {arg!r}; use 1-4 or a candidate slug")


def lock_candidate(arg: str) -> dict:
    cand = resolve_candidate(arg)
    num = cand["num"]
    ref_src = REFS_DIR / f"ref_candidate_{num}.wav"
    if not ref_src.exists():
        raise SystemExit(f"ERROR: {ref_src} not built yet; run without --lock first")
    voices_dir = REPO / "assets" / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {"locked_candidate": cand["slug"], "num": num, "style_prompt": cand["style"]}

    # backups (copy, never symlink; do not clobber the original .bak files)
    for name in ("channel_narrator_ref.wav", "channel_narrator_ref.txt"):
        src = voices_dir / name
        if src.exists():
            shutil.copyfile(src, voices_dir / f"{name}.prelock.bak")
            summary[f"backup_{name}"] = str(voices_dir / f"{name}.prelock.bak")
    for name in ("voice.wav", "voice.json", "bed.wav"):
        src = WORK_DIR / name
        if src.exists():
            shutil.copyfile(src, src.with_name(f"{name}.prelock.bak"))
            summary[f"backup_{name}"] = str(src.with_name(f"{name}.prelock.bak"))

    dst_ref = voices_dir / "channel_narrator_ref.wav"
    shutil.copyfile(ref_src, dst_ref)
    dst_style = voices_dir / "channel_narrator_style.txt"
    dst_style.write_text(cand["style"] + "\n", encoding="utf-8")
    # ref transcript for tts_lines_voxcpm2 (--ref-text): transcribe the composite ref
    ref_txt = voices_dir / "channel_narrator_ref.txt"
    try:
        tr = transcribe(ref_src)
        ref_txt.write_text((tr["transcript"] or "").strip() + "\n", encoding="utf-8")
        summary["ref_transcript"] = tr["transcript"]
    except Exception as e:
        ref_txt.write_text("Reference voice sample.\n", encoding="utf-8")
        summary["ref_transcribe_error"] = str(e)
    summary["channel_ref_wav"] = str(dst_ref)
    summary["channel_style_txt"] = str(dst_style)
    summary["channel_ref_txt"] = str(ref_txt)
    print(f" locked candidate {num} ({cand['slug']}) -> {dst_ref} + {dst_style}", flush=True)

    steps = []
    def step(name, cmd, timeout=3600, tolerate_fail=False):
        print(f" [lock] {name}: {' '.join(cmd[:4])}...", flush=True)
        r = run(cmd, timeout=timeout)
        ok = r.returncode == 0
        steps.append({"step": name, "exit": r.returncode, "ok": ok,
                      "stdout_tail": (r.stdout or "")[-1200:], "stderr_tail": (r.stderr or "")[-1200:]})
        print(f" [lock] {name} exit={r.returncode}", flush=True)
        if not ok and not tolerate_fail:
            raise RuntimeError(f"lock step {name} failed rc={r.returncode}: {(r.stderr or '')[-2000:]}")
        return r

    step("tts_lines_voxcpm2_full_render", [
        sys.executable, str(SCRIPTS_DIR / "tts_lines_voxcpm2.py"),
        "--script", str(SCRIPT_TXT), "--out-wav", str(WORK_DIR / "voice.wav"),
        "--out-json", str(WORK_DIR / "voice.json"),
        "--ref-wav", str(dst_ref), "--ref-text", str(ref_txt),
        "--style-file", str(dst_style),
        "--cfg", str(cand["cfg"]), "--timesteps", str(cand["timesteps"]),
        "--seed", str(cand["seed"]), "--no-align"], timeout=7200)
    step("align_words", [
        sys.executable, str(SCRIPTS_DIR / "align_words.py"),
        "--wav", str(WORK_DIR / "voice.wav"), "--voice-json", str(WORK_DIR / "voice.json")])
    vr = step("validate_storyboard", [
        sys.executable, str(SCRIPTS_DIR / "validate_storyboard.py"),
        "--storyboard", str(WORK_DIR / "storyboard.json"),
        "--voice-json", str(WORK_DIR / "voice.json"),
        "--script", str(SCRIPT_TXT)], tolerate_fail=True)
    summary["validate_storyboard_exit"] = vr.returncode
    summary["validate_storyboard_note"] = ("storyboard timings were authored against the previous voice; "
                                          "re-time shots if it reports FAIL") if vr.returncode else "PASS"
    # No --cues: bed_cues.json timestamps belong to the previous voice take;
    # synth_bed's default arc follows the new voice.json line timings.
    bed_cmd = [sys.executable, str(SCRIPTS_DIR / "synth_bed.py"),
               "--voice-json", str(WORK_DIR / "voice.json"), "--out", str(WORK_DIR / "bed.wav")]
    step("synth_bed", bed_cmd)
    voice_dur = wav_duration(WORK_DIR / "voice.wav")
    empty_cues = RAW_DIR / "empty_cues.json"
    empty_cues.parent.mkdir(parents=True, exist_ok=True)
    empty_cues.write_text("[]", encoding="utf-8")
    preview = Path(r"D:\ai-cache\tmp\mcdonalds_mix_preview.wav")
    report = Path(r"D:\ai-cache\tmp\mcdonalds_mix_preview.report.json")
    step("mix_preview", [
        sys.executable, str(SCRIPTS_DIR / "mix.py"), str(empty_cues),
        str(RAW_DIR / "lock_sfx_empty.wav"), "--lib", str(WORK_DIR),
        "--len", f"{voice_dur:.4f}",
        "--voice", str(WORK_DIR / "voice.wav"), "--bed", str(WORK_DIR / "bed.wav"),
        "--master-out", str(preview), "--report-json", str(report),
        "--bed-gap-target", "11.85"], tolerate_fail=True)
    summary["voice_wav"] = str(WORK_DIR / "voice.wav")
    summary["voice_duration_sec"] = round(voice_dur, 4)
    summary["preview_wav"] = str(preview) if preview.exists() else None
    summary["preview_report"] = str(report) if report.exists() else None
    summary["steps"] = steps
    summary["note"] = "preview mix uses voice+bed (empty SFX cues); full SFX mix needs the project's mix cues/events."
    out_json = OUT_DIR / f"lock_result_candidate_{num}.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["lock_result_json"] = str(out_json)
    print(json.dumps({k: summary[k] for k in ("locked_candidate", "voice_duration_sec", "preview_wav", "validate_storyboard_exit")}, indent=2))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description="Hybrid VoiceDesign narrator candidates + winner lock")
    ap.add_argument("--lock", default=None, help="Lock candidate 1-4 (or slug): copy ref+style, re-render full voice, align/validate/bed/mix preview")
    ap.add_argument("--candidates", default="1,2,3,4", help="Comma list of candidates to build (default all)")
    ap.add_argument("--skip-probe", action="store_true")
    ap.add_argument("--force-refs", action="store_true", help="Rebuild composite refs even if present")
    ap.add_argument("--force-render", action="store_true", help="Re-render VoxCPM chunks even if cached valid")
    ap.add_argument("--probe-only", action="store_true")
    args = ap.parse_args()

    if args.lock:
        lock_candidate(args.lock)
        return

    manifest_path = STRIPPED_DIR / "manifest.json"
    if not manifest_path.exists():
        print(f"ERROR: {manifest_path} missing; run scripts/strip_references.py first", file=sys.stderr)
        sys.exit(1)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not SCRIPT_TXT.exists():
        print(f"ERROR: script not found: {SCRIPT_TXT}", file=sys.stderr)
        sys.exit(1)
    opening3 = split_sentences(SCRIPT_TXT.read_text(encoding="utf-8-sig"))[:3]
    if len(opening3) < 3:
        print(f"ERROR: expected >=3 opening sentences, got {len(opening3)}", file=sys.stderr)
        sys.exit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    wanted = set()
    for tok in args.candidates.split(","):
        tok = tok.strip()
        if tok:
            wanted.add(resolve_candidate(tok)["num"])

    probe = None
    if not args.skip_probe:
        print("=== VoxCPM2 controllable-cloning probe ===", flush=True)
        probe = run_probe(manifest, opening3)
    elif (OUT_DIR / "probe" / "probe_result.json").exists():
        probe = json.loads((OUT_DIR / "probe" / "probe_result.json").read_text(encoding="utf-8"))
        print(f" reusing saved probe verdict: {probe.get('verdict')}")
    if args.probe_only:
        print(json.dumps(probe, indent=2, ensure_ascii=False))
        return

    print("=== building composite refs ===", flush=True)
    ref_info = build_refs(manifest, force=args.force_refs)
    results = build_candidates(manifest, ref_info, opening3, wanted, force_render=args.force_render)

    report = {
        "probe": probe,
        "refs": ref_info,
        "candidates": results,
        "audition_text_opening_3_sentences": opening3,
        "manifest": str(manifest_path),
        "roles": manifest.get("roles"),
        "top_ref": manifest.get("top_ref_by_quality"),
    }
    report_path = OUT_DIR / "candidates.json"
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nDONE report={report_path}")
    for num in sorted(wanted):
        e = results[str(num)]
        print(f" candidate_{num} {e['slug']}: dry={e['dry_wav']} mix={e['mix_wav']} "
              f"dur={e['dry_duration_sec']}s LUFS={e['dry_lufs']} style_spoken={e.get('style_words_spoken')}")


if __name__ == "__main__":
    main()
