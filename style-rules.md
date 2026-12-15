# Style Rules — Repo Defaults (GTA 6 / Motion Design Standards)

Active repo style rules for the storyboard-first pipeline. The motion-craft skill
copy (`.agents/skills/motion-craft/references/style-rules.md`) remains the
authoritative craft reference; this file locks the repo-specific defaults that
INSTRUCTIONS.md Phases 2–4 enforce.

## 1. No Bottom Karaoke/Subtitle Tracks (Hard Rule)
- Never render a bottom subtitle track when kinetic upper-frame titles are present.
- Build hooks word by word (crisp rise — **NO blur on readable text**, ever; Remotion `motionBlur` is reserved for `<TransitionSeries.Transition>` cuts only — -3% tracking, no scale pops), then use
  sparse high-contrast key-word supers only in the upper/middle safe zone
  (`y = 180..1500` on `1080x1920`).
- Zero emoji. Zero camera shake. Text on a card title may roll behind a soft
  top/bottom fade; it must never collide with the line under it.

## 2. True 3D Staging & Anti-Repetition Cap (Phases 3-4)
- No single 2D card or prop may occupy the same screen slot for more than
  2 consecutive shots (~25% of runtime max).
- Use distinct visual stages across the reel (e.g., 3/4 3D studio scene in
  `@remotion/three`, macro close-up, dark data stage with dashed grid, spatial
  comparison scene) with real perspective camera moves, shallow depth-of-field
  cues, and 3D card tilt/parallax.
- Use one compact running native device (progress/rule indicator) rather than
  recycling the hero container as a static backdrop.
- Shape-morph every major act transition: outgoing object ~8% anticipation
  squash -> grows/floods next background -> next scene eases in 93%->100%.
- One continuous camera: exponential ease-out opening, then gentle pushes.
  Direction never reverses (<=90 deg turns). Zero dead holds; continuous
  micro-motion on every beat.

## 3. Word-Onset Cadence & On-Screen Source Citations (Phases 2-4)
- Extract word-level timestamps from `voice.json`; major visual beats, supers,
  and SFX must hit exact word onsets. Aim for a visual change or accent roughly
  every 0.5-1.0s; every shot readable in under 2s.
- Every statistic, dollar figure, or estimate on screen MUST carry a clean,
  high-contrast micro source+date label (e.g., `Delta FY2025 10-K`).
- Zero decorative boxes or containers may be rendered blank.

## 3b. Spoken-Voice Anti-Slop Hard Bans (Phase 1, loop-until-pass)
- `0` em-dashes (`—`) in spoken `script.txt`.
- `0` aphorism/antithesis clichés ("X is the bait, Y is the business",
  "not X, but Y") and never the same metaphor twice.
- At most `1` rule-of-three list in the entire script.
- Natural spoken contractions; varied sentence length (short 3-6 word punches
  mixed with longer beats).
- Zero exaggerated absolutes ("through everything", "collect forever").
- Gates run every round: text-lint PASS + humanizer `scan --fail-above 25`
  exit 0 + `compare --check-facts` exit 0 + retention architecture (see
  INSTRUCTIONS.md Phase 1). Loop up to 5 rounds until all four pass together.

## 4. Dynamic Music Storytelling + Layered Sound (Phases 2 & 4)
- Beyond sparse synth clicks: generate/arrange an original procedural/dynamic
  bed (~10 LU under voice; voice >= 12 dB above music+SFX in the speech band).
- Structural sound design: silence/tick on tension beats, drop/lift on
  mechanism & payoff, ringing tail on the end card. `tape_stop_silence`
  dropouts are **bounded to 1.2–2.6s** (max 2 per reel) with smooth musical
  re-entry, so active underscore covers **>= 70%** of runtime (target 72%+).
- Still mastered to `-14.0 LUFS`, `<= -1.5 dBTP`; SFX sync `<= 33 ms`.

