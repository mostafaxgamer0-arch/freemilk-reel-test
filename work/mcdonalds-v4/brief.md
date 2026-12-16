# Brief — mcdonalds-v4

Slug: mcdonalds-v4
Topic: How McDonald's turns $139.4 billion in customer spending into $26.9 billion of revenue and a 46.1% operating margin (FY2025 Form 10-K)
Access date: 2026-12-16 (live via SEC EDGAR direct HTTPS fetch; filing index and Form 10-K primary document verified, every quote fragment checked verbatim on this date)
Primary source: McDonald's Corporation Form 10-K, fiscal year ended December 31, 2025, filed 2026-02-24, Accession No. 0000063908-26-000035
Primary document URL: https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm
Filing index URL: https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/0000063908-26-000035-index.html
Preflight: `python scripts/neuro_gate.py preflight` returned `STATUS: PASS` (all checks OK) on 2026-12-16.
Clean start: `work/mcdonalds-v4/` and `D:\ai-cache\tmp\voxcpm2_chunks_mcdonalds-v4` were deleted and verified absent before this run created any artifact.

## Thesis

McDonald's 46.1% operating margin is the arithmetic of two restaurant engines inside one income statement. In FY2025, company-owned restaurants booked $9.69 billion of sales and earned $1.42 billion in margin, while franchised restaurants produced $16.55 billion of fee revenue and $13.93 billion in margin, about 90% of restaurant margin dollars. Because roughly 95% of the 45,356 restaurants are franchised, the $129.7 billion those restaurants sell is never booked as McDonald's revenue; only the rent and royalties on those sales are. Add $647 million of other revenue, subtract occupancy, overhead, and other costs, and $26.9 billion of revenue carries $12.4 billion of operating income: a 46.1% operating margin.

## Antialgorithm framing (Phase 0, scope-locked)

Recent moves check (read-only): `$env:XDG_STATE_HOME='D:\ins quality\.state'; python .opencode/skills/antialgorithm/scripts/moves.py` returned `no moves saved yet`.

- Obvious default explainer angle (rejected): "McDonald's is secretly a real-estate company, not a burger company." It is the first pick, it belongs to earlier landlord reels, and it spoils the rent mechanism in line 1.
- Lazy opposite (rejected): a neutral textbook explainer of franchising in general ("a franchise charges fees so it is asset-light") with no FY2025 company-specific numbers. It could belong to any franchise brand.
- Fresh angle committed: the two-engine margin mix anchored in the FY2025 10-K's own margin lines. Company-owned stores convert $9.69 billion of sales into $1.42 billion of margin; franchised restaurants convert $16.55 billion of fee revenue into $13.93 billion, about 90% of restaurant margin dollars; with 95% of 45,356 restaurants franchised, the consolidated P&L produces a 46.1% operating margin. The hook states the paradox (margin comes from the 95% it doesn't operate), the body proves it with the two margin engines and the $647 million revenue bridge, and the ending returns to the viewer's own payment feeding the sales base behind those fees.

## Live-cited facts (full data room in facts.md)

| # | Claim | Exact figure as published | Exact quote fragment | Live URL |
|---|---|---|---|---|
| 1 | Consolidated revenues 2025 | $26.9 billion | "Consolidated revenues increased 4% (2% in constant currencies) to $26.9 billion." | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 2 | Systemwide sales 2025 | $139.4 billion | "Systemwide sales increased 7% (5% in constant currencies) to $139.4 billion." | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 3 | Consolidated operating income 2025 | $12.4 billion; 12,393 million | "Consolidated operating income increased 6% (4% in constant currencies) to $12.4 billion." and "Operating income 12,393 6 11,712 1 11,647" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 4 | Operating margin 2025 vs 2024 | 46.1%; 45.2% | "Operating margin, defined as operating income as a percent of total revenues, increased from 45.2% in 2024 to 46.1% in 2025." | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 5 | Total revenues 2025 | $26,885 million | "Total Revenues $ 26,885 $ 25,920 $ 25,494 4 %" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 6 | Revenues from franchised restaurants 2025 | $16,548 million (spoken: $16.55 billion) | "Revenues from franchised restaurants $ 16,548 5 % $ 15,715 2 % $ 15,437" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 7 | Sales by Company-owned and operated restaurants 2025 | $9,690 million (spoken: $9.69 billion) | "Sales by Company-owned and operated restaurants 9,690 (1) 9,782 — 9,742" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 8 | Other revenues 2025 | $647 million | "Other revenues 647 53 423 34 316" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 9 | Franchised sales not booked as revenue | n/a | "While franchised sales are not recorded as revenues by the Company ... these sales are the basis on which the Company calculates and records franchised revenues" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 10 | Franchised sales 2025 | $129,675 million (spoken: $129.7 billion) | "Total $ 129,675 $ 120,933 $ 119,750 7 % 1 % 6 % 2 %" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 11 | Franchised margins; Company-owned margins 2025 | $13,930 million (spoken: $13.93 billion); $1,422 million (spoken: $1.42 billion) | "Franchised margins 13,930 13,178 12,962" and "Company-owned and operated margins 1,422 1,447 1,517" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 12 | Franchised margins share of restaurant margin dollars | approximately 90% | "Franchised margins represented approximately 90% of restaurant margin dollars." | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 13 | Restaurants at year-end 2025; franchised share | 45,356; approximately 95% | "Of the 45,356 McDonald's restaurants at year-end 2025, approximately 95% were franchised." | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 15 | Rent and royalties on a percent of sales | n/a | "Revenues from conventional franchised restaurants include rent and royalties based on a percent of sales with minimum rent payments, and initial fees." | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |
| 18 | Operating costs and expenses; occupancy; SG&A 2025 | $14,492 million; $2,618 million; $3,039 million | "Total operating costs and expenses 14,492 2 14,208 3 13,847" and "Franchised restaurants-occupancy expenses 2,618 3 2,536 2 2,475" and "Selling, general & administrative expenses 3,039 2,858 2,817" | https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm |

