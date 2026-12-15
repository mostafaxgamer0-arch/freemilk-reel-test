#!/usr/bin/env python3
"""Generate a labeled multi-frame contact sheet from a rendered MP4.

Samples timestamps from storyboard.json (start + midpoint of every shot) or at
uniform intervals when no storyboard is supplied, and tiles them into one JPG.

Usage:
  python scripts/contact_sheet.py --video out.mp4 --out contact_sheet.jpg \
      [--storyboard work/<slug>/storyboard.json] [--cols 4] [--every 3.0]
"""

from __future__ import annotations

import argparse
import json
import math
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw


def probe_duration(video: Path) -> float:
    p = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(video),
        ],
        capture_output=True, text=True, check=True,
    )
    return float(p.stdout.strip())


def build_timestamps(video: Path, storyboard: Path | None, every: float) -> list[tuple[float, str]]:
    dur = probe_duration(video)
    if storyboard and storyboard.exists():
        sb = json.loads(storyboard.read_text(encoding="utf-8-sig"))
        pts: list[tuple[float, str]] = []
        for idx, s in enumerate(sb.get("shots", []), start=1):
            s0 = max(0.0, float(s["startSec"]))
            s1 = min(dur - 0.05, float(s["endSec"]))
            mid = s0 + (s1 - s0) * 0.55
            pts.append((min(s0 + 0.15, max(0.0, dur - 0.05)), f"S{idx:02d} start ({s0:.1f}s)"))
            pts.append((min(mid, max(0.0, dur - 0.05)), f"S{idx:02d} mid ({mid:.1f}s)"))
        if pts:
            return pts
    pts = []
    t = 0.25
    while t < dur:
        pts.append((t, f"{t:.2f}s"))
        t += every
    return pts


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--storyboard", type=Path, default=None)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--every", type=float, default=3.0)
    ap.add_argument("--tile-width", type=int, default=360)
    args = ap.parse_args()

    timestamps = build_timestamps(args.video, args.storyboard, args.every)
    tiles: list[Image.Image] = []

    with tempfile.TemporaryDirectory(dir="D:/ai-cache/tmp") as td:
        tmp = Path(td)
        for i, (ts, label) in enumerate(timestamps):
            frame_path = tmp / f"f_{i:03d}.png"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
                    "-ss", f"{ts:.3f}", "-i", str(args.video),
                    "-frames:v", "1", str(frame_path),
                ],
                check=True,
            )
            im = Image.open(frame_path).convert("RGB")
            w = args.tile_width
            h = int(round(im.height * (w / im.width)))
            im = im.resize((w, h), Image.Resampling.LANCZOS)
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
    print(json.dumps({"status": "OK", "out": str(args.out), "frames": len(tiles), "size": [sheet.width, sheet.height]}))


if __name__ == "__main__":
    main()
