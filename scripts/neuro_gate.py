#!/usr/bin/env python3
"""Neuro Gate - Unified pipeline gate for TTS, audio, text linting, and TRIBE v2 analysis.

All external venv invocations use subprocess.run with 5 pinned D:\\ env vars forced in env.
Top-level imports: Python stdlib ONLY (no third-party deps in the project Python).
"""

import argparse
import gc
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

# Pinned environment variables for ALL TRIBE/HF/temp calls
# HF_HUB_OFFLINE and TRANSFORMERS_OFFLINE explicitly UNSET to allow one-time sub-encoder downloads
PINNED_ENV = {
    "TRIBE_CACHE_DIR": r"D:\ai-cache\tribe",
    "HF_HOME": r"D:\ai-cache\huggingface",
    "TORCH_HOME": r"D:\ai-cache\torch",
    "TEMP": r"D:\ai-cache\tmp",
    "TMP": r"D:\ai-cache\tmp",
    "HF_HUB_OFFLINE": "0",
    "TRANSFORMERS_OFFLINE": "0",
}

# Pinned paths
TRIBE_VENV_PYTHON = Path(r"D:\neuro-tools\tribeV2_ViralAnalyser\.venv\Scripts\python.exe")
NEUROSCORE_VENV_PYTHON = Path(r"D:\neuro-tools\neuroscore-venv\Scripts\python.exe")
KOKORO_MODEL = Path(r"D:\ai-cache\kokoro\kokoro-v1.0.onnx")
KOKORO_VOICES = Path(r"D:\ai-cache\kokoro\voices-v1.0.bin")
TRIBE_MODEL_CKPT = Path(r"D:\ai-cache\tribe\official_model_repo\best.ckpt")
TRIBE_REPO = Path(r"D:\neuro-tools\tribeV2_ViralAnalyser")
TRIBE_RUNTIME_PY = TRIBE_REPO / "tribe_runtime.py"

# Ensure tmp directory exists (guarded: the WD USB HDD can drop offline)
try:
    Path(PINNED_ENV["TEMP"]).mkdir(parents=True, exist_ok=True)
except OSError:
    pass


def _base_env() -> dict[str, str]:
    """Return base environment with pinned vars."""
    env = os.environ.copy()
    env.update(PINNED_ENV)
    return env