## 4b. Narrative Score Events + Dense Word-Synced SFX (Phases 3-4)
- Bed directives (`scripts/synth_bed.py`): `tape_stop_silence` (pitch-drop into
  dead silence + clock tick), `crash_drop` (full beat entry on the anchor word),
  `half_time` (analytical groove shift), `varispeed_down` (dramatic freeze),
  `key_lift` (+1 semitone final act), `ring_tail` (clean sustain under end card).
- Visual-causality SFX (`scripts/sfx_engine.py`): cues fire ONLY from
  editorial events — beat cuts/stage switches (varied soft/tight whoosh,
  never identical twice in a row), hero landings/reveals (thud/stamp/paper),
  data reveals (warm chime/riser), and ultra-quiet `ticker_click` ONLY inside
  explicit counter/split-flap spans (-18..-24 dB). **22–45 purposeful cues**
  per 14-beat reel, >= 180 ms cooldown between non-ticker cues, seeded
  round-robin variants (pitch ±6%). The old 100–250 word-tick quota is dead.
- SFX bank (`assets/sfx/`): 8 organic families (`whoosh_soft`, `whoosh_tight`,
  `thud_architectural`, `paper_flip`, `stamp_lock`, `chime_data`,
  `riser_subtle`, `ticker_click`) × seeded variants, warmly low-passed with
  the 1.2–3.8 kHz speech band gently carved so SFX never fights the voice.
- `mix.py` bed-gap gate is silence-aware: measured over active-music windows
  only, so deliberate dropouts pass while unintended loudness fails.

## 5. Deterministic Layout, Mask & Safe-Zone QA Gate (Phase 4 Pre-TRIBE QA)
Run `scripts/qa_frames.py` on every draft (`r0`, `r1`, `r2`) before TRIBE v2:
3 frames per shot (`start + 0.20s`, midpoint, `end - 0.20s`) plus the end card,
with Instagram Reels safe-zone guide lines overlaid
(top 180px, bottom 380px, right 150px, left 60px at 1080x1920, scaled).

Explicit verification required before scoring:
- Zero text/stamp/barcode collisions
- Zero elements cropped by frame edges
- Zero circular/container mask overflows (`overflow: hidden` on masked fills)
- Zero blank/unpopulated UI boxes
- Zero key text, captions, or focal graphics inside the Instagram red zones
- End card CTA kicker and payoff both high-contrast and centered, zero drift
- Zero black WebGL frames (non-black canvas on every audited frame)
- Zero unintended freezes: >1.0s identical pixels outside the end-card ring tail FAIL the gate (`qa_pass` + exit code enforce it in `qa_frames.py` JSON)
- Frozen-camera check: mean frame-to-frame pixel difference across distinct sampled beats `< 12.0` FAILs (camera/stage must actually progress)
- Bright-cyclorama check: >55% near-black pixels (`luma < 25`) on a white `StudioStage` beat FAILs (murky-void bug)
- Zero magenta missing-prop fallback pixels anywhere FAIL the gate

## 5b. Motion-Engineering Spec (Phase 3-4, kill AI-slop storyboards)
- `storyboard.json` carries a top-level `motionLanguage`: `toneAxis`,
  `enterEase`, `exitEase`, `springConfig` (minimal/zero overshoot on serious
  finance), `baseUnitMs`, `staggerMs`, `holdMinSec >= 0.3s`,
  `transitionFamily` (max 2 types reel-wide), `restraintList`.
- Per-shot engineering fields: `camera {fromPos, toPos, lookAt, fov}`,
  `threeJsObjects` (meshes/materials/lights), `layers {hero, support, texture}`
  (1 hero moves at a time), `safeZoneBands` (exact px y-bands inside
  `y=180..1500`), `subBeats` (word-onset-locked, <= ~1.5s spacing in shots
  > 3.5s; zero >2s dead holds).
- Max 1 stamp/seal animation per reel. Zero clip-art/cartoon metaphor icons.
  Shape-morphs only at 2-3 major act turns, each with an exact buildable
  geometric/camera handoff; hard cuts / camera-match cuts elsewhere.
  Alternate luminance/stage tone across acts.

## 5d. Pure-Function Motion Math & Tactile Looks (v2.1)
- `video/src/engine/math.ts`: pure helpers ported from kit/lib.js (`seg`,
  `backOut`, damped `spring`, `hash`, `halton`, easings) — frame/t in,
  value out, zero state. Every frame is a pure function of time.
