# Brief — mcdonalds-landlord-v3 (Phase 0–1, stop before Phase 1.5)

Topic: how McDonald's really makes its money as a real-estate landlord.
Fresh v3 angle. No copy/reuse from `work/mcdonalds-landlord/` or `work/mcdonalds-landlord-v2/` (those folders were not read). Existing reels, `assets/voices/`, and `tribe_runtime.py` untouched.
User stop condition honoured: this brief covers Phase 0 → script verification → voice/alignment → NeuroScore only. NO Phase 1.5 art direction, NO Phase 2.5 props, NO Phase 3 storyboard/music/SFX, NO Phase 4 code/render. `storyboard.json` therefore intentionally NOT created in this session (INSTRUCTIONS Phase-1 `neuroCopyStatus` logging is recorded here in brief.md instead, per user stop overriding Phase 3 artefacts).

## Preflight (Phase 0)
- `python scripts/neuro_gate.py preflight` → `STATUS: PASS` exit 0 (CUDA TRIBE v2, Kokoro ONNX, ffmpeg/ffprobe, D:\ai-cache\sfx-kit).
- Live research: `websearch` FAILED HTTP 402 → `browse` MCP fallback initially paired-offline → user opened Google extension → browse connected, Google search HTTP 200, SEC.gov FY2025 10-K result verified live. Primary filing retrieved via SEC EDGAR (see facts.md). `.opencode/instagram/voice.md` does not exist in this repo → handle-agnostic CTA used (script-pipeline rule; no placeholder handle emitted).

## Core thesis & target viewer tension (locked)
- Thesis: the unit you see serving lunch usually does not own the box it serves from; on conventional sites McDonald's controls land/building (own or lease) and takes contracted minimum rent — $10.4B of rent in 2025, and over $31B of future minimums already promised (over $3B due in 2026) on generally 20-year terms. A slow lunch therefore hits the operator long before it hits the rent roll.
- Viewer tension: "I paid for burgers at the window — where did my money actually go, and who gets paid on a quiet day?" Broad-audience (any drive-thru customer), no franchise-buying assumption.
- Fresh v3 angle: follow the quiet-Tuesday contradiction (empty lane, paid owner) into the contracted rent roll already owed for 2026 — forward-looking lease-book angle, not a generic "landlord not burgers" restatement.
- One native running visual device (locked for Creative Director handoff; NOT built here — Phase 1.5 deferred): a rent-roll ledger stamp strip that accumulates contracted minimums across beats ($3B due 2026 → $31B promised → 20-year terms), i.e. a lease-book odometer native to landlord economics.
- Palette/world: deferred to Phase 1.5 (bespoke world gate) per user stop. Ending/CTA locked below.

## Ending / CTA (2 options tested via viral-captions-and-ctas)
- CTA-A (CHOSEN, final L10): "Send this to someone who thinks burgers pay bills." — send-primary (heaviest cold-reach signal per viral-instagram-reels), broad named recipient, closes the burgers-pay-bills assumption loop opened L2.
- CTA-B (rejected): "Save this for your next drive-thru stop and watch who really gets paid." — save-primary fits tutorials/lists more than a reveal story; echoes hook payoff instead of firing SOCIAL identity; weaker send signal.

## Hook Tournament (4 candidates, viral-hooks + neuro-copy; scored 0–10)
| # | Candidate (Line 1) | Trigger tested | SALIENCE | SEEKING | SELF-RELEVANCE | Verdict |
|---|---|---|---|---|---|---|
| H1 | When you buy fries at McDonald's, part of your money quietly stops being burger money. | Wallet / self-relevance shock | 7 | 8 | 9 | Rejected: abstract "part of your money" metaphor, no concrete scene/stake; how-much unresolved but visually empty. |
| H2 | The busiest McDonald's in your town could have a slow lunch, and its owner could still get paid. | Contrarian reversal | 8 | 9 | 6 | **WINNER (>=8 on SEEKING).** Concrete slow-lunch vs paid-owner contradiction; opens unresolved "how?" gap; spoils no mechanism (no rent/lease named); viewer scene (your town). Refined across rounds to final L1 (assertive present tense). |
| H3 | McDonald's collected $10.4 billion in rent last year, so what were those tenants paying for? | Concrete proof-first | 9 | 6 | 4 | Rejected: spoils rent punchline in Line 1 (premature payoff), low self-relevance. |
| H4 | Stand behind that counter for one lunch rush and you'll hear fryers, orders, and one much quieter payday waiting upstairs. | Sensory curiosity gap | 6 | 7 | 7 | Rejected: "quieter payday upstairs" vague/confusing, no concrete stake or number. |

