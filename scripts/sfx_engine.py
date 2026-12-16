#!/usr/bin/env python3
"""System v2.2 Visual-Causality SFX scheduler (KILLS the 100-250 word quota).

Schedules SFX strictly from visual/editorial events in storyboard.json —
never per spoken word:
  - Beat cuts / stage switches -> whoosh_soft (stage switch) or whoosh_tight
    (intra-stage cut), varied round-robin, NEVER identical twice in a row.
  - Hero prop landings / reveals -> thud_architectural / stamp_lock /
    paper_flip (by heroSubject keywords) at the beat's first transformation
    subBeat.
  - Data/stat reveals -> chime_data at the measured figure word onset
    (voice.json), riser_subtle on rent-rise/payoff beats.
  - Rapid micro-ticks -> ONLY during explicit counter_roll/split_flap spans
    (beats whose headline carries a $ figure rolled by SplitFlapCounter),
    ultra-quiet ticker_click at -18..-24 dB.

Constraints enforced here: 22-45 total cues target on a 14-beat reel,
>=180 ms cooldown between non-ticker cues (priority-kept on conflict),
seeded variant round-robin + pitch +-6% (never identical sample+pitch
back-to-back). Output is mix.py-compatible ({at,file,db,align,pitch,family,note}).

Usage:
  python scripts/sfx_engine.py --voice-json work/<slug>/voice.json \
      --storyboard work/<slug>/storyboard.json --out work/<slug>/cues.json \
      [--seed 42]
"""
from __future__ import annotations

import argparse
import json
import random
import re
from pathlib import Path

FAMILY_DB = {
    "whoosh_soft": -21.0,
    "whoosh_tight": -20.0,
    "thud_architectural": -16.0,
    "paper_flip": -19.0,
    "stamp_lock": -15.0,
    "chime_data": -19.0,
    "riser_subtle": -21.0,
    "ticker_click": -22.0,
}
# keyword -> landing family (checked in order)
LANDING_RULES = [
    (("padlock", "deed", "lock", "seal", "stamp"), "stamp_lock"),
    (("burger", "lift", "flip"), "paper_flip"),
    (("coin", "slice", "flow", "ramp", "counter"), "thud_architectural"),
    (("restaurant", "parcel", "building", "corner"), "thud_architectural"),
]
COOLDOWN_S = 0.18


def _words(voice: dict) -> list[dict]:
    out = []
    for line in voice.get("lines", []):
        out.extend(line.get("words", []) or [])
    return out


def _figure_onset(words: list[dict], figure: str, fallback: float) -> float:
    fig = figure.strip().lstrip("$").rstrip("%").lower()
    for w in words:
        tok = str(w.get("word", "")).strip().strip(",.!?:;").lower()
        if tok == fig or tok.startswith(fig):
            return float(w["start"])
    return fallback