Full verbatim data room with 25 numbered claims: `work/mcdonalds-v4/facts.md`. Flat baseline for the fact gate: `work/mcdonalds-v4/facts_draft.txt` (14 fact tokens, all used by the final script).

## Hook Tournament (4 candidates, different triggers)

Winner must score >= 8 on its primary trigger, open an unresolved curiosity gap, and not spoil the payoff (the two-engine margin split and the 46.1% arithmetic are withheld).

| ID | Line 1 candidate | Trigger | SALIENCE | SEEKING | SELF-RELEVANCE | Verdict |
|---|---|---|---|---|---|---|
| A | McDonald's 46.1% operating margin comes from the 95% of restaurants it doesn't operate. | SALIENCE / paradox | 9 | 8 | 5 | WINNER. Links two published headline numbers into an unresolved how-question; payoff withheld; no spoiled mechanism. |
| B | Your McDonald's order feeds two businesses: the restaurant that serves you and the company that collects a fee on the sale. | SELF-RELEVANCE | 6 | 7 | 9 | Rejected: "collects a fee on the sale" implies a direct fee on every order (company-owned stores pay none), and it spoils part of the mechanism. |
| C | McDonald's runs two restaurant businesses inside one income statement, and one of them produces about 90% of the profit. | SEEKING | 7 | 8 | 4 | Rejected: generic "two businesses" framing that could describe many franchisors; weaker specificity than A. |
| D | McDonald's makes more money from the 95% of restaurants it doesn't run than from the 5% it does. | SALIENCE / contrast | 8 | 7 | 4 | Rejected: spoils the payoff (the comparison is the punchline), and "5% it does" is a derived complement rather than a published figure. |

## Round 1 — verbatim draft and 7-channel table

Round 1 `script.txt` (123 words by whitespace count, 134 by the humanizer tokenizer; mean sentence length 12.3 words; 0 em/en-dashes):

> McDonald's 46.1% operating margin comes from the 95% of restaurants it doesn't operate. Systemwide sales hit $139.4 billion across 45,356 restaurants in 2025, but revenue was $26.9 billion. Franchised restaurants generated $129.7 billion of sales, but McDonald's books only rent and royalties on them. Those fees brought in $16.55 billion of revenue and $13.93 billion of margin. Company-owned restaurants booked $9.69 billion in sales and earned $1.42 billion in margin. So about 90% of restaurant margin dollars come from franchised sales like yours. After occupancy, overhead, and other costs, operating income hits $12.4 billion. That is your 46.1% operating margin. Your burger payment feeds the sales base behind those fees. Save this for the next time someone calls McDonald's a burger business.

Tier 1 neuro-copy estimate (expert-system estimate grounded in affective-neuroscience mappings; not measured brain activity):