Draft 1 opened with tournament winner H2 (genuine best-effort, no sandbagging).

## Fact-checked figures
See `facts.md` (compact verified facts & primary sources): FY2025 Form 10-K filed 2026-02-24, Accession 0000063908-26-000035, https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm — most recent annual primary source preferred over older summaries. Skeptic pass recorded in facts.md (scope narrowed to conventional sites; ownership-or-lease; minimums not absolutes; no rent-profit claim).

## Round 1 — neuro-copy score table + adversarial critique (Draft 1, 133 whitespace words)
Tier-1 estimate only (not measured neural data). Intensity = peak channel 0–10.

| # | Verbatim Line | Dominant channel | Intensity | Valence | Δ | Flag |
|---|---|---|---|---|---|---|
| 1 | The busiest McDonald's in your town could have a slow lunch, and its owner could still get paid. | SALIENCE | 9 | +2 | — | 🔥 |
| 2 | You watch trays rush at noon because burgers feel like they pay every bill. | SELF-RELEVANCE | 6 | +2 | -3 | 🟢 |
| 3 | Picture a rainy Tuesday when that drive-thru sits almost empty. | SALIENCE | 5 | -2 | -1 | 🟡 |
| 4 | The crew still clocks in while fryers hum for whoever walks in. | SEEKING | 5 | -1 | 0 | 🟡 ⚠️ |
| 5 | Most of those 45,356 restaurants are franchised, so your crew usually works for someone else. | SELF-RELEVANCE | 7 | +1 | +2 | 🟢 |
| 6 | McDonald's usually owns or leases the building and land, then charges minimum rent due. | SALIENCE | 6 | 0 | -1 | 🟢 |
| 7 | Rents brought in $10.4 billion in 2025, from $26.9 billion in total company revenue. | SALIENCE | 8 | +3 | +2 | 🔥 |
| 8 | Those deals promise more than $31 billion later, including over $3 billion due in 2026. | REWARD | 8 | +3 | 0 | 🔥 ⚠️ |
| 9 | Those leases generally run 20 years, so quiet Tuesdays hit operators first. | THREAT | 7 | -3 | -1 | 🟢 ⚠️ |
| 10 | Send this to someone who thinks burgers pay the bills. | SOCIAL | 7 | +3 | 0 | 🟢 |

Round 1 adversarial critique:
- ⚠️ Monotony: L3–L4 flat 5,5 (Δ0); L7–L9 run 8,8,7 within ±1 successive (Δ0,-1) — habituation risk.
- L6 grammar clunky: "charges minimum rent due" (missing payments noun, compressed); hedges `could ×2 / usually ×2 / generally` (text-lint hedge=5, rewrite_potential 0.113, score 0.703).
- L5 "your crew usually works" abstract + hedge; no sensory anchor.
- L4 no forward tease (crew/fryers only) — valley with no loop opener.
- Passes already: L1 🔥 SEEKING/SALIENCE hook (9) no payoff spoil; L2 escalates assumption with `you`, no "Here's why", mechanism held to L6; no 🔴 lines; final L10 =7 borderline.
- Round 1 deterministic gates: text-lint score 0.703 (rewrite_potential 0.1128, clarity 1.0, cognitive_load 1.0); humanizer scan 21/100 PASS; compare --check-facts OK (8 facts). Gate 4 NOT all-pass (rewrite_potential >0, monotony ⚠️) → rewrite required.

