# AGENTS.md — Studio Operating Map (System v2.5, Two-Brain)

## 1. Studio Role & Two-Brain Split

`D:\ins quality` builds 9:16 3D motion-design Instagram Reels with:
- **Render stack:** Remotion `4.0.545`, `@remotion/three`, Three.js.
- **Voice:** local VoxCPM2 `mix3` (locked channel narrator reference + prompt assets in `assets/voices/`).
- **Audio:** procedural bed `synth_bed.py`, visual-causality SFX `sfx_engine.py`, 9-gate mastering `mix.py` → `audio_master.wav`.
- **Deterministic QA:** `validate_storyboard.py`, `qa_frames.py`.
- **Division of labor:** Track A (OpenCode) locks research, script, and voice; the user's Gemini Creative Director session turns that handoff into the approved Gemini Master Director Prompt; Track B (OpenCode) builds, masters, and drafts the reel from that prompt.
- **Hard stops:** Track A ends at HARD STOP 1 (handoff bundle); Track B Phase 4 ends at HARD STOP 2 (human video audit before `--mode final`).

**Two-Brain Workflow**
- **Track A — OpenCode Phase 0–2:** Live research → `antialgorithm` + `neuro-copy` + `humanizer-skill` script loop → VoxCPM2 `mix3` voice + `--snap-rms` word alignment → **HARD STOP** and print the Gemini Creative Director handoff bundle.
  - Artifacts: `work/<slug>/brief.md`, `facts_draft.txt`, `script.txt`, `voice.wav`, `voice.json`.
  - Do not create `art_direction.json`, `storyboard.json`, `bed_cues.json`, or Remotion scenes in Track A.
- **Track B — OpenCode Phase 3–4 & 6:** Execute the user's approved **Gemini Master Director Prompt** verbatim (disable `antialgorithm`) → build `art_direction.json`, `storyboard.json`, `props/needed.json`, engine-based scenes, and 9-gate `audio_master.wav` → pass `validate_storyboard.py`, `--mode stills`, `--mode draft`, and `qa_frames.py` → **HARD STOP** for human video audit before `--mode final`.
  - Artifacts: `work/<slug>/art_direction.json`, `props/manifest.json`, `props/needed.json`, `storyboard.json`, scenes under `video/src/videos/reel/<slug>/`, `audio_master.wav`, draft MP4 + QA sheet.
  - `--mode final` (`1080x1920`) happens in Phase 6 only after explicit user approval of the draft.
  - Phase 5 (external/cloud TRIBE v2) is optional and ask-first; Phase 6 adds `contact_sheet.py`, final `qa_frames.py`, `ffprobe`/`ebur128` verification, and one `moves.py add` signature-move log.

## 2. Environment & Hardware Invariants (Every Shell Command)

- **OS/GPU:** Windows; NVIDIA RTX 4060 Laptop GPU (**8 GB VRAM**).
- **Shell:** run commands from `D:\ins quality` in PowerShell; quote paths containing spaces.
- **Toolchain:** Python environment on `D:`, Node/`npx`, ffmpeg/ffprobe; Chromium ANGLE WebGL stays configured in `video/remotion.config.ts`.
- **Drive `D:` is FAT32:** strict 4.0 GiB max file size; **zero symlinks, hardlinks, or junctions** (plain file copies only).
- **Offline HF lock** (every ML / TTS / alignment command):
  ```powershell
  $env:HF_HOME='D:\ai-cache\huggingface'; $env:HF_HUB_OFFLINE='1'
  ```
  Zero ML model downloads; zero caches or temp renders on `C:`.
- **`antialgorithm` state lock** (every `moves.py` or `seed.py` call):
  ```powershell
  $env:XDG_STATE_HOME='D:\ins quality\.state'
  ```
