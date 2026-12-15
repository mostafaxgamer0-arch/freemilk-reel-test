#!/usr/bin/env python3
"""Join neuro_gate.py ticket output with storyboard.json to diagnose TRIBE v2 dips.

Maps each stimulus-aligned dip window onto the overlapping storyboard shot(s),
flags concrete root-cause hypotheses (static hold, auditory flatness, cognitive
load, repeated visual subject, or weak hook), and emits a bounded fix brief
(max 2 retries, no hook regression).

Usage:
  python scripts/diagnose_dips.py --ticket work/<slug>/ticket.json \
      --storyboard work/<slug>/storyboard.json [--out work/<slug>/diagnosis.json]
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

NUMBER_RE = re.compile(r"(\$?\d[\d,\.]*[kKmMbB%]?)")


def analyze_shot(shot: dict[str, Any], prev_shot: dict[str, Any] | None) -> list[dict[str, str]]:
    causes: list[dict[str, str]] = []
    dur = float(shot["endSec"]) - float(shot["startSec"])
    vo_text = " ".join(shot.get("voLines", []) if isinstance(shot.get("voLines"), list) else [str(shot.get("voLines", ""))])
    num_count = len(NUMBER_RE.findall(vo_text))
    sfx = shot.get("sfxCues", [])
    anchors = shot.get("wordAnchors", [])

    if dur > 4.5 and len(anchors) < 2:
        causes.append({
            "modality": "visual",
            "reason": f"Long shot ({dur:.1f}s) with fewer than 2 visual/word anchors.",
            "fix": "Add a mid-shot visual reveal, prop transformation, or continuous camera angle shift.",
        })
    if not sfx:
        causes.append({
            "modality": "auditory",
            "reason": "No SFX cues scheduled on this shot.",
            "fix": "Add a transition whoosh/pop or musical change (drop, riser, or deliberate silence + tick) locked to an anchor word.",
        })
    if num_count >= 3:
        causes.append({
            "modality": "language",
            "reason": f"High numeric density ({num_count} figures in one shot) may overload comprehension.",
            "fix": "Split numbers across sub-beats, simplify wording, or insert a 0.35s-0.40s pause after the headline figure.",
        })
    if prev_shot and str(shot.get("heroSubject", "")).strip().lower() == str(prev_shot.get("heroSubject", "")).strip().lower():
        causes.append({
            "modality": "visual",
            "reason": f"Repeated heroSubject '{shot.get('heroSubject')}' from previous shot.",
            "fix": "Introduce a distinct visual metaphor or execute a clear shape-morph transition into a new scene state.",
        })
    if not causes:
        causes.append({
            "modality": "multimodal",
            "reason": "No single structural omission detected; likely pacing or energy trough.",
            "fix": "Tighten the VO phrasing, add a contrast reveal on the anchor word, and reinforce the beat entry with a subtle SFX hit.",
        })
    return causes


def _recompute_dip_windows(action: dict[str, Any], timeline: list[dict[str, Any]], overall_mean: float) -> tuple[float, float]:
    """Fallback when the ticket's cause_window_seconds is degenerate ([0.0, 0.0]).

    The ticket builder in neuro_gate.py does not carry real dip timestamps, so
    recompute the window from the TRIBE timeline: find contiguous runs of
    points below the mean (the dip regions) and match the run whose deepest
    point's severity best matches this action's severity_pct.
    """
    points = sorted(timeline, key=lambda p: float(p.get("seconds", 0.0)))
    if not points or overall_mean <= 0:
        return 0.0, 0.0
    runs: list[tuple[float, float, float]] = []  # (t_start, t_end, severity_pct)
    run_start: float | None = None
    run_sev = 0.0
    prev_t = float(points[0]["seconds"])
    for p in points:
        t = float(p["seconds"])
        v = float(p.get("response_magnitude", p.get("signal_score", 0.0)) or 0.0)
        sev = 100.0 * (1.0 - v / overall_mean) if v < overall_mean else 0.0
        if sev > 0:
            if run_start is None:
                run_start, run_sev = t, sev
            else:
                run_sev = max(run_sev, sev)
        else:
            if run_start is not None:
                runs.append((run_start, prev_t, run_sev))
                run_start, run_sev = None, 0.0
        prev_t = t
    if run_start is not None:
        runs.append((run_start, prev_t, run_sev))
    if not runs:
        return 0.0, 0.0
    target = float(action.get("severity_pct", 0.0) or 0.0)
    if target > 0:
        best = min(runs, key=lambda r: abs(r[2] - target))
        return best[0], best[1]
    return runs[0][0], runs[0][1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ticket", type=Path, required=True, help="JSON saved from `neuro_gate.py ticket`")
    ap.add_argument("--storyboard", type=Path, required=True, help="Path to work/<slug>/storyboard.json")
    ap.add_argument("--tribe", type=Path, default=None, help="Path to tribe_<slug>.json report (timeline); required to repair degenerate [0.0, 0.0] ticket windows")
    ap.add_argument("--out", type=Path, default=None, help="Optional output diagnosis JSON path")
    ap.add_argument("--iteration", type=int, default=1, help="Current fix iteration (1 or 2; hard cap is 2)")
    args = ap.parse_args()

    ticket = json.loads(args.ticket.read_text(encoding="utf-8-sig"))
    sb = json.loads(args.storyboard.read_text(encoding="utf-8-sig"))
    shots = sb.get("shots", [])

    timeline: list[dict[str, Any]] = []
    if args.tribe and args.tribe.exists():
        try:
            tribe = json.loads(args.tribe.read_text(encoding="utf-8-sig"))
            timeline = tribe.get("timeline", {}).get("points", []) or []
        except Exception:
            timeline = []

    status = ticket.get("status", "UNKNOWN")
    hook_ratio = float(ticket.get("hook_vs_mean_ratio", 0.0))
    overall_mean = float(ticket.get("overall_mean", 0.0))
    actions = ticket.get("top_actions", [])

    diagnosed: list[dict[str, Any]] = []
    if hook_ratio < 1.00:
        hook_shots = [s for s in shots if float(s["startSec"]) < 5.0]
        diagnosed.append({
            "type": "HOOK_WEAK",
            "window_seconds": [1.5, 5.0],
            "hook_vs_mean_ratio": hook_ratio,
            "affected_shots": [s["id"] for s in hook_shots],
            "hypotheses": [
                {
                    "modality": "multimodal",
                    "reason": f"hook_vs_mean_ratio={hook_ratio:.3f} is below 1.00 threshold.",
                    "fix": "Sharpen opening curiosity gap in 0-3.5s, ensure frame 0 is already moving, and land a decisive visual+SFX accent on the anchor word.",
                }
            ],
        })

    window_source = "ticket"
    for action in actions:
        w0, w1 = action.get("cause_window_seconds", [0.0, 0.0])
        frames = action.get("remotion_frames_30fps", [0, 0])
        if (not w0 and not w1) and timeline:
            w0, w1 = _recompute_dip_windows(action, timeline, overall_mean)
            frames = [int(round(w0 * 30)), int(round(w1 * 30))]
            window_source = "tribe_timeline_recomputed"
        overlapping = []
        for idx, s in enumerate(shots):
            s0, s1 = float(s["startSec"]), float(s["endSec"])
            overlap = min(w1, s1) - max(w0, s0)
            if overlap > 0:
                prev_s = shots[idx - 1] if idx > 0 else None
                overlapping.append({
                    "shot_index": idx + 1,
                    "shot_id": s["id"],
                    "act": s.get("act"),
                    "shot_range_sec": [s0, s1],
                    "overlap_sec": round(overlap, 3),
                    "heroSubject": s.get("heroSubject"),
                    "hypotheses": analyze_shot(s, prev_s),
                })
        diagnosed.append({
            "type": "ENGAGEMENT_DIP",
            "cause_window_seconds": [w0, w1],
            "remotion_frames_30fps": frames,
            "window_source": window_source,
            "severity_pct": action.get("severity_pct"),
            "overlapping_shots": overlapping,
        })

    result = {
        "ticket_status": status,
        "iteration": args.iteration,
        "max_iterations": 2,
        "can_retry": (status != "PASS") and (args.iteration <= 2),
        "baseline_metrics": {
            "hook_vs_mean_ratio": hook_ratio,
            "overall_mean": overall_mean,
            "dips": ticket.get("dips", len(actions)),
        },
        "regression_guard": "Accept redo ONLY if dips decrease (or reach 0), raw 0-5s hook activation does not drop below baseline r0 raw hook mean, AND hook_vs_mean_ratio >= 1.00. Do NOT reject solely because lifting mid/late activation raised overall_mean and lowered the ratio below r0's ratio.",
        "findings": diagnosed,
    }

    encoded = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(encoded, encoding="utf-8")
    print(encoded)


if __name__ == "__main__":
    main()