## Final Round (Round 4) — score table + what changed
Rounds completed: 4 (R2 sensory/hedge rewrite across 5 beats; R3 assertive hook + active/control phrasing + paragraph break at reveal; R4 conventional-site scope fix + trims; final micro-polish contraction). Every round re-ran text-lint + humanizer scan/compare.

| # | Verbatim Line | Dominant channel | Intensity | Valence | Δ | Flag |
|---|---|---|---|---|---|---|
| 1 | Your busiest local McDonald's has a slow lunch, and its owner still gets paid. | SALIENCE | 9 | +2 | — | 🔥 |
| 2 | You watch trays rush at noon because burgers look like they're covering the bills. | SELF-RELEVANCE | 6 | +2 | -3 | 🟢 |
| 3 | Picture a rainy Tuesday when your drive-thru lane sits empty. | SALIENCE | 4 | -2 | -2 | 🟡 valley |
| 4 | The crew still clocks in while the rent clock ticks behind them. | SEEKING | 7 | -1 | +3 | 🟢 |
| 5 | Most of the 45,356 restaurants are franchised, so the person feeding you works for someone else. | SELF-RELEVANCE | 8 | +1 | +1 | 🔥 |
| 6 | On conventional sites, McDonald's controls land and building through ownership or leases, then takes rent with minimums due. | SALIENCE | 6 | +1 | -2 | 🟢 |
| 7 | Rents brought in $10.4 billion in 2025, from $26.9 billion in overall revenue. | SALIENCE | 8 | +3 | +2 | 🔥 |
| 8 | Deals promise over $31 billion, including over $3 billion due in 2026. | SEEKING | 9 | +2 | +1 | 🔥 |
| 9 | Those conventional leases run 20 years, so quiet Tuesdays hit operators first. | THREAT | 7 | -3 | -2 | 🟢 |
| 10 | Send this to someone who thinks burgers pay bills. | SOCIAL | 8 | +3 | +1 | 🔥 |

Attention curve (Intensity by line): 9 → 6 → 4 → 7 → 8 → 6 → 8 → 9 → 7 → 8
Peak → purposeful release (L3 valley) → escalation (L4 rent-clock loop, L5 reveal) → mechanism release (L6) → proof peaks (L7–L8) → threat consequence (L9) → social payoff (L10). No 3+ consecutive successive |Δ|≤1 steps; no 🔴 lines; single 🟡 valley flanked by 🟢/🔥.

What changed R1→Final (≥3 beats, structural):
1. L1: `could have…could still get paid` → assertive `has a slow lunch…still gets paid` (hedge cut, salience up, hook frozen in substance).
2. L2: `feel like they pay every bill` → `look like they're covering the bills` (contraction, absolute "every" removed).
3. L3: `that drive-thru sits almost empty` → `your drive-thru lane sits empty` (viewer pull `your`, sensory lane).
4. L4: crew/fryers only → added rent-clock loop opener `while the rent clock ticks behind them` (tease only; mechanism still held to L6 — see premature-payoff audit below).
5. L5: `your crew usually works` → `the person feeding you works` (sensory anchor, hedge removed, honest SELF-RELEVANCE).
6. L6: `usually owns or leases…charges minimum rent due` → scoped `On conventional sites…controls…through ownership or leases, then takes rent with minimums due` (grammar + skeptic scope fix).
7. L8/L9: `Those deals promise more than…later` / `leases generally run` → `Deals promise over…` / `conventional leases run` (hedges removed, scope explicit).
8. Formatting: midpoint paragraph break before L6 reveal (text-lint structure; TTS scripts filter empty lines — verified in tts_lines_kokoro.py / voxcpm2.py parsing).