| # | Verbatim Line | Dominant channel | Intensity | Valence | Δ | Flag |
|---|---|---|---|---|---|---|
| 1 | McDonald's 46.1% operating margin comes from the 95% of restaurants it doesn't operate. | SALIENCE | 9 | 0 | — | 🔥 |
| 2 | Systemwide sales hit $139.4 billion across 45,356 restaurants in 2025, but revenue was $26.9 billion. | SALIENCE | 8 | -1 | -1 | 🔥 |
| 3 | Franchised restaurants generated $129.7 billion of sales, but McDonald's books only rent and royalties on them. | SEEKING | 7 | 0 | -1 | 🟢 |
| 4 | Those fees brought in $16.55 billion of revenue and $13.93 billion of margin. | REWARD | 8 | +2 | +1 | 🔥 |
| 5 | Company-owned restaurants booked $9.69 billion in sales and earned $1.42 billion in margin. | SALIENCE | 6 | -1 | -2 | 🟢 |
| 6 | So about 90% of restaurant margin dollars come from franchised sales like yours. | REWARD | 8 | +1 | +2 | 🔥 |
| 7 | After occupancy, overhead, and other costs, operating income hits $12.4 billion. | SEEKING | 6 | 0 | -2 | 🟢 |
| 8 | That is your 46.1% operating margin. | REWARD | 9 | +2 | +3 | 🔥 |
| 9 | Your burger payment feeds the sales base behind those fees. | SELF-RELEVANCE | 7 | +1 | -2 | 🟢 |
| 10 | Save this for the next time someone calls McDonald's a burger business. | SOCIAL | 8 | +2 | +1 | 🔥 |

Round 1 gate results (exact):
- scan: `Result: PASS. No file scores above 25.` / `Scanned 1 file(s). mean=19 max=19` / `19/100   Pristine   work/mcdonalds-v4/script.txt`, exit 0.
- compare --check-facts: `Score: 24 -> 19  (delta -5)` / `wordCount: 91 -> 134  +43` / `Fact check: 1 fact(s) lost or changed: number 647` / `FAIL: 1 fact(s) lost in the rewrite`, exit 1.
- text-lint: `{"score": 0.67, "metrics": {"clarity": 1.0, "cognitive_load": 1.0, "change_risk": 1.0, "structure_quality": 0.35, "rewrite_potential": 0.0}, "flags": [{"dimension": "structure_quality", ...}, {"dimension": "rewrite_potential", "value": 0.0, "explanation": "Hedge words: 0. Long sentences: 0. Passive voice: 0. Repeated phrases: 0."}]}`, exit 0.

Round 1 critique: the hook passes (SALIENCE 9, gap unresolved, 46.1% payoff withheld to line 8), and scan/text-lint pass, but two real problems block lock. First, `compare --check-facts` fails because the draft dropped the $647 million other-revenue fact, which leaves the revenue bridge incomplete ($16.55B + $9.69B = $26.24B, not $26.9B). Second, the 7-channel curve has a ⚠️ monotony run at lines 2-4 (8, 7, 8, all within ±1) and no viewer-facing turn until line 6. Round 2 restructures five beats: it adds the $647 million bridge in an "Add ... subtract ..." line, tightens lines 3, 4, 6, 8 and 10, and breaks the monotony run.

## Round 2 — structural pass (all gates pass, 135 tokens)

Changed beats: line 3 ("Franchised sales hit ... the rent and royalties"), line 4 kept, line 5 kept, line 6 ("About 90%..." without "So"), line 7 rebuilt to include the $647 million other-revenue bridge, line 8 ("That's your..."), line 10 ("Save this before..."). Round 2 gate results (exact): scan `17/100 Pristine` exit 0; compare `OK. All 14 fact(s) in the original survive the rewrite.` exit 0 (`wordCount: 91 -> 135  +44`); text-lint `rewrite_potential 0.0`, `Passive voice: 0`, clarity/cognitive_load/change_risk all 1.0, exit 0. Retention critique: the ⚠️ run is gone (curve 9, 7, 6, 8, 6, 8, 6, 9, 7, 8), the revenue bridge is complete, and the ending resolves the opening loop. Remaining weakness: the first viewer-facing turn still arrives at line 6 ("like yours"), so lines 2-5 are four fact beats with no you/your turn. Round 3 adds a viewer turn at line 3 ("sales like yours") and tightens lines 5 and 6.

## Final Round (Round 3) — verbatim script and 7-channel table

Final `script.txt` (122 words by whitespace count, 134 by the humanizer tokenizer; mean sentence length 12.2 words; 0 em/en-dashes; shortest sentence 5 words, so 0 consecutive short fragments; 0 rule-of-three lists beyond the single "occupancy, overhead, and other costs" bridge; 0 aphorism clichés; 0 passive constructions):

