# FreeMilk Opus 5.5 Sandbox Guide

## Active test target: `mcdonalds-v4`
- You are editing a temporary sandbox of a Remotion 4.0.545 + Three.js 9:16 reel.
- Work in `work/mcdonalds-v4/` + `video/src/videos/reel/mcdonalds-v4/` + `video/src/engine/`.
- Read `AGENTS.md`, `style-rules.md`, and `video/src/engine/index.ts` before editing.
- Never use `useFrame()`, `Math.random()`, or `Date.now()` — `useCurrentFrame()` only.
- Import only `video/src/engine/` primitives; never copy scenes from another reel.

## Locked Track A inputs — do NOT edit
- `work/mcdonalds-v4/script.txt`
- `work/mcdonalds-v4/voice.json`
- Local `voice.wav` stays on the user's PC (gitignored, never uploaded).

## Deliverables you create for `mcdonalds-v4`
- `work/mcdonalds-v4/art_direction.json`
- `work/mcdonalds-v4/storyboard.json`
- `work/mcdonalds-v4/bed_cues.json`
- `work/mcdonalds-v4/cues.json`
- `video/src/videos/reel/mcdonalds-v4/` (composition + heroes + beats)
- Register composition `McdonaldsV4` in `video/src/Root.tsx`.
- Match `voice.json` duration + `>= 1.2s` ring tail.

## How the render bridge works
- Always `git pull` before editing so you read the latest bridge feedback.
- Read `freemilk_feedback/RENDER_RESULT.md` and `freemilk_feedback/qa_sheet_draft.jpg`.
- Pushing to `main` (without `[render-bridge]` in the commit message) triggers the PC bridge.
- Bridge chain: `tsc --noEmit` -> `validate_storyboard.py` ->
  `synth_bed.py` + `sfx_engine.py` + `mix.py` (9/9 gates) ->
  `render_reel.py --mode draft` -> `qa_frames.py`.
- Bridge resolves the composition ID from the slug in `Root.tsx` (PascalCase of slug).
- Results are pushed back to `main`: `freemilk_feedback/RENDER_RESULT.md` + `qa_sheet_draft.jpg`.
- Mobile preview `draft_preview.mp4` is pushed to the `preview-media` branch.
- Commits containing `[render-bridge]` never re-trigger the bridge (loop guard).

## Repo rules
- Bridge defaults to `-Slug mcdonalds-v4` (overridable with `-Slug <slug>` / `-Comp <Id>`).
- Never commit `*.wav`, `*.mp4`, `*.glb`, `node_modules/`, or `assets/voices/`.
- Those files are local-only on the user's PC and are gitignored by design.
- If Gate 2.5 fails, fix the missing `bed_cues.json` / `cues.json` input it names.
