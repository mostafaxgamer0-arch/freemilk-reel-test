# McDonald's Landlord v3 — Verified Facts & Primary Sources (compact)

Slug: `mcdonalds-landlord-v3` · Topic: how McDonald's really makes its money as a real-estate landlord
Fresh script/angle for v3. Nothing copied from `work/mcdonalds-landlord/` or `work/mcdonalds-landlord-v2/`.

## Live research check (Phase 0, this session, 2026-12-14)
- `websearch` first: FAILED `HTTP 402`.
- `browse` MCP fallback: first checks `paired-offline / reconnecting`; user then opened the Google extension; retry `browse.status` connected=true, Google search navigated (HTTP 200), SEC.gov 10-K result read in snapshot. Logged honestly: initial browse failure, later browse PASS.
- Primary filing also retrieved live via SEC EDGAR endpoints below (`data.sec.gov` submissions JSON to locate latest 10-K; filing HTML parsed for figures).

## Primary sources (most recent annual filing preferred over articles/older summaries)
1. **McDonald's Corporation FY2025 Form 10-K** (year ended 2025-12-31, filed 2026-02-24), Accession `0000063908-26-000035`:
   https://www.sec.gov/Archives/edgar/data/63908/000006390826000035/mcd-20251231.htm
2. SEC submissions index used to identify latest 10-K vs later 2026 10-Qs:
   https://data.sec.gov/submissions/CIK0000063908.json

## Verified figures (filing exact → spoken script rounding, direction checked)
| Filing fact (FY2025 10-K) | Exact filing value | Spoken in script.txt |
|---|---|---|
| Total System restaurants, Dec 31 2025 | 45,356 total; 43,317 franchised (conventional + developmental licensed + foreign affiliated); 2,039 company-owned & operated. Filing text: approx. 95% franchised. | L5 "Most of the 45,356 restaurants are franchised" (43,317/45,356 = 95.5%) |
| Conventional-site land/building control | Franchised margins note: company generally owns or secures a long-term lease on land and building. Owned approx. 56% of land and approx. 80% of buildings in consolidated markets (Dec 31, 2025). | L6 "On conventional sites, McDonald's controls land and building through ownership or leases…" (scoped to conventional sites; owns OR leases, not universal ownership) |
| Rents from franchised restaurants, 2025 | $10,442M (royalties $6,018M; initial fees $88M; franchised revenues total $16,548M) | L7 "$10.4 billion in 2025" (rounded down from 10.442) |
| Total revenues, 2025 | $26,885M (franchised $16,548M + company-owned sales $9,690M + other $647M) | L7 "$26.9 billion in overall revenue" (26.885 → 26.9 nearest 0.1) |
| Future gross minimum rent payments, existing conventional arrangements | Total $31,451M (owned sites $15,843M; leased sites $15,608M); 2026 slice $3,045M | L8 "over $31 billion… over $3 billion due in 2026" (both "over" directions correct) |
| Franchise/license term | Agreements generally have 20-year terms; conventional rent+royalties based on % of sales with minimum rent payments | L6 "minimums due"; L9 "Those conventional leases run 20 years" |
| Context (not spoken) | Franchised occupancy expenses $2,618M (2025); net property & equipment under franchise arrangements $22.8B incl. land $7.1B (Dec 31, 2025) | — (kept out of spoken script to cap stat load) |

## Skeptic pass — claims rejected / narrowed before scripting
- REJECTED "McDonald's owns the land under almost every restaurant": filing says owned ~56% of land (consolidated markets); remainder secured via long-term leases. Spoken line scoped to conventional sites + "ownership or leases".
- REJECTED "rent is guaranteed no matter what": filing basis is % of sales WITH minimum rent payments under existing arrangements. Spoken claim limited to "minimums due" / "promise over $31 billion" (contracted minimums). L9 inference ("quiet Tuesdays hit operators first") follows from minimums + operator bearing sales risk; no absolute "collect forever" claim made.
- REJECTED any spoken profit/margin claim for rent alone: occupancy costs ($2,618M) not spoken; script claims revenue scale only.
- REJECTED developmental-licensee overgeneralisation: developmental licensed rents are not the conventional rent roll; L6/L9 scoped "conventional".
- Rounding audit: $10.4B < $10.442B ✓; over $31B < $31.451B ✓; over $3B < $3.045B ✓; $26.9B = $26.885B rounded ✓; "most… franchised" < 95.5% claim ✓ (no false precision).

## Numbers carried into humanizer compare
`facts_draft.txt` contains only digit tokens also present in final `script.txt` (45,356 / 10.4 / 2025 / 26.9 / 31 / 3 / 2026 / 20); final compare: "OK. All 8 fact(s) in the original survive the rewrite."