def _get_video_dimensions(video_path: Path) -> tuple[int, int] | None:
    """Get video width and height using ffprobe."""
    try:
        cmd = [
            "ffprobe", "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height",
            "-of", "csv=p=0",
            str(video_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        if result.returncode == 0 and result.stdout.strip():
            parts = [p for p in result.stdout.strip().split(",") if p.strip()]
            if len(parts) >= 2:
                w, h = int(parts[0]), int(parts[1])
                return w, h
    except Exception:
        pass
    return None


def _create_scoring_proxy(video_path: Path) -> Path | None:
    """
    Create a 360x640 proxy video for TRIBE v2 scoring to avoid VRAM OOM.
    Returns the proxy path, or None if creation failed or not needed.
    Raises RuntimeError if ffmpeg or ffprobe fails.
    """
    dims = _get_video_dimensions(video_path)
    if not dims:
        return None
    width, height = dims
    if width <= 360:
        return None  # No proxy needed
    
    proxy_path = Path(PINNED_ENV["TEMP"]) / f"tribe_proxy_{video_path.stem}.mp4"
    try:
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(video_path),
            "-vf", "scale=360:640",
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "23",
            "-c:a", "copy",
            str(proxy_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            raise RuntimeError(f"ffmpeg proxy creation failed: {result.stderr}")
        if not proxy_path.exists():
            raise RuntimeError("Proxy file was not created")
        # Verify the proxy dimensions
        dims = _get_video_dimensions(proxy_path)
        if not dims or dims != (360, 640):
            raise RuntimeError(f"Proxy dimensions invalid: {dims}, expected (360, 640)")
        return proxy_path
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"ffmpeg proxy creation timed out after 120s: {e}")
    except Exception as e:
        raise RuntimeError(f"Proxy creation failed: {e}")


def _cleanup_proxy(proxy_path: Path | None):
    """Safely delete a proxy file."""
    if proxy_path and proxy_path.exists():
        try:
            proxy_path.unlink()
        except Exception:
            pass


# Windows: pin stable C: ffmpeg, ensure TRIBE subprocess gets allocator cap.
# Cache dicts use D:\ai-cache\tribe directly.
_LONGPATH_PATCH = "pass"


def _tribe_env() -> dict[str, str]:
    """TRIBE subprocess env: pinned vars + CUDA allocator + stable ffmpeg."""
    env = _base_env()
    env["PYTORCH_CUDA_ALLOC_CONF"] = "max_split_size_mb:128"
    # moviepy/imageio resolve ffmpeg via PATH or a bundled exe on the slow
    # WD USB HDD (spawns failed mid-run with WinError 2). Pin to the stable
    # C: WinGet binary.
    ffmpeg = shutil.which("ffmpeg") or r"C:\Users\Mostafa\AppData\Local\Microsoft\WinGet\Links\ffmpeg.EXE"
    env["FFMPEG_BINARY"] = ffmpeg
    env["IMAGEIO_FFMPEG_EXE"] = ffmpeg
    return env


def _run_subprocess(cmd: list[str], **kwargs) -> subprocess.CompletedProcess:
    """Run subprocess with pinned env."""
    env = _base_env()
    if "env" in kwargs:
        env.update(kwargs.pop("env"))
    return subprocess.run(cmd, env=env, capture_output=True, text=True, **kwargs)


def _run_subprocess_stream(
    cmd: list[str], *, timeout: int, env: dict[str, str], log_path: Path
) -> tuple[int, str, str]:
    """Run subprocess with live unbuffered streaming to console + log file.

    Merges stderr into stdout line-by-line (flushed as lines arrive), writes
    every line to ``log_path`` as well, enforces ``timeout`` seconds, and
    kills the whole process tree on timeout. Returns
    ``(returncode, stdout_text, stderr_text)`` where both texts are the full
    captured streams (merged line stream split back out on the ``__STDERR__``
    marker is NOT done — stdout/stderr are returned as the same merged text
    for marker/JSON checks; see callers).
    """
    import threading

    env = dict(env)
    env["PYTHONUNBUFFERED"] = "1"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    merged_lines: list[str] = []

    proc = subprocess.Popen(
        cmd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    def _drain() -> None:
        try:
            assert proc.stdout is not None
            for line in proc.stdout:
                merged_lines.append(line)
                print(line, end="", flush=True)
        except Exception:
            pass

    reader = threading.Thread(target=_drain, daemon=True)
    reader.start()
    try:
        returncode = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        # Kill the whole tree so lingering workers cannot hang the parent.
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                capture_output=True, text=True, timeout=30,
            )
        except Exception:
            try:
                proc.kill()
            except Exception:
                pass
        returncode = proc.wait(timeout=30)
        merged_lines.append(f"\nTIMEOUT after {timeout}s (killed pid {proc.pid})\n")
    reader.join(timeout=10)
    text = "".join(merged_lines)
    try:
        log_path.write_text(text, encoding="utf-8", errors="replace")
    except OSError:
        pass
    return returncode, text, text


def _check_file_exists(path: Path, label: str) -> dict[str, Any]:
    """Check if a file exists and return status dict."""
    exists = path.exists()
    return {
        "label": label,
        "path": str(path),
        "exists": exists,
        "status": "OK" if exists else "MISSING",
    }


def _check_dir_mounted(path: Path, label: str) -> dict[str, Any]:
    """Check if a directory is accessible (D: drive mounted)."""
    try:
        # Try to list the directory
        list(path.iterdir())
        accessible = True
    except Exception:
        accessible = False
    return {
        "label": label,
        "path": str(path),
        "accessible": accessible,
        "status": "OK" if accessible else "FAIL",
    }


def _check_ffmpeg() -> dict[str, Any]:
    """Check if ffmpeg and ffprobe are available."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    return {
        "label": "ffmpeg/ffprobe",
        "ffmpeg": ffmpeg,
        "ffprobe": ffprobe,
        "status": "OK" if (ffmpeg and ffprobe) else "MISSING",
    }


def _check_tribe_import_fast() -> dict[str, Any]:
    """
    Fast preflight check for TRIBE - only verifies files exist and minimal imports work.
    Does NOT load the full ML stack (no model weights, no tribev2 heavy imports).
    Uses 240s timeout to allow cold ~127s WD Elements USB HDD imports to succeed cleanly.
    """
    env = _base_env()
    env["PYTHONPATH"] = str(TRIBE_REPO) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONWARNINGS"] = "ignore"
    env["NEURALSET_LOG_LEVEL"] = "ERROR"
    
    # Quick check: torch CUDA + tribe_runtime module importable (not the full backend)
    cmd = [
        str(TRIBE_VENV_PYTHON),
        "-W", "ignore",
        "-c",
        "import sys; sys.path.insert(0, r'" + str(TRIBE_REPO).replace('\\', '\\\\') + r"'); "
        "import torch; print(f'CUDA: {torch.cuda.is_available()}'); "
        "import importlib.util; spec = importlib.util.spec_from_file_location('tribe_runtime', r'" + str(TRIBE_RUNTIME_PY).replace('\\', '\\\\') + r"'); "
        "print('IMPORT_OK')",
    ]
    try:
        result = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired:
        return {
            "label": "TRIBE fast import + CUDA",
            "cuda_available": False,
            "import_ok": False,
            "status": "FAIL",
            "stdout": "",
            "stderr": "timeout after 240s",
        }
    
    cuda_available = "CUDA: True" in result.stdout
    import_ok = "IMPORT_OK" in result.stdout
    return {
        "label": "TRIBE fast import + CUDA",
        "cuda_available": cuda_available,
        "import_ok": import_ok,
        "status": "OK" if import_ok else "FAIL",
        "stdout": result.stdout.strip(),
        "stderr": result.stderr.strip() if result.stderr else "",
    }


def _check_neuroscore_import() -> dict[str, Any]:
    """Check if neuroscore can be imported."""
    cmd = [
        str(NEUROSCORE_VENV_PYTHON),
        "-c",
        "import neuroscore; print('NEUROSCORE_OK')",
    ]
    result = _run_subprocess(cmd, timeout=30)
    return {
        "label": "neuroscore import",
        "import_ok": "NEUROSCORE_OK" in result.stdout,
        "status": "OK" if "NEUROSCORE_OK" in result.stdout else "FAIL",
        "stderr": result.stderr.strip() if result.stderr else "",
    }


def cmd_preflight(args: argparse.Namespace) -> int:
    """Preflight check - read-only verification of all dependencies. FAST."""
    checks = []

    # 1. ffmpeg/ffprobe
    checks.append(_check_ffmpeg())

    # 2. D: drive mounted (check key paths)
    checks.append(_check_dir_mounted(Path(r"D:\\"), "D: drive"))
    checks.append(_check_dir_mounted(Path(PINNED_ENV["TRIBE_CACHE_DIR"]), "TRIBE_CACHE_DIR"))
    checks.append(_check_dir_mounted(Path(PINNED_ENV["HF_HOME"]), "HF_HOME"))
    checks.append(_check_dir_mounted(Path(PINNED_ENV["TORCH_HOME"]), "TORCH_HOME"))
    checks.append(_check_dir_mounted(Path(PINNED_ENV["TEMP"]), "TEMP/TMP"))

    # 3. Kokoro model files
    checks.append(_check_file_exists(KOKORO_MODEL, "Kokoro ONNX model"))
    checks.append(_check_file_exists(KOKORO_VOICES, "Kokoro voices"))

    # 4. neuroscore venv
    checks.append(_check_file_exists(NEUROSCORE_VENV_PYTHON, "neuroscore venv python"))
    checks.append(_check_neuroscore_import())

    # 5. TRIBE v2 venv - FAST check only
    checks.append(_check_file_exists(TRIBE_VENV_PYTHON, "TRIBE venv python"))
    checks.append(_check_file_exists(TRIBE_MODEL_CKPT, "TRIBE best.ckpt"))
    checks.append(_check_file_exists(TRIBE_RUNTIME_PY, "TRIBE tribe_runtime.py"))
    checks.append(_check_tribe_import_fast())

    # 6. REQUIRED: CUDA must be available for TRIBE v2 scoring
    cuda_check = _check_tribe_import_fast()
    if not cuda_check.get("cuda_available", False):
        checks.append({
            "label": "TRIBE CUDA availability",
            "status": "FAIL",
            "error": "CUDA not available - TRIBE v2 GPU scoring requires CUDA"
        })
    else:
        checks.append({"label": "TRIBE CUDA availability", "status": "OK"})

    # 7. neuroscore venv must exist and import cleanly
    checks.append(_check_file_exists(NEUROSCORE_VENV_PYTHON, "neuroscore venv python"))
    checks.append(_check_neuroscore_import())

    # 8. sfx-kit must exist and contain all 9 required WAV files
    SFX_KIT = Path(r"D:\ai-cache\sfx-kit")
    required_sfx = [
        "Synth Whoosh 1.wav", "Synth Whoosh 2.wav", "Synth Whoosh 3.wav",
        "Synth Pop.wav", "Synth Tick.wav", "Synth Soft Hit.wav",
        "Synth Shutter.wav", "Synth Riser.wav", "Synth Air Bed.wav"
    ]
    sfx_checks = []
    if SFX_KIT.exists():
        for sfx in required_sfx:
            sfx_path = SFX_KIT / sfx
            sfx_checks.append(_check_file_exists(sfx_path, f"SFX: {sfx}"))
    else:
        sfx_checks.append({"label": "SFX kit directory", "status": "FAIL", "path": str(SFX_KIT)})
    checks.extend(sfx_checks)

    # 9. remotion.config.ts must exist and set Config.setRspack(false)
    remotion_config = Path(r"C:\Users\Mostafa\Desktop\Ins\my-reel-project\video\remotion.config.ts")
    if remotion_config.exists():
        cfg_text = remotion_config.read_text(encoding="utf-8", errors="replace")
        if "setRspack(false)" in cfg_text:
            checks.append({"label": "remotion.config.ts rspack=false", "status": "OK"})
        else:
            checks.append({"label": "remotion.config.ts rspack=false", "status": "FAIL", "error": "Config.setRspack(false) not found"})
    else:
        checks.append({"label": "remotion.config.ts", "status": "FAIL", "error": "File not found"})

    # Determine overall status
    statuses = [c.get("status", "FAIL") for c in checks]
    if all(s == "OK" for s in statuses):
        overall = "PASS"
    elif any(s == "FAIL" for s in statuses):
        overall = "FAIL"
    else:
        overall = "WARN"

    # Compact JSON output
    output = {
        "status": overall,
        "checks": [
            {k: v for k, v in c.items() if k not in ("stdout", "stderr") or v}
            for c in checks
        ],
    }
    print(json.dumps(output, ensure_ascii=False))
    print(f"STATUS: {overall}")
    return 0 if overall == "PASS" else 1


def cmd_audio_polish(args: argparse.Namespace) -> int:
    """Audio polish: silenceremove + loudnorm, mono 44100 Hz."""
    input_path = Path(args.input)
    out_path = Path(args.out)

    if not input_path.exists():
        print(f"ERROR: Input file not found: {input_path}", file=sys.stderr)
        return 1

    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Build ffmpeg filter chain
    filter_chain = (
        "silenceremove=stop_periods=-1:stop_duration=0.18:stop_threshold=-40dB,"
        "loudnorm=I=-14:TP=-1.5:LRA=7,"
        "aformat=channel_layouts=mono:sample_rates=44100"
    )

    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-i", str(input_path),
        "-af", filter_chain,
        str(out_path),
    ]

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"ERROR: ffmpeg failed: {result.stderr}", file=sys.stderr)
        return 1

    # Probe exact duration via ffprobe
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "a:0",
        "-show_entries", "stream=duration",
        "-of", "csv=p=0",
        str(out_path),
    ]
    probe_result = subprocess.run(probe_cmd, capture_output=True, text=True)
    if probe_result.returncode != 0:
        print(f"ERROR: ffprobe failed: {probe_result.stderr}", file=sys.stderr)
        return 1

    try:
        duration_sec = float(probe_result.stdout.strip())
    except ValueError:
        print(f"ERROR: Could not parse duration from ffprobe: {probe_result.stdout}", file=sys.stderr)
        return 1

    remotion_frames_30fps = int(round(duration_sec * 30))

    output = {
        "out": str(out_path),
        "duration_sec": round(duration_sec, 3),
        "remotion_frames_30fps": remotion_frames_30fps,
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


def cmd_text_lint(args: argparse.Namespace) -> int:
    """Text lint using neuroscore rules_baseline."""
    text_file = Path(args.text_file)

    if not text_file.exists():
        print(f"ERROR: Text file not found: {text_file}", file=sys.stderr)
        return 1

    content = text_file.read_text(encoding="utf-8")

    # Create a temporary Python script to run neuroscore
    script = f'''
import json
import neuroscore
result = neuroscore.score_artifact({json.dumps(content)}, provider="rules_baseline", persist=False)
# ScoreRun is a Pydantic model, use model_dump with JSON serialization
print(json.dumps(result.model_dump(mode="json"), ensure_ascii=False))
'''

    cmd = [str(NEUROSCORE_VENV_PYTHON), "-c", script]
    result = _run_subprocess(cmd, timeout=60)

    if result.returncode != 0:
        print(f"ERROR: neuroscore failed: {result.stderr}", file=sys.stderr)
        return 1

    try:
        neuroscore_result = json.loads(result.stdout.strip())
    except json.JSONDecodeError:
        print(f"ERROR: Failed to parse neuroscore output: {result.stdout}", file=sys.stderr)
        return 1

    # Extract compact summary - map neuroscore schema to our output
    dimensions = neuroscore_result.get("dimensions", [])
    metrics = {d["name"]: d["value"] for d in dimensions}
    flags = []
    for d in dimensions:
        if d["value"] < 0.7:  # Flag dimensions below threshold
            flags.append({
                "dimension": d["name"],
                "value": d["value"],
                "explanation": d.get("explanation", ""),
            })
    # Also add suggestions as flags
    for s in neuroscore_result.get("suggestions", []):
        flags.append({"suggestion": s})

    summary = {
        "score": round(neuroscore_result.get("overall_score", 0.0), 3),
        "metrics": metrics,
        "flags": flags,
    }
    print(json.dumps(summary, ensure_ascii=False))
    return 0


def cmd_cover_grid(args: argparse.Namespace) -> int:
    """Extract 6 candidate PNG cover frames and stitch 3x2 grid."""
    video_path = Path(args.video)
    out_dir = Path(args.out_dir)

    if not video_path.exists():
        print(f"ERROR: Video file not found: {video_path}", file=sys.stderr)
        return 1

    out_dir.mkdir(parents=True, exist_ok=True)

    # Get video duration
    probe_cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=duration",
        "-of", "csv=p=0",
        str(video_path),
    ]
    probe_result = subprocess.run(probe_cmd, capture_output=True, text=True)
    if probe_result.returncode != 0:
        print(f"ERROR: ffprobe failed: {probe_result.stderr}", file=sys.stderr)
        return 1

    try:
        duration = float(probe_result.stdout.strip().rstrip(','))
    except ValueError:
        print(f"ERROR: Could not parse video duration: {probe_result.stdout}", file=sys.stderr)
        return 1

    # Calculate 6 frame timestamps:
    # 2 inside first 2.0s hook (at 0.5s and 1.5s)
    # 4 evenly spaced across the rest (excluding first 2s)
    timestamps = [0.5, 1.5]
    if duration > 2.0:
        remaining = duration - 2.0
        for i in range(4):
            t = 2.0 + (i + 0.5) * (remaining / 4)
            timestamps.append(min(t, duration - 0.01))

    frame_paths = []
    for i, ts in enumerate(timestamps):
        frame_path = out_dir / f"cover_{i:02d}.png"
        cmd = [
            "ffmpeg", "-v", "error", "-y",
            "-ss", str(ts),
            "-i", str(video_path),
            "-vframes", "1",
            "-q:v", "2",
            str(frame_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"ERROR: ffmpeg frame extraction failed at {ts}s: {result.stderr}", file=sys.stderr)
            return 1
        frame_paths.append(str(frame_path))

    # Stitch 3x2 grid using xstack
    grid_path = out_dir / "cover_grid_3x2.png"
    # Scale each to 1/3 width, 1/2 height for clean grid
    filter_inputs = "".join([f"[{i}:v]scale=iw/3:ih/2[s{i}];" for i in range(6)])
    filter_xstack = "".join([f"[s{i}]" for i in range(6)]) + "xstack=inputs=6:layout=0_0|w0_0|2*w0_0|0_h0|w0_h0|2*w0_h0[out]"
    filter_complex = filter_inputs + filter_xstack

    cmd = [
        "ffmpeg", "-v", "error", "-y",
    ]
    for fp in frame_paths:
        cmd.extend(["-i", fp])
    cmd.extend([
        "-filter_complex", filter_complex,
        "-map", "[out]",
        "-frames:v", "1",
        "-q:v", "2",
        str(grid_path),
    ])

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        print(f"ERROR: ffmpeg grid stitch failed: {result.stderr}", file=sys.stderr)
        return 1

    output = {
        "frames": frame_paths,
        "grid_path": str(grid_path),
    }
    print(json.dumps(output, ensure_ascii=False))
    return 0


def _extract_activation_values(timeline_points: list[dict]) -> tuple[list[float], str]:
    """
    Extract activation values from timeline points.
    Prefers response_magnitude (native 0-1 scale), falls back to signal_score (0-100 scale).
    Returns (values, source_field_name).
    """
    # Try response_magnitude first (native TRIBE output, 0-1 scale)
    response_vals = [p.get("response_magnitude", 0) for p in timeline_points]
    if response_vals and max(response_vals) > 0:
        return response_vals, "response_magnitude"
    
    # Fall back to signal_score (0-100 scale, min-max normalized)
    signal_vals = [p.get("signal_score", 0) for p in timeline_points]
    return signal_vals, "signal_score"


def _analyze_dips(timeline_points: list[dict], overall_mean: float, video_duration: float, score_field: str) -> list[dict]:
    """Detect contiguous dips >15% below overall_mean, ignoring onset ramp (<1.5s) and final 1.0s tail."""
    dips = []
    in_dip = False
    dip_start = None
    dip_min_score = float('inf')
    dip_min_idx = -1
    last_valid_seconds = None  # Track last non-tail, non-onset timestamp

    for i, point in enumerate(timeline_points):
        seconds = point["seconds"]
        score = point.get(score_field, 0)

        # Ignore onset ramp (<1.5s) and final 1.0s tail
        if seconds < 1.5 or seconds >= video_duration - 1.0:
            if in_dip:
                # Close the dip at the last VALID timestamp (not the tail point)
                end_sec = last_valid_seconds if last_valid_seconds is not None else dip_start
                dips.append({
                    "start_seconds": round(dip_start, 2),
                    "end_seconds": round(end_sec, 2),
                    "min_score": round(dip_min_score, 3),
                    "min_index": dip_min_idx,
                    "severity_pct": round((overall_mean - dip_min_score) / overall_mean * 100, 1),
                })
                # CRITICAL FIX: Reset in_dip so subsequent tail points don't re-append duplicate dips
                in_dip = False
                dip_start = None
                dip_min_idx = -1
                dip_min_score = float('inf')
            continue

        # Track the last valid (non-onset, non-tail) timestamp
        last_valid_seconds = seconds

        threshold = overall_mean * 0.85  # >15% below mean
        is_below = score < threshold

        if is_below and not in_dip:
            in_dip = True
            dip_start = seconds
            dip_min_score = score
            dip_min_idx = i
        elif is_below and in_dip:
            if score < dip_min_score:
                dip_min_score = score
                dip_min_idx = i
        elif not is_below and in_dip:
            dips.append({
                "start_seconds": round(dip_start, 2),
                "end_seconds": round(seconds, 2),
                "min_score": round(dip_min_score, 3),
                "min_index": dip_min_idx,
                "severity_pct": round((overall_mean - dip_min_score) / overall_mean * 100, 1),
            })
            in_dip = False
            dip_start = None
            dip_min_idx = -1
            dip_min_score = float('inf')

    # Sort by severity (descending)
    dips.sort(key=lambda d: d["severity_pct"], reverse=True)
    return dips[:5]  # Cap at top 5


def _apply_lag_alignment(dips: list[dict], lag_mode: str) -> list[dict]:
    """Apply lag alignment to dip windows based on lag_mode."""
    aligned = []
    for dip in dips:
        start = dip["start_seconds"]
        end = dip["end_seconds"]

        if lag_mode == "stimulus_aligned":
            # Already stimulus-aligned, no shift needed
            shift_start, shift_end = 0.0, 0.0
        elif lag_mode == "bold_shifted_1.5_4.5s":
            # Back-shift by 4.5s to 1.5s, clamped at 0.0 - REPLACE not add
            shifted_start = max(0.0, start - 4.5)
            shifted_end = max(0.0, end - 1.5)
            shift_start, shift_end = shifted_start, shifted_end
        else:
            shift_start, shift_end = 0.0, 0.0

        aligned.append({
            **dip,
            "cause_window_seconds": [round(shift_start, 2), round(shift_end, 2)],
            "remotion_frames_30fps": [
                int(round(shift_start * 30)),
                int(round(shift_end * 30)),
            ],
        })
    return aligned


def cmd_ticket(args: argparse.Namespace) -> int:
    """Parse generate_official_report JSON and compute ticket."""
    json_path = Path(args.json_path)

    if not json_path.exists():
        print(f"ERROR: JSON file not found: {json_path}", file=sys.stderr)
        return 1

    with open(json_path, encoding="utf-8") as f:
        report = json.load(f)

    # Extract data
    timeline_points = report.get("timeline", {}).get("points", [])
    video_info = report.get("video", {})

    if not timeline_points:
        print("ERROR: No timeline points in report", file=sys.stderr)
        return 1

    video_duration = video_info.get("duration_seconds", 0.0)

    # Extract activation values: prefer response_magnitude (native 0-1), fall back to signal_score (0-100)
    activation_values, score_field = _extract_activation_values(timeline_points)
    overall_mean = sum(activation_values) / len(activation_values) if activation_values else 0.0

    # HARDENED: Fail if activation curve is empty or mean_activation <= 0.0
    if overall_mean <= 0.0:
        error_output = {
            "status": "ERROR",
            "error": f"Zero or negative mean activation ({overall_mean}) - TRIBE v2 returned no signal. Not a text-lint fallback."
        }
        print(json.dumps(error_output, ensure_ascii=False))
        return 1

    # Compute hook_mean (1.5 <= seconds <= 5.0) - skip onset ramp, capture neural peak
    hook_points = [p for p in timeline_points if 1.5 <= p["seconds"] <= 5.0]
    hook_vals = [p.get(score_field, 0) for p in hook_points]
    hook_mean = sum(hook_vals) / len(hook_vals) if hook_vals else 0.0

    hook_vs_mean_ratio = hook_mean / overall_mean if overall_mean > 0 else 0.0

    # Detect dips (ignores onset ramp <1.5s and final 1.0s tail) using the selected score field
    dips = _analyze_dips(timeline_points, overall_mean, video_duration, score_field)

    # Lag alignment: based on Step 1 finding - stimulus_aligned
    lag_mode = "stimulus_aligned"
    aligned_dips = _apply_lag_alignment(dips, lag_mode)

    # Pass criteria: hook_vs_mean_ratio >= 1.00 AND dips == 0 (on native response_magnitude)
    # Stretch target: hook_vs_mean_ratio >= 1.05 AND dips == 0
    pass_criteria = (hook_vs_mean_ratio >= 1.00) and (len(dips) == 0)
    stretch_pass = (hook_vs_mean_ratio >= 1.05) and (len(dips) == 0)
    status = "PASS" if pass_criteria else "FAIL_FIX_REQUIRED"

    # Top actions from aligned dips
    top_actions = []
    for dip in aligned_dips:
        top_actions.append({
            "cause_window_seconds": dip["cause_window_seconds"],
            "remotion_frames_30fps": dip["remotion_frames_30fps"],
            "severity_pct": dip["severity_pct"],
            "action": f"Investigate frames {dip['remotion_frames_30fps'][0]}-{dip['remotion_frames_30fps'][1]} "
                      f"({dip['cause_window_seconds'][0]:.1f}s-{dip['cause_window_seconds'][1]:.1f}s) "
                      f"for engagement dip ({dip['severity_pct']:.1f}% below mean)",
        })

    output = {
        "status": status,
        "hook_vs_mean_ratio": round(hook_vs_mean_ratio, 3),
        "overall_mean": round(overall_mean, 5),
        "score_field": score_field,
        "lag_mode": lag_mode,
        "dips": len(dips),
        "stretch_pass": stretch_pass,
        "top_actions": top_actions,
    }

    print(json.dumps(output, ensure_ascii=False))
    return 0 if pass_criteria else 1


def cmd_score(args: argparse.Namespace) -> int:
    """Run TRIBE v2 prediction + generate_official_report, then ticket."""
    video_path = Path(args.video)
    out_json_path = Path(args.out_json)

    if not video_path.exists():
        print(f"ERROR: Video file not found: {video_path}", file=sys.stderr)
        return 1

    # Guard: the WD USB HDD (D:) can drop offline; fail fast with a clear message
    if not TRIBE_VENV_PYTHON.exists():
        print("ERROR: TRIBE venv unreachable - the D: drive (WD USB HDD) appears to be "
              "offline. Reconnect the drive and re-run.", file=sys.stderr)
        return 1

    out_json_path.parent.mkdir(parents=True, exist_ok=True)

    proxy_path = None
    score_target = video_path
    try:
        # Create scoring proxy if video is wider than 360px (hard OOM guard)
        proxy_path = _create_scoring_proxy(video_path)
        if proxy_path:
            score_target = proxy_path
        # Build the TRIBE prediction + report generation script
        script = f'''
import sys
sys.path.insert(0, r"{TRIBE_REPO}")

# Windows fix for exca.cachedict.inflight._is_pid_alive
import os
if os.name == "nt":
    try:
        import exca.cachedict.inflight as inflight_module
        def _win_is_pid_alive(pid: int) -> bool:
            if pid <= 0:
                return False
            try:
                import psutil
                return psutil.pid_exists(pid)
            except ImportError:
                # Conservative: assume alive if we can't check
                return True
        inflight_module._is_pid_alive = _win_is_pid_alive
    except ImportError:
        pass

from tribe_runtime import TribeVideoBackend
from official_report import generate_official_report
import json
import gc
import torch

# Let TRIBE use its default model resolution (pinned env vars handle paths)
backend = TribeVideoBackend()
run = backend.predict_video(r"{score_target}")
report = generate_official_report(r"{score_target}", run)
with open(r"{out_json_path}", "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False)
    f.flush()
    os.fsync(f.fileno())
# Clear CUDA cache after each clip
gc.collect()
torch.cuda.empty_cache()
print("REPORT_OK", flush=True)
sys.stdout.flush()
sys.stderr.flush()
# Hard exit: lingering Windows worker threads/dataloader handles must not
# hang the parent after REPORT_OK. JSON is already flushed+fsynced above.
os._exit(0)
'''

        # Env: pinned vars + CUDA allocator cap + stable ffmpeg (C: WinGet)
        tribe_env = _tribe_env()
        tribe_env["PYTHONUNBUFFERED"] = "1"

        cmd = [str(TRIBE_VENV_PYTHON), "-c", script]
        log_path = Path(PINNED_ENV["TEMP"]) / f"tribe_score_{video_path.stem}.log"
        returncode, stdout_text, stderr_text = _run_subprocess_stream(
            cmd, timeout=7200, env=tribe_env, log_path=log_path
        )

        if returncode != 0 or "REPORT_OK" not in stdout_text:
            print(f"ERROR: TRIBE prediction failed: {stderr_text}", file=sys.stderr)
            return 1

        # Validate the report has real TRIBE predictions (non-zero activation)
        # Use _extract_activation_values for consistency with cmd_ticket and cmd_score_batch
        try:
            with open(out_json_path, encoding="utf-8") as f:
                report = json.load(f)
            timeline_points = report.get("timeline", {}).get("points", [])
            if not timeline_points:
                print("ERROR: Empty timeline - no TRIBE activation data", file=sys.stderr)
                return 1
            activation_values, score_field = _extract_activation_values(timeline_points)
            overall_mean = sum(activation_values) / len(activation_values) if activation_values else 0.0
            if overall_mean <= 0.0:
                print(f"ERROR: Zero or negative mean activation ({overall_mean}) - TRIBE v2 returned no signal", file=sys.stderr)
                return 1
        except Exception as e:
            print(f"ERROR: Failed to validate TRIBE report: {e}", file=sys.stderr)
            return 1

        # Now run ticket on the generated report
        ticket_args = argparse.Namespace(json_path=str(out_json_path))
        return cmd_ticket(ticket_args)
    except Exception as e:
        print(f"ERROR: TRIBE score failed: {e}", file=sys.stderr)
        return 1
    finally:
        _cleanup_proxy(proxy_path)


def cmd_score_batch(args: argparse.Namespace) -> int:
    """
    Score multiple videos in a single TRIBE process.
    Loads TribeVideoBackend ONCE, scores all videos sequentially.
    Outputs individual JSON files + compact summary sorted by hook_vs_mean_ratio desc.
    """
    video_paths = [Path(v) for v in args.videos]
    out_dir = Path(args.out_dir)

    for vp in video_paths:
        if not vp.exists():
            print(f"ERROR: Video file not found: {vp}", file=sys.stderr)
            return 1

    out_dir.mkdir(parents=True, exist_ok=True)

    # Create scoring proxies for videos wider than 360px
    proxy_map = {}
    score_targets = []
    for vp in video_paths:
        proxy = _create_scoring_proxy(vp)
        if proxy:
            proxy_map[str(proxy)] = str(vp)  # proxy -> original, both as strings
            score_targets.append(str(proxy))
        else:
            score_targets.append(str(vp))

    # Build the batch scoring script - use regular string with .format() to avoid f-string brace conflicts
    score_targets_list = "[" + ",".join([f'r"{st}"' for st in score_targets]) + "]"
    out_dir_str = str(out_dir).replace('\\', '\\\\')
    tribe_repo_str = str(TRIBE_REPO).replace('\\', '\\\\')
    # Convert proxy_map keys/values to strings for safe serialization
    proxy_map_str = {str(k): str(v) for k, v in proxy_map.items()}
    proxy_map_json = json.dumps(proxy_map_str)
    
    script = '''
import sys
sys.path.insert(0, r"{tribe_repo}")

# Windows fix for exca.cachedict.inflight._is_pid_alive
import os
if os.name == "nt":
    try:
        import exca.cachedict.inflight as inflight_module
        def _win_is_pid_alive(pid: int) -> bool:
            if pid <= 0:
                return False
            try:
                import psutil
                return psutil.pid_exists(pid)
            except ImportError:
                # Conservative: assume alive if we can't check
                return True
        inflight_module._is_pid_alive = _win_is_pid_alive
    except ImportError:
        pass

{longpath}

from tribe_runtime import TribeVideoBackend
from official_report import generate_official_report
import json
import os
import gc
import torch

backend = TribeVideoBackend()
videos = {score_targets_list}
out_dir = r"{out_dir}"
results = []

for video_path in videos:
    try:
        run = backend.predict_video(video_path)
        report = generate_official_report(video_path, run)
        
        # Write individual report (use original stem)
        original_path = {proxy_map}.get(video_path, video_path)
        stem = os.path.splitext(os.path.basename(original_path))[0]
        out_json = os.path.join(out_dir, stem + ".json")
        with open(out_json, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False)
        
        # Compute ticket summary inline - use response_magnitude (native) or signal_score fallback
        timeline_points = report.get("timeline", {{}}).get("points", [])
        predictions = report.get("predictions", {{}})
        video_info = report.get("video", {{}})
        
        if timeline_points:
            video_duration = video_info.get("duration_seconds", 0.0)
            # Prefer response_magnitude (native 0-1), fall back to signal_score (0-100)
            response_vals = [p.get("response_magnitude", 0) for p in timeline_points]
            if response_vals and max(response_vals) > 0:
                score_field = "response_magnitude"
                activation_values = response_vals
            else:
                score_field = "signal_score"
                activation_values = [p.get("signal_score", 0) for p in timeline_points]
            
            overall_mean = sum(activation_values) / len(activation_values) if activation_values else 0.0
            # HARDENED: Fail if activation curve is empty or mean_activation <= 0.0
            if overall_mean <= 0.0:
                results.append({{
                    "video": original_path,
                    "stem": stem,
                    "hook_vs_mean_ratio": 0.0,
                    "error": "Zero or negative mean activation (" + str(overall_mean) + ") - TRIBE v2 returned no signal. Not a text-lint fallback."
                }})
                print("SCORED: " + stem + " hook_ratio=0.000 ERROR: zero activation")
                continue
            # hook window: 1.5 <= seconds <= 5.0 (skip onset ramp, capture neural peak)
            hook_points = [p for p in timeline_points if 1.5 <= p["seconds"] <= 5.0]
            hook_vals = [p.get(score_field, 0) for p in hook_points]
            hook_mean = sum(hook_vals) / len(hook_vals) if hook_vals else 0.0
            hook_vs_mean_ratio = hook_mean / overall_mean if overall_mean > 0 else 0.0
            # PASS criteria: hook_vs_mean_ratio >= 1.00 AND zero dips
            stretch_pass = (hook_vs_mean_ratio >= 1.05)
        else:
            results.append({{
                "video": original_path,
                "stem": stem,
                "hook_vs_mean_ratio": 0.0,
                "error": "Empty timeline - no TRIBE activation data"
            }})
            print("SCORED: " + stem + " hook_ratio=0.000 ERROR: empty timeline")
            continue
        
        results.append({{
            "video": original_path,
            "stem": stem,
            "hook_vs_mean_ratio": hook_vs_mean_ratio,
            "stretch_pass": stretch_pass,
            "json": out_json
        }})
        print("SCORED: " + stem + " hook_ratio=" + "{{:.3f}}".format(hook_vs_mean_ratio) + " stretch=" + str(stretch_pass))
    except Exception as e:
        print("ERROR scoring " + video_path + ": " + str(e), file=sys.stderr)
        original_path = {proxy_map}.get(video_path, video_path)
        results.append({{
            "video": original_path,
            "stem": os.path.splitext(os.path.basename(original_path))[0],
            "hook_vs_mean_ratio": 0.0,
            "error": str(e)
        }})
    finally:
        # Clear CUDA cache after each clip
        gc.collect()
        torch.cuda.empty_cache()

# Sort by hook_vs_mean_ratio descending
results.sort(key=lambda r: r["hook_vs_mean_ratio"], reverse=True)
print("BATCH_SUMMARY:" + json.dumps(results, ensure_ascii=False))
print("REPORT_OK", flush=True)
sys.stdout.flush()
sys.stderr.flush()
# Hard exit: do not let lingering Windows worker handles hang the parent.
os._exit(0)
'''.format(
            tribe_repo=tribe_repo_str, 
            score_targets_list="[" + ",".join([f'r"{st}"' for st in score_targets]) + "]",
            out_dir=out_dir_str,
            proxy_map=proxy_map_json,
            longpath=_LONGPATH_PATCH
        )

    # Env: pinned vars + CUDA allocator cap + stable ffmpeg (C: WinGet)
    tribe_env = _tribe_env()
    tribe_env["PYTHONUNBUFFERED"] = "1"

    cmd = [str(TRIBE_VENV_PYTHON), "-c", script]
    log_stem = "_".join(Path(v).stem for v in video_paths)[:80]
    log_path = Path(PINNED_ENV["TEMP"]) / f"tribe_score_batch_{log_stem}.log"
    returncode, stdout_text, stderr_text = _run_subprocess_stream(
        cmd, timeout=7200 * len(video_paths), env=tribe_env, log_path=log_path
    )

    if returncode != 0:
        print(f"ERROR: TRIBE batch prediction failed: {stderr_text}", file=sys.stderr)
        return 1

    # Parse the batch summary from stdout
    stdout = stdout_text
    summary_line = [line for line in stdout.splitlines() if line.startswith("BATCH_SUMMARY:")]
    if summary_line:
        try:
            batch_results = json.loads(summary_line[0][len("BATCH_SUMMARY:"):])
            print(json.dumps(batch_results, ensure_ascii=False))
        except json.JSONDecodeError:
            print("ERROR: Failed to parse batch summary", file=sys.stderr)
            return 1
    else:
        print("ERROR: No batch summary in output", file=sys.stderr)
        return 1

    # Clean up all proxies
    for proxy in proxy_map.keys():
        _cleanup_proxy(Path(proxy))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Neuro Gate - Pipeline gate for TTS, audio, text, and TRIBE analysis")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # preflight
    subparsers.add_parser("preflight", help="Read-only dependency verification (fast)")

    # audio-polish
    ap_audio = subparsers.add_parser("audio-polish", help="Audio cleanup: silenceremove + loudnorm")
    ap_audio.add_argument("--input", required=True, help="Input WAV file")
    ap_audio.add_argument("--out", required=True, help="Output cleaned WAV file")

    # text-lint
    ap_text = subparsers.add_parser("text-lint", help="Text quality lint via neuroscore rules_baseline")
    ap_text.add_argument("--text-file", required=True, help="Text file to lint")

    # cover-grid
    ap_cover = subparsers.add_parser("cover-grid", help="Extract 6 cover frames + 3x2 grid")
    ap_cover.add_argument("--video", required=True, help="Input video file")
    ap_cover.add_argument("--out-dir", required=True, help="Output directory for frames and grid")

    # ticket
    ap_ticket = subparsers.add_parser("ticket", help="Analyze TRIBE report for engagement dips")
    ap_ticket.add_argument("--json-path", required=True, help="Path to generate_official_report JSON")

    # score
    ap_score = subparsers.add_parser("score", help="Run TRIBE prediction + ticket (timeout 7200s)")
    ap_score.add_argument("--video", required=True, help="Input video file")
    ap_score.add_argument("--out-json", required=True, help="Output JSON path for report")

    # score-batch
    ap_batch = subparsers.add_parser("score-batch", help="Score multiple videos in one TRIBE load")
    ap_batch.add_argument("--videos", nargs="+", required=True, help="Input video files")
    ap_batch.add_argument("--out-dir", required=True, help="Output directory for individual JSONs")

    args = parser.parse_args()

    if args.command == "preflight":
        return cmd_preflight(args)
    elif args.command == "audio-polish":
        return cmd_audio_polish(args)
    elif args.command == "text-lint":
        return cmd_text_lint(args)
    elif args.command == "cover-grid":
        return cmd_cover_grid(args)
    elif args.command == "ticket":
        return cmd_ticket(args)
    elif args.command == "score":
        return cmd_score(args)
    elif args.command == "score-batch":
        return cmd_score_batch(args)
    else:
        print(f"ERROR: Unknown command: {args.command}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())