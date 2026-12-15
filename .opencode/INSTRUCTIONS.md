# OpenCode Instructions — System v2.5 Two-Brain Playbook

## Header & Two-Brain Map

- **Track A — Research, Script Lock & Voice Alignment (Phase 0–2):** live research → scope-locked `antialgorithm` framing → Hook Tournament + loop-until-pass humanized script lock → VoxCPM2 `mix3` production voice + `--snap-rms` word alignment → **HARD STOP 1** (print Gemini Creative Director handoff bundle).
- **Track B — Execute Gemini Master Director Prompt (Phase 3–4 & 6):** approved Gemini Master Director Prompt verbatim (`antialgorithm` disabled) → art direction + hero props + storyboard validation → engine scenes + 9-gate `audio_master.wav` + `--mode stills` → `--mode draft` + `qa_frames.py` → **HARD STOP 2** (human video audit).
- **Phase 5 — Optional External / Cloud TRIBE v2:** ask first; never auto-run locally.
- **Phase 6 — Final `1080x1920` Master & Move Log:** only after explicit user approval of the Phase 4 draft audit.
- **Hard-stop contract:** both stops require explicit user action — never auto-advance from Track A into storyboard/Remotion work or from the draft audit into `--mode final`. Invoke the read-only `@verifier` subagent before each stop, and use `/handoff <slug>` to write `work/<slug>/HANDOFF.md` before opening a fresh session.

---

## TRACK A — Research, Script Lock & Voice Alignment (Phase 0–2)

### Phase 0: Preflight, Live Research & `antialgorithm` Check

1. **Preflight:** run `python scripts/neuro_gate.py preflight`. Note: preflight checks legacy Kokoro/`sfx-kit` paths alongside CUDA/ffmpeg/D: paths; production SFX is `assets/sfx/` with 24 WAVs and production TTS is `tts_lines_voxcpm2.py`.
2. **Live research (mandatory):** verify live research via `websearch`; if it fails (`HTTP 402` or unavailable), fall back to `browse` MCP or primary SEC EDGAR/IR filings. **Hard-stop** if all live research paths fail. Prefer the most recent primary filing (latest 10-K / IR release) over older summaries, and log live URLs in `work/<slug>/brief.md`.
3. **Scope-locked `antialgorithm` (Phase 0–1 ONLY):**
   ```powershell
   $env:XDG_STATE_HOME='D:\ins quality\.state'
   python .opencode/skills/antialgorithm/scripts/moves.py
   ```
   State the obvious default explainer angle in 1 line, reject it and reject lazy opposites, then anchor the hook + ending to a concrete subject fact. Never use `rough.py`, `check.py`, or `visuals.md`.
   Do not install `cairo`/`cairosvg`; `seed.py` and `moves.py` are Python 3 standard library only, and `antialgorithm` state stays in `D:\ins quality\.state\antialgorithm\`.

### Phase 1: Hook Tournament & Loop-Until-Pass Humanized Retention Gate (Max 5 Rounds)

1. **Load skills:** `.agents/skills/neuro-copy/` (required), `.agents/skills/viral-hooks/`, `.agents/skills/viral-instagram-reels/`, `.agents/skills/viral-captions-and-ctas/`, `.agents/skills/script-pipeline/`, `.agents/skills/humanizer/`, and `.agents/skills/kallaway-consultant/` as relevant.
2. **4-candidate Hook Tournament:** generate 4 distinct Line-1 candidates from different psychological triggers, score each on `SALIENCE` / `SEEKING` / `SELF-RELEVANCE` (0–10); the winner (`>= 8`) opens an unresolved curiosity gap without spoiling the payoff.
3. **Write `work/<slug>/brief.md`:** thesis, live-cited facts + URLs, Hook Tournament table, Round 1 + Final Round verbatim 7-channel neuro-copy tables (`# | Verbatim Line | Dominant channel | Intensity | Valence | Δ | Flag`), retention critique, and exact gate outputs.
4. **Write `work/<slug>/facts_draft.txt`:** fact baseline for `--check-facts` (every dated number/figure retained from live sources).
5. **Draft `work/<slug>/script.txt`:** `95–135` words, `0` em-dashes, mean sentence length `9.0–16.5` words (`max_consecutive_short_fragments <= 2`), natural spoken flow (no staccato detector-gaming fragments, no aphorism clichés, max 1 rule-of-three, no premature payoff on Line 2, broad-audience CTA).
6. **Run all deterministic gates every round** (up to 5 genuine structural rewrite rounds, never sandbagging Draft 1):
   ```powershell
   node tools/humanizer-skill/cli/index.js scan work/<slug>/script.txt --fail-above 25
   node tools/humanizer-skill/cli/index.js compare --before work/<slug>/facts_draft.txt --after work/<slug>/script.txt --check-facts
   python scripts/neuro_gate.py text-lint --text-file work/<slug>/script.txt
   ```
   Require exit `0` on `scan` (`<= 25/100`) and `compare --check-facts`, and `text-lint` metrics clean (`clarity` / `ambiguity` / `cognitive_load >= 0.9`, `rewrite_potential == 0`; ignore `structure_quality`). Save exact outputs in `work/<slug>/brief.md`.