def _authored_schedule(voice: dict, storyboard: dict) -> tuple[list[dict], dict]:
    """Resolve v4's authored contacts against exact measured word onsets."""
    shots = storyboard["shots"]
    word_keys = {(float(w["start"]), w["word"]) for w in _words(voice)}
    anchors = {}
    for shot in shots:
        for sub in shot["subBeats"]:
            if "event" not in sub:
                continue
            name, t = sub["event"], float(sub["atSec"])
            if name in anchors or (t, sub["word"]) not in word_keys:
                raise ValueError(f"Invalid v4 word anchor: {name}")
            anchors[name] = (t, shot)
    stamps = []
    for name, family, offset in storyboard["sfxDesign"]:
        anchor, shot = anchors[name]
        t = round(anchor + float(offset), 4)
        if family not in FAMILY_DB or not shot["startSec"] <= t < shot["endSec"]:
            raise ValueError(f"Invalid v4 cue: {name} at {t}")
        if family == "ticker_click":
            roll = shot.get("roll", {})
            if (shot.get("dataArchetype") != "SplitFlapBoard" or roll.get("anchor") != name
                    or not roll["start"] <= t < roll["end"]):
                raise ValueError(f"Ticker outside an active flap roll: {name} at {t}")
        stamps.append((t, family, name))
    from collections import Counter
    counts: Counter[str] = Counter()
    cues = []
    prior = -1.0
    pitches = (0.96, 1.02, 0.99, 1.05, 0.94, 1.01)
    for t, family, name in sorted(stamps):
        if round(t - prior, 4) < COOLDOWN_S:
            raise ValueError(f"Cues within 180 ms: {name}")
        idx = counts[family]
        counts[family] += 1
        prior = t
        cues.append({"at": t, "file": f"{family}_0{idx % 3 + 1}",
                     "db": FAMILY_DB[family] - (2 if family != "ticker_click" else 0),
                     "align": "start", "pitch": pitches[idx % len(pitches)],
                     "family": family, "note": f"{family}:{name}"})
    non_ticks = len(cues) - counts["ticker_click"]
    if (not 30 <= len(cues) <= 40 or any(n / non_ticks > 0.35 for f, n in counts.items() if f != "ticker_click")):
        raise ValueError("v4 cue count or family balance outside bounds")
    return cues, {"total_cues": len(cues), "non_ticker_cues": non_ticks,
                  "ticker_cues": counts["ticker_click"], "by_family": dict(counts), "beat_count": len(shots)}


