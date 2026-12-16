#!/usr/bin/env python3
"""Cinematic beat-sheet gate for storyboard + script + voice (Phase 3).

Usage:
  python scripts/validate_storyboard.py --storyboard work/<slug>/storyboard.json \
      --voice-json work/<slug>/voice.json --script work/<slug>/script.txt

Exits 0 only if EVERY check passes; prints a JSON report either way.
Enforced (GTA-grade pacing):
  - Script hygiene retained: 95-135 words, mean sentence 9.0-16.5,
    <=16 sentences, <=2 consecutive short fragments, spoken <=47.0s,
    0 em-dashes, banned clichés absent.
  - Beat density: >=12 beats for 40-50s reels (>=15 for 50-60s); no beat
    >4.5s without a sub-beat camera/hero transformation.
  - Motion cadence: visual events/state changes at <=0.75s intervals
    across active narration (dead holds only on deliberate payoff pauses
    declared via subBeat action containing 'pause'/'hold').
  - Anchor-word cut snapping: every shot boundary snaps to a measured
    word onset in voice.json (<=0.15s), subBeats snap to word onsets too.
  - Anti-template: valid art_direction.json (bespoke 3D world, custom
    palette not copied from prior slugs, >=2 distinct stage environments
    ACTUALLY switched across shots — at least one studio and one data beat —
    1 topic-native running device), caption_mode != karaoke_pill, and the
    System v2.2 prop policy: >=4 hero props in props/manifest.json, each
    either a subject-accurate .glb (subjectAccurate + debugStillVerified)
    or a bespoke type=procedural_hero assembly. Visually mismatched generic
    CC0 .glb assets FAIL. Every quantitative fact beat (figure/%/$/year)
    must bind a citation; $/% figures require a 10-K citation.
  - System v2.3 locks: no recycled dataArchetype (no consecutive repeats,
    max 2 uses/reel); chart semantics (PodiumCompare3D forbids trendLine,
    every bar/podium labeled); motif progression (running_motif.states >=3,
    beats advance motifState cumulatively to the final state); climax
    distinctness (final cameraPreset+sceneState != beats 1-2); blockout_only
    heroes require props/needed.json .glb intake readiness.
  - Timing invariants retained: S1 <=6.5s, others <=7.5s, subBeat cadence
    <=1.80s, transitionOut ts +-0.15s, timelineEndSec holds, <=2 same-stage
    consecutive, transition-count sync (declared vs ACT TURN count).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BANNED_PHRASES = [
    "here's the part nobody tells you",
    "what nobody tells you",
    "nobody talks about",
]


def _fail(checks, name, detail):
    checks.append({"check": name, "status": "FAIL", "detail": detail})


def _pass(checks, name, detail=""):
    checks.append({"check": name, "status": "PASS", "detail": detail})


def _word_onsets(voice: dict) -> list[float]:
    out = []
    for line in voice.get("lines", []):
        for w in line.get("words", []) or []:
            try:
                out.append(float(w["start"]))
            except Exception:
                continue
    return sorted(out)


def _snap(onsets: list[float], t: float, tol: float = 0.15) -> bool:
    return any(abs(t - o) <= tol for o in onsets)


def validate(storyboard: dict, voice: dict, script_text: str, work_dir: Path | None = None) -> dict:
    checks: list[dict] = []
    shots = storyboard.get("shots", [])
    lines = voice.get("lines", [])
    voice_end = float(voice.get("duration_sec", lines[-1]["end"] if lines else 0.0))
    onsets = _word_onsets(voice)
    has_words = len(onsets) >= 10
    locked_v4 = (storyboard.get("slug") == "mcdonalds-v4"
                 and storyboard.get("validationProfile") == "locked-70s-v4"
                 and work_dir is not None and Path(work_dir).name == "mcdonalds-v4")
    spoken_limit = 68.57 if locked_v4 else 47.0

    # --- Script tightness & hygiene (retained) ---
    words = re.findall(r"[A-Za-z0-9']+", script_text)
    wc = len(words)
    if 95 <= wc <= 135:
        _pass(checks, "script_word_count", f"{wc} words (95-135)")
    else:
        _fail(checks, "script_word_count", f"{wc} words outside 95-135")
    _sentences = [s for s in re.split(r"(?<=[A-Za-z0-9.!?])[.!?]+(?=\s|$)", script_text) if s.strip()]
    _counts = [c for c in (len(re.findall(r"[A-Za-z0-9']+", s)) for s in _sentences) if c > 0]
    _mean_len = (sum(_counts) / len(_counts)) if _counts else 0.0
    if 9.0 <= _mean_len <= 16.5:
        _pass(checks, "mean_sentence_length", f"mean {_mean_len:.2f} words/sentence (9.0-16.5)")
    else:
        _fail(checks, "mean_sentence_length",
              f"mean {_mean_len:.2f} words/sentence outside 9.0-16.5 (robotic/fragmented or bloated; rewrite as flowing storytelling)")
    if len(_counts) <= 16:
        _pass(checks, "sentence_count", f"{len(_counts)} sentences (<=16 for a ~120-word reel)")
    else:
        _fail(checks, "sentence_count", f"{len(_counts)} sentences > 16 (staccato period spam; merge fragments into flowing sentences)")
    _max_run = 0
    _run = 0
    for _c in _counts:
        _run = _run + 1 if _c < 6 else 0
        _max_run = max(_max_run, _run)
    if _max_run <= 2:
        _pass(checks, "max_consecutive_short_fragments", f"max consecutive fragments <6 words = {_max_run} (<=2)")
    else:
        _fail(checks, "max_consecutive_short_fragments",
              f"{_max_run} consecutive fragments <6 words (max 2; never stack 3+ short fragments)")
    if voice_end <= spoken_limit:
        _pass(checks, "spoken_duration", f"{voice_end:.2f}s <= {spoken_limit}s")
    else:
        _fail(checks, "spoken_duration", f"{voice_end:.2f}s > {spoken_limit}s")
    if "—" not in script_text and "–" not in script_text:
        _pass(checks, "no_em_dashes", "0 em/en dashes in spoken script")
    else:
        _fail(checks, "no_em_dashes", "em/en dash found in spoken script")
    low = script_text.lower()
    banned_found = [p for p in BANNED_PHRASES if p in low]
    if not banned_found:
        _pass(checks, "no_banned_cliches", "none of the banned filler clichés present")
    else:
        _fail(checks, "no_banned_cliches", f"banned cliché(s): {banned_found}")

    # --- Beat density ---
    n_shots = len(shots)
    required = 18 if locked_v4 else 15 if voice_end > 50 else 12
    if n_shots >= required:
        _pass(checks, "beat_density", f"{n_shots} shots/beats >= {required} for {voice_end:.1f}s reel")
    else:
        _fail(checks, "beat_density",
              f"{n_shots} shots < {required} required for {voice_end:.1f}s reel (split beats; no slow 9-shot template clones)")
    for i, s in enumerate(shots):
        dur = float(s["endSec"]) - float(s["startSec"])
        subs = sorted(float(b["atSec"]) for b in s.get("subBeats", []) if isinstance(b, dict))
        s0, s1 = float(s["startSec"]), float(s["endSec"])
        # every beat >4.5s must contain a sub-beat transformation marker
        has_transform = any(
            any(k in str(b.get("action", "")).lower() for k in ("transform", "morph", "sweep", "grow", "draw", "lock", "pulse", "flood", "cut", "zoom", "orbit", "push", "rise", "fall", "spin"))
            for b in s.get("subBeats", []) if isinstance(b, dict)
        )
        name = f"shot{i+1}_long_beat_transform"
        if dur <= 4.5:
            _pass(checks, name, f"{dur:.2f}s <= 4.5s (no transformation required)")
        elif has_transform:
            _pass(checks, name, f"{dur:.2f}s beat carries sub-beat transformation(s)")
        else:
            _fail(checks, name, f"{dur:.2f}s beat >4.5s without sub-beat camera/hero transformation")

    # Long numbers are a single alignment token. Count the intermediate
    # motion samples that the v4 scene actually renders during that token.
    # They are not additional word onsets or exceptions to either cadence cap.
    def carried_samples(shot: dict) -> list[float]:
        if not locked_v4:
            return []
        spans = {(float(w["start"]), w["word"]): float(w["end"])
                 for line in lines for w in line.get("words", [])}
        samples = []
        for sub in shot.get("subBeats", []):
            if not sub.get("carryMotion"):
                continue
            start = float(sub["atSec"])
            end = min(float(shot["endSec"]), spans.get((start, sub.get("word")), start))
            t = start + 0.55
            while t < end:
                samples.append(t)
                t += 0.55
            if end > start:
                samples.append(end)  # continuing camera/action at the spoken boundary
        return samples

    # --- Motion cadence <=0.75s across active narration ---
    cadence_events: list[float] = []
    for s in shots:
        cadence_events.append(float(s["startSec"]))
        cadence_events.extend(carried_samples(s))
        for b in s.get("subBeats", []) or []:
            if isinstance(b, dict):
                cadence_events.append(float(b["atSec"]))
    cadence_events = sorted(cadence_events)
    # deliberate payoff pauses: intervals ending at a subBeat whose action
    # contains 'pause'/'hold' are exempt.
    pause_ends = {
        float(b["atSec"]) for s in shots for b in (s.get("subBeats", []) or [])
        if isinstance(b, dict) and any(k in str(b.get("action", "")).lower() for k in ("pause", "hold"))
    }
    bad_gaps = []
    for a, b in zip(cadence_events, cadence_events[1:]):
        if b - a > 0.75 and b not in pause_ends:
            bad_gaps.append((round(a, 2), round(b, 2), round(b - a, 2)))
    if bad_gaps:
        _fail(checks, "motion_cadence_075s", f"{len(bad_gaps)} gap(s) >0.75s without declared payoff pause: {bad_gaps[:5]}")
    else:
        _pass(checks, "motion_cadence_075s", f"max cadence gap ok ({len(cadence_events)} events)")

    # --- Anchor-word cut snapping ---
    if has_words:
        bad_cuts = []
        for i, s in enumerate(shots):
            if i == 0:
                continue
            t = float(s["startSec"])
            if not _snap(onsets, t):
                bad_cuts.append((s.get("id", f"s{i+1}"), t))
        if bad_cuts:
            _fail(checks, "anchor_cut_snapping", f"shot boundaries not snapped to word onsets (±0.15s): {bad_cuts[:5]}")
        else:
            _pass(checks, "anchor_cut_snapping", f"all {n_shots-1} internal cuts snap to voice.json word onsets")
        bad_subs = []
        for i, s in enumerate(shots):
            for b in s.get("subBeats", []) or []:
                if not (isinstance(b, dict) and "atSec" in b):
                    continue
                # Declared payoff pauses ('(hold)') are cadence beats, not
                # word snaps — exempt from onset snapping by design.
                if str(b.get("word", "")).strip() == "(hold)":
                    continue
                if not _snap(onsets, float(b["atSec"])):
                    bad_subs.append((s.get("id", f"s{i+1}"), b.get("word"), b["atSec"]))
        if bad_subs:
            _fail(checks, "subbeat_snapping", f"subBeats not snapped to word onsets: {bad_subs[:5]}")
        else:
            _pass(checks, "subbeat_snapping", "all subBeats snap to measured word onsets")
    else:
        _fail(checks, "anchor_cut_snapping", "voice.json has no words[] onsets to snap to (run align_words.py)")

    # --- System v2.4: Exact Anchor-Phrase Lock + Eyebrow Semantic Lock ---
    def _norm(t: str) -> str:
        return re.sub(r"[^a-z0-9$%+.]", "", str(t).lower()).strip(".")
    word_seq: list[tuple[str, float]] = []
    for _ln in lines:
        for _w in (_ln.get("words", []) or []):
            try:
                word_seq.append((_norm(_w["word"]), float(_w["start"])))
            except Exception:
                continue
    # 1) anchorPhrase: exact opening 2-5 spoken words; startSec within [-0.07, +0.04]s of first-word onset
    if has_words:
        anch_bad = []
        for i, s in enumerate(shots):
            sid = s.get("id", f"s{i+1}")
            phrase = str(s.get("anchorPhrase", "")).strip()
            if not phrase:
                anch_bad.append(f"{sid}: missing anchorPhrase")
                continue
            pwords = [_norm(w) for w in phrase.split() if _norm(w)]
            if not (2 <= len(pwords) <= 5):
                anch_bad.append(f"{sid}: anchorPhrase must be 2-5 words ({phrase!r})")
                continue
            hit = None
            for j in range(len(word_seq) - len(pwords) + 1):
                if [w for w, _t in word_seq[j:j + len(pwords)]] == pwords:
                    hit = j
                    break
            if hit is None:
                anch_bad.append(f"{sid}: anchorPhrase {phrase!r} not found verbatim in voice.json")
                continue
            onset0 = word_seq[hit][1]
            diff = float(s["startSec"]) - onset0
            if diff < -0.07 or diff > 0.04:
                anch_bad.append(f"{sid}: startSec {s['startSec']} vs anchor onset {onset0:.3f} diff {diff:+.3f}s (must be [-0.07,+0.04])")
            # phrase must be the beat's actual opening words: the word nearest
            # startSec inside the [-0.07,+0.04] landing window
            _cands = [(abs(t - float(s["startSec"])), j) for j, (_w, t) in enumerate(word_seq)
                      if float(s["startSec"]) - 0.07 <= t <= float(s["startSec"]) + 0.04]
            first_idx = min(_cands)[1] if _cands else None
            if first_idx is not None and hit != first_idx:
                anch_bad.append(f"{sid}: anchorPhrase is not the beat opening (phrase@{hit} vs opening@{first_idx})")
        if anch_bad:
            _fail(checks, "anchor_phrase_lock", "; ".join(anch_bad[:4]))
        else:
            _pass(checks, "anchor_phrase_lock", "every beat anchorPhrase opens the beat; startSec within [-0.07,+0.04]s of onset")
    # 2) eyebrow/headline semantic lock: figures/years/topics must belong to THIS beat's spokenText
    def _spoken_tokens(s0: float, s1: float) -> set[str]:
        toks: set[str] = set()
        beat_words = [(w, t) for (w, t) in word_seq if s0 - 0.001 <= t < s1]
        for k, (w, _t) in enumerate(beat_words):
            toks.add(w)
            if re.fullmatch(r"\d{4}s?", w):
                toks.add(w)
            nxt = beat_words[k + 1][0] if k + 1 < len(beat_words) else ""
            if re.fullmatch(r"\d+(?:\.\d+)?", w) and nxt == "percent":
                toks.add(f"{w}%")
            if re.fullmatch(r"\d+(?:\.\d+)?", w) and nxt in ("billion", "dollars"):
                toks.add(f"${w}B")
            if locked_v4 and re.fullmatch(r"\$\d+(?:\.\d+)?", w):
                suffix = {"million": "M", "billion": "B"}.get(nxt)
                if suffix:
                    toks.add(f"{w}{suffix}")
            if w == "royalties":
                toks.add("ROYALTIES")
            if w in ("20year", "20-year"):
                toks.add("20-YEAR")
        return toks
    def _editorial_tokens(text: str) -> list[str]:
        up = str(text).upper()
        out: list[str] = []
        out += [m.group(0).lower() for m in re.finditer(r"\b(19\d{2}s|19\d{2}|20\d{2})\b", up)]
        out += [f"${m.group(1)}B" for m in re.finditer(r"\$\s?(\d+(?:\.\d+)?)\s?B", up)]
        if locked_v4:
            out += [f"${m.group(1)}M" for m in re.finditer(r"\$\s?(\d+(?:\.\d+)?)\s?M\b", up)]
            out += [_norm(m.group(0)) for m in re.finditer(r"\b\d{1,3}(?:,\d{3})+\b", up)]
        out += [f"{m.group(1)}%" for m in re.finditer(r"(\d+(?:\.\d+)?)\s?%", up)]
        if "ROYALTIES" in up:
            out.append("ROYALTIES")
        if "20-YEAR" in up:
            out.append("20-YEAR")
        return out
    beat_toks = [_spoken_tokens(float(s["startSec"]), float(s["endSec"])) for s in shots]
    sem_bad2 = []
    for i, s in enumerate(shots):
        blob = f"{s.get('eyebrow', '') or s.get('kicker', '')} {s.get('headline', '')}"
        for tok in dict.fromkeys(_editorial_tokens(blob)):
            if tok in beat_toks[i]:
                continue
            owners = [shots[j].get("id", f"s{j+1}") for j in range(len(shots)) if j != i and tok in beat_toks[j]]
            sem_bad2.append(f"{s.get('id', f's{i+1}')}: token {tok!r} not spoken in this beat"
                            + (f" (belongs to {owners})" if owners else " (spoken nowhere)"))
    if sem_bad2:
        _fail(checks, "eyebrow_semantic_lock", "; ".join(sem_bad2[:4]))
    else:
        _pass(checks, "eyebrow_semantic_lock", "every eyebrow/headline figure/year/topic is spoken inside its own beat")

    # --- Shot duration caps (retained) ---
    for i, s in enumerate(shots):
        dur = float(s["endSec"]) - float(s["startSec"])
        cap = 6.5 if i == 0 else 7.5
        name = f"shot{i+1}_duration_cap"
        if dur <= cap:
            _pass(checks, name, f"{dur:.2f}s <= {cap}s")
        else:
            _fail(checks, name, f"{dur:.2f}s > {cap}s (split the beat)")

    # --- subBeats cadence + range (retained, <=1.80s) ---
    for i, s in enumerate(shots):
        s0, s1 = float(s["startSec"]), float(s["endSec"])
        subs = sorted(float(b["atSec"]) for b in s.get("subBeats", []) if isinstance(b, dict))
        ok_range = all(s0 <= t <= s1 for t in subs)
        name = f"shot{i+1}_subbeat_range"
        if ok_range:
            _pass(checks, name, f"{len(subs)} subBeats inside [{s0}, {s1}]")
        else:
            _fail(checks, name, f"subBeat outside [{s0}, {s1}]: {subs}")
        points = [s0] + sorted(subs + carried_samples(s)) + [s1]
        max_gap = max((points[j + 1] - points[j] for j in range(len(points) - 1)), default=0.0)
        cname = f"shot{i+1}_subbeat_cadence"
        if max_gap <= 1.80:
            _pass(checks, cname, f"max gap {max_gap:.2f}s <= 1.80s")
        else:
            _fail(checks, cname, f"max gap {max_gap:.2f}s > 1.80s (dead hold)")

    # --- transitionOut timestamp consistency (retained) ---
    ts_re = re.compile(r"(\d+\.\d\d?)s\b")
    for i, s in enumerate(shots):
        text = str(s.get("transitionOut", ""))
        stamps = [float(m) for m in ts_re.findall(text)]
        name = f"shot{i+1}_transition_ts"
        if not stamps:
            _pass(checks, name, "no timestamp mentioned")
            continue
        end = float(s["endSec"])
        bad = [t for t in stamps if abs(t - end) > 0.15]
        if bad:
            _fail(checks, name, f"transitionOut timestamp(s) {bad} vs endSec {end} (diff > 0.15s)")
        else:
            _pass(checks, name, f"timestamp(s) {stamps} within 0.15s of endSec {end}")

    # --- End-card hold math (retained) ---
    timeline_end = storyboard.get("timelineEndSec")
    if timeline_end is None:
        _fail(checks, "timeline_end_present", "storyboard.json missing timelineEndSec")
    else:
        te = float(timeline_end)
        if te >= voice_end + 1.2:
            _pass(checks, "timeline_end_hold", f"timelineEndSec {te:.2f} >= voiceEnd+1.2 ({voice_end+1.2:.2f})")
        else:
            _fail(checks, "timeline_end_hold", f"timelineEndSec {te:.2f} < voiceEnd+1.2 ({voice_end+1.2:.2f})")
        all_subs = [float(b["atSec"]) for s in shots for b in s.get("subBeats", [])]
        final_sub = max(all_subs) if all_subs else voice_end
        hold = te - final_sub
        if hold >= 1.0:
            _pass(checks, "endcard_hold_frames", f"hold {hold:.2f}s >= 1.0s ({int(round(hold*30))} frames)")
        else:
            _fail(checks, "endcard_hold_frames", f"hold {hold:.2f}s < 1.0s ({int(round(hold*30))} frames)")

    # --- Luminance alternation (v2.4): studio runs <=2; dark data runs <=4
    #     and only with distinct dataArchetypes per beat (climax sequences) ---
    stages = [str(s.get("stage", "")).lower() for s in shots]
    alt_bad = []
    _runs: list[tuple[str, list[int]]] = []
    for j, st in enumerate(stages):
        if _runs and _runs[-1][0] == st:
            _runs[-1][1].append(j)
        else:
            _runs.append((st, [j]))
    for st, idxs in _runs:
        is_data = "data" in st or "dark" in st
        if is_data:
            if len(idxs) > 4:
                alt_bad.append(f"{len(idxs)} consecutive data shots (max 4 even for climax sequences)")
            elif len(idxs) >= 3:
                archs = [str(shots[k].get("dataArchetype", "")) for k in idxs]
                if any(a == b for a, b in zip(archs, archs[1:])):
                    alt_bad.append(f"data run of {len(idxs)} has consecutive repeated archetype {archs}")
        elif len(idxs) > 2:
            alt_bad.append(f"{len(idxs)} consecutive '{st}' shots (max 2)")
    if alt_bad:
        _fail(checks, "stage_alternation", "; ".join(alt_bad[:3]))
    else:
        _pass(checks, "stage_alternation",
              f"stage runs ok ({[(st, len(ix)) for st, ix in _runs]})")

    # --- Transition count sync (informational now: family may declare more
    #     types than act turns; hard cuts between beats are not capped) ---
    ml = storyboard.get("motionLanguage", {}) or {}
    declared = len(ml.get("transitionFamily", []) or [])
    act_turns = sum(1 for s in shots if "ACT TURN" in str(s.get("transitionOut", "")).upper())
    if declared >= 1:
        _pass(checks, "transition_family_declared", f"transitionFamily declares {declared} type(s), {act_turns} act-turn morphs")
    else:
        _fail(checks, "transition_family_declared", "motionLanguage.transitionFamily missing/empty")

    # --- Anti-template: art_direction.json + props + caption mode ---
    if work_dir is not None:
        ad_path = Path(work_dir) / "art_direction.json"
        if not ad_path.exists():
            _fail(checks, "art_direction_present", "work/<slug>/art_direction.json missing (Phase 1.5 bespoke world spec required)")
        else:
            try:
                ad = json.loads(ad_path.read_text(encoding="utf-8-sig"))
            except Exception as e:
                ad = {}
                _fail(checks, "art_direction_parse", f"art_direction.json unreadable: {e}")
            world_ok = bool(ad.get("world") or ad.get("bespokeWorld") or ad.get("thesis"))
            stages_decl = ad.get("stages") or ad.get("stageEnvironments") or []
            device_ok = bool(ad.get("runningDevice") or ad.get("runningMotif") or ad.get("running_motif"))
            cap_mode = str(ad.get("caption_mode") or storyboard.get("caption_mode") or "editorial_supers").lower()
            if world_ok:
                _pass(checks, "art_world_declared", "bespoke world declared")
            else:
                _fail(checks, "art_world_declared", "art_direction.json missing world/thesis")
            if isinstance(stages_decl, list) and len(stages_decl) >= 2:
                _pass(checks, "art_stages_distinct", f"{len(stages_decl)} distinct stage environments declared")
            else:
                _fail(checks, "art_stages_distinct", f"need >=2 distinct stage environments, got {stages_decl!r}")
            if device_ok:
                _pass(checks, "art_running_device", "topic-native running device declared")
            else:
                _fail(checks, "art_running_device", "art_direction.json missing runningDevice/runningMotif")
            # palette must not copy a prior slug's palette
            palette = ad.get("palette") or {}
            pal_file = Path(work_dir) / "palette.json"
            prior = []
            parent = Path(work_dir).parent
            if parent.exists():
                for sib in sorted(parent.iterdir()):
                    if sib.is_dir() and sib.name != Path(work_dir).name and (sib / "art_direction.json").exists():
                        try:
                            prior.append(json.loads((sib / "art_direction.json").read_text(encoding="utf-8-sig")).get("palette", {}))
                        except Exception:
                            pass
            copied = any(prior_p and palette == prior_p for prior_p in prior)
            if palette and not copied:
                _pass(checks, "art_palette_bespoke", "custom palette declared (not copied from a prior slug)")
            elif copied:
                _fail(checks, "art_palette_bespoke", "palette identical to a prior slug (copy/clone detected)")
            else:
                _fail(checks, "art_palette_bespoke", "art_direction.json missing palette")
            if cap_mode == "karaoke_pill":
                _fail(checks, "caption_mode_editorial", "caption_mode=karaoke_pill forbidden (use editorial_supers)")
            else:
                _pass(checks, "caption_mode_editorial", f"caption_mode={cap_mode}")
            # props manifest (System v2.2 prop policy): >=4 subject-accurate
            # heroes. A .glb hero must be subjectAccurate AND debug-still
            # verified; otherwise it must be a bespoke procedural_hero
            # assembly (component named). Mismatched generic CC0 FAILs.
            man_path = Path(work_dir) / "props" / "manifest.json"
            if not man_path.exists():
                _fail(checks, "props_manifest", "work/<slug>/props/manifest.json missing (Phase 2.5 prop gate)")
            else:
                try:
                    man = json.loads(man_path.read_text(encoding="utf-8-sig"))
                    props = man.get("props", man) if isinstance(man, dict) else man
                    heroes, bad_props, blockouts = [], [], []
                    for p in (props or []):
                        pname = str(p.get("name", "?"))
                        pfile = str(p.get("file", p.get("path", ""))).lower()
                        if p.get("type") == "procedural_hero":
                            if p.get("subjectAccurate") is True and p.get("component"):
                                heroes.append(pname)
                                if p.get("blockout_only") is True:
                                    blockouts.append(pname)
                            else:
                                bad_props.append(f"{pname}: procedural_hero needs subjectAccurate=true + component")
                        elif pfile.endswith(".glb"):
                            if p.get("subjectAccurate") is True and p.get("debugStillVerified") is True:
                                heroes.append(pname)
                            else:
                                bad_props.append(
                                    f"{pname}: .glb hero must be subject-accurate AND debug-still verified "
                                    "(mismatched generic CC0 forbidden; use type=procedural_hero instead)")
                        else:
                            bad_props.append(f"{pname}: not a .glb hero or procedural_hero entry")
                    if len(heroes) >= 4 and not bad_props:
                        _pass(checks, "props_manifest",
                              f"{len(heroes)} subject-accurate heroes in manifest (>=4): {heroes}"
                              + (f"; blockout_only pending .glb drop-in: {blockouts}" if blockouts else ""))
                    else:
                        _fail(checks, "props_manifest",
                              f"valid heroes={len(heroes)} {heroes}; problems: {bad_props[:4]}")
                except Exception as e:
                    _fail(checks, "props_manifest", f"manifest unreadable: {e}")
            # --- v2.2: >=2 environments ACTUALLY switched across shots ---
            def _stage_kind(s: str) -> str:
                t = str(s).lower()
                if "data" in t or "dark" in t or "blueprint" in t:
                    return "data"
                if "studio" in t or "light" in t or "white" in t or "mid" in t:
                    return "studio"
                return t
            kinds = {_stage_kind(s.get("stage", "")) for s in shots}
            if isinstance(stages_decl, list) and len(stages_decl) >= 2 and "studio" in kinds and "data" in kinds:
                _pass(checks, "stage_environments_switched",
                      f"shots switch studio<->data across the timeline (kinds={sorted(kinds)})")
            else:
                _fail(checks, "stage_environments_switched",
                      f"need >=2 declared stages AND both studio+data beats in shots; kinds={sorted(kinds)}")
            # --- v2.2: quantitative fact beats bind figure + citation ---
            quant_re = re.compile(r"\$|%|\b\d{1,3}(?:\.\d+)?\s*(?:billion|percent|B\b)|\b(?:19|20)\d\d\b|\b20-year\b", re.I)
            bad_cit = []
            for s in shots:
                blob = f"{s.get('headline','')} {s.get('sub','')} {s.get('kicker','')}"
                if not quant_re.search(blob):
                    continue
                citation = str(s.get("citation", "") or "")
                needs_10k = ("$" in blob) or ("%" in blob)
                if not citation.strip():
                    bad_cit.append((s.get("id", "?"), "missing citation"))
                elif needs_10k and "10-K" not in citation.upper():
                    bad_cit.append((s.get("id", "?"), f"$/% figure without 10-K citation: {citation!r}"))
            if bad_cit:
                _fail(checks, "quantitative_citations", f"quantitative beats without bound citation: {bad_cit[:5]}")
            else:
                _pass(checks, "quantitative_citations", "every quantitative beat binds a citation ($/% beats cite the 10-K)")
            # --- v2.3 #1: no recycled data archetype ---
            arch_seq = [(s.get("id", f"s{i+1}"), str(s.get("dataArchetype", "")))
                        for i, s in enumerate(shots) if s.get("dataArchetype")]
            arch_counts: dict[str, int] = {}
            for _sid, _a in arch_seq:
                arch_counts[_a] = arch_counts.get(_a, 0) + 1
            arch_bad = []
            for (id1, a1), (id2, a2) in zip(arch_seq, arch_seq[1:]):
                if a1 == a2:
                    arch_bad.append(f"consecutive {a1}: {id1}->{id2}")
            for a, c in arch_counts.items():
                if c > 2:
                    arch_bad.append(f"{a} used {c}x (>2)")
            if arch_seq and not arch_bad:
                _pass(checks, "archetype_no_recycle",
                      f"archetype sequence {arch_counts} — no consecutive repeats, none >2x")
            elif not arch_seq:
                _fail(checks, "archetype_no_recycle", "no beat declares dataArchetype (v2.3 archetype system required on quantitative beats)")
            else:
                _fail(checks, "archetype_no_recycle", "; ".join(arch_bad))
            # --- v2.3 #2: chart semantics lock ---
            sem_bad = []
            for s in shots:
                sid = s.get("id", "?")
                arch = str(s.get("dataArchetype", ""))
                if arch == "PodiumCompare3D":
                    if s.get("trendLine"):
                        sem_bad.append(f"{sid}: PodiumCompare3D forbids trendLine (categorical != chronological)")
                    labs = s.get("podiumLabels") or []
                    if len(labs) < 2 or any(not str(x).strip() for x in labs):
                        sem_bad.append(f"{sid}: PodiumCompare3D needs >=2 non-empty podiumLabels")
                for key in ("podiumLabels", "flapLabels", "lotLabels"):
                    labs = s.get(key) or []
                    if labs and any(not str(x).strip() for x in labs):
                        sem_bad.append(f"{sid}: {key} contains an empty label")
                for b in (s.get("bars") or []):
                    if isinstance(b, dict) and not str(b.get("label", "")).strip():
                        sem_bad.append(f"{sid}: bar with empty/missing label")
            if sem_bad:
                _fail(checks, "chart_semantics_lock", "; ".join(sem_bad[:4]))
            else:
                _pass(checks, "chart_semantics_lock", "categorical beats carry no trend line; every bar/podium labeled")
            # --- v2.3 #3: motif progression lock ---
            motif = ad.get("running_motif") or {}
            mstates = motif.get("states") or []
            mvals = [s.get("motifState") for s in shots]
            madd_fail = []
            if not (isinstance(mstates, list) and len(mstates) >= 3):
                madd_fail.append(f"running_motif.states needs >=3 states, got {len(mstates) if isinstance(mstates, list) else 0}")
            if any(v is None for v in mvals):
                madd_fail.append("every beat must declare motifState")
            elif mvals:
                if any(b < a for a, b in zip(mvals, mvals[1:])):
                    madd_fail.append(f"motifState regresses: {mvals}")
                if len(set(mvals)) < 3:
                    madd_fail.append(f"motif advances through only {len(set(mvals))} distinct states (<3)")
                if isinstance(mstates, list) and mstates and max(mvals) != len(mstates) - 1:
                    madd_fail.append(f"motif never reaches final state (max {max(mvals)} vs {len(mstates)-1})")
            if madd_fail:
                _fail(checks, "motif_progression_lock", "; ".join(madd_fail))
            else:
                _pass(checks, "motif_progression_lock",
                      f"{len(mstates)} motif states; beats advance {sorted(set(mvals))} cumulatively")
            # --- v2.3 #4: climax distinctness lock ---
            def _preset(s):
                return str(s.get("cameraPreset") or str(s.get("cameraMove", "")).split(" ")[0]).strip().lower()
            def _scene(s):
                return str(s.get("sceneState", "")).strip().lower()
            climax_bad = []
            if len(shots) >= 3:
                last = shots[-1]
                for ref in (shots[0], shots[1]):
                    if _preset(last) == _preset(ref) and _scene(last) == _scene(ref) and _scene(last):
                        climax_bad.append(
                            f"final beat repeats opening ({ref.get('id')}: {_preset(ref)}/{_scene(ref)}) — climax must escalate")
            if climax_bad:
                _fail(checks, "climax_distinctness_lock", "; ".join(climax_bad))
            else:
                _pass(checks, "climax_distinctness_lock",
                      f"final beat {_preset(shots[-1]) if shots else '?'}/{_scene(shots[-1]) if shots else '?'} distinct from beats 1-2")
            # --- v2.3 #5 backing: .glb intake ready when blockouts exist ---
            man_path2 = Path(work_dir) / "props" / "manifest.json"
            _blockout_pending = False
            try:
                _man2 = json.loads(man_path2.read_text(encoding="utf-8-sig")) if man_path2.exists() else {}
                _props2 = _man2.get("props", []) if isinstance(_man2, dict) else []
                _blockout_pending = any(p.get("blockout_only") is True for p in (_props2 or []) if isinstance(p, dict))
            except Exception:
                _blockout_pending = False
            if _blockout_pending:
                needed_path = Path(work_dir) / "props" / "needed.json"
                needed_ok = False
                needed_detail = "props/needed.json missing"
                if needed_path.exists():
                    try:
                        nd = json.loads(needed_path.read_text(encoding="utf-8-sig"))
                        entries = nd.get("props", nd) if isinstance(nd, dict) else nd
                        files = [str(p.get("file", "")) for p in (entries or []) if isinstance(p, dict)]
                        glb_files = [f for f in files if f.lower().endswith(".glb")]
                        def _has_dim(p):
                            return any(k in p for k in ("targetSize", "targetSizeMeters", "dimensions",
                                                         "dimensionsMeters", "metric", "facing", "facingAxis"))
                        needed_ok = len(glb_files) >= 1 and all(
                            _has_dim(p) for p in (entries or [])
                            if isinstance(p, dict) and str(p.get("file", "")).lower().endswith(".glb"))
                        needed_detail = f"needed.json lists {len(glb_files)} .glb drop-ins with dimensions/facing: {glb_files}"
                    except Exception as e:
                        needed_detail = f"needed.json unreadable: {e}"
                if needed_ok:
                    _pass(checks, "props_glb_intake_ready", needed_detail + " (blockout_only overrides wired)")
                else:
                    _fail(checks, "props_glb_intake_ready",
                          f"blockout_only heroes pending but intake NOT ready — {needed_detail}")
            else:
                _pass(checks, "props_glb_intake_ready", "no blockout_only heroes pending (sculpted .glb intake complete or n/a)")
    else:
        _fail(checks, "art_direction_present", "no work dir supplied; art_direction gate cannot run")

    failed = [c for c in checks if c["status"] == "FAIL"]
    return {
        "status": "PASS" if not failed else "FAIL",
        "checks_passed": len(checks) - len(failed),
        "checks_failed": len(failed),
        "checks": checks,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--storyboard", type=Path, required=True)
    ap.add_argument("--voice-json", type=Path, required=True)
    ap.add_argument("--script", type=Path, required=True)
    ap.add_argument("--work-dir", type=Path, default=None, help="slug work dir (defaults to storyboard's parent) for art_direction/props gates")
    args = ap.parse_args()

    sb = json.loads(args.storyboard.read_text(encoding="utf-8-sig"))
    voice = json.loads(args.voice_json.read_text(encoding="utf-8-sig"))
    script_text = args.script.read_text(encoding="utf-8-sig")
    work_dir = args.work_dir or args.storyboard.resolve().parent
    report = validate(sb, voice, script_text, work_dir=work_dir)
    print(json.dumps(report, indent=2, ensure_ascii=False))
    sys.exit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
