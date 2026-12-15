#!/usr/bin/env python3
"""Blind 6-contender male explainer voice audition (-14.0 LUFS / -1.5 dBTP)."""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import edge_tts
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tts_gen import KOKORO_MODEL, KOKORO_VOICES  # noqa: E402

TARGET_SR = 48000

BEATS = [
    {
        "id": "b1_hook",
        "text": "When you buy a burger, part of that money becomes rent.",
        "kokoro_speed": 1.03,
        "edge_rate_offset": 2,
        "pause_ms": 340,
    },
    {
        "id": "b2_stat",
        "text": "In 2025, McDonald's collected 10.4 billion dollars in rent alone, while royalties added 6 billion dollars.",
        "kokoro_speed": 1.01,
        "edge_rate_offset": 0,
        "pause_ms": 380,
    },
    {
        "id": "b3_reveal",
        "text": "Rent wins, and it is not close.",
        "kokoro_speed": 0.95,
        "edge_rate_offset": -3,
        "pause_ms": 460,
    },
    {
        "id": "b4_mech",
        "text": "Because behind the counter, McDonald's usually owns the land under the restaurant.",
        "kokoro_speed": 1.05,
        "edge_rate_offset": 4,
        "pause_ms": 280,
    },
    {
        "id": "b5_ratio",
        "text": "It owns 56 percent of the land, and 80 percent of the buildings.",
        "kokoro_speed": 0.99,
        "edge_rate_offset": -1,
        "pause_ms": 340,
    },
    {
        "id": "b6_lease",
        "text": "And once franchisees sign their 20-year leases, that rent is owed in good years and bad.",
        "kokoro_speed": 1.04,
        "edge_rate_offset": 3,
        "pause_ms": 320,
    },
    {
        "id": "b7_2020",
        "text": "In 2020 some rent was deferred, but those leases still held through the pressure.",
        "kokoro_speed": 1.04,
        "edge_rate_offset": 3,
        "pause_ms": 340,
    },
    {
        "id": "b8_origin",
        "text": "That model began in the 1950s as Harry Sonneborn started owning corner lots and leasing them out.",
        "kokoro_speed": 1.03,
        "edge_rate_offset": 2,
        "pause_ms": 380,
    },
    {
        "id": "b9_cta",
        "text": "So next time you order, think about who owns the building you're standing in, and save this.",
        "kokoro_speed": 0.98,
        "edge_rate_offset": -1,
        "pause_ms": 120,
    },
]

CONTENDERS = [
    {
        "internal_id": "kokoro_warm_anchor",
        "engine": "kokoro-onnx",
        "license": "Apache 2.0 (100% local, commercial-safe)",
        "recipe": "0.55 am_michael + 0.25 am_onyx + 0.20 am_liam",
        "weights": {"am_michael": 0.55, "am_onyx": 0.25, "am_liam": 0.20},
        "base_speed": 1.00,
    },
    {
        "internal_id": "kokoro_sharp_analyst",
        "engine": "kokoro-onnx",
        "license": "Apache 2.0 (100% local, commercial-safe)",
        "recipe": "0.50 am_fenrir + 0.30 am_michael + 0.20 bm_george",
        "weights": {"am_fenrir": 0.50, "am_michael": 0.30, "bm_george": 0.20},
        "base_speed": 1.01,
    },
    {
        "internal_id": "kokoro_midnight_explainer",
        "engine": "kokoro-onnx",
        "license": "Apache 2.0 (100% local, commercial-safe)",
        "recipe": "0.45 am_michael + 0.25 am_fenrir + 0.15 am_onyx + 0.15 bm_daniel",
        "weights": {
            "am_michael": 0.45,
            "am_fenrir": 0.25,
            "am_onyx": 0.15,
            "bm_daniel": 0.15,
        },
        "base_speed": 0.99,
    },
    {
        "internal_id": "edge_brian_podcast",
        "engine": "edge-tts",
        "license": "Unofficial Edge endpoint (no explicit commercial grant; migrate to Azure Speech S0 for monetized use)",
        "voice_candidates": ["en-US-BrianMultilingualNeural", "en-US-BrianNeural"],
        "base_rate": 5,
        "pitch": "-3Hz",
    },
    {
        "internal_id": "edge_liam_canadian",
        "engine": "edge-tts",
        "license": "Unofficial Edge endpoint (no explicit commercial grant; migrate to Azure Speech S0 for monetized use)",
        "voice_candidates": ["en-CA-LiamNeural", "en-GB-RyanNeural"],
        "base_rate": 4,
        "pitch": "-4Hz",
    },
    {
        "internal_id": "edge_william_aussie",
        "engine": "edge-tts",
        "license": "Unofficial Edge endpoint (no explicit commercial grant; migrate to Azure Speech S0 for monetized use)",
        "voice_candidates": ["en-AU-WilliamMultilingualNeural", "en-AU-WilliamNeural"],
        "base_rate": 4,
        "pitch": "-2Hz",
    },
]