> McDonald's 46.1% operating margin comes from the 95% of restaurants it doesn't operate. Systemwide sales hit $139.4 billion across 45,356 restaurants in 2025, but revenue was $26.9 billion. Franchised sales hit $129.7 billion, but McDonald's books only the rent and royalties on sales like yours. Those fees brought in $16.55 billion of revenue and $13.93 billion of margin. Company-owned restaurants booked $9.69 billion and earned $1.42 billion in margin. About 90% of restaurant margin dollars come from the franchised side. Add $647 million of other revenue, subtract occupancy, overhead, and other costs, and operating income hits $12.4 billion. That's your 46.1% operating margin. Your burger payment feeds the sales base behind those fees. Save this before someone calls McDonald's a burger business.

| # | Verbatim Line | Dominant channel | Intensity | Valence | Δ | Flag |
|---|---|---|---|---|---|---|
| 1 | McDonald's 46.1% operating margin comes from the 95% of restaurants it doesn't operate. | SALIENCE | 9 | 0 | — | 🔥 |
| 2 | Systemwide sales hit $139.4 billion across 45,356 restaurants in 2025, but revenue was $26.9 billion. | SALIENCE | 7 | -1 | -2 | 🟢 |
| 3 | Franchised sales hit $129.7 billion, but McDonald's books only the rent and royalties on sales like yours. | SEEKING | 6 | 0 | -1 | 🟢 |
| 4 | Those fees brought in $16.55 billion of revenue and $13.93 billion of margin. | REWARD | 8 | +2 | +2 | 🔥 |
| 5 | Company-owned restaurants booked $9.69 billion and earned $1.42 billion in margin. | SALIENCE | 6 | -1 | -2 | 🟢 |
| 6 | About 90% of restaurant margin dollars come from the franchised side. | REWARD | 8 | +1 | +2 | 🔥 |
| 7 | Add $647 million of other revenue, subtract occupancy, overhead, and other costs, and operating income hits $12.4 billion. | SEEKING | 6 | 0 | -2 | 🟢 |
| 8 | That's your 46.1% operating margin. | REWARD | 9 | +2 | +3 | 🔥 |
| 9 | Your burger payment feeds the sales base behind those fees. | SELF-RELEVANCE | 7 | +1 | -2 | 🟢 |
| 10 | Save this before someone calls McDonald's a burger business. | SOCIAL | 8 | +2 | +1 | 🔥 |

Attention curve (Intensity by line): 9 → 7 → 6 → 8 → 6 → 8 → 6 → 9 → 7 → 8. Jagged, no 3+ consecutive lines within ±1, hook 🔥 on SALIENCE, payoff peak at line 8 (not line 2), viewer-facing turns at lines 3, 8 and 9, close resolves the line-1 loop and fires SOCIAL. The two 🟡-adjacent beats (lines 3 and 5 at 6) are isolated connective tissue between peaks, acceptable for a video beat sequence.

## Final gate outputs (exact, Round 3)

```
=== SCAN ===
Result: PASS. No file scores above 25.
Scanned 1 file(s). mean=16 max=16  16/100   Pristine   work/mcdonalds-v4/script.txt
scan-exit:0
=== COMPARE ===
Score: 24 -> 16  (delta -8)  wordCount:            91        -> 134       +43
  burstiness:           0.231     -> 0.306     +0.075
  typeTokenRatio:       0.582     -> 0.634     +0.052
  mattr:                0.638     -> 0.79      +0.152
  trigramRepetition:    0.034     -> 0.015     -0.019
  fleschKincaidGrade:   5.3       -> 5.8       +0.5
Fact check:
  OK. All 14 fact(s) in the original survive the rewrite.
compare-exit:0
=== TEXT-LINT ===
{"score": 0.67, "metrics": {"clarity": 1.0, "cognitive_load": 1.0, "change_risk": 1.0, "structure_quality": 0.35, "rewrite_potential": 0.0}, "flags": [{"dimension": "structure_quality", "value": 0.35, "explanation": "Headings: 0. Paragraphs: 1. Lists: 0. Avg line: 404 chars."}, {"dimension": "rewrite_potential", "value": 0.0, "explanation": "Hedge words: 0. Long sentences: 0. Passive voice: 0. Repeated phrases: 0."}]}
lint-exit:0
```

Gate verdicts: scan 16/100 <= 25 PASS; compare --check-facts 14/14 facts survive PASS; text-lint clarity 1.0 / cognitive_load 1.0 / change_risk 1.0 (all >= 0.9; this neuroscore build reports change_risk in place of ambiguity) and rewrite_potential 0.0 PASS (structure_quality 0.35 ignored per spec). Script SHA-256 (final): 1DB54A9AFFC44719BF085FC323643EE3EF084A7DF54D966261297653790D8429

## Voice (Phase 2)