def schedule(voice: dict, storyboard: dict, seed: int = 42) -> tuple[list[dict], dict]:
    if storyboard.get("slug") == "mcdonalds-v4" and storyboard.get("sfxProfile") == "authored-v4":
        return _authored_schedule(voice, storyboard)
    words = _words(voice)
    shots = storyboard.get("shots", [])
    rng = random.Random(seed)
    variant_cursor: dict[str, int] = {f: 0 for f in FAMILY_DB}
    last_pitch: dict[str, float] = {}
    last_whoosh: str | None = None

    # candidate: (at, family, priority, note)
    cands: list[tuple[float, str, int, str]] = []
    tick_cands: list[tuple[float, str, str]] = []

    def add(at: float, family: str, priority: int, note: str) -> None:
        cands.append((round(float(at), 4), family, priority, note))

    prev_stage = ""
    for i, s in enumerate(shots):
        start = float(s["startSec"])
        stage = str(s.get("stage", "")).lower()
        hero = str(s.get("heroSubject", "")).lower()
        blob = f"{s.get('headline','')} {s.get('sub','')} {s.get('kicker','')}"
        # 1) beat-cut whoosh (stage switch = soft, intra-stage = tight)
        if i == 0:
            fam = "whoosh_soft"
        elif "data" in stage or "dark" in stage:
            fam_changed = stage != prev_stage
            fam = "whoosh_soft" if fam_changed else "whoosh_tight"
        else:
            fam_changed = stage != prev_stage
            fam = "whoosh_soft" if fam_changed else "whoosh_tight"
        if fam == last_whoosh:  # never identical twice in a row
            fam = "whoosh_tight" if fam == "whoosh_soft" else "whoosh_soft"
        add(start + (0.04 if i == 0 else 0.01), fam, 1, f"beat cut {s.get('id','')}")
        last_whoosh = fam

        # 2) hero landing/reveal on studio beats (first transform subBeat)
        if "data" not in stage and "dark" not in stage:
            subs = [b for b in (s.get("subBeats", []) or []) if isinstance(b, dict) and "atSec" in b]
            land_at = None
            for b in subs:
                act = str(b.get("action", "")).lower()
                if any(k in act for k in ("transform", "morph", "grow", "lock", "rise", "cut", "push")):
                    land_at = float(b["atSec"])
                    break
            if land_at is None and subs:
                land_at = start + 0.5
            if land_at is not None:
                fam_land = "paper_flip"
                for keys, f in LANDING_RULES:
                    if any(k in hero for k in keys):
                        fam_land = f
                        break
                add(land_at, fam_land, 3, f"hero reveal {s.get('id','')}")

        # 3) data/stat reveals: chime at the figure word; riser on build beats
        fig = re.search(r"\$\s?(\d+(?:\.\d+)?)|\b(\d+(?:\.\d+)?)\s?%", blob)
        if fig:
            figure = fig.group(1) or fig.group(2)
            at = _figure_onset(words, figure, start + 0.8)
            add(at, "chime_data", 2, f"stat reveal {s.get('id','')} ${figure}")
        if "rent alone" in blob.lower() or "kept climbing" in blob.lower():
            add(start + 0.25, "riser_subtle", 2, f"rent rise {s.get('id','')}")

        # 4) counter_roll / split_flap ticker span — ONLY where the storyboard
        # declares an explicit on-screen counter roll (counterRoll: true).
        if s.get("counterRoll"):
            span0 = start + 0.34  # matches SplitFlapCounter fromFrame (+10f)
            t = span0
            while t <= span0 + 1.05:  # ~1.1 s span, 110 ms ticks -> 10 ticks
                tick_cands.append((round(t, 4), "ticker_click", f"counter_roll {s.get('id','')}"))
                t += 0.11
        prev_stage = stage

    # payoff riser on the final beat (musical lift into the end card)
    if shots:
        add(float(shots[-1]["startSec"]) + 0.2, "riser_subtle", 2, "closing lift")

    # --- cooldown resolution: >=180ms between non-ticker cues, priority wins ---
    cands.sort(key=lambda c: c[0])
    accepted: list[tuple[float, str, int, str]] = []
    for c in cands:
        if accepted and c[0] - accepted[-1][0] < COOLDOWN_S:
            if c[2] > accepted[-1][2]:
                accepted[-1] = c  # higher-priority event replaces the weaker one
            continue
        accepted.append(c)

    cues: list[dict] = []
    prev_sample_pitch: tuple[str, float] | None = None
    for at, family, _prio, note in accepted:
        variant = variant_cursor[family] % 3
        variant_cursor[family] += 1
        fname = f"{family}_0{variant + 1}"
        pitch = round(rng.uniform(0.94, 1.06), 3)
        tries = 0
        while prev_sample_pitch == (fname, pitch) and tries < 4:
            pitch = round(rng.uniform(0.94, 1.06), 3)
            tries += 1
        prev_sample_pitch = (fname, pitch)
        cues.append({
            "at": at, "file": fname, "db": FAMILY_DB[family], "align": "start",
            "pitch": pitch, "family": family, "note": f"{family}:{note}",
        })
    for at, family, note in tick_cands:
        variant = variant_cursor[family] % 3
        variant_cursor[family] += 1
        fname = f"{family}_0{variant + 1}"
        pitch = round(rng.uniform(0.94, 1.06), 3)
        cues.append({
            "at": at, "file": fname, "db": -22.0, "align": "start",
            "pitch": pitch, "family": family, "note": f"{family}:{note}",
        })
    cues.sort(key=lambda c: c["at"])

    from collections import Counter
    by_family = dict(Counter(c["family"] for c in cues))
    non_ticker = [c for c in cues if c["family"] != "ticker_click"]
    summary = {
        "total_cues": len(cues),
        "non_ticker_cues": len(non_ticker),
        "ticker_cues": len(cues) - len(non_ticker),
        "by_family": by_family,
        "beat_count": len(shots),
    }
    return cues, summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--voice-json", type=Path, required=True)
    ap.add_argument("--storyboard", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    voice = json.loads(args.voice_json.read_text(encoding="utf-8-sig"))
    sb = json.loads(args.storyboard.read_text(encoding="utf-8-sig"))
    cues, summary = schedule(voice, sb, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(cues, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"out": str(args.out), **summary}, ensure_ascii=False))


if __name__ == "__main__":
    main()
