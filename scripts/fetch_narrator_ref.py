#!/usr/bin/env python3
"""Fetch ONE locked energetic commercial-safe male narrator reference clip.

Primary: MLCommons/peoples_speech ``clean`` subset (CC-BY family; courtroom /
SCOTUS and civic-meeting sources hard-rejected), streamed sequentially
(``datasets`` streaming when installed, otherwise the equivalent HF
datasets-server rows API; never a full archive download). Scans up to 350
rows, scores every clip passing ALL energetic acoustic gates (close-mic
presence, pitch expressiveness, 2.80-3.50 wps explainer pace), stops early
once 12 clips pass, and saves only the single highest composite scorer.

Winner is pre-cleaned (85 Hz highpass + loudnorm -16 LUFS, 48 kHz mono,
+0.4 s digital silence tail) and re-transcribed with local stable-ts Whisper
so --prompt-text aligns 100% with the saved audio.

Outputs (assets/voices/):
  channel_narrator_ref.wav / .txt / channel_narrator_attribution.json
"""
from __future__ import annotations

import os
import sys

for _k, _v in {
    "HF_HOME": r"D:\ai-cache\huggingface",
    "XDG_CACHE_HOME": r"D:\ai-cache\xdg",
    "PIP_CACHE_DIR": r"D:\ai-cache\pip",
    "TMP": r"D:\ai-cache\tmp",
    "TEMP": r"D:\ai-cache\tmp",
    "HF_HUB_DISABLE_SYMLINKS_WARNING": "1",
}.items():
    os.environ.setdefault(_k, _v)

import json
import re
import subprocess
import time
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))
ASSETS = SCRIPTS_DIR.parent / "assets" / "voices"
WORK = Path(r"D:\ai-cache\tmp\narrator_ref_work")
MAX_SCAN = 350
STOP_AFTER_PASSING = 12

HARD_REJECT_TOKENS = [
    "forum", "council", "commission", "board", "senate", "house", "hearing",
    "court", "committee", "legislat", "minutes", "motion", "resolution",
    "sermon", "church", "pastor", "prayer", "city_of", "county", "meeting",
    "gov", "farm-to-school", "agenda", "moderator",
]

# ---------------------------------------------------------------- features
def _frame_rms(x: np.ndarray, sr: int, frame_ms: float = 20.0, hop_ms: float = 10.0) -> np.ndarray:
    fl = max(1, int(round(sr * frame_ms / 1000)))
    hop = max(1, int(round(sr * hop_ms / 1000)))
    if x.size < fl:
        return np.array([np.sqrt(np.mean(x ** 2) + 1e-18)])
    frames = np.lib.stride_tricks.sliding_window_view(x, fl)[::hop]
    return np.sqrt(np.mean(frames ** 2, axis=1) + 1e-18)


def f0_stats(x: np.ndarray, sr: int) -> dict:
    """Autocorrelation F0 at 8 kHz with median/IQR/std (Hz) + semitone std."""
    if sr != 8000:
        g = np.gcd(sr, 8000)
        x = resample_poly(x, 8000 // g, sr // g).astype(np.float64)
        sr = 8000
    fl, hop = int(0.04 * sr), int(0.02 * sr)
    if x.size < fl:
        return {"median_f0_hz": 0.0, "f0_iqr_hz": 0.0, "f0_std_hz": 0.0, "f0_semi_std": 0.0, "voiced_frames": 0}
    frames = np.lib.stride_tricks.sliding_window_view(x, fl)[::hop]
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-12)
    thr = max(rms.max() * 0.08, 1e-4)
    lo, hi = int(sr / 400), int(sr / 50)
    f0s = []
    for fr, r in zip(frames, rms):
        if r < thr:
            continue
        fr = fr - fr.mean()
        ac = np.correlate(fr, fr, mode="full")[len(fr) - 1:]
        if ac[0] <= 0:
            continue
        seg = ac[lo:hi]
        if seg.size == 0:
            continue
        lag = int(np.argmax(seg)) + lo
        if ac[lag] / ac[0] < 0.30:
            continue
        f0s.append(sr / lag)
    arr = np.array(f0s, dtype=float)
    if arr.size >= 10:
        med0 = np.median(arr)
        folded = arr.copy()
        folded[folded > med0 * 1.8] /= 2.0
        folded[folded < med0 / 1.8] *= 2.0
        arr = folded
    if arr.size == 0:
        return {"median_f0_hz": 0.0, "f0_iqr_hz": 0.0, "f0_std_hz": 0.0, "f0_semi_std": 0.0, "voiced_frames": 0}
    med = float(np.median(arr))
    q25, q75 = np.percentile(arr, [25, 75])
    return {
        "median_f0_hz": round(med, 2),
        "f0_iqr_hz": round(float(q75 - q25), 2),
        "f0_std_hz": round(float(np.std(arr)), 2),
        "f0_semi_std": round(float(np.std(12 * np.log2(arr / med))), 3) if med > 0 else 0.0,
        "voiced_frames": int(arr.size),
    }