7. **Rewrite rule:** Draft 1 must be a genuine best effort opening with the tournament winner. Rounds 2–5 require genuine structural upgrades across at least 3 beats (not a 1-phrase tack-on); re-score every line, re-run all gates, and stop at 5 rounds reporting any failing gate honestly.
   - **Retention architecture:** Hook (0–3s) opens an unresolved curiosity gap without spoiling the payoff; every beat earns the next; broad-audience CTA earns saves/sends with no niche assumptions.
   - **7-channel adversarial critique:** reject weak hook (`< 8`), premature payoff on Line 2 (e.g. `"Here's why:"`), dead/filler beats, 3+ consecutive lines within `±1` Intensity, 3+ stat-stacking lines with no viewer-facing (`you`/`your`) turn, weak ending (`< 7`), or inflated channel labels.
   - **Anti-slop bans:** `0` em-dashes, `0` aphorism/antithesis clichés and no repeated metaphor, max `1` rule-of-three list, natural spoken contractions, zero exaggerated absolutes, no 3+ stacked sub-6-word fragments.
   - **Fresh-eyes verification:** test gates against the exact verbatim text in `work/<slug>/script.txt`, never against a summary of intent.

### Phase 2: Production Voice (`mix3`) + Acoustic Word Alignment

1. **Synthesize locked `mix3` narrator voice** with explicit per-slug `--chunks-dir` and offline env locks (`--align` runs automatically; `--snap-rms` defaults to `True`):
   ```powershell
   $env:HF_HOME='D:\ai-cache\huggingface'; $env:HF_HUB_OFFLINE='1'
   python scripts/tts_lines_voxcpm2.py `
     --script work/<slug>/script.txt `
     --out-wav work/<slug>/voice.wav `
     --out-json work/<slug>/voice.json `
     --ref-wav assets/voices/channel_narrator_ref.wav `
     --ref-text assets/voices/channel_narrator_ref.txt `
     --prompt-wav assets/voices/channel_narrator_prompt.wav `
     --prompt-text-file assets/voices/channel_narrator_prompt.txt `
     --chunks-dir D:\ai-cache\tmp\voxcpm2_chunks_<slug> `
     --cfg 1.75 --timesteps 12 --seed 42 --no-style --natural
   ```
2. **Optional fast draft fallback (only if explicitly requested by the user):** `python scripts/tts_lines_kokoro.py --text-file work/<slug>/script.txt --out work/<slug>/voice.wav --timings work/<slug>/voice.json --speed 1.15 --gap 0.26`.
3. **Standalone re-alignment (if ever needed):** `python scripts/align_words.py --wav work/<slug>/voice.wav --voice-json work/<slug>/voice.json` (`--snap-rms` is on by default; decodes via `soundfile` to a 16 kHz mono ndarray to avoid the PyAV crash).
4. **Audit:** spoken proper nouns/numbers — fix via `PRONUNCIATION_OVERRIDES` in TTS only (never corrupt `script.txt`); confirm monotonic `words[]` with 0 NaN / 0 zero-spans.
5. **Forbidden vocal techniques:** DSP pitch/formant shifting, `afftdn`, `dynaudnorm`, internal `silenceremove`, or style prompts.
6. **Voice lock:** keep `assets/voices/` untouched (`channel_narrator_ref.wav/.txt` + `channel_narrator_prompt.wav/.txt` are locked `mix3` refs); alignment must leave monotonic `words[]` with `word`, `start`, `end`, `frame` in `voice.json`.

### HARD STOP 1 — Gemini Creative Director Handoff (MANDATORY)

- **DO NOT** author `art_direction.json`, `storyboard.json`, `bed_cues.json`, or Remotion scenes yet.
- Print the ready-to-paste handoff bundle for the user's Gemini Creative Director session:
  1. Slug + verbatim `work/<slug>/script.txt` + SHA-256 hash.
  2. Verified primary-source fact table + exact citation strings + URLs.
  3. `humanizer-skill` scan/compare + `text-lint` pass summary.
  4. `voice.wav` duration + `voice.json` word count and line/key-phrase timestamps.
  5. Recent `Past Moves:` output from `python .opencode/skills/antialgorithm/scripts/moves.py`.

---

## TRACK B — Execute Gemini Master Director Prompt (Phase 3–4 & Phase 6)

**Track B Entry Rule:** Disable/ignore `antialgorithm` completely. Execute the user's approved Gemini Master Director Prompt faithfully without altering locked `script.txt`, `voice.wav`, or `voice.json` unless explicitly instructed.

### Phase 3: Art Direction, Hero Props, Beat Sheet & Validation Gate

1. **Create `work/<slug>/art_direction.json`:** bespoke 3D world, unique palette (never copied from prior slugs), `>= 2` distinct switched stages (`StudioStage` ↔ `DataStage`), `running_motif.states` (`>= 3` cumulative milestones), `caption_mode: "editorial_supers"` (`karaoke_pill` FAILs).
2. **Create `work/<slug>/props/manifest.json` + `work/<slug>/props/needed.json`** (`>= 4` subject-accurate heroes):
   - **Production ship heroes:** vetted sculpted `.glb` files in `work/<slug>/props/` (plain FAT32 copy to `video/public/props/<slug>/`), verified via `render_reel.py --mode prop-check` (4-angle turntable) and loaded via `GlbProp` / `OverrideOrBlockout`.
   - **Pending `.glb`s / abstractions:** `procedural_hero` for geometric/architectural abstractions or `"blockout_only": true` wired through `OverrideOrBlockout` so dropping a `.glb` auto-overrides with zero scene rewrites. Craft deliberate beveled architectural maquettes (beveled `ExtrudeGeometry`, `LatheGeometry`, inset lit windows, `LookRegistry` micro-grain PBR) — never lazy unchamfered boxes or generic mismatched CC0 `.glb`s.
3. **Create `work/<slug>/storyboard.json`** from Gemini's beat sheet + `voice.json` timestamps:
   - `>= 12` beats (40–50s) / `>= 15` beats (50–60s); `timelineEndSec` hold `>= 1.2s` past voice end (`>= 1.0s` after final subBeat).
   - Top-level `motionLanguage` + per-beat `anchorPhrase` (`startSec` within `[-0.07s, +0.04s]` of exact spoken onset), matching `eyebrow`/`kicker` and `headline` (every year/figure/topic spoken in that same beat), `camera`, `threeJsObjects`, `layers`, `safeZoneBands` (`y=180..1500`), `subBeats`, `dataArchetype` (from the 5 `engine/data/` archetypes — no consecutive repeats, `<= 2` uses/reel, no trend line on `PodiumCompare3D`), cumulative `motifState`, bound micro citation on every quantitative beat, and escalated climax (`cameraPreset` + `sceneState` distinct from beats 1–2).
   - `engine/data/` archetypes: `LotMatrix3D`, `SplitFlapBoard`, `FilingHighlightCard`, `PodiumCompare3D` (categorical only, no trend line), `TimelineStage3D` (chronological only).
4. **Deterministic storyboard build + validation (must exit `0`; note `validate_storyboard.py` does not validate `bed_cues.json` or `cues.json`):**
   ```powershell
   python scripts/build_storyboard.py --storyboard work/<slug>/storyboard.json --out work/<slug>/storyboard.html --audio voice.wav
   ```
5. **Flow rule:** if the user passed a full Gemini Master Director Prompt, proceed directly from `validate_storyboard.py` exit `0` into Phase 4; only pause at `storyboard.html` if the user explicitly requested a storyboard-only review.

### Phase 4: Engine Build, 9-Gate Audio Master, 3-Tier Render & Pre-Audit QA

1. **Build bespoke scenes** in `video/src/videos/reel/<slug>/` importing reusable primitives from `video/src/engine/` ONLY. Enforce: `useCurrentFrame()` determinism (zero `useFrame`/`Math.random`/`Date.now`), Physical Contact Law (`y = targetTopY`), single-label podiums (`revealAtFrame` post-roll, X clamped `±1.55`), timeline node X clamped `±1.85`, no double source footers on `FilingHighlightCard`, light-surface high-contrast `RunningMotifBar`, continuous full-beat camera drift, duration-preserving stage transitions, zero blurred readable headlines. Derive scene `BEATS` and `work/<slug>/events.json` directly from `voice.json` + `storyboard.json` (single source of truth).
2. **Type-check:** `cd video; npx tsc --noEmit` (must exit `0`).
3. **Build `bed_cues.json`** (`synth_bed.py` enforces max `2` true-silence events and `2.0s` dead-air cap; longer spans re-enter as `half_time`), generate visual-causality `cues.json` (~22–45 purposeful cues), and master with explicit `--master-out work/<slug>/audio_master.wav`:
   ```powershell
   python scripts/synth_bed.py --voice-json work/<slug>/voice.json --cues work/<slug>/bed_cues.json --out work/<slug>/bed.wav
   python scripts/sfx_engine.py --voice-json work/<slug>/voice.json --storyboard work/<slug>/storyboard.json --out work/<slug>/cues.json
   python scripts/mix.py work/<slug>/cues.json work/<slug>/sfx.wav `
     --lib assets/sfx --events work/<slug>/events.json --len <duration> `
     --voice work/<slug>/voice.wav --bed work/<slug>/bed.wav `
     --master-out work/<slug>/audio_master.wav --report-json work/<slug>/mix_report.json
   ```
   **All 9 `mix.py` gates must PASS (exit `0`):**
   - `sfx_sync_le_33ms` — worst SFX offset `<= 33 ms`.
   - `lufs_in_range` — integrated loudness `-15.0..-13.5 LUFS`.
   - `true_peak_le_-1.5` — true peak `<= -1.5 dBTP`.
   - `bed_gap_8_13_lu` — active-window bed-vs-voice gap `8.0..13.0 LU`.
   - `active_bed_ratio_ge_70pct` — active bed ratio `>= 0.70`.
   - `sfx_single_type_le_35pct` — max single SFX family share `<= 0.35`.
   - `sfx_non_ticker_density_ok` — `>= 180 ms` spacing, no identical back-to-back sample+pitch, `<= 3 × --beat-count`.
   - `speech_margin_ge_12db` — speech-band margin `>= 12 dB`.
   - `speech_margin_ge_9db` — speech-band margin `>= 9 dB`.