SM7B_PRE_CHAIN = ",".join(
    [
        f"aresample={TARGET_SR}",
        "highpass=f=78:poles=2",
        "equalizer=f=135:t=q:w=1.1:g=2.8",
        "equalizer=f=330:t=q:w=1.4:g=-2.2",
        "equalizer=f=3200:t=q:w=1.2:g=1.8",
        "equalizer=f=7400:t=q:w=2.0:g=-2.5",
        "deesser=i=0.35:m=0.5:f=0.5:s=o",
        "lowpass=f=13500:poles=2",
        "acompressor=threshold=0.1:ratio=2.8:attack=12:release=140:makeup=1.35",
        "aecho=0.88:0.9:11|19:0.06|0.03",
    ]
)


def normalize_benchmark_text(text: str) -> str:
    replacements = [
        (r"\b10\.4\b", "ten point four"),
        (r"\b1950s\b", "nineteen fifties"),
        (r"\b2025\b", "twenty twenty-five"),
        (r"\b2020\b", "twenty twenty"),
        (r"\b20-year\b", "twenty-year"),
        (r"\b56 percent\b", "fifty-six percent"),
        (r"\b80 percent\b", "eighty percent"),
        (r"\b6 billion\b", "six billion"),
    ]
    out = text
    for pat, rep in replacements:
        out = re.sub(pat, rep, out)
    return out


def trim_silence(
    audio: np.ndarray,
    sr: int,
    db_thresh: float = -45.0,
    pre_ms: int = 25,
    post_ms: int = 40,
    fade_ms: int = 8,
) -> np.ndarray:
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim > 1:
        audio = audio[:, 0]
    thresh = 10.0 ** (db_thresh / 20.0)
    active = np.where(np.abs(audio) > thresh)[0]
    if active.size == 0:
        return audio
    pre = int(sr * pre_ms / 1000)
    post = int(sr * post_ms / 1000)
    start = max(0, int(active[0]) - pre)
    end = min(len(audio), int(active[-1]) + post)
    seg = audio[start:end].copy()
    fade = min(int(sr * fade_ms / 1000), len(seg) // 4)
    if fade > 1:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        seg[:fade] *= ramp
        seg[-fade:] *= ramp[::-1]
    return seg


def decode_to_mono_48k(src_path: Path, tmp_dir: Path) -> np.ndarray:
    wav_path = tmp_dir / f"{src_path.stem}_48k.wav"
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(src_path),
        "-ac",
        "1",
        "-ar",
        str(TARGET_SR),
        "-c:a",
        "pcm_f32le",
        str(wav_path),
    ]
    subprocess.run(cmd, check=True)
    data, sr = sf.read(str(wav_path), dtype="float32")
    assert sr == TARGET_SR, f"Expected {TARGET_SR}, got {sr}"
    return data


