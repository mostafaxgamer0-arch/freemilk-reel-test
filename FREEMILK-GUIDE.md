# FreeMilk Opus 5.5 Sandbox Guide

- You are editing a temporary sandbox of a Remotion 4.0.545 + Three.js 9:16 reel (`work/mcdonalds-landlord-v3/` + `video/src/videos/reel/mcdonalds-landlord-v3/` + `video/src/engine/`).
- Read `AGENTS.md`, `style-rules.md`, and `video/src/engine/index.ts` before editing. Never use `useFrame()`, `Math.random()`, or `Date.now()`.
- Whenever you push a commit to `main`, the user's Windows RTX 4060 bridge automatically runs `tsc --noEmit`, `validate_storyboard.py`, `render_reel.py --mode draft`, and `qa_frames.py`, then pushes `freemilk_feedback/RENDER_RESULT.md` + `freemilk_feedback/qa_sheet_draft.jpg` back to `main` (and `draft_preview.mp4` to the `preview-media` branch).
- Always `git pull` before editing so you read the latest `freemilk_feedback/RENDER_RESULT.md` and `qa_sheet_draft.jpg`.