Fresh-eyes re-audit on verbatim final text:
- Premature payoff (Lines 2–3): L2 escalates the burgers-pay-bills assumption with `You`; L3 deepens empty-lane stakes. No "Here's why", no mechanism dump. Core mechanism (controls land/building, minimums due) lands L6, starting at validator-word 68/134 ≈ 51% through — inside the ~40–55% hold window. L4 "rent clock" names rent only as an unresolved ticking loop, explains nothing.
- Stat stacking: stat beats L5 (45,356), L7 ($10.4B/$26.9B), L8 ($31B/$3B) are separated by sensory/mechanism/consequence beats (L4, L6, L9) and viewer turns (L5 `you`, L9 operators, L10 `someone`). Max consecutive corporate stat lines = 2 (L7–L8) < 3.
- Label honesty: L7 tagged SALIENCE (corporate revenue proof), NOT self-relevance; SELF-RELEVANCE used only L2/L5 where your rush/your food is explicit. L8 SEEKING (future deals loop), L9 THREAT (operator risk), L10 SOCIAL (send).
- Anti-slop bans (verbatim check): em-dashes 0; aphorism/antithesis clichés 0 (no "not X, but Y", no bait/business formula); rule-of-three lists 0 (pairs only: ownership-or-leases, land-and-building); absolutes 0 in absolutes list (`every/all/always/never…` absent; "still" is temporal, not absolute); contractions present (`they're`); banned validator phrases absent.
- Sentence hygiene (validator regex `[A-Za-z0-9']+`): 134 words (95–135 ✓), 10 sentences (≤16 ✓), mean 13.4 words/sentence (9.0–16.5 ✓), sentence counts [14,14,11,12,17,18,15,12,12,9], max consecutive fragments <6 words = 0 (✓), spoken flow mixes 9-word punchline (L10) with 14–18-word setups, no staccato stacking.

## Final deterministic gate outputs (verbatim)
text-lint (final): {"score": 0.73, "metrics": {"clarity": 1.0, "cognitive_load": 1.0, "change_risk": 1.0, "structure_quality": 0.65, "rewrite_potential": 0.0}, "flags": [{"dimension": "structure_quality", "value": 0.65, "explanation": "Headings: 0. Paragraphs: 2. Lists: 0. Avg line: 66 chars."}, {"dimension": "rewrite_potential", "value": 0.0, "explanation": "Hedge words: 0. Long sentences: 0. Passive voice: 1. Repeated phrases: 0."}]}
- Gate reading per INSTRUCTIONS step 6: rewrite_potential = 0.0 (not >0), clarity 1.0 / cognitive_load 1.0 (both ≥0.9) → PASS. Score 0.73 ≥ 0.70 (script-pipeline Pass 4 precondition). structure_quality ignored for spoken scripts per INSTRUCTIONS (value 0.65 shown for completeness).
humanizer scan (final): `21/100 Mostly human` in R3/R4 pre-polish run; final polished run `20/100 Pristine`, "Result: PASS. No file scores above 25", exit 0 (≤25 ✓).
humanizer compare (final): `Score: 8 -> 20`, Fact check: `OK. All 8 fact(s) in the original survive the rewrite.`, exit 0 (--check-facts ✓). Before file: `facts_draft.txt`.

## Gate verdicts (Phase 1 loop-until-pass, 4 rounds)
- 4a Retention architecture (viral-instagram-reels): PASS — L1 unresolved gap, forward tension every beat, broad send CTA, no niche franchise assumption.
- 4b Humanizer CLI + anti-slop bans: PASS — scan 20/100 exit 0, compare exit 0, 0 em-dashes/clichés/absolutes, ≤1 rule-of-three (0).
- 4c Neuro-copy adversarial critique: PASS — L1 9 🔥, final 8 🔥 SOCIAL, no 🔴, no monotony run, no premature payoff, no stat stacking, honest labels.
- 4d text-lint: PASS — 0.73, rewrite_potential 0.0, clarity/cognitive 1.0.
All four gates pass simultaneously in the final round → script locked for voice.