def synth_kokoro_contender(kokoro: Kokoro, spec: dict, raw_out: Path) -> None:
    first_voice = next(iter(spec["weights"]))
    blended = np.zeros_like(kokoro.get_voice_style(first_voice), dtype=np.float32)
    for voice_name, weight in spec["weights"].items():
        blended += kokoro.get_voice_style(voice_name).astype(np.float32) * float(weight)

    parts = []
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        for beat in BEATS:
            txt = normalize_benchmark_text(beat["text"])
            spd = round(beat["kokoro_speed"] * spec["base_speed"], 3)
            samples, sr = kokoro.create(txt, voice=blended, speed=spd, lang="en-us")
            beat_in = td_path / f"{beat['id']}_in.wav"
            sf.write(str(beat_in), np.asarray(samples, dtype=np.float32), sr)
            data_48k = decode_to_mono_48k(beat_in, td_path)
            trimmed = trim_silence(data_48k, TARGET_SR)
            parts.append(trimmed)
            parts.append(
                np.zeros(int(TARGET_SR * beat["pause_ms"] / 1000), dtype=np.float32)
            )

    full = np.concatenate(parts)
    sf.write(str(raw_out), full, TARGET_SR, subtype="PCM_24")


async def _edge_synth_beat(text: str, voice: str, rate: str, pitch: str, out_mp3: Path) -> None:
    comm = edge_tts.Communicate(text=text, voice=voice, rate=rate, pitch=pitch)
    await comm.save(str(out_mp3))


async def resolve_edge_voices() -> set[str]:
    voices = await edge_tts.list_voices()
    return {v["ShortName"] for v in voices}


def synth_edge_contender(spec: dict, available_voices: set[str], raw_out: Path) -> str:
    chosen = None
    for cand in spec["voice_candidates"]:
        if cand in available_voices:
            chosen = cand
            break
    if not chosen:
        raise RuntimeError(
            f"None of {spec['voice_candidates']} found in edge-tts voice list"
        )

    parts = []
    with tempfile.TemporaryDirectory() as td:
        td_path = Path(td)
        for beat in BEATS:
            txt = normalize_benchmark_text(beat["text"])
            rate_val = spec["base_rate"] + beat["edge_rate_offset"]
            rate_str = f"{rate_val:+d}%"
            beat_mp3 = td_path / f"{beat['id']}.mp3"
            asyncio.run(_edge_synth_beat(txt, chosen, rate_str, spec["pitch"], beat_mp3))
            data_48k = decode_to_mono_48k(beat_mp3, td_path)
            trimmed = trim_silence(data_48k, TARGET_SR)
            parts.append(trimmed)
            parts.append(
                np.zeros(int(TARGET_SR * beat["pause_ms"] / 1000), dtype=np.float32)
            )

    full = np.concatenate(parts)
    sf.write(str(raw_out), full, TARGET_SR, subtype="PCM_24")
    return chosen


def parse_loudnorm_json(stderr_text: str) -> dict:
    matches = re.findall(r'\{[^{}]*"input_i"[^{}]*\}', stderr_text, re.DOTALL)
    if not matches:
        raise RuntimeError(f"Could not parse loudnorm JSON from FFmpeg output:\n{stderr_text}")
    return json.loads(matches[-1])


