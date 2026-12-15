#!/usr/bin/env python3
"""Remotion render runner (debug -> stills -> draft -> final), System v2.2.

  python scripts/render_reel.py --mode debug  --comp <Id> --frames 150 ...
  python scripts/render_reel.py --mode stills --comp <Id> --frames 15,150,400,720,1080,1310 ...
  python scripts/render_reel.py --mode draft  --comp AirlineBanks ...
  python scripts/render_reel.py --mode final  --comp <Id> --audio work/<slug>/audio_master.wav --out work/<slug>/<slug>.mp4

--mode debug renders per-prop turntable/debug-camera stills (full/hero/macro)
with debugView passed ONLY via --props input props (Remotion 4.0.545 CLI).
--mode prop-check renders a 4-angle turntable (yaw 0/90/180/270 via
debugView+turntableYaw props) of the hero at --frame and tiles it into
prop_turntable.jpg — bevels/proportions/grounding/materials verified before
build. Lists any .glb files found in --props-dir (default:
work/<slug>/props when --out points there).
--mode stills renders actual animated timeline beat frames across
Studio+Data stages with debugView OFF (no --props are ever passed).
Compositions must read the debugView input prop
and default to undefined/OFF. All modes use --gl=angle --concurrency=2
(stable RTX 4060 WebGL default). Final mode renders muted video then muxes
audio_master.wav bit-clean (AAC 256k, faststart, zero re-normalization).
Offline D: env enforced. Stills/debug exit non-zero if any frame fails.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

for _k, _v in {
    "HF_HOME": r"D:\ai-cache\huggingface",
    "HF_HUB_OFFLINE": "1",
    "PYTHONUTF8": "1",
    "NPM_CONFIG_CACHE": r"D:\ai-cache\npm",
    "TEMP": r"D:\ai-cache\tmp",
    "TMP": r"D:\ai-cache\tmp",
}.items():
    os.environ[_k] = _v

VIDEO_DIR = Path(__file__).resolve().parents[1] / "video"
GL_ARGS = ["--gl=angle", "--concurrency=2"]


def _npx() -> str:
    import shutil

    return shutil.which("npx.cmd") or shutil.which("npx") or "npx.cmd"


def run(cmd: list[str], cwd: Path = VIDEO_DIR) -> int:
    if cmd and cmd[0] == "npx":
        cmd = [_npx()] + cmd[1:]
    print("+", " ".join(cmd), flush=True)
    r = subprocess.run(cmd, cwd=str(cwd))
    return int(r.returncode)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["debug", "prop-check", "stills", "draft", "final"])
    ap.add_argument("--props-dir", type=Path, default=None, help="prop-check: dir scanned for .glb drop-ins (listed in output)")
    ap.add_argument("--comp", required=True, help="Composition id")
    ap.add_argument("--entry", default=None, help="Entry file (default src/index.ts)")
    ap.add_argument("--frames", default=None, help="Comma list of frames for stills (default: 5,45,88)")
    ap.add_argument("--audio", type=Path, default=None, help="audio_master.wav for final mux")
    ap.add_argument("--out", type=Path, default=None, help="Output mp4 (final) or dir/png base (stills)")
    ap.add_argument("--scale", type=float, default=0.5, help="Draft scale (default 0.5)")
    args = ap.parse_args()

    entry = args.entry or str(VIDEO_DIR / "src" / "index.ts")

    if args.mode == "debug":
        # Per-prop turntable / debug-camera checks: debugView arrives ONLY via
        # input props here (never hardcoded in the composition). Remotion
        # 4.0.545 CLI flag is --props; a JSON file path is used (robust on
        # Windows vs inline quote escaping).
        out_dir = args.out or (Path(r"D:\ai-cache\tmp") / "reel_debug")
        out_dir.mkdir(parents=True, exist_ok=True)
        frames = [int(x) for x in (args.frames or "150").split(",") if x.strip()]
        views = ["full", "hero", "macro"]
        failed = 0
        props_dir = Path(r"D:\ai-cache\tmp\reel_props")
        props_dir.mkdir(parents=True, exist_ok=True)
        for f in frames:
            for view in views:
                props_file = props_dir / f"debug_{view}.json"
                props_file.write_text(json.dumps({"debugView": view}), encoding="utf-8")
                png = out_dir / f"f{f:04d}_{view}.png"
                rc = run(["npx", "remotion", "still", entry, args.comp, str(png),
                          f"--frame={f}", f"--props={props_file}", *GL_ARGS])
                if rc != 0:
                    failed += 1
        print(json.dumps({"mode": "debug", "comp": args.comp, "frames": frames,
                          "views": views, "out_dir": str(out_dir), "failed": failed}))
        sys.exit(1 if failed else 0)

    if args.mode == "prop-check":
        # 4-angle turntable contact sheet (prop_turntable.jpg): same frame,
        # debugView=full with turntableYaw 0/90/180/270 via --props files.
        out_dir = (args.out or (Path(r"D:\ai-cache\tmp") / "prop_turntable")).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        frame = int((args.frames or "150").split(",")[0])
        yaws = [0, 90, 180, 270]
        props_dir = Path(r"D:\ai-cache\tmp\reel_props")
        props_dir.mkdir(parents=True, exist_ok=True)
        failed = 0
        pngs = []
        for yaw in yaws:
            props_file = props_dir / f"turntable_{yaw}.json"
            props_file.write_text(json.dumps({"debugView": "full", "turntableYaw": yaw}), encoding="utf-8")
            png = out_dir / f"yaw{yaw:03d}.png"
            pngs.append(png)
            rc = run(["npx", "remotion", "still", entry, args.comp, str(png),
                      f"--frame={frame}", f"--props={props_file}", *GL_ARGS])
            if rc != 0:
                failed += 1
        sheet_path = out_dir / "prop_turntable.jpg"
        if not failed:
            try:
                from PIL import Image, ImageDraw
                tiles = []
                for yaw, png in zip(yaws, pngs):
                    im = Image.open(png).convert("RGB").resize((360, 640))
                    d = ImageDraw.Draw(im)
                    d.rectangle([0, 0, 360, 28], fill=(10, 12, 16))
                    d.text((10, 7), f"yaw {yaw}deg · f{frame}", fill=(255, 255, 255))
                    tiles.append(im)
                sheet = Image.new("RGB", (360 * 4, 640), (15, 17, 21))
                for i, t in enumerate(tiles):
                    sheet.paste(t, (i * 360, 0))
                sheet.save(sheet_path, quality=88)
            except Exception as e:
                print(f"prop-check sheet tiling failed: {e}", flush=True)
                failed += 1
        glbs = []
        scan_dir = args.props_dir
        if scan_dir and scan_dir.exists():
            glbs = [p.name for p in sorted(scan_dir.glob("*.glb"))]
        print(json.dumps({"mode": "prop-check", "comp": args.comp, "frame": frame,
                          "yaws": yaws, "out_dir": str(out_dir),
                          "sheet": str(sheet_path) if not failed else None,
                          "glb_files_found": glbs, "failed": failed}))
        sys.exit(1 if failed else 0)

    if args.mode == "stills":
        # Actual animated timeline beat frames (Studio + Data stages).
        # NO --input-props is ever passed: debugView stays OFF in stills.
        out_dir = args.out or (Path(r"D:\ai-cache\tmp") / "reel_stills")
        out_dir.mkdir(parents=True, exist_ok=True)
        frames = [int(x) for x in (args.frames or "5,45,88").split(",") if x.strip()]
        failed = 0
        for f in frames:
            png = out_dir / f"f{f:04d}.png"
            rc = run(["npx", "remotion", "still", entry, args.comp, str(png),
                      f"--frame={f}", *GL_ARGS])
            if rc != 0:
                failed += 1
        print(json.dumps({"mode": "stills", "comp": args.comp, "frames": frames,
                          "out_dir": str(out_dir), "failed": failed}))
        sys.exit(1 if failed else 0)

    if args.mode == "draft":
        # Muted draft render + bit-clean mux of audio_master.wav (v2.3b
        # audit-on-draft loop: full motion + audio sync in one file).
        out = (args.out or (Path(r"D:\ai-cache\tmp") / f"{args.comp}_draft.mp4")).resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        video_only = Path(r"D:\ai-cache\tmp") / f"{args.comp}_draft_video.mp4"
        rc = run(["npx", "remotion", "render", entry, args.comp, str(video_only),
                  "--muted", "--codec=h264", "--image-format=jpeg",
                  f"--scale={args.scale}", *GL_ARGS])
        if rc != 0:
            print(json.dumps({"mode": "draft", "comp": args.comp, "out": str(out), "exit": rc}))
            sys.exit(rc)
        if args.audio:
            mux = ["ffmpeg", "-y", "-v", "error",
                   "-i", str(video_only), "-i", str(args.audio.resolve()),
                   "-map", "0:v:0", "-map", "1:a:0",
                   "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                   "-movflags", "+faststart", str(out)]
            print("+", " ".join(mux), flush=True)
            rc = subprocess.run(mux).returncode
        else:
            import shutil
            shutil.copyfile(video_only, out)
        print(json.dumps({"mode": "draft", "comp": args.comp, "out": str(out),
                          "audio": str(args.audio) if args.audio else None, "exit": rc}))
        sys.exit(rc)

    # final
    out = args.out or (VIDEO_DIR / "out" / f"{args.comp}.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    video_only = Path(r"D:\ai-cache\tmp") / f"{args.comp}_video_only.mp4"
    rc = run(["npx", "remotion", "render", entry, args.comp, str(video_only),
              "--muted", "--codec=h264", "--image-format=jpeg", *GL_ARGS])
    if rc != 0:
        sys.exit(rc)
    if args.audio:
        mux = ["ffmpeg", "-y", "-v", "error",
               "-i", str(video_only), "-i", str(args.audio),
               "-map", "0:v:0", "-map", "1:a:0",
               "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
               "-movflags", "+faststart", str(out)]
        print("+", " ".join(mux), flush=True)
        rc = subprocess.run(mux).returncode
    else:
        rc = run(["powershell", "-NoProfile", "-Command",
                  f"Copy-Item -Force '{video_only}' '{out}'"])
    print(json.dumps({"mode": "final", "comp": args.comp, "out": str(out), "exit": rc}))
    sys.exit(rc)


if __name__ == "__main__":
    main()
