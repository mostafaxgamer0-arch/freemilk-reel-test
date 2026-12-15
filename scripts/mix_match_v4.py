#!/usr/bin/env python3
"""V4 fused single-speaker evolutions of Mix3 x Mix4 (no two-speaker splicing).

Assets (all from D:/ai-cache/tmp/user_refs_clean clean_3/clean_4/clean_6 only):
  refs/ref0_baritone.wav          ref0 pitch+formants x0.74, tempo x0.93 (asetrate)
  refs/graft_ref4_onto_ref3.wav   ref3 STFT magnitude grafted toward ref4 liftered
                                  cepstral envelope (phase preserved), -1.5st settle
  refs/distilled_mix3_anchor.wav  Pass-1 Mix3 cross-clone monologue (unified voice)
  refs/ref3_deep_warm.wav         ref3 pitch+formants x0.87, tempo x0.94 (asetrate)
Candidates v4_1..v4_4: --no-style except v4_3 (grounded style, -r only);
v4_4 uses TTS-input prosody sculpting. Sonneborn->Sonnborn override (Sunborn
fallback on final retry). Lock supports v4_1..v4_4 + mix3 fallback.

Modes:
  python scripts/mix_match_v4.py --build-only   # assets + recipes, no candidate renders
  python scripts/mix_match_v4.py                # prep assets + render all 4
  python scripts/mix_match_v4.py --lock v4_2    # or mix3
Rubberband filter IS present in this ffmpeg, but asetrate is used per spec:
joint pitch+formant scaling enlarges the simulated vocal tract (natural male
chest) instead of formant-preserved chipmunk/hollow shifting.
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
from scipy.signal import istft, stft

SCRIPTS_DIR = Path(__file__).resolve().parent
REPO = SCRIPTS_DIR.parent
sys.path.insert(0, str(SCRIPTS_DIR))

from mix_match_voices import load_clean_entries, measure_loudnorm, norm_tokens, retime_storyboard, transcribe_16k  # noqa: E402
from mix_match_v3 import sonneborn_check_v3  # noqa: E402
from prep_user_refs import estimate_f0_range  # noqa: E402
from tts_lines_voxcpm2 import PRONUNCIATION_OVERRIDES, sculpt_prosody, chunk_sentences, split_sentences  # noqa: E402

VOXCLI = Path(r"D:\neuro-tools\llama-cpp-omni\build\bin\voxcpm2-cli.exe")
BASELM = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-BaseLM-Q8_0.gguf")
ACOUSTIC = Path(r"D:\ai-cache\models\VoxCPM2-GGUF\VoxCPM2-Acoustic-F16.gguf")
OUT_DIR = Path(r"D:\ai-cache\tmp\voice_mix_v4")
REFS_DIR = OUT_DIR / "refs"
RAW_DIR = OUT_DIR / "raw"
SCRIPT_TXT = REPO / "work" / "mcdonalds-landlord" / "script.txt"
WORK_DIR = REPO / "work" / "mcdonalds-landlord"
SR = 16000
ANCHOR_TEXT = ("You know what's fascinating about the biggest businesses in the world? "
               "The part everyone sees out front is almost never where the real money gets made.")
V43_STYLE = "(deep magnetic male storyteller, warm resonant chest tone, unhurried conversational rhythm, curious expressive inflection)"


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


def load16(path: Path) -> np.ndarray:
    x, sr = sf.read(str(path), always_2d=False)
    if getattr(x, "ndim", 1) > 1:
        x = x.mean(axis=1)
    x = np.asarray(x, dtype=np.float32)
    if sr != SR:
        from scipy.signal import resample_poly
        g = np.gcd(sr, SR)
        x = resample_poly(x, SR // g, sr // g).astype(np.float32)
    return x


def winner_spelling() -> str:
    p = Path(r"D:\ai-cache\tmp\voice_mix_v3\pronunciation_probe.json")
    if p.exists():
        try:
            w = json.loads(p.read_text(encoding="utf-8")).get("winner")
            if w:
                return w
        except Exception:
            pass
    return PRONUNCIATION_OVERRIDES.get("Sonneborn", "Sonnborn")


# ---------------------------------------------------------------- render core

def render_once_v4(styled: str, plain_count_text: str, r_wav: Path | None,
                   prompt_wav: Path | None, prompt_text: str | None,
                   out: Path, cfg: float, timesteps: int, seed: int, backend: str) -> dict:
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(VOXCLI), "-t", styled, "-o", str(out)]
    if r_wav:
        cmd += ["-r", str(r_wav)]
    if prompt_wav:
        cmd += ["--prompt-wav", str(prompt_wav), "--prompt-text", prompt_text or ""]
    cmd += ["--cfg", str(cfg), "--timesteps", str(timesteps), "--seed", str(seed)]
    if backend == "cpu":
        cmd.append("--cpu")
    cmd += [str(BASELM), str(ACOUSTIC)]
    t0 = time.time()
    try:
        r = run(cmd, timeout=1800)
        rc, tail = r.returncode, (r.stderr or "")[-800:]
    except subprocess.TimeoutExpired:
        rc, tail = -99, "TIMEOUT"
    rec = {"backend": backend, "seed": seed, "cfg": cfg, "timesteps": timesteps,
           "exit": rc, "elapsed_sec": round(time.time() - t0, 1), "stderr_tail": tail if rc != 0 else ""}
    if out.exists() and rc == 0:
        x = load16(out)
        dur = x.size / SR if x.size else 0.0
        rms_db = round(20 * math.log10(float(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-18)), 2) if x.size else None
        rec.update({"duration_sec": round(dur, 4), "rms_dbfs": rms_db,
                    "words_expected": len(plain_count_text.split()),
                    "wps": round(len(plain_count_text.split()) / dur, 3) if dur else None,
                    "sr_native": int(sf.info(str(out)).samplerate),
                    "basic_ok": bool(dur > 0.5 and (rms_db or -99) > -38.0)})
    else:
        rec.update({"duration_sec": None, "wps": None, "basic_ok": False})
    return rec


def render_with_fallback(styled, plain, r_wav, prompt_wav, prompt_text, out, cfg, timesteps, seed) -> dict:
    rec = render_once_v4(styled, plain, r_wav, prompt_wav, prompt_text, out, cfg, timesteps, seed, "gpu")
    if rec["exit"] != 0 or not rec.get("basic_ok"):
        rec_cpu = render_once_v4(styled, plain, r_wav, prompt_wav, prompt_text, out, cfg, timesteps, seed, "cpu")
        rec_cpu["gpu_attempt"] = rec
        return rec_cpu
    return rec


# ---------------------------------------------------------------- asset builders

def ffmpeg_shift(src: Path, dst: Path, factor: float, tempo_target: float) -> Path:
    """Joint pitch+formant shift via asetrate; atempo restores target pace ratio."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    asetrate = int(round(SR * factor))
    atempo = tempo_target / factor
    af = (f"asetrate={asetrate},aresample={SR},atempo={atempo:.4f},"
          "loudnorm=I=-18:TP=-2:LRA=9")
    r = run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-vn", "-ac", "1",
             "-ar", str(SR), "-af", af, "-c:a", "pcm_s16le", str(dst)])
    if r.returncode != 0:
        raise RuntimeError(f"shift failed {src}->{dst}: {(r.stderr or '')[-1500:]}")
    return dst