4. **Render via `scripts/render_reel.py`** (`--gl=angle --concurrency=2 --image-format=jpeg`, always passing `--audio work/<slug>/audio_master.wav`):
   1. `--mode prop-check` (if sculpted `.glb` heroes are present) / `--mode debug` as needed.
   2. `--mode stills` → verify via `qa_frames.py` (`--stills-dir <stills_dir> --storyboard work/<slug>/storyboard.json --out work/<slug>/qa_sheet_stills.jpg`).
   3. Proceed directly to `--mode draft` (`540x960` scale 0.5, muted render + bit-clean `audio_master.wav` mux) → run `python scripts/qa_frames.py --video <draft_mp4> --storyboard work/<slug>/storyboard.json --out work/<slug>/qa_sheet_draft.jpg` (must exit `0`: zero black frames, zero magenta fallback pixels, zero murky-void white-stage beats, zero mid-beat camera freezes at 30/60/85% MAD `< 1.8`, zero safe-zone violations). Keep a persistent draft path (`--out work/<slug>/<slug>_draft.mp4`) for the audit return.

### HARD STOP 2 — Human Video Audit (MANDATORY)

STOP here. Do NOT run local TRIBE scoring and do NOT render `--mode final`. Return:
- Clickable draft MP4 path.
- Beat-to-VO audit table (`beat | startSec | anchorPhrase | eyebrow | headline | stage`).
- `validate_storyboard.py` + `mix_report.json` (9/9) + `qa_frames.py` pass metrics.
- `props/needed.json`.
- Untouched-path confirmation.