def presence_to_mud_db(x: np.ndarray, sr: int) -> float:
    """FFT power 1500-4000 Hz / 100-350 Hz summed over voiced frames (dB)."""
    fl = max(64, int(round(0.020 * sr)))
    hop = max(32, int(round(0.010 * sr)))
    if x.size < fl:
        return -99.0
    frames = np.lib.stride_tricks.sliding_window_view(x.astype(np.float64), fl)[::hop]
    rms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-18)
    voiced = frames[rms > max(rms.max() * 0.30, 1e-5)]
    if len(voiced) == 0:
        return -99.0
    nfft = 1
    while nfft < fl * 2:
        nfft *= 2
    win = np.hamming(fl)
    spec = np.abs(np.fft.rfft(voiced * win, n=nfft)) ** 2
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    pres = float(spec[:, (freqs >= 1500) & (freqs <= 4000)].sum())
    mud = float(spec[:, (freqs >= 100) & (freqs <= 350)].sum())
    if mud <= 0 or pres <= 0:
        return -99.0
    return round(float(10 * np.log10(pres / mud)), 2)


def acoustic_metrics(x: np.ndarray, sr: int) -> dict:
    dur = x.size / sr if sr else 0.0
    peak = float(np.max(np.abs(x))) if x.size else 0.0
    fr = _frame_rms(x.astype(np.float64), sr)
    if fr.size >= 10:
        srt = np.sort(fr)
        speech_rms = float(np.sqrt(np.mean(srt[int(len(srt) * 0.8):] ** 2) + 1e-18))
        noise_rms = float(np.sqrt(np.mean(srt[: max(1, len(srt) // 10)] ** 2) + 1e-18))
        snr = 20 * np.log10(speech_rms / max(noise_rms, 1e-12))
        sil_thr = fr.max() * (10 ** (-40 / 20))
        sil_frac = float(np.mean(fr < sil_thr))
        # longest internal silence run (between first/last above-threshold frames)
        quiet = fr < sil_thr
        act = np.flatnonzero(~quiet)
        max_gap = 0.0
        if act.size:
            seg = quiet[act[0]:act[-1] + 1]
            run = 0
            for q in seg:
                run = run + 1 if q else 0
                max_gap = max(max_gap, run * 0.010)
    else:
        snr, sil_frac, max_gap = 0.0, 1.0, dur
    m = {
        "duration_sec": round(dur, 3),
        "peak_dbfs": round(float(20 * np.log10(peak + 1e-12)), 2),
        "snr_db": round(float(snr), 2),
        "silence_fraction": round(sil_frac, 4),
        "max_silence_gap_sec": round(float(max_gap), 3),
        "clip_frac": float(np.mean(np.abs(x) >= 0.999)) if x.size else 0.0,
    }
    m.update(f0_stats(x.astype(np.float64), sr))
    m["presence_to_mud_db"] = presence_to_mud_db(x, sr)
    return m


def composite_score(m: dict, wps: float) -> float:
    iqr_s = max(0.0, min(100.0, m["f0_iqr_hz"] / 40.0 * 100.0))
    pres_s = max(0.0, min(100.0, (m["presence_to_mud_db"] + 20.0) / 20.0 * 100.0))
    wps_s = max(0.0, 100.0 - abs(wps - 3.10) / 0.40 * 100.0)
    snr_s = max(0.0, min(100.0, m["snr_db"] / 50.0 * 100.0))
    return round(0.35 * iqr_s + 0.35 * pres_s + 0.20 * wps_s + 0.10 * snr_s, 2)


def acoustic_pass(m: dict, strict_presence: bool = True) -> bool:
    if not (8.0 <= m["duration_sec"] <= 12.5):
        return False
    if m["max_silence_gap_sec"] > 0.7 or m["silence_fraction"] >= 0.18:
        return False
    if m["snr_db"] < 25.0 or m["peak_dbfs"] >= -0.5 or m["clip_frac"] > 0:
        return False
    if not (105.0 <= m["median_f0_hz"] <= 148.0) or m["voiced_frames"] < 40:
        return False
    if not (m["f0_iqr_hz"] >= 18.0 or m["f0_std_hz"] >= 16.0):
        return False
    if strict_presence and m["presence_to_mud_db"] < -14.0:
        return False
    return True


def find_slices(x: np.ndarray, sr: int):
    dur = x.size / sr
    fr = _frame_rms(x.astype(np.float64), sr)
    hop_s = 0.010
    # Adaptive pause threshold: a phrase boundary is a sustained dip well below
    # the median speech level (works on noisy continuous recordings where an
    # absolute -42 dB threshold is never crossed), floored at -35 dB rel peak.
    thr = max(fr.max() * (10 ** (-35 / 20)), float(np.median(fr)) * 0.35, 1e-4)
    quiet = fr < thr
    regions = []
    i = 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if (j - i) * hop_s >= 0.15:
                regions.append((i * hop_s, j * hop_s))
            i = j
        else:
            i += 1
    act = np.flatnonzero(~quiet)
    speech_start = float(act[0] * hop_s) if act.size else 0.0
    speech_end = float(act[-1] * hop_s + 0.02) if act.size else dur
    out = []
    if 8.0 <= (speech_end - speech_start) <= 12.5:
        out.append((int(speech_start * sr), min(x.size, int(speech_end * sr))))
    if dur > 12.5:
        for (s0, _s1) in regions:
            if 8.0 <= (s0 - speech_start) <= 12.5:
                out.append((int(speech_start * sr), int((s0 + 0.04) * sr)))
                break
        for a in range(len(regions)):
            resume = regions[a][1]
            for b in range(a + 1, len(regions)):
                if 8.0 <= (regions[b][0] - resume) <= 12.5:
                    out.append((int(resume * sr), int((regions[b][0] + 0.04) * sr)))
                    break
            if len(out) >= 2:
                break
    seen, uniq = set(), []
    for s in out:
        if s not in seen and s[1] > s[0]:
            seen.add(s); uniq.append(s)
    return uniq


# ---------------------------------------------------------------- whisper
_whisper_model = None


def whisper_text(x_16k: np.ndarray) -> str:
    global _whisper_model
    if _whisper_model is None:
        from align_words import _load_model
        _whisper_model = _load_model("base.en")
    result = _whisper_model.transcribe(np.asarray(x_16k, dtype=np.float32), language="en")
    if hasattr(result, "text") and isinstance(result.text, str) and result.text.strip():
        return result.text.strip()
    parts = []
    for seg in (getattr(result, "segments", None) or []):
        t = seg.get("text") if isinstance(seg, dict) else getattr(seg, "text", None)
        if t:
            parts.append(str(t))
    return " ".join(parts).strip()


def to_16k(x: np.ndarray, sr: int) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    if sr == 16000:
        return x.astype(np.float32)
    g = np.gcd(sr, 16000)
    return resample_poly(x, 16000 // g, sr // g).astype(np.float32)


# ---------------------------------------------------------------- sources
def _http_get_json(url: str, tries: int = 6):
    import urllib.error
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            return json.loads(urllib.request.urlopen(req, timeout=90).read())
        except urllib.error.HTTPError as e:
            last = e
            wait = 20 * (i + 1)
            try:
                wait = max(wait, int(e.headers.get("Retry-After") or 0))
            except Exception:
                pass
            print(f"  http {e.code} backoff {wait}s", flush=True)
            time.sleep(wait)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 * (i + 1))
    raise last


def _download(url: str, dest: Path) -> bool:
    for i in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=90) as r:
                dest.write_bytes(r.read())
            return dest.stat().st_size > 1000
        except Exception:  # noqa: BLE001
            time.sleep(2 * (i + 1))
    return False


def iter_peoples_rows():
    try:
        from datasets import load_dataset  # type: ignore
        ds = load_dataset("MLCommons/peoples_speech", "clean", split="train", streaming=True)
        try:
            ds = ds.shuffle(seed=42, buffer_size=2048)
        except Exception:
            pass
        for row in ds:
            aud = row.get("audio") or {}
            yield (str(row.get("id", "")), str(row.get("text", "")).strip(),
                   (np.asarray(aud.get("array")), int(aud.get("sampling_rate", 16000))) if aud.get("array") is not None else None,
                   None, "datasets-streaming")
        return
    except Exception as e:  # noqa: BLE001
        print(f"datasets streaming unavailable ({repr(e)[:160]}); using HF rows API streaming", flush=True)
    # HF rows API with deterministic shuffled offsets (seed 42). Plain offset
    # order is source-sorted: the first >10k rows are one forum recording +
    # city-council meetings, all hard-rejected, so a sequential 0..350 scan
    # can never reach solo narrators. Shuffled sampling examines rows
    # one-by-one within the same 350-row cap.
    import random
    probe = _http_get_json(
        "https://datasets-server.huggingface.co/rows?dataset=MLCommons%2Fpeoples_speech"
        "&config=clean&split=train&offset=0&length=1")
    total = int(probe.get("num_rows_total") or 0)
    if total <= 0:
        return
    # Batched random offsets (20 rows/request): single-row requests trip the
    # HF rate limit (429 after ~37), batches stay well under it while still
    # sampling many distinct sources across the dataset.
    rng = random.Random(42)
    starts = rng.sample(range(max(1, total - 19)), k=min(60, total))
    for offset in starts:
        url = ("https://datasets-server.huggingface.co/rows?dataset=MLCommons%2Fpeoples_speech"
               f"&config=clean&split=train&offset={offset}&length=20")
        d = _http_get_json(url)
        for item in d.get("rows", []):
            row = item.get("row", {})
            aud = (row.get("audio") or [{}])[0]
            yield (str(row.get("id", "")), str(row.get("text", "")).strip(), None, aud.get("src"), "hf-rows-api-shuffled-seed42")


def iter_wikimedia_rows():
    for term in ("english narration audiobook", "spoken english speech", "english narrator"):
        offset = 0
        while offset < 100:
            qs = urllib.parse.urlencode({
                "action": "query", "generator": "search",
                "gsrsearch": f"{term} filetype:audio", "gsrnamespace": 6,
                "gsrlimit": 50, "gsroffset": offset, "prop": "imageinfo",
                "iiprop": "url|size|extmetadata", "format": "json",
            })
            d = _http_get_json(f"https://commons.wikimedia.org/w/api.php?{qs}")
            pages = ((d.get("query") or {}).get("pages") or {})
            if not pages:
                break
            for page in pages.values():
                infos = page.get("imageinfo") or []
                if not infos:
                    continue
                info = infos[0]
                meta = info.get("extmetadata") or {}
                lic = ((meta.get("LicenseShortName") or {}).get("value") or "").strip()
                # Constraint: CC0 / CC BY 4.0 only.
                if lic not in ("CC0", "CC BY 4.0"):
                    continue
                if int(info.get("size") or 0) > 40_000_000:
                    continue
                yield (str(page.get("title", "")), "", None,
                       (info.get("url"), lic, info.get("descriptionurl", "")), "wikimedia")
            offset += 50


def evaluate_row(x: np.ndarray, sr: int, dataset_text: str):
    """Best passing slice of this row. Returns (seg, sr, metrics, wps, score, strict) or None tuple."""
    best_strict, best_relaxed = None, None
    whole_len = x.size
    for (a, b) in find_slices(x, sr):
        seg = np.asarray(x[a:b], dtype=np.float64)
        m = acoustic_metrics(seg, sr)
        strict_ac = acoustic_pass(m, strict_presence=True)
        relaxed_ac = acoustic_pass(m, strict_presence=False)
        if not relaxed_ac:
            continue
        # WPS gate (dataset text for near-whole slices, else Whisper on the slice)
        if dataset_text and (b - a) >= 0.95 * whole_len:
            words = len(dataset_text.split())
        else:
            words = len(whisper_text(to_16k(seg, sr)).split())
        wps = words / m["duration_sec"] if m["duration_sec"] > 0 else 0
        if not (2.80 <= wps <= 3.50):
            continue
        m["words_per_sec"] = round(wps, 3)
        m["word_count_for_wps"] = words
        score = composite_score(m, wps)
        cand = (seg, sr, m, wps, score)
        if strict_ac:
            if best_strict is None or score > best_strict[4]:
                best_strict = cand
        else:
            if best_relaxed is None or score > best_relaxed[4]:
                best_relaxed = cand
    return best_strict, best_relaxed


def main() -> int:
    ASSETS.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    scanned = 0
    strict_pool = []   # (score, seg, sr, metrics, wps, source_dict)
    relaxed_pool = []

    def consider(row_id, text, audio_pair, audio_url, method):
        nonlocal scanned
        scanned += 1
        combined = f"{row_id} {text}".lower()
        if any(tok in combined for tok in HARD_REJECT_TOKENS):
            return
        if any(tok in row_id.lower() for tok in ("scotus", "supreme", "court")):
            return
        if "[" in text or "]" in text:
            return
        if audio_pair is not None:
            x, sr = audio_pair
            x = np.asarray(x, dtype=np.float64)
        else:
            raw = WORK / "cand.flac"
            if not _download(audio_url, raw):
                return
            x, sr = sf.read(str(raw), always_2d=False)
            if getattr(x, "ndim", 1) > 1:
                x = x.mean(axis=1)
            x = np.asarray(x, dtype=np.float64)
        best_strict, best_relaxed = evaluate_row(x, sr, text)
        src = {"row_id": row_id, "dataset_text": text, "method": method}
        if best_strict is not None:
            strict_pool.append((*best_strict, src))
            print(f"[{scanned}] PASS strict {row_id[:70]} f0={best_strict[2]['median_f0_hz']} iqr={best_strict[2]['f0_iqr_hz']} pres={best_strict[2]['presence_to_mud_db']} wps={best_strict[3]:.2f} score={best_strict[4]} ({len(strict_pool)}/{STOP_AFTER_PASSING})", flush=True)
        elif best_relaxed is not None:
            relaxed_pool.append((*best_relaxed, src))
            print(f"[{scanned}] pass relaxed(presence) {row_id[:70]} pres={best_relaxed[2]['presence_to_mud_db']} score={best_relaxed[4]}", flush=True)
        elif scanned % 25 == 0:
            print(f"[{scanned}] scanning... strict={len(strict_pool)} relaxed={len(relaxed_pool)}", flush=True)

    # Primary: peoples_speech clean/train. Metadata prefilter (hard-reject
    # tokens / duration_ms) does not count toward the 350 examined cap;
    # scanned_rows in the attribution is the examined-candidate count.
    raw_seen = 0
    try:
        for row_id, text, audio_pair, audio_url, method in iter_peoples_rows():
            if scanned >= MAX_SCAN or len(strict_pool) >= STOP_AFTER_PASSING:
                break
            raw_seen += 1
            combined = f"{row_id} {text}".lower()
            if any(tok in combined for tok in HARD_REJECT_TOKENS):
                continue
            if any(tok in row_id.lower() for tok in ("scotus", "supreme", "court")):
                continue
            if "[" in text or "]" in text or not text.strip():
                continue
            consider(row_id, text, audio_pair, audio_url, method)
    except Exception as e:  # noqa: BLE001
        print(f"peoples_speech scan failed: {repr(e)[:300]}", flush=True)

    license_name, license_note, source_url = "CC-BY-4.0", "MLCommons/peoples_speech clean subset (CC-BY family)", None
    pool = strict_pool
    presence_relaxed = False
    if not pool and relaxed_pool:
        pool = relaxed_pool
        presence_relaxed = True
        print("no strict-presence passers; relaxing presence gate to top-tier candidate", flush=True)

    if not pool:
        print(f"peoples_speech yielded no passers in {scanned} rows; Wikimedia fallback", flush=True)
        try:
            for title, _t, _ap, payload, _m in iter_wikimedia_rows():
                if scanned >= MAX_SCAN + 200 or len(strict_pool) >= STOP_AFTER_PASSING:
                    break
                url, lic, desc = payload
                scanned += 1
                raw = WORK / "wiki_audio"
                if not _download(url, raw):
                    continue
                dec = WORK / "wiki_decoded.wav"
                r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ar", "48000", "-ac", "1", str(dec)],
                                   capture_output=True, text=True)
                if r.returncode != 0 or not dec.exists():
                    continue
                x, sr = sf.read(str(dec), always_2d=False)
                if getattr(x, "ndim", 1) > 1:
                    x = x.mean(axis=1)
                bs, br = evaluate_row(np.asarray(x, dtype=np.float64), sr, "")
                cand = bs or br
                if cand is None:
                    continue
                seg, seg_sr, m, wps, score = cand
                strict_pool.append((seg, seg_sr, m, wps, score,
                                    {"row_id": title, "dataset_text": "", "method": "wikimedia-commons"}))
                relaxed_pool.append((seg, seg_sr, m, wps, score,
                                     {"row_id": title, "dataset_text": "", "method": "wikimedia-commons"}))
                license_name = "CC0" if lic == "CC0" else "CC-BY-4.0"
                license_note = f"Wikimedia Commons LicenseShortName={lic}"
                source_url = desc
                print(f"[{scanned}] wikimedia PASS {title[:70]} score={score}", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"wikimedia fallback failed: {repr(e)[:300]}", flush=True)
        pool = strict_pool or relaxed_pool
        presence_relaxed = not strict_pool and bool(relaxed_pool)

    if not pool:
        print(f"ERROR: no clip passed gates (scanned={scanned})", flush=True)
        return 2

    pool.sort(key=lambda c: c[4], reverse=True)
    seg, seg_sr, m, wps, score, src = pool[0]
    print(f"WINNER score={score} row={src['row_id']} f0={m['median_f0_hz']} iqr={m['f0_iqr_hz']} pres={m['presence_to_mud_db']} wps={wps:.2f} snr={m['snr_db']}", flush=True)

    raw_wav = WORK / "winner_raw.wav"
    sf.write(raw_wav, seg.astype(np.float32), seg_sr, subtype="PCM_16")
    out_wav = ASSETS / "channel_narrator_ref.wav"
    # Pre-clean: 85 Hz highpass + loudnorm -16 (forward reference), 48 kHz mono.
    filt = "highpass=f=85,loudnorm=I=-16:TP=-1.5:LRA=6,aresample=48000"
    pre_wav = WORK / "winner_preclean.wav"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw_wav), "-af", filt,
                        "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(pre_wav)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print(f"ERROR pre-clean ffmpeg failed: {r.stderr[:1000]}", flush=True)
        return 3
    # Append 0.4 s clean digital silence (prevents reference-tail bleed).
    fx, fsr = sf.read(str(pre_wav), always_2d=False)
    if getattr(fx, "ndim", 1) > 1:
        fx = fx.mean(axis=1)
    fx = np.asarray(fx, dtype=np.float32)
    fx = np.concatenate([fx, np.zeros(int(round(0.4 * fsr)), dtype=np.float32)])
    sf.write(out_wav, fx, fsr, subtype="PCM_16")
    transcript = whisper_text(to_16k(fx.astype(np.float64), fsr))
    transcript = re.sub(r"\s+", " ", transcript).strip()
    (ASSETS / "channel_narrator_ref.txt").write_text(transcript + "\n", encoding="utf-8")
    final_metrics = acoustic_metrics(fx.astype(np.float64), fsr)
    attribution = {
        "source_url": source_url or "https://huggingface.co/datasets/MLCommons/peoples_speech",
        "row_id": src["row_id"],
        "license": license_name,
        "license_note": license_note,
        "method": src["method"],
        "scanned_rows": scanned,
        "metadata_rows_fetched": raw_seen,
        "passing_candidates": len(strict_pool),
        "presence_gate_relaxed": presence_relaxed,
        "selection_score": score,
        "date": datetime.now().astimezone().isoformat(),
        "dataset_text": src.get("dataset_text", ""),
        "gate_metrics_pre_clean": m,
        "final_metrics": final_metrics,
        "final_words_per_sec": round(len(transcript.split()) / final_metrics["duration_sec"], 3) if final_metrics["duration_sec"] else 0,
        "transcript_source": "stable-ts base.en re-transcription of cleaned channel_narrator_ref.wav",
    }
    (ASSETS / "channel_narrator_attribution.json").write_text(
        json.dumps(attribution, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"WROTE {out_wav} dur={final_metrics['duration_sec']} f0={final_metrics['median_f0_hz']} iqr={final_metrics['f0_iqr_hz']} pres={final_metrics['presence_to_mud_db']} snr={final_metrics['snr_db']}", flush=True)
    print(f"TRANSCRIPT: {transcript}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
