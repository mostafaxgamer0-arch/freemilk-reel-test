#!/usr/bin/env python3
"""Deterministic Pre-TRIBE visual QA: 3 frames/shot + safe-zone overlay sheet.

Extracts start+0.20s / midpoint / end-0.20s per storyboard shot (plus the
final end-card frame), overlays Instagram Reels safe-zone guides
(top 180, bottom 380, right 150, left 60 px at 1080x1920, scaled to the
source resolution), and tiles everything into one labeled contact sheet.

System v2.2 automated visual checks (all FAIL the gate, exit 1):
  - still_delta: mean frame-to-frame pixel difference across distinct
    sampled beats < 12.0 -> frozen camera/static scene FAIL.
  - studio_dark: >55% near-black pixels (luma < 25) on a white StudioStage
    beat -> murky-void FAIL (dark DataStage beats are exempt by design).
  - magenta: any missing-prop fallback magenta pixels -> FAIL.
Video mode (--video) and Tier-1 stills mode (--stills-dir + --storyboard,
frame numbers parsed from f####.png filenames) share the same checks.

Usage:
  python scripts/qa_frames.py --video work/<slug>/<slug>_final.mp4 \
      --storyboard work/<slug>/storyboard.json --out <qa_sheet.jpg> \
      [--cols 4] [--tile-width 360]
  python scripts/qa_frames.py --stills-dir <dir> \
      --storyboard work/<slug>/storyboard.json --out <sheet.jpg>
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageStat

# Instagram Reels safe zones at 1080x1920 (px), scaled to source resolution.
SAFE_TOP, SAFE_BOTTOM, SAFE_RIGHT, SAFE_LEFT = 180, 380, 150, 60


def probe(video: Path) -> tuple[float, int, int]:
    # Section order from ffprobe csv can vary; parse robustly by value shape.
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration:stream=width,height", "-of", "csv=p=0", str(video)],
        capture_output=True, text=True, check=True,
    )
    dur = 0.0
    w = h = 0
    for ln in p.stdout.strip().splitlines():
        ln = ln.strip().strip(",")
        if not ln:
            continue
        parts = [x for x in ln.split(",") if x != ""]
        if len(parts) == 1:
            try:
                dur = float(parts[0])
            except ValueError:
                pass
        elif len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
            w, h = int(parts[0]), int(parts[1])
    return dur, w, h


def build_timestamps(dur: float, storyboard: Path | None) -> list[tuple[float, str]]:
    pts: list[tuple[float, str]] = []
    hi = max(dur - 1.0 / 30.0, 0.0)  # last decodable frame start
    if storyboard and storyboard.exists():
        sb = json.loads(storyboard.read_text(encoding="utf-8-sig"))
        shots = sb.get("shots", [])
        for idx, s in enumerate(shots, start=1):
            s0 = float(s["startSec"]); s1 = float(s["endSec"])
            s1 = min(s1, dur)
            a = min(s0 + 0.20, hi)
            b = min(s0 + (s1 - s0) * 0.5, hi)
            c = min(max(s1 - 0.20, a), hi)
            pts.append((a, f"S{idx:02d}a start+0.2 ({a:.1f}s)"))
            pts.append((b, f"S{idx:02d}b mid ({b:.1f}s)"))
            pts.append((c, f"S{idx:02d}c end-0.2 ({c:.1f}s)"))
        if pts:
            pts.append((hi, f"END card ({dur:.1f}s)"))
            return pts
    t = 0.25
    while t < dur:
        pts.append((t, f"{t:.2f}s"))
        t += 3.0
    return pts


def overlay_safe_zones(im: Image.Image) -> Image.Image:
    """Red guide bands (top/bottom) + right action rail + left margin."""
    w, h = im.size
    sx, sy = w / 1080.0, h / 1920.0
    top, bottom, right, left = (int(SAFE_TOP * sy), int(SAFE_BOTTOM * sy),
                                int(SAFE_RIGHT * sx), int(SAFE_LEFT * sx))
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    red = (255, 45, 85, 46)
    rail = (255, 45, 85, 30)
    d.rectangle([0, 0, w, top], fill=red)
    d.rectangle([0, h - bottom, w, h], fill=red)
    d.rectangle([w - right, 0, w, h], fill=rail)
    d.rectangle([0, 0, left, h], fill=rail)
    line = (255, 45, 85, 220)
    d.line([0, top, w, top], fill=line, width=max(2, w // 270))
    d.line([0, h - bottom, w, h - bottom], fill=line, width=max(2, w // 270))
    d.line([w - right, 0, w - right, h], fill=line, width=max(2, w // 270))
    d.line([left, 0, left, h], fill=line, width=max(2, w // 270))
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def extract_frame(video: Path, ts: float, out: Path) -> None:
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
         "-ss", f"{ts:.3f}", "-i", str(video), "-frames:v", "1", str(out)],
        capture_output=True, text=True,
    )
    if not out.exists() or out.stat().st_size == 0:
        # Seek fallback: decode from start to the timestamp (slow but sure).
        r2 = subprocess.run(
            ["ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
             "-i", str(video), "-ss", f"{ts:.3f}", "-frames:v", "1", str(out)],
            capture_output=True, text=True,
        )
        if not out.exists() or out.stat().st_size == 0:
            raise RuntimeError(f"frame extraction failed at {ts:.3f}s: {r2.stderr[-400:]}")


def _shot_at(sb: dict, ts: float) -> dict | None:
    for s in sb.get("shots", []) if sb else []:
        try:
            if float(s["startSec"]) <= ts < float(s["endSec"]):
                return s
        except Exception:
            continue
    return None


def _is_studio_shot(shot: dict | None) -> bool:
    if not shot:
        return False
    t = str(shot.get("stage", "")).lower()
    return ("studio" in t or "light" in t or "white" in t) and "data" not in t


def _magenta_px(im: Image.Image) -> int:
    """Magenta fallback pixels on a 270x480 probe (r>200,g<80,b>140)."""
    small = im.convert("RGB").resize((270, 480))
    return sum(1 for r, g, b in small.get_flattened_data() if r > 200 and g < 80 and b > 140)


def _dark_share(im: Image.Image) -> float:
    """Share of near-black pixels (luma < 25) on a 270x480 grayscale probe."""
    gray = im.convert("L").resize((270, 480))
    px = gray.get_flattened_data()
    return sum(1 for v in px if v < 25) / max(1, len(px))


def _mad(a: Image.Image, b: Image.Image) -> float:
    """Mean absolute pixel difference (0-255) between two frames."""
    ga = a.convert("L").resize((180, 320))
    gb = b.convert("L").resize((180, 320))
    return float(ImageStat.Stat(ImageChops.difference(ga, gb)).mean[0])


def _visual_checks(metas: list[dict]) -> dict:
    """metas: [{label, image (PIL RGB), is_studio, is_beat_mid}] -> v2.2 checks."""
    magenta_frames = []
    studio_dark = []
    for m in metas:
        mag = _magenta_px(m["image"])
        if mag > 20:
            magenta_frames.append({"frame": m["label"], "magenta_px_270": mag})
        if m.get("is_studio"):
            share = _dark_share(m["image"])
            if share > 0.55:
                studio_dark.append({"frame": m["label"], "dark_share": round(share, 3)})
    mids = [m for m in metas if m.get("is_beat_mid")]
    pairs = []
    for a, b in zip(mids, mids[1:]):
        pairs.append([a["label"], b["label"], round(_mad(a["image"], b["image"]), 2)])
    delta_mean = round(sum(p[2] for p in pairs) / len(pairs), 2) if pairs else None
    checks = {
        "still_delta_mean_ge_12": bool(delta_mean is not None and delta_mean >= 12.0),
        "studio_dark_le_55pct": len(studio_dark) == 0,
        "magenta_none": len(magenta_frames) == 0,
    }
    return {
        "beat_delta_mean": delta_mean,
        "beat_delta_pairs": pairs,
        "studio_dark_frames": studio_dark,
        "magenta_frames": magenta_frames,
        "checks": checks,
        "all_pass": all(checks.values()),
    }


def _run_stills_mode(args) -> int:
    """Tier-1 stills QA: f####.png timeline stills -> sheet + v2.2 checks."""
    if not args.storyboard or not args.storyboard.exists():
        print(json.dumps({"status": "FAIL", "mode": "stills",
                          "error": "--stills-dir mode requires --storyboard for beat/stage mapping"}))
        return 2
    sb = json.loads(args.storyboard.read_text(encoding="utf-8-sig"))
    files = sorted(args.stills_dir.glob("f*.png"))
    if not files:
        print(json.dumps({"status": "FAIL", "mode": "stills",
                          "error": f"no f*.png stills in {args.stills_dir}"}))
        return 2
    tiles: list[Image.Image] = []
    metas: list[dict] = []
    for fp in files:
        digits = "".join(ch for ch in fp.stem if ch.isdigit())
        frame_no = int(digits) if digits else 0
        ts = frame_no / 30.0
        shot = _shot_at(sb, ts)
        im = Image.open(fp).convert("RGB")
        label = f"f{frame_no:04d} {shot.get('id','?') if shot else '?'} {shot.get('stage','?') if shot else '?'} ({ts:.1f}s)"
        metas.append({"label": label, "image": im, "is_studio": _is_studio_shot(shot), "is_beat_mid": True})
        w = args.tile_width
        h = int(round(im.height * (w / im.width)))
        tile = im.resize((w, h), Image.Resampling.LANCZOS)
        tile = overlay_safe_zones(tile)
        draw = ImageDraw.Draw(tile)
        draw.rectangle([0, 0, w, 26], fill=(10, 12, 16))
        draw.text((8, 6), label, fill=(255, 255, 255))
        tiles.append(tile)
    cols = max(1, args.cols)
    rows = math.ceil(len(tiles) / cols)
    tw, read_th = tiles[0].size
    sheet = Image.new("RGB", (tw * cols, read_th * rows), (15, 17, 21))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % cols) * tw, (i // cols) * read_th))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out, quality=88)
    vc = _visual_checks(metas)
    qa_ok = bool(vc["all_pass"])
    print(json.dumps({
        "status": "OK" if qa_ok else "FAIL",
        "mode": "stills",
        "out": str(args.out), "frames": len(tiles),
        "size": [sheet.width, sheet.height],
        "beat_delta_mean": vc["beat_delta_mean"],
        "beat_delta_pairs": vc["beat_delta_pairs"],
        "studio_dark_frames": vc["studio_dark_frames"],
        "magenta_frames": vc["magenta_frames"],
        "checks": vc["checks"],
        "qa_pass": qa_ok,
    }))
    return 0 if qa_ok else 1


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, default=None)
    ap.add_argument("--stills-dir", type=Path, default=None,
                    help="Tier-1 stills mode: dir of f####.png timeline stills (requires --storyboard)")
    ap.add_argument("--storyboard", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--tile-width", type=int, default=360)
    args = ap.parse_args()

    if args.stills_dir:
        raise SystemExit(_run_stills_mode(args))
    if not args.video:
        ap.error("--video is required unless --stills-dir is given")

    dur, src_w, src_h = probe(args.video)
    # --- WebGL / freeze detection on a coarse 2 fps sample grid ---
    freeze_runs: list[list] = []
    black_frames = 0
    sample_ts: list[float] = []
    t = 0.25
    while t < dur:
        sample_ts.append(t)
        t += 0.5
    prev_sig = None
    run_start = None
    with tempfile.TemporaryDirectory(dir="D:/ai-cache/tmp") as td0:
        tmp0 = Path(td0)
        for j, ts in enumerate(sample_ts):
            fp = tmp0 / f"s_{j:03d}.png"
            try:
                extract_frame(args.video, ts, fp)
            except Exception:
                continue
            im = Image.open(fp).convert("L").resize((64, 114))
            mean = ImageStat.Stat(im).mean[0]
            if mean < 4.0:
                black_frames += 1
            sig = bytes(im.tobytes()[::37])  # coarse fingerprint
            if prev_sig is not None and sig == prev_sig:
                if run_start is None:
                    run_start = ts - 0.5
            else:
                if run_start is not None and ts - run_start > 1.0:
                    freeze_runs.append([round(run_start, 2), round(ts, 2)])
                run_start = None
            prev_sig = sig
        if run_start is not None and sample_ts and sample_ts[-1] - run_start > 1.0:
            freeze_runs.append([round(run_start, 2), round(sample_ts[-1], 2)])

    sb_data = {}
    if args.storyboard and args.storyboard.exists():
        try:
            sb_data = json.loads(args.storyboard.read_text(encoding="utf-8-sig"))
        except Exception:
            sb_data = {}
    timeline_end = float(sb_data.get("timelineEndSec", dur) or dur)
    overhang_s = round(max(0.0, timeline_end - dur), 3)
    timestamps = build_timestamps(dur, args.storyboard)
    # --- v2.4 mid-beat freeze gate: 30/60/85% samples inside beats >1.5s ---
    mid_beat_freezes: list[dict] = []
    if sb_data.get("shots"):
        with tempfile.TemporaryDirectory(dir="D:/ai-cache/tmp") as td1:
            tmp1 = Path(td1)
            for si, s in enumerate(sb_data["shots"]):
                s0, s1 = float(s["startSec"]), min(float(s["endSec"]), dur)
                if s1 - s0 <= 1.5:
                    continue
                imgs = []
                for frac in (0.30, 0.60, 0.85):
                    ts = s0 + (s1 - s0) * frac
                    fp = tmp1 / f"m_{si}_{int(frac*100)}.png"
                    try:
                        extract_frame(args.video, ts, fp)
                        imgs.append(Image.open(fp).convert("RGB"))
                    except Exception:
                        imgs.append(None)
                for k, (a, b) in enumerate(zip(imgs, imgs[1:])):
                    if a is None or b is None:
                        continue
                    mad = _mad(a, b)
                    if mad < 1.8:
                        mid_beat_freezes.append({
                            "shot": s.get("id", f"S{si+1:02d}"),
                            "samples": [30, 60, 85][k:k + 2],
                            "mad": round(mad, 2),
                        })
    tiles: list[Image.Image] = []

    metas: list[dict] = []
    with tempfile.TemporaryDirectory(dir="D:/ai-cache/tmp") as td:
        tmp = Path(td)
        for i, (ts, label) in enumerate(timestamps):
            fp = tmp / f"f_{i:03d}.png"
            extract_frame(args.video, ts, fp)
            im = Image.open(fp).convert("RGB")
            shot = _shot_at(sb_data, ts)
            metas.append({
                "label": label, "image": im.copy(),
                "is_studio": _is_studio_shot(shot),
                "is_beat_mid": (" mid " in label),
            })
            w = args.tile_width
            h = int(round(im.height * (w / im.width)))
            im = im.resize((w, h), Image.Resampling.LANCZOS)
            im = overlay_safe_zones(im)
            draw = ImageDraw.Draw(im)
            draw.rectangle([0, 0, w, 26], fill=(10, 12, 16))
            draw.text((8, 6), label, fill=(255, 255, 255))
            tiles.append(im)

    cols = max(1, args.cols)
    rows = math.ceil(len(tiles) / cols)
    tw, th = tiles[0].size
    sheet = Image.new("RGB", (tw * cols, th * rows), (15, 17, 21))
    for i, tile in enumerate(tiles):
        sheet.paste(tile, ((i % cols) * tw, (i // cols) * th))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(args.out, quality=88)
    vc = _visual_checks(metas)
    vc["checks"]["mid_beat_motion_ok"] = len(mid_beat_freezes) == 0
    qa_ok = (black_frames == 0) and (len(freeze_runs) == 0) and bool(vc["all_pass"]) and len(mid_beat_freezes) == 0
    print(json.dumps({
        "status": "OK" if qa_ok else "FAIL",
        "out": str(args.out), "frames": len(tiles),
        "source": [src_w, src_h], "size": [sheet.width, sheet.height],
        "video_duration_sec": round(dur, 3),
        "timeline_end_sec": timeline_end,
        "timeline_overhang_sec": overhang_s,
        "timeline_overhang_frames": int(round(overhang_s * 30)),
        "black_webgl_frames": black_frames,
        "freeze_runs_gt_1s": freeze_runs,
        "beat_delta_mean": vc["beat_delta_mean"],
        "beat_delta_pairs": vc["beat_delta_pairs"],
        "studio_dark_frames": vc["studio_dark_frames"],
        "magenta_frames": vc["magenta_frames"],
        "mid_beat_freezes": mid_beat_freezes,
        "checks": vc["checks"],
        "qa_pass": qa_ok,
        "safe_zones_1080x1920": {"top": SAFE_TOP, "bottom": SAFE_BOTTOM,
                                 "right": SAFE_RIGHT, "left": SAFE_LEFT},
    }))
    raise SystemExit(0 if qa_ok else 1)


if __name__ == "__main__":
    main()