- Engine: production `mix3` VoxCPM2 via `scripts/tts_lines_voxcpm2.py` with locked refs `assets/voices/channel_narrator_ref.wav/.txt` + `channel_narrator_prompt.wav/.txt`, `--cfg 1.75 --timesteps 12 --seed 42 --no-style --natural`, offline HF env, explicit `--chunks-dir D:\ai-cache\tmp\voxcpm2_chunks_mcdonalds-v4`. `script.txt` was not modified for pronunciation; no DSP, style prompt, or tempo change was applied.
- Chunking: 10 sentences -> 5 chunks (2 sentences per chunk). `chunk_seeds`: 1-4 = 43 (retry), 5 = 42.
- Pace-warning record (honest): chunks 1-4 failed the script's built-in 2.4-4.0 wps chunk validity check on both seed 42 and retry seed 43, so the script kept the last output with a `WARNING` (same VoxCPM number-read behavior documented on v3). Measured: chunk1 19.68s (1.42 wps) / retry 18.88s (1.48); chunk2 16.48s (1.82) / 16.00s (1.88); chunk3 12.32s (1.79) / 12.00s (1.83); chunk4 14.08s (1.63) / 14.40s (1.60); chunk5 valid 7.36s (2.58 wps). Cause: number-dense sentences are read slowly by VoxCPM2 (word spans on `$139.4`, `45,356`, `46.1%`, `$129.7`, etc. run 1.2-2.4s each).
- `voice.wav`: 48 kHz mono `pcm_s24le`, duration **68.5614s** (2057 frames @30fps), integrated -14.6 LUFS, true peak -1.5 dBTP, sample peak -1.46 dBFS, clipping false, `loudness_ok: true`, `peak_ok: true`.
- `voice.json`: engine `voxcpm2-gguf-clone`, 10 lines, `word_count` 122, `alignment_method`: `stable_ts forced alignment (faster-whisper base.en, cpu/int8, exact Kokoro text, suppress_silence)`. Audit: 122 words across lines == `word_count`; 0 NaN/null/Infinity; 0 zero-length spans; 0 monotonic violations; 0 within-line overlaps. Last word `business.` ends at 68.5674s vs `duration_sec` 68.5614s (6 ms rounding overshoot, sub-frame; flagged for Track B).
- Line timestamps (from `voice.json`):

| Line | Start (s) | End (s) | Words | Text |
|---|---|---|---|---|
| 1 | 0.000 | 6.620 | 13 | McDonald's 46.1% operating margin comes from the 95% of restaurants it doesn't operate. |
| 2 | 6.720 | 18.640 | 15 | Systemwide sales hit $139.4 billion across 45,356 restaurants in 2025, but revenue was $26.9 billion. |
| 3 | 18.971 | 27.321 | 17 | Franchised sales hit $129.7 billion, but McDonald's books only the rent and royalties on sales like yours. |
| 4 | 27.491 | 34.761 | 13 | Those fees brought in $16.55 billion of revenue and $13.93 billion of margin. |
| 5 | 35.069 | 42.449 | 11 | Company-owned restaurants booked $9.69 billion and earned $1.42 billion in margin. |
| 6 | 42.449 | 46.629 | 11 | About 90% of restaurant margin dollars come from the franchised side. |
| 7 | 46.968 | 57.508 | 18 | Add $647 million of other revenue, subtract occupancy, overhead, and other costs, and operating income hits $12.4 billion. |
| 8 | 57.688 | 60.947 | 5 | That's your 46.1% operating margin. |
| 9 | 61.417 | 65.007 | 10 | Your burger payment feeds the sales base behind those fees. |
| 10 | 65.207 | 68.567 | 9 | Save this before someone calls McDonald's a burger business. |

- Key figure word timestamps: `46.1%` 0.490-1.850 and 58.008-59.807; `95%` 3.580-4.620; `$139.4` 7.820-9.660; `45,356` 11.060-12.500; `$26.9` 16.420-17.680; `$129.7` 20.221-22.221; `$16.55` 28.521-30.001; `$13.93` 31.921-33.061; `$9.69` 36.549-37.709; `$1.42` 39.469-40.429; `90%` 42.529-43.449; `$647` 47.127-47.527; `$12.4` 55.148-56.288.
- Duration disclosure for the Creative Director: 68.56s exceeds the 40-60s storyboard band because of the slow number reads (the same 122 words at the 2.8 wps pace of chunk 5 would be ~44s). Track A did not alter the locked voice; decide in Track B whether to accept 68.56s (needs 18+ beats) or apply a pitch-preserving tempo adjustment (v3 precedent: `atempo` 1.20 in Track B only).