### Phase 5: Optional External / Cloud TRIBE v2 NeuroScore (Ask First — Never Auto-Run Locally)

`D:\neuro-tools\tribeV2_ViralAnalyser\tribe_runtime.py` is video-only (V-JEPA2-Giant) with no audio/text-only flag and stalls on 8 GB VRAM. Never invoke `neuro_gate.py score` / `score-batch` locally unless the user explicitly commands a detached run; prefer external/cloud GPU scoring on the approved draft MP4.

### Phase 6: Final `1080x1920` Master & Move Log (After User Draft Approval Only)

1. **After user approves `--mode draft`** (and drops any final `.glb` files verified with `--mode prop-check`), render `--mode final` (`1080x1920`, 30 fps, H.264/AAC 256k `+faststart`, bit-clean `--audio work/<slug>/audio_master.wav` mux) with an explicit output path: `python scripts/render_reel.py --mode final --comp <Comp> --audio work/<slug>/audio_master.wav --out work/<slug>/<slug>_final.mp4`.
2. **Verify final master:** run `scripts/contact_sheet.py` + `scripts/qa_frames.py` on the final MP4 and verify `ffprobe` streams + `ebur128` loudness (`-15.0..-13.5 LUFS`, peak `<= -1.5 dBTP`).
3. **Log the shipped reel's signature move once:**
   ```powershell
   $env:XDG_STATE_HOME='D:\ins quality\.state'
   python .opencode/skills/antialgorithm/scripts/moves.py add "<8-12 word signature move>"
   ```