- **Per-reel TTS chunk cache:** always pass explicit `--chunks-dir D:\ai-cache\tmp\voxcpm2_chunks_<slug>` to `tts_lines_voxcpm2.py` to prevent chunk-cache collisions across reels.
- **Temp & cache discipline:** HF cache, Whisper models, TTS chunks, debug/stills/draft renders, and QA temp frames all stay under `D:\ai-cache\`; `antialgorithm` history stays in `D:\ins quality\.state\antialgorithm\`.
- **Render scratch:** debug, prop-check, stills, and draft renders default to `D:\ai-cache\tmp\` unless the user specifies `--out` inside the active `work/<slug>/`.
- **No downloads:** Hugging Face, Whisper alignment models, and TTS chunk caches all resolve under `D:\ai-cache\`; never trigger a model fetch.

## 3. Source-of-Truth & Precedence Map

- **Workflow & CLI contracts:** `.opencode/INSTRUCTIONS.md` — read the relevant track section before executing.
  - Track A command: `.opencode/commands/track-a.md`; Track B command: `.opencode/commands/track-b.md`.
- **Track precedence:** hard stops and track entry rules in `.opencode/INSTRUCTIONS.md` always win; the Gemini Master Director Prompt governs Track B art direction and scene design only.
- **Validation boundary:** `validate_storyboard.py` does not validate `bed_cues.json` or `cues.json`; `synth_bed.py`, `sfx_engine.py`, and `mix.py` are authoritative for those.
- **Visual, motion & safe-zone standards:** root `style-rules.md` overrides `.agents/skills/motion-craft/references/style-rules.md` where they differ.
- **Numeric pass gates:** enforcing scripts are always authoritative over prose:
  - `scripts/validate_storyboard.py`
  - `scripts/mix.py`
  - `scripts/synth_bed.py`
  - `scripts/qa_frames.py`
- **Reusable 3D engine:** `video/src/engine/`
  - Stages & direction: `StudioStage`, `DataStage`, `CameraRig`, `GlbProp`, `EditorialOverlay`, `looks.ts`, `math.ts`.
  - Data archetypes (`video/src/engine/data/`): `LotMatrix3D`, `SplitFlapBoard`, `FilingHighlightCard`, `PodiumCompare3D`, `TimelineStage3D`.
- **Startup & startup config:** root `opencode.json` — project config (`$schema`, `compaction` auto + prune, ordered `permissions` guardrails). Read it before assuming an edit is allowed.
- **Scoped agents:** `.opencode/agents/` — `track-a` (Phase 0–2, edits `work/*` only), `track-b` (Phase 3–4 & 6, no research tools, no `antialgorithm`), `@verifier` (read-only auditor, invoked fresh before each hard stop; returns a `PASS / FAIL` table).
- **Slash commands:**
  - `/track-a <slug> <topic>` — Phase 0–2 research, data room, humanized script lock & `mix3` voice.
  - `/track-b <slug>` — implement the approved Gemini Master Director Prompt (Phase 3–4 + draft audit).
  - `/handoff <slug>` — checkpoint gates, changed files, next command, and open errors into `work/<slug>/HANDOFF.md` before a fresh session.
- **Production assets:** `assets/sfx/` (24 WAVs) and `assets/voices/` (`mix3` narrator reference + prompt files).
- **Anti-clone rule:** import only `video/src/engine/` primitives; never copy scene/shot files or `work/<slug>/` artifacts from another reel.
- **Supporting references:** `opencode.json` (project config + permission guardrails), `.opencode/agents/` (`track-a`, `track-b`, `@verifier`), `.opencode/PIPELINE-DIAGRAM.md` (data flow + PowerShell gates), `.agents/skills/` (craft skills), `.opencode/skills/antialgorithm/` (Phase 0–1 only).

## 4. Three-Tier Boundaries (`Always / Ask First / Never`)

### Always
- Lock voice + word alignment (`work/<slug>/voice.wav`, `work/<slug>/voice.json`) before writing Remotion code.
- Pass explicit `--master-out work/<slug>/audio_master.wav` to `mix.py` and `--audio work/<slug>/audio_master.wav` to `render_reel.py`.
- Render via `--gl=angle --concurrency=2` (`--image-format=jpeg`).
- Pass `--chunks-dir D:\ai-cache\tmp\voxcpm2_chunks_<slug>` on every `tts_lines_voxcpm2.py` call.
- Run `npx tsc --noEmit` (in `video/`), `validate_storyboard.py`, `mix.py` (9/9 gates), and `qa_frames.py` before any audit handoff.
- Verify `--mode stills` with `qa_frames.py` before `--mode draft`, then proceed directly to `--mode draft` once stills pass (unless the user requested storyboard-only review).
- Use `--lib assets/sfx` on `mix.py` and keep production audio assets under `assets/`.
- Respect both hard stops: Track A (Gemini Creative Director handoff bundle) and Track B (human video audit of the draft MP4 before `--mode final`).
- Keep `D:` copy-only: plain file copies for `.glb` props (`work/<slug>/props/` → `video/public/props/<slug>/`) and all assets.

### Ask First
- Running external/cloud TRIBE v2 scoring (Phase 5).
- Promoting `--mode draft` to `--mode final` (`1080x1920`).
- Editing locked `work/<slug>/script.txt`, `voice.wav`, or `voice.json` after Track A.
- Editing any shared engine primitive in `video/src/engine/` or shared script in `scripts/`.
- Installing new dependencies or changing render configuration.
- Falling back to `tts_lines_kokoro.py` (optional fast draft fallback only, never default production TTS).

### Never
- NEVER run local `neuro_gate.py score` or `score-batch` automatically — external `tribe_runtime.py` is video-only V-JEPA2-Giant with no audio/text-only mode and overflows 8 GB VRAM for 20+ hours.
- NEVER modify protected paths: `assets/voices/`, `video/remotion.config.ts`, shipped reel folders outside the active `work/<slug>/`, or external `D:\neuro-tools\tribeV2_ViralAnalyser\tribe_runtime.py`.
- NEVER copy scene/shot files from another `work/<slug>/` or `video/src/videos/reel/<other-slug>/`.
- NEVER use `useFrame()`, `Math.random()`, or `Date.now()` inside `video/src/engine/` or reel scenes — 100% `useCurrentFrame()` determinism.
- NEVER run `antialgorithm` (or its `rough.py` / `check.py` / `visuals.md`) during Track B engineering.
- NEVER blur readable headlines or render bottom karaoke subtitles alongside kinetic upper titles.
- NEVER store caches or temp renders on `C:`, and NEVER alter locked `script.txt`, `voice.wav`, or `voice.json` during Track B unless explicitly instructed.
- NEVER hand-wave a failing validator (`validate_storyboard.py`, `mix.py`, `synth_bed.py`, `qa_frames.py`).
- NEVER use unchamfered primitive boxes as hero blockouts or generic mismatched CC0 `.glb` props.
- NEVER run destructive git operations inside `.opencode/skills/antialgorithm/` (it has its own `.git/` directory).