def master_sm7b_two_pass(raw_wav: Path, mastered_wav: Path) -> dict:
    af_p1 = f"{SM7B_PRE_CHAIN},loudnorm=I=-14.0:TP=-1.5:LRA=7:print_format=json"
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-i", str(raw_wav), "-af", af_p1, "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=True,
    )
    m = parse_loudnorm_json(p1.stderr)

    af_p2 = (
        f"{SM7B_PRE_CHAIN},"
        f"loudnorm=I=-14.0:TP=-1.5:LRA=7:"
        f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
        f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
        f"offset={m['target_offset']}:linear=true:print_format=json"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-i",
            str(raw_wav),
            "-af",
            af_p2,
            "-ac",
            "1",
            "-ar",
            str(TARGET_SR),
            "-c:a",
            "pcm_s16le",
            str(mastered_wav),
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    ver = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-i",
            str(mastered_wav),
            "-af",
            "loudnorm=I=-14.0:TP=-1.5:LRA=7:print_format=json",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    v = parse_loudnorm_json(ver.stderr)
    info = sf.info(str(mastered_wav))
    word_count = sum(len(b["text"].split()) for b in BEATS)
    duration_s = round(info.duration, 2)
    wpm = round((word_count / info.duration) * 60.0, 1)

    lufs = float(v["input_i"])
    tp = float(v["input_tp"])
    if abs(lufs - (-14.0)) > 0.6 or tp > -1.3:
        raise RuntimeError(
            f"Loudness verification failed for {mastered_wav.name}: LUFS={lufs}, TP={tp}"
        )

    return {
        "lufs": round(lufs, 2),
        "true_peak_dbtp": round(tp, 2),
        "lra": round(float(v["input_lra"]), 2),
        "duration_s": duration_s,
        "wpm": wpm,
    }


def write_audition_html(out_html: Path, blind_entries: list[dict]) -> None:
    safe_json = json.dumps(blind_entries, indent=2)
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Blind Male Explainer Voice Audition (-14 LUFS)</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; background: #0f1115; color: #e6e8ec; margin: 0; padding: 28px; }}
  h1 {{ margin: 0 0 6px; font-size: 22px; }}
  .sub {{ color: #9aa3b2; margin-bottom: 22px; font-size: 14px; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 16px; }}
  .card {{ background: #181c24; border: 1px solid #2a3140; border-radius: 10px; padding: 16px; }}
  .card h2 {{ margin: 0 0 8px; font-size: 17px; display: flex; justify-content: space-between; align-items: center; }}
  .badges {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 10px; }}
  .badge {{ background: #232936; color: #b8c2d1; font-size: 12px; padding: 3px 8px; border-radius: 6px; }}
  audio {{ width: 100%; margin: 8px 0 12px; }}
  .row {{ display: flex; gap: 8px; align-items: center; margin-bottom: 8px; font-size: 13px; }}
  select, input[type="text"] {{ background: #0f1115; color: #e6e8ec; border: 1px solid #323a4c; border-radius: 6px; padding: 6px 8px; }}
  input[type="text"] {{ flex: 1; }}
  .reveal-box {{ margin-top: 24px; padding: 16px; background: #181c24; border: 1px solid #2a3140; border-radius: 10px; }}
  button {{ background: #3b82f6; color: #fff; border: none; border-radius: 6px; padding: 10px 16px; font-size: 14px; cursor: pointer; }}
  button:hover {{ background: #2563eb; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px; }}
  th, td {{ border-bottom: 1px solid #2a3140; padding: 8px; text-align: left; }}
  th {{ color: #9aa3b2; }}
  .hidden {{ display: none; }}
</style>
</head>
<body>
  <h1>Blind Male Explainer Voice Audition</h1>
  <div class="sub">All 6 contenders are loudness-matched to -14.0 LUFS / -1.5 dBTP with the identical SM7B broadcast vocal chain. Listen blind, score each clip, then click Reveal Blind Key below.</div>
  <div class="grid" id="cards"></div>

  <div class="reveal-box">
    <button id="revealBtn">Reveal Blind Key</button>
    <div id="keyWrap" class="hidden">
      <table>
        <thead>
          <tr><th>Blind ID</th><th>Engine</th><th>Voice / Blend Recipe</th><th>Commercial License Note</th><th>LUFS / TP</th><th>Duration / WPM</th></tr>
        </thead>
        <tbody id="keyBody"></tbody>
      </table>
    </div>
  </div>

<script>
const ENTRIES = {safe_json};
const cards = document.getElementById("cards");
ENTRIES.forEach((e) => {{
  const div = document.createElement("div");
  div.className = "card";
  div.innerHTML = `
    <h2><span>${{e.blind_label}}</span><span class="badge">${{e.metrics.duration_s}}s · ${{e.metrics.wpm}} WPM</span></h2>
    <div class="badges">
      <span class="badge">${{e.metrics.lufs}} LUFS</span>
      <span class="badge">${{e.metrics.true_peak_dbtp}} dBTP</span>
      <span class="badge">LRA ${{e.metrics.lra}} LU</span>
    </div>
    <audio controls preload="metadata" src="${{e.rel_audio}}"></audio>
    <div class="row">
      <label>Score:</label>
      <select>
        <option value="">--</option>
        <option>5 - Hooked / Ship it</option>
        <option>4 - Strong</option>
        <option>3 - Okay</option>
        <option>2 - Fatiguing</option>
        <option>1 - Reject</option>
      </select>
      <input type="text" placeholder="Notes (warmth, cadence, number clarity)..." />
    </div>
  `;
  cards.appendChild(div);
}});

document.getElementById("revealBtn").addEventListener("click", () => {{
  const tbody = document.getElementById("keyBody");
  tbody.innerHTML = "";
  ENTRIES.forEach((e) => {{
    const tr = document.createElement("tr");
    tr.innerHTML = `
      <td><strong>${{e.blind_label}}</strong></td>
      <td>${{e.engine}}</td>
      <td>${{e.recipe}}</td>
      <td>${{e.license}}</td>
      <td>${{e.metrics.lufs}} LUFS / ${{e.metrics.true_peak_dbtp}} dBTP</td>
      <td>${{e.metrics.duration_s}}s / ${{e.metrics.wpm}} WPM</td>
    `;
    tbody.appendChild(tr);
  }});
  document.getElementById("keyWrap").classList.remove("hidden");
}});
</script>
</body>
</html>
"""
    out_html.write_text(html, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-dir", default="work/voice_audition_v1")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    raw_dir = out_dir / "raw"
    mastered_dir = out_dir / "mastered"
    raw_dir.mkdir(parents=True, exist_ok=True)
    mastered_dir.mkdir(parents=True, exist_ok=True)

    kokoro = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
    available_edge = asyncio.run(resolve_edge_voices())

    shuffled = list(CONTENDERS)
    random.Random(20261213).shuffle(shuffled)

    blind_entries = []
    for idx, spec in enumerate(shuffled, start=1):
        blind_id = f"contender_{idx:02d}"
        blind_label = f"Contender {idx:02d}"
        raw_wav = raw_dir / f"{blind_id}_raw.wav"
        mastered_wav = mastered_dir / f"{blind_id}.wav"

        if spec["engine"] == "kokoro-onnx":
            synth_kokoro_contender(kokoro, spec, raw_wav)
            recipe = f"{spec['recipe']} (base_speed={spec['base_speed']})"
        else:
            chosen = synth_edge_contender(spec, available_edge, raw_wav)
            recipe = f"{chosen} (base_rate={spec['base_rate']:+d}%, pitch={spec['pitch']})"

        metrics = master_sm7b_two_pass(raw_wav, mastered_wav)
        entry = {
            "blind_id": blind_id,
            "blind_label": blind_label,
            "rel_audio": f"mastered/{blind_id}.wav",
            "internal_id": spec["internal_id"],
            "engine": spec["engine"],
            "recipe": recipe,
            "license": spec["license"],
            "metrics": metrics,
        }
        blind_entries.append(entry)
        print(
            f"[OK] {blind_label}: {metrics['lufs']} LUFS | "
            f"{metrics['true_peak_dbtp']} dBTP | {metrics['duration_s']}s | "
            f"{metrics['wpm']} WPM"
        )

    (out_dir / "blind_key.json").write_text(
        json.dumps(blind_entries, indent=2), encoding="utf-8"
    )
    write_audition_html(out_dir / "audition.html", blind_entries)
    print(f"DONE: {(out_dir / 'audition.html').resolve()}")


if __name__ == "__main__":
    main()