- `video/src/engine/looks.ts`: semantic part families (`body/accent/dark/
  brass/metal/glass/lamp/ground/...`) + `LookRegistry` worlds (lit/clay/
  blueprint/synth/chrome/neon) + real-world `metric()` bounding helper.
  Each reel's `art_direction.json` picks a distinct physical world; never
  ship default flat Three.js shading.
- Renderer grade: linear HDR in, ONE ACES grade out (exposure 1.0, PCFSoft
  shadows, sRGB out); graphic looks skip the tone curve for exact colours.
- Camera craft: one lens per reel, one cubic-bezier rail per move, eased
  progress + matched look-at; debug views (full/hero/macro) for prop QA.
- Motion blur: Remotion native `motionBlur` on `<TransitionSeries.Transition>`
  + `HtmlInCanvasMotionBlur` (never deprecated `CameraMotionBlur`/`Trail`);
  render defaults `--gl=angle --concurrency=2` on the RTX 4060.
- Word starts snap onto 10 ms RMS acoustic onsets (`align_words.py --snap-rms`,
  ±80 ms window, monotonicity preserved).

## 5c. Bespoke World Engine & Beat-Sheet Law (Phases 1.5-4)
- **Anti-Clone Rule:** NEVER copy another slug's shot/scene files. Reuse only
  `video/src/engine/` primitives (`StudioStage`, `DataStage`, `CameraRig`,
  `GlbProp`, `EditorialOverlay`), 100% `useCurrentFrame()`-driven
  (`useFrame`/`Math.random`/`Date.now` forbidden — motion blur + parallel
  rendering must stay deterministic).
- Phase 1.5 `art_direction.json`: bespoke 3D world, custom palette (validator
  FAILs palettes copied from prior slugs), >=2 distinct stage environments
  **actually switched** across shots (studio↔data), 1 topic-native running
  device. Phase 2.5: >=4 subject-accurate heroes in `props/manifest.json` —
  debug-still-verified `.glb` OR bespoke `type: "procedural_hero"` assemblies
  (FAM/LookRegistry PBR); mismatched generic CC0 FAILs; every quantitative
  beat binds its verified figure + micro citation. Bright `StudioStage`
  (`#F3F1EB` cyclorama, 3-point light, single NoToneMapping grade — never
  double-ACES, never a dark void) vs dark `DataStage` (`#0F1420`) must look
  unmistakably distinct; `debugView` only via `--mode debug` inputProps.
- **v2.3 Data Archetypes (§5c/§5d):** quantitative beats use 5 distinct
  archetypes (`engine/data/`): `LotMatrix3D` (10×10 ownership grids),
  `SplitFlapBoard` ($ reveals), `FilingHighlightCard` (10-K proof with gold
  highlighter lock), `PodiumCompare3D` (categorical only — trend line
  structurally forbidden, every podium labeled top+front),
  `TimelineStage3D` (chronological only, automatic label clearance guard).
  No archetype repeats consecutively or >2× per reel (validator-enforced).
- **v2.3 Running Motif + Climax:** `art_direction.json` declares
  `running_motif.states` (>=3 cumulative milestones); beats advance
  `motifState` monotonically (`RunningMotifBar` + `MotifStamp` in
  EditorialOverlay); the final beat's `cameraPreset`+`sceneState` must
  differ from beats 1–2 (escalated climax, never a repeat angle).
- **v2.3 Hero intake:** production ships use vetted sculpted `.glb` heroes
  (`render_reel.py --mode prop-check` 4-angle turntable before build);
  `procedural_hero` = architectural abstractions or `"blockout_only": true`
  pending drop-in via `props/needed.json` (auto-override through `GlbProp`).
- **v2.3 Lighting:** offline `RoomEnvironment` PMREM reflections
  (`envMapIntensity` per FAM family in `looks.ts` — brass/chrome reflective,
  clay/plaster soft matte 0.78–0.88), tight ±7 shadow frustum (2048²,
  bias+normalBias), `GroundedShadow` contact anchors, citation-safe radial
  floor fade + `SourceCitation` matte backing.