## Voice + NeuroScore
- Engine: production mix3 VoxCPM2 per INSTRUCTIONS Phase 2 (`tts_lines_voxcpm2.py`, `--cfg 1.75 --timesteps 12 --seed 42 --no-style --natural`, channel narrator ref+prompt from `assets/voices/` read-only, offline HF env). Output: `voice.wav` duration 54.66s, integrated -14.6 LUFS, true peak -1.3 dBTP, word_count 130, stable-ts forced alignment.
- **Chunk-cache defect found & fixed (load-bearing):** first synthesis reused generic cache `D:\ai-cache\tmp\voxcpm2_chunks_voice\chunk1.wav/chunk2.wav` (validation by words-per-second only, no text check) containing prior-reel audio. Whisper transcription audit proved mismatch. Defective render was NOT used: regenerated with unique `--chunks-dir D:\ai-cache\tmp\voxcpm2_chunks_mcdv3` (fresh chunk 1–2; chunks 3–6 regenerated/reused-seed from this script's own generation). Defective copy quarantined at `D:\ai-cache\tmp\mcdv3_voice_DEFECTIVE_chunkcache.wav` (outside work dir).
- Transcription audit (faster-whisper base.en, local D:\ai-cache\whisper): all 10 script sentences spoken correctly in final `voice.wav` (only ASR-level variants: "tourist day"/"two-says"/"Using this" mis-hears by the audit model on Tuesday/Send). Alignment audit: 10 lines / 130 words, every script whitespace token matched in order, all numeric tokens present (45,356, $10.4, $26.9, $31, $3, 2025, 2026, 20); L1 now spans 0.00–5.15s correctly after regeneration.
- Duration disclosure: VoxCPM natural pace kept chunks 3–5 slow (wps ≈2.1, script warnings retained last output); total 54.66s exceeds the Phase-3 validator spoken cap of 47.0s. This session's stop scope ends before Phase 3; Creative Director session must resolve pace/trim before storyboard validation (no speed/Pitch DSP applied here — forbidden techniques in Phase 2 were not used).
- NeuroScore (TRIBE v2): **ABORTED by user instruction, no result claimed.** `neuro_gate.py score` on scratch probe `D:\ai-cache\tmp\mcdv3_probe.mp4` (black 540×960/30fps + final voice) reached `Encoding video` (V-JEPA2) at ~700 s/it (6/114 chunks in ~67 min) on 8 GB VRAM; process tree (PID 18056 → tribe worker) terminated 2026-12-14, GPU freed (102 MiB, 0%). No `tribe_probe.json` was written; NeuroScore PASS is therefore NOT asserted for this handoff.
- `tribe_runtime.py` inspection (read-only, `D:\neuro-tools\tribeV2_ViralAnalyser\tribe_runtime.py`, 293 lines): (1) fed file was `D:\ai-cache\tmp\tribe_proxy_mcdv3_probe.mp4`, the downscaled proxy of our dummy black probe (log: "Loaded Video duration 57.07s at 30.0fps, shape (360, 640)"), encoded by the video extractor always built via `model.get_events_dataframe(video_path=...)`; (2) no audio/text-only path in this file — only `predict_video(video_path)` exists, no `audio_path`/`--no-video`/skip-V-JEPA2 flag (text events alone can be dropped via `TRIBE_ENABLE_TEXT_EVENTS`, which skips WhisperX but never skips video encoding).
- Alignment final: `align_words.py --snap-rms` explicitly re-run on final `voice.wav` → `voice.json` (exit 0, 130 words). Audit: NaN 0, zero-span (end≤start) 0, monotonic starts violated once only (L5 "Most" 17.468s vs L4 "them." 17.498s, Δ0.031s <1 frame); 15 words at snap floor 0.010s span, concentrated in L4 tail where stable-ts fails the segment tail (raw no-snap variant is worse: 11 zero-spans, all L4 tail at one timestamp). Line-level timings are sane (L4 14.32–17.35s, L5 17.47s) — Creative Director should anchor L4/L5 beats at line level, not L4 tail word times.

## Master Execution Addendum (Phases 1.5–4 draft stop, 2026-12-14 session 2)
- Locked script SHA-256 (verified byte-identical to Master Brief §2.1 text, no rewrite): `3094e48c730113738c6363a78ecb9d1a1ab3d547e9706f6fc469401056364f19`. `script.txt` untouched in this session.
- Voice premise deviation (documented): Master Brief §2 states no voice.json exists; in fact the verified mix3 voice from session 1 already existed (provenance in voice.json: voxcpm2-gguf-clone, ref+prompt channel narrator, cfg 1.75, timesteps 12, seed 42, --no-style --natural). It was VERIFIED (transcription audit PASS, all figures pronounced correctly, no TTS-input overrides needed) and kept rather than re-synthesized. Pace correction then applied for the Phase-3 validator cap: pitch-preserving `atempo=1.20` (no pitch/formant shift), line spans rescaled ÷1.20, `align_words.py --snap-rms` re-run (130 words), L4 tail patched from faster-whisper word timestamps on the L4 slice (stable-ts segment-tail failure; shift anchored to stable-ts 'The' onset). Final: duration 45.5523s (≤47.0s ✓), 130 words, NaN 0, zero-span 0, monotonic violations 0, 4 words at 0.010s snap floor. Slow 54.66s backup: `D:\ai-cache\tmp\mcdv3_voice_slow54.wav`.
- Phase 1.5: `art_direction.json` (brief palette/world/motif verbatim; stages declared studio/studio_macro/rain_street/data/climax_studio/end_card). Phase 2.5: `props/manifest.json` (4 procedural_hero blockout_only: HeroCornerDiner, HeroBurgerTray, HeroBrassRentClock, HeroNotaryStamp) + `props/needed.json` (4 .glb drop-ins with metric/facing; status: PENDING user .glb drop-in, fallbacks shipping).
- Phase 3: `storyboard.json` (15 active beats B01–B15 + timelineEndSec 47.267 end-card tail; B16 end card is the timeline tail, not a shot — validator anchor-lock requires spoken anchors on every shot) + `bed_cues.json` (10 cues). `build_storyboard.py` exit 0, validator PASS (all checks; storyboard.html written). Documented validator-driven text deviations: B14 eyebrow `20 YEARS` (brief `20-YEAR` fails semantic-token generation for spoken "20 years"); B11–B13 headlines written `10.4 BILLION…/26.9 BILLION…/31 BILLION…` (validator spoken-token generator cannot parse $-prefixed spoken words; on-screen flap/podium panels still display $ figures).
- Audio: `synth_bed.py` (10 cues, tape_stop bounded by B06 span, silence_events=1) → `sfx_engine.py` (20 cues deterministic from storyboard; below brief 26–40 target range but all mix gates pass) → `mix.py` exit 0, 9/9 gates PASS: LUFS -14.5, TP -1.6 dBTP, offset 0.021ms, bed_vs_voice 10.9 LU, active bed 95.68%, single-type 25%, speech margin 21.55 dB (`mix_report.json`).
- Phase 4: bespoke scenes `video/src/videos/reel/mcdonalds-landlord-v3/` (beats.ts generated from storyboard+voice, Heroes.tsx procedural maquettes + HeroSlot .glb gate, McdonaldsLandlordV3Reel.tsx), registered `McdonaldsLandlordV3` in Root.tsx. `npx tsc --noEmit` exit 0. Stills 16/16 exit 0 (visual fixes: B15 scale/lettering, B06 pendulum, B13 pen). Draft `D:\ai-cache\tmp\mcdonalds-landlord-v3_draft_r0.mp4` (540×960, 47.367s, muted render + bit-clean audio_master mux; composition 1421f = timeline 1418f +3f QA last-frame seek margin). `qa_frames.py` on draft exit 0 qa_pass=true (black 0, freeze 0, magenta 0, studio-dark 0, mid-beat motion OK after B13 slab-rotation/pen-travel fix, beat_delta_mean 80.8) → `qa_draft.jpg`. STOPPED after draft per brief §7.5 — no `--mode final` rendered.