def band_ratio_db(x: np.ndarray) -> float:
    """Presence (1.5-4kHz) to mud (100-350Hz) average-PSD ratio, dB."""
    win = np.hanning(1024).astype(np.float32)
    acc = np.zeros(513)
    cnt = 0
    for i in range(0, max(1, x.size - 1023), 512):
        fr = x[i:i + 1024]
        if fr.size < 1024:
            fr = np.pad(fr, (0, 1024 - fr.size))
        acc += np.abs(np.fft.rfft(fr * win)) ** 2
        cnt += 1
    psd = acc / max(1, cnt)
    freqs = np.fft.rfftfreq(1024, 1.0 / SR)
    def band(lo, hi):
        m = (freqs >= lo) & (freqs < hi)
        return float(np.sum(psd[m]))
    return round(10 * math.log10(band(1500, 4000) + 1e-18) - 10 * math.log10(band(100, 350) + 1e-18), 3)


def liftered_envelope_mean(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """STFT + mean liftered log-magnitude envelope over voiced frames (cepstral lifter ~1.8ms)."""
    f, t, Z = stft(x, fs=SR, window="hann", nperseg=1024, noverlap=768, nfft=1024,
                   boundary="zeros", padded=True)
    mag = np.abs(Z)
    frame_level = np.sqrt(np.mean(mag ** 2, axis=0) + 1e-18)
    voiced = frame_level > (float(np.max(frame_level)) * 0.15 if frame_level.size else 0.0)
    if not np.any(voiced):
        voiced = np.ones(Z.shape[1], dtype=bool)
    logmag = np.log(mag + 1e-9)  # (513, T)
    full = np.concatenate([logmag, logmag[-2:0:-1]], axis=0)  # (1024, T) symmetric
    cep = np.fft.ifft(full, axis=0).real
    # quefrency in seconds: signed cepstral index / SR (fftfreq*1024 = signed index)
    q = np.fft.fftfreq(1024) * 1024 / SR
    cut, trans = 0.0018, 0.0003
    frac = np.clip((np.abs(q) - (cut - trans)) / (2 * trans), 0.0, 1.0)
    lifter = 0.5 * (1.0 + np.cos(np.pi * frac))
    env_full = np.fft.fft(cep * lifter[:, None], axis=0).real[:513]
    E = np.mean(env_full[:, voiced], axis=1)
    return E, f, Z


def build_graft(entries: dict) -> tuple[Path, dict]:
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    dst = REFS_DIR / "graft_ref4_onto_ref3.wav"
    x3 = load16(Path(entries["ref3"]["clean_wav"]))
    x4 = load16(Path(entries["ref4"]["clean_wav"]))
    E3, freqs, Z3 = liftered_envelope_mean(x3)
    E4, _, _ = liftered_envelope_mean(x4)
    gain_db = np.clip(0.55 * (E4 - E3) * (20.0 / math.log(10.0)), -7.0, 7.0)
    taper = np.ones_like(freqs)
    m = freqs > 6500
    taper[m] = np.cos((freqs[m] - 6500) / (8000 - 6500) * (np.pi / 2)) ** 2
    gain_db = gain_db * taper
    Z_new = Z3 * (10 ** (gain_db / 20.0))[:, None]
    _, x_rec = istft(Z_new, fs=SR, window="hann", nperseg=1024, noverlap=768, boundary=True)
    x_rec = np.asarray(x_rec, dtype=np.float32)
    if x_rec.size > x3.size:
        x_rec = x_rec[:x3.size]
    elif x_rec.size < x3.size:
        x_rec = np.pad(x_rec, (0, x3.size - x_rec.size))
    corr = float(np.corrcoef(x_rec.astype(np.float64), x3.astype(np.float64))[0, 1]) if x3.size else 0.0
    peak = float(np.max(np.abs(x_rec))) if x_rec.size else 0.0
    scale_note = ""
    if peak > 0.99:
        x_rec = x_rec * (0.99 / peak)
        scale_note = f"pre-scale peak {peak:.3f} -> 0.99"
    raw_tmp = REFS_DIR / "_graft_raw.wav"
    sf.write(str(raw_tmp), x_rec, SR, subtype="PCM_16")
    # -1.5 semitone settle (factor 0.917), pace ratio 0.96 => atempo 1.047
    ffmpeg_shift(raw_tmp, dst, 0.917, 0.96)
    sanity = {
        "correlation_with_ref3_pre_settle": round(corr, 4),
        "gain_db_min": round(float(np.min(gain_db)), 3), "gain_db_max": round(float(np.max(gain_db)), 3),
        "presence_ratio_db_ref3": band_ratio_db(x3),
        "presence_ratio_db_graft_raw": band_ratio_db(x_rec),
        "presence_ratio_db_graft_final": band_ratio_db(load16(dst)),
        "rms_dbfs_ref3": round(20 * math.log10(float(np.sqrt(np.mean(x3.astype(np.float64) ** 2)) + 1e-18)), 2),
        "rms_dbfs_graft_final": round(20 * math.log10(float(np.sqrt(np.mean(load16(dst).astype(np.float64) ** 2)) + 1e-18)), 2),
        "clip_fraction_final": float(np.mean(np.abs(load16(dst)) >= 0.999)),
        "scale_note": scale_note,
        "method": "STFT liftered cepstral envelope (cutoff 1.8ms), gain=clip(0.55*(E4-E3)dB,-7,+7) tapered >6.5kHz, phase preserved, then asetrate x0.917/atempo 1.047 settle",
    }
    return dst, sanity


def build_anchor(entries: dict, force: bool = False) -> tuple[Path, dict]:
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    dst = REFS_DIR / "distilled_mix3_anchor.wav"
    meta_path = REFS_DIR / "distilled_mix3_anchor.json"
    if dst.exists() and meta_path.exists() and not force:
        return dst, json.loads(meta_path.read_text(encoding="utf-8"))
    r_wav = Path(entries["ref4"]["clean_wav"])
    prompt_wav = Path(entries["ref3"]["clean_wav"])
    prompt_text = entries["ref3"]["transcript"]
    attempts, best = [], None
    for ai, seed in enumerate((42, 43), 1):
        raw = REFS_DIR / f"_anchor_raw_a{ai}.wav"
        rec = render_with_fallback(ANCHOR_TEXT, ANCHOR_TEXT, r_wav, prompt_wav, prompt_text,
                                   raw, 1.65, 14, seed)
        transcript, overlap = "", None
        if rec.get("basic_ok"):
            try:
                transcript = transcribe_16k(raw)["transcript"]
                exp = norm_tokens(ANCHOR_TEXT)
                heard = set(norm_tokens(transcript))
                overlap = round(sum(1 for t in exp if t in heard) / max(1, len(exp)), 3)
            except Exception as e:
                transcript = f"<transcribe_error: {e}>"
        wps = rec.get("wps")
        ok = bool(rec.get("basic_ok") and wps is not None and 2.3 <= wps <= 2.8
                  and overlap is not None and overlap >= 0.8)
        penalty = (0 if ok else 10.0) + (abs(wps - 2.55) if wps else 5.0) - (overlap or 0)
        entry = {"attempt": ai, "seed": seed, "wps": wps, "overlap": overlap,
                 "transcript": transcript, "accepted": ok, "render": rec, "raw_wav": str(raw)}
        attempts.append(entry)
        print(f" anchor attempt{ai} seed={seed} wps={wps} overlap={overlap} accepted={ok}", flush=True)
        if best is None or penalty < best[0]:
            best = (penalty, raw, entry)
        if ok:
            best = (penalty, raw, entry)
            break
    trim_af = ("silenceremove=start_periods=1:start_silence=0.08:start_threshold=-40dB,"
               "areverse,silenceremove=start_periods=1:start_silence=0.08:start_threshold=-40dB,areverse")
    r = run(["ffmpeg", "-v", "error", "-y", "-i", str(best[1]), "-vn", "-ac", "1",
             "-ar", str(SR), "-af", trim_af, "-c:a", "pcm_s16le", str(dst)])
    if r.returncode != 0:
        raise RuntimeError(f"anchor trim failed: {(r.stderr or '')[-1500:]}")
    meta = {"anchor_text": ANCHOR_TEXT, "cfg": 1.65, "timesteps": 14, "attempts": attempts,
            "chosen_attempt": best[2]["attempt"], "flags": "-r clean_4 --prompt-wav clean_3 (Mix3), no-style"}
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return dst, meta


def harmonic_median_f0(x: np.ndarray) -> float | None:
    """Harmonic-sum spectrum F0 (robust when formant-shifted autocorrelation biases high)."""
    frame_n = 2048
    win = np.hanning(frame_n).astype(np.float32)
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    cand = np.arange(80.0, 251.0, 1.0)
    f0s = []
    for i in range(0, max(0, x.size - frame_n), 512):
        seg = x[i:i + frame_n].astype(np.float32)
        if float(np.sqrt(np.mean(seg.astype(np.float64) ** 2) + 1e-18)) < max(peak * 0.08, 1e-4):
            continue
        mag = np.abs(np.fft.rfft(seg * win))
        scores = []
        for f0 in cand:
            s = 0.0
            wsum = 0.0
            for k in range(1, 9):
                fk = f0 * k
                if fk >= 7800:
                    break
                idx = int(round(fk / (SR / frame_n)))
                lo = max(0, idx - 1)
                hi = min(mag.size, idx + 2)
                w = 1.0 / (k ** 0.5)
                s += float(np.max(mag[lo:hi])) * w
                wsum += w
            scores.append(s / max(wsum, 1e-9))
        f0s.append(float(cand[int(np.argmax(scores))]))
    return round(float(np.median(f0s)), 2) if f0s else None


def measure_asset(path: Path, label: str) -> dict:
    x = load16(path)
    raw = estimate_f0_range(x, 70.0, 320.0)
    restr = estimate_f0_range(x, 75.0, 260.0)
    tr_err, transcript, wc = None, "", None
    try:
        tr = transcribe_16k(path)
        transcript, wc = tr["transcript"], tr["word_count"]
    except Exception as e:
        tr_err = str(e)
    return {"label": label, "path": str(path), "duration_sec": round(x.size / SR, 4),
            "median_f0_raw_hz": raw["median_f0_hz"], "median_f0_75_260_hz": restr["median_f0_hz"],
            "median_f0_harmonic_hz": harmonic_median_f0(x),
            "f0_iqr_75_260_hz": restr.get("f0_iqr_hz"),
            "transcript": transcript, "word_count": wc, "transcribe_error": tr_err,
            "rms_dbfs": round(20 * math.log10(float(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-18)), 2) if x.size else None}


def prep_assets(entries: dict, force: bool = False) -> dict:
    REFS_DIR.mkdir(parents=True, exist_ok=True)
    infos: dict = {}
    baritone = REFS_DIR / "ref0_baritone.wav"
    if force or not baritone.exists():
        ffmpeg_shift(Path(entries["ref0"]["clean_wav"]), baritone, 0.74, 0.93)
    infos["ref0_baritone"] = measure_asset(baritone, "ref0_baritone (ref0 x0.74 pitch+formants, tempo x0.93)")

    graft_path = REFS_DIR / "graft_ref4_onto_ref3.wav"
    graft_meta_path = REFS_DIR / "graft_ref4_onto_ref3.json"
    if force or not graft_path.exists():
        graft_path, sanity = build_graft(entries)
        graft_meta_path.write_text(json.dumps(sanity, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        sanity = json.loads(graft_meta_path.read_text(encoding="utf-8")) if graft_meta_path.exists() else {}
    ginfo = measure_asset(graft_path, "graft_ref4_onto_ref3")
    ginfo["sanity"] = sanity
    infos["graft_ref4_onto_ref3"] = ginfo

    anchor_path, anchor_meta = build_anchor(entries, force=force)
    ainfo = measure_asset(anchor_path, "distilled_mix3_anchor")
    ainfo["anchor_meta"] = anchor_meta
    infos["distilled_mix3_anchor"] = ainfo

    deep = REFS_DIR / "ref3_deep_warm.wav"
    if force or not deep.exists():
        ffmpeg_shift(Path(entries["ref3"]["clean_wav"]), deep, 0.87, 0.94)
    infos["ref3_deep_warm"] = measure_asset(deep, "ref3_deep_warm (ref3 x0.87 pitch+formants, tempo x0.94)")

    (REFS_DIR / "asset_prep.json").write_text(json.dumps(infos, indent=2, ensure_ascii=False), encoding="utf-8")
    for k, v in infos.items():
        print(f" asset {k}: {v['duration_sec']}s F0[75-260]={v['median_f0_75_260_hz']}Hz "
              f"rms={v['rms_dbfs']}dB transcript={v['transcript'][:70]!r}", flush=True)
    return infos


# ---------------------------------------------------------------- setups / render

def build_setups(entries: dict) -> dict[str, dict]:
    c3 = entries["ref3"]["clean_wav"]; c4 = entries["ref4"]["clean_wav"]
    setups = {
        "v4_1_baritone_ref0_x_ref4": {
            "num": 1, "slug": "v4_1_baritone_ref0_x_ref4", "cfg": 1.65, "timesteps": 16, "seed": 42,
            "style": None, "no_style": True, "prosody_sculpt": False,
            "r_ref_wav": c4, "prompt_wav": str(REFS_DIR / "ref0_baritone.wav"),
            "prompt_text": entries["ref0"]["transcript"]},
        "v4_2_spectral_graft_ref4_onto_ref3": {
            "num": 2, "slug": "v4_2_spectral_graft_ref4_onto_ref3", "cfg": 1.70, "timesteps": 16, "seed": 42,
            "style": None, "no_style": True, "prosody_sculpt": False,
            "r_ref_wav": str(REFS_DIR / "graft_ref4_onto_ref3.wav"),
            "prompt_wav": str(REFS_DIR / "graft_ref4_onto_ref3.wav"),
            "prompt_text": entries["ref3"]["transcript"]},
        "v4_3_two_pass_mix3_controllable": {
            "num": 3, "slug": "v4_3_two_pass_mix3_controllable", "cfg": 1.65, "timesteps": 16, "seed": 42,
            "style": V43_STYLE, "no_style": False, "prosody_sculpt": False,
            "r_ref_wav": str(REFS_DIR / "distilled_mix3_anchor.wav"),
            "prompt_wav": None, "prompt_text": None},
        "v4_4_deep_velvet_mix3_prosody": {
            "num": 4, "slug": "v4_4_deep_velvet_mix3_prosody", "cfg": 1.60, "timesteps": 18, "seed": 42,
            "style": None, "no_style": True, "prosody_sculpt": True,
            "r_ref_wav": c4, "prompt_wav": str(REFS_DIR / "ref3_deep_warm.wav"),
            "prompt_text": entries["ref3"]["transcript"]},
        "mix3": {
            "num": None, "slug": "mix3", "cfg": 1.75, "timesteps": 12, "seed": 42,
            "style": None, "no_style": True, "prosody_sculpt": False,
            "r_ref_wav": c4, "prompt_wav": c3,
            "prompt_text": entries["ref3"]["transcript"],
            "note": "original v2 Mix3 flagship + Sonnborn override"},
    }
    return setups


def render_chunk_v4(plain: str, setup: dict, seed_base: int, out: Path, winner: str) -> dict:
    base = sculpt_prosody(plain) if setup.get("prosody_sculpt") else plain
    attempt_specs = [(seed_base, winner), (seed_base + 1, winner), (seed_base + 2, "Sunborn")]
    attempts, best = [], None
    for ai, (sd, spelling) in enumerate(attempt_specs, 1):
        tts_text = re.sub(r"\bSonneborn\b", spelling, base)
        styled = f"{setup['style']}{tts_text}" if setup.get("style") else tts_text
        alt = out.with_name(f"{out.stem}_a{ai}.wav")
        rec = render_with_fallback(styled, plain,
                                   Path(setup["r_ref_wav"]) if setup.get("r_ref_wav") else None,
                                   Path(setup["prompt_wav"]) if setup.get("prompt_wav") else None,
                                   setup.get("prompt_text"), alt,
                                   setup["cfg"], setup["timesteps"], sd)
        transcript = ""
        if rec.get("basic_ok"):
            try:
                transcript = transcribe_16k(alt)["transcript"]
            except Exception as e:
                transcript = f"<transcribe_error: {e}>"
        sonn = sonneborn_check_v3(transcript, plain)
        wps = rec.get("wps")
        pace_ok = bool(wps is not None and 1.6 <= wps <= 2.90)
        sonn_ok = (sonn["ok"] is True) or (not sonn["applicable"])
        accepted = bool(rec.get("basic_ok") and pace_ok and sonn_ok)
        penalty = (0 if rec.get("basic_ok") else 10.0)
        if wps is not None and wps > 2.90:
            penalty += (wps - 2.90) * 3.0
        if sonn["applicable"] and sonn["ok"] is not True:
            penalty += 2.0
        entry = {"attempt": ai, "seed_used": sd, "spelling": spelling, "tts_text": styled,
                 "wps": wps, "sonneborn": sonn, "transcript": transcript, "accepted": accepted,
                 "render": rec, "attempt_wav": str(alt)}
        attempts.append(entry)
        print(f"    attempt{ai} seed={sd} spelling={spelling} backend={rec['backend']} wps={wps} sonneborn={sonn} accepted={accepted}", flush=True)
        if best is None or penalty < best[0]:
            best = (penalty, alt, entry)
        if accepted:
            best = (penalty, alt, entry)
            break
    shutil.copyfile(best[1], out)
    return {"out": str(out), "chosen_attempt": best[2]["attempt"], "attempts": attempts,
            "accepted_strict": bool(best[2]["accepted"])}


def master_and_mix_v4(slug: str, chunk_paths: list[Path], beats: list[str], plain_text: str, style: str | None) -> dict:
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
        "mix_gates": mix_report.get("gates") if mix_report else None,
        "mix_pass": mix_report.get("pass") if mix_report else None,
        "mix_report": mix_report, "mix_py_exit": r.returncode,
    }
    words_expected = len(plain_text.split())
    result["words_expected"] = words_expected
    result["measured_wps"] = round(words_expected / dry_dur, 4) if dry_dur else None
    result["measured_wpm"] = round(result["measured_wps"] * 60, 1) if result["measured_wps"] else None
    try:
        tr = transcribe_16k(dry)
        result["dry_transcript"] = tr["transcript"]
        result["sonneborn_check"] = sonneborn_check_v3(tr["transcript"], plain_text)
        if style:
            script_words = set(norm_tokens(plain_text))
            style_words = {w for w in norm_tokens(style) if len(w) > 3} - script_words
            heard = set(norm_tokens(tr["transcript"]))
            result["style_words_spoken"] = sorted(style_words & heard)
        else:
            result["style_words_spoken"] = []
    except Exception as e:
        result["transcribe_error"] = str(e)
        result["sonneborn_check"] = sonneborn_check_v3("", plain_text)
        result["style_words_spoken"] = None
    return result


def render_all_v4(setups: dict, chunks: list[str], opening_text: str, winner: str,
                  wanted: list[str], force_render: bool) -> dict:
    results = {}
    for slug in wanted:
        setup = setups[slug]
        print(f"\n=== {slug} cfg={setup['cfg']} ts={setup['timesteps']} style={setup.get('style')} prosody={setup.get('prosody_sculpt')} ===", flush=True)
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
            rec = render_chunk_v4(ctext, setup, 42 + (ci - 1), out, winner)
            chunk_recs.append(rec)
            chunk_paths.append(out)
        beats = ["flow"] * max(0, len(chunks) - 1)
        mm = master_and_mix_v4(slug, chunk_paths, beats, opening_text, setup.get("style"))
        entry = {"slug": slug, "num": setup.get("num"), "cfg": setup["cfg"], "timesteps": setup["timesteps"],
                 "style": setup.get("style"), "prosody_sculpt": setup.get("prosody_sculpt"),
                 "setup": setup, "chunks": chunk_recs, "chunk_texts": chunks, **mm}
        results[slug] = entry
        print(f" -> dry={mm['dry_wav']} dur={mm['dry_duration_sec']}s WPM={mm['measured_wpm']} "
              f"LUFS={mm['dry_lufs']} LRA={mm['dry_lra']} sonneborn={mm['sonneborn_check']} leak={mm.get('style_words_spoken')}", flush=True)
        (OUT_DIR / "candidates.json").write_text(
            json.dumps({"pronunciation_winner": winner, "candidates": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    return results


# ---------------------------------------------------------------- lock

def lock_v4(arg: str) -> dict:
    entries = load_clean_entries()
    recipes_path = OUT_DIR / "recipes.json"
    if recipes_path.exists():
        setups = json.loads(recipes_path.read_text(encoding="utf-8")).get("candidates") or {}
    else:
        prep_assets(entries)
        setups = build_setups(entries)
    winner = winner_spelling()
    a = arg.strip().lower()
    setup = None
    for slug, s in setups.items():
        if a in (slug.lower(), str(s.get("num")), f"v4_{s.get('num')}") or slug.lower().startswith(a):
            setup = s
            break
    if setup is None and a == "mix3":
        setup = setups.get("mix3")
    if setup is None:
        raise SystemExit(f"ERROR: unknown lock target {arg!r}; use v4_1..v4_4 or mix3")
    slug = setup["slug"]
    voices_dir = REPO / "assets" / "voices"
    voices_dir.mkdir(parents=True, exist_ok=True)
    summary: dict = {"locked_candidate": slug, "setup": setup,
                     "pronunciation_overrides": {"Sonneborn": winner, "fallback_retry": "Sunborn"},
                     "prosody_sculpt": bool(setup.get("prosody_sculpt")), "style": setup.get("style")}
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
    by_clean = {e["clean_wav"]: e for e in entries.values()}
    if str(setup["r_ref_wav"]) in by_clean:
        ref_transcript = by_clean[str(setup["r_ref_wav"])]["transcript"]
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
                  "prompt_text": setup.get("prompt_text"), "cfg": setup["cfg"],
                  "timesteps": setup["timesteps"], "style": setup.get("style"),
                  "no_style": not bool(setup.get("style")), "prosody_sculpt": bool(setup.get("prosody_sculpt")),
                  "pronunciation_overrides": {"Sonneborn": winner}, "setup": setup}
    (voices_dir / "channel_narrator_recipe.json").write_text(
        json.dumps(recipe_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    summary["channel_recipe_json"] = str(voices_dir / "channel_narrator_recipe.json")
    print(f" locked {slug} cfg={setup['cfg']} ts={setup['timesteps']} style={setup.get('style')} prosody={setup.get('prosody_sculpt')}", flush=True)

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
               "--cfg", str(setup["cfg"]), "--timesteps", str(setup["timesteps"]), "--seed", "42",
               "--natural", "--min-wps", "1.9", "--max-wps", "2.90",
               "--chunks-dir", str(Path(r"D:\ai-cache\tmp") / f"voxcpm2_chunks_voice_lock_{slug}"),
               "--no-align"]
    tts_cmd += prompt_args
    if setup.get("style"):
        tts_cmd += ["--style-file", str(dst_style)]
    else:
        tts_cmd += ["--no-style"]
    if setup.get("prosody_sculpt"):
        tts_cmd += ["--prosody-sculpt"]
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
    ap = argparse.ArgumentParser(description="V4 fused single-speaker Mix3xMix4 evolutions")
    ap.add_argument("--lock", default=None, help="Lock v4_1..v4_4 or mix3")
    ap.add_argument("--build-only", action="store_true", help="Prep assets + recipes only")
    ap.add_argument("--candidates", default="v4_1,v4_2,v4_3,v4_4", help="Comma list v4_1..v4_4 (or 1,2,3,4)")
    ap.add_argument("--force-assets", action="store_true")
    ap.add_argument("--force-render", action="store_true")
    args = ap.parse_args()

    if args.lock:
        lock_v4(args.lock)
        return
    for p, lab in ((VOXCLI, "voxcpm2-cli"), (BASELM, "BaseLM"), (ACOUSTIC, "Acoustic"), (SCRIPT_TXT, "script")):
        if not p.exists():
            print(f"ERROR: {lab} missing: {p}", file=sys.stderr); sys.exit(1)
    entries = load_clean_entries()
    opening4 = split_sentences(SCRIPT_TXT.read_text(encoding="utf-8-sig"))[:4]
    if len(opening4) < 4:
        print(f"ERROR: expected >=4 opening sentences, got {len(opening4)}", file=sys.stderr); sys.exit(1)

    print("=== preparing fused reference assets ===", flush=True)
    asset_infos = prep_assets(entries, force=args.force_assets)
    setups = build_setups(entries)
    winner = winner_spelling()
    recipes_doc = {"pronunciation_winner": winner, "asset_prep": asset_infos, "candidates": setups}
    (OUT_DIR / "recipes.json").write_text(json.dumps(recipes_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    if args.build_only:
        print("build-only: assets + recipes.json written, not rendering candidates")
        return

    slug_by_key = {}
    for slug, s in setups.items():
        if s.get("num"):
            slug_by_key[f"v4_{s['num']}"] = slug
            slug_by_key[str(s["num"])] = slug
            slug_by_key[slug] = slug
    wanted = []
    for tok in args.candidates.split(","):
        tok = tok.strip().lower()
        if tok and tok in slug_by_key:
            wanted.append(slug_by_key[tok])

    chunks = chunk_sentences(opening4)
    opening_text = " ".join(opening4)
    print(f" audition text ({len(opening4)} sentences -> {len(chunks)} chunks): {chunks}", flush=True)
    results = render_all_v4(setups, chunks, opening_text, winner, wanted, force_render=args.force_render)
    for slug in wanted:
        rec = results[slug]
        setups[slug]["render_result"] = {k: rec.get(k) for k in (
            "dry_wav", "mix_wav", "dry_duration_sec", "measured_wpm", "measured_wps",
            "dry_lufs", "dry_lra", "sonneborn_check", "style_words_spoken", "dry_transcript", "mix_gates")}
    (OUT_DIR / "recipes.json").write_text(json.dumps(recipes_doc, indent=2, ensure_ascii=False), encoding="utf-8")
    print("\nDONE:")
    for slug, rec in results.items():
        print(f" {slug}: mix={rec['mix_wav']} dry={rec['dry_wav']}")


if __name__ == "__main__":
    main()