- Beat density: >=12 beats (40-50s) / >=15 (50-60s); visual events <=0.75s
  apart; every cut snaps to a `voice.json` word onset (no arbitrary
  non-speech cuts); beats >4.5s need a sub-beat transformation.
- `caption_mode=karaoke_pill` FAILs validation. Editorial supers only.

## 5e. Creative Autonomy & Miniature Craft (System v2.3b)
- **Signature Moment Law:** every reel invents >=1 script-native visual gag/twist
  (stamp slam with spring recoil, burger-as-vault-lid parcel reveal, freeze-frame
  date stamp) + in-world 3D typography/signage (fascia arches, etched deed plates,
  podium fronts, stamp heads) instead of all-2D floating text. Transition grammar:
  anticipation/settle (`backOut`/damped `spring` in `math.ts`), match-cuts, or
  `motionBlur` on `<TransitionSeries.Transition>` cuts ONLY — never blurred headlines.
- **Intentional miniature craft:** `OverrideOrBlockout` keeps production `.glb`
  swaps one drop-in away, but absent `.glb`s must read as deliberate maquettes:
  beveled `ExtrudeGeometry` arches/canopies, inset warm-glowing windows with dark
  frames, layered plinth bases, faceted architectural trees, beveled car
  silhouettes, `LookRegistry` roughness/metalness contrast (matte clay vs brass).
  Lazy unchamfered boxes/cylinders/lollipop trees FAIL the craft bar.
- **Audit-on-draft default:** Tier-1 stills `qa_frames.py` PASS → proceed straight
  to `--mode draft` (540x960 + bit-clean audio mux) for full-motion audit; stills
  are a gate, not a parking lot.

## 5f. Physical Contact Law + Sync Locks (System v2.4)
- **Physical Contact Law:** animated props must land directly on their target
  geometry's exact world surface (`y = targetTopY`) — never floating in front
  of targets or slamming onto empty floor behind them. Stamps/padlocks/coins
  seat on the slab/document top they strike; collars wrap the geometry they
  clasp; post-impact recoil/lift reveals the mark left on the surface.
- **Semantic Sync Locks (validator-enforced):** every beat declares
  `anchorPhrase` (exact opening spoken words; `startSec` within
  `[-0.07s, +0.04s]` of its onset — picture 1-2f early max, never seconds
  early) and eyebrow/headline figures/years/topics must be spoken inside
  the same beat (`eyebrow` mirrors `kicker`).
- **Layout locks:** single label per podium (reveal after paired counter
  rolls via `revealAtFrame`), podium X clamped ±1.55, timeline node X
  clamped ±1.85 with guaranteed label clearance, no double source footers
  (filing beats hide the floating citation), motif bar contrast-locked per
  surface (`surface="light"` charcoal-on-matte on `#F3F1EB`).
- **Camera/transitions:** continuous full-beat drift (linear progress +
  ~8% dolly + ~5° orbit) under the eased entrance move — no dead mid-beat
  holds (`qa_frames.py` samples 30/60/85%, MAD < 1.8 FAILs); stage switches
  use duration-preserving scale-momentum anticipation + wipe overlays so
  `voice.json` sync can never drift.
- **Tactile PBR:** deterministic canvas micro-grain roughness maps
  (`looks.ts makeMicroGrainTexture`) on plaster/asphalt/roofs over
  `RoomEnvironment` IBL.

## 6. Text, Type & Feel (carried from motion-craft)
- Brand font, tight tracking (~-3%), sentence case, short, full stop.
- Word-by-word crisp rise on measured onsets (NO blur on readable text);
  no hard reveal lines,
  letter fades, bounces, or scale pops. Gradients only on dark backgrounds.
- Ink pop bursts / ticks stamping / glow flash on payoff beats; avoid 2010
  drop shadows, lens flares, light-leak packs, ghosted motion blur.
- End cards perfectly centered by visible bounding box; no camera drift on
  the final shot. Minimum 30-frame card readability.
