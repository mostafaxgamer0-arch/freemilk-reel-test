# HANDOFF — mcdonalds-landlord-v3 (System v2.5 draft-stop handoff)

## 1. Completed Gates
- `validate_storyboard.py`: PASS via `build_storyboard.py` exit 0 (15 beats B01–B15, `timelineEndSec` 47.267s, `caption_mode=editorial_supers`; `storyboard.html` written).
- `mix.py`: exit 0, 9/9 gates PASS (`mix_report.json`: LUFS -14.5, true peak -1.6 dBTP, SFX offset 0.021 ms, bed-vs-voice 10.9 LU, active bed 95.68%, single type 25.0%, spacing 190 ms, speech margin 21.55 dB).
- `npx tsc --noEmit`: exit 0 (run in `video/`); stills 16/16 exit 0.
- `qa_frames.py` (draft): exit 0, `qa_pass=true` — black 0, freeze 0, magenta 0, studio-dark 0, mid-beat motion OK, `beat_delta_mean` 80.8 → `work/mcdonalds-landlord-v3/qa_draft.jpg`.

## 2. Files Created / Modified So Far
- Work: `brief.md`, `script.txt`, `facts_draft.txt`, `voice.wav`, `voice.json`, `art_direction.json`, `props/manifest.json`, `props/needed.json`, `storyboard.json`, `storyboard.html`, `bed_cues.json`, `bed.wav`, `cues.json`, `sfx.wav`, `audio_master.wav`, `mix_report.json`, `qa_draft.jpg` (all under `work/mcdonalds-landlord-v3/`).
- Code/composition: `video/src/videos/reel/mcdonalds-landlord-v3/` (`beats.ts`, `Heroes.tsx`, `McdonaldsLandlordV3Reel.tsx`); `video/src/Root.tsx` registered `McdonaldsLandlordV3`.
- Draft: `D:\ai-cache\tmp\mcdonalds-landlord-v3_draft_r0.mp4` (540x960, 47.367s, 16,334,197 bytes, 1421 frames).
- Persistent audit copy (2026-12-15): `work/mcdonalds-landlord-v3/mcdonalds-landlord-v3_draft.mp4` (byte-identical, SHA-256 `51DDAFD0582595C398AAFDCF79BA73802793B5A2F8AE324455B1FB1BF7266BBD`); `qa_sheet_draft.jpg` written via `qa_frames.py` (exit 0, `qa_pass=true`).
- Re-verified at HARD STOP 2 return (2026-12-15): `validate_storyboard.py` PASS 105/105; `qa_frames.py` on draft PASS (`beat_delta_mean` 80.8, black/magenta/studio-dark/freeze = 0).
- Instruction layer (this session): `AGENTS.md`, `.opencode/INSTRUCTIONS.md`, `.opencode/commands/track-a.md`, `.opencode/commands/track-b.md`, `.opencode/START-PROMPT.md`, `.opencode/PIPELINE-DIAGRAM.md`.

## 3. Next Unfinished Step / Open Error Trace
- **HARD STOP 2 — human video audit of the draft** `D:\ai-cache\tmp\mcdonalds-landlord-v3_draft_r0.mp4` (do NOT run local TRIBE, do NOT render `--mode final`): return clickable draft path, beat-to-VO table (`beat | startSec | anchorPhrase | eyebrow | headline | stage`), gate metrics above, `props/needed.json`, untouched-path confirmation.
- After explicit approval: drop final `.glb`s → `--mode prop-check` → `--mode final` 1080x1920 → `contact_sheet.py` + `qa_frames.py` + `ffprobe`/`ebur128` (`-15.0..-13.5 LUFS`, peak `<= -1.5 dBTP`) → `moves.py add`.
- Open error trace: **none**. TRIBE probe was aborted by user (V-JEPA2 stalled ~700 s/it on 8 GB VRAM); no NeuroScore result claimed.

## 4. Locked Constraints Still Pending
- 4 sculpted `.glb` heroes pending user drop-in (`hero_corner_diner`, `hero_burger_tray`, `hero_brass_rent_clock`, `hero_notary_stamp`; metrics/facing in `props/needed.json`): plain FAT32 copy to `video/public/props/mcdonalds-landlord-v3/`, verify each with `render_reel.py --mode prop-check`, enable `useGlbProps` so `HeroSlot` auto-overrides `blockout_only` maquettes with zero scene rewrites.
- Phase 6 final master + contact sheet + final QA/loudness proof + signature-move log await explicit draft approval; `--mode prop-check` and `--mode final` not yet run.
- Locked script SHA-256 `3094e48c730113738c6363a78ecb9d1a1ab3d547e9706f6fc469401056364f19`; preserve `script.txt`, `voice.wav`, `voice.json` unless explicitly instructed.
