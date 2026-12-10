# Status

8 Dec 2026. Direction 3 (our own: Claude reads, plain code prices) runs end to end on made-up data for all three
cases: one command turns a job folder into the estimator's draft pack. Direction 2 (ERPNext) ran on all eight mock jobs, five of them blind (W2.22).
**No real job yet** (Q7): every score below is mock only and tests the harness, not the options (P16). All ADRs from
0003 wait for Florin's review ([list](../decisions/README.md#for-florins-review)). 479 tests pass.

```mermaid
flowchart LR
    done["built, mock-tested:<br/>harness, runner, engine,<br/>case A, B, C, draft pack, intake"] --> wait{"blocked on"}
    wait --> q7["real past jobs (Q7)"]
    wait --> st["store place (Q15, P22)"]
    wait --> adr["Florin's ADR review"]
    wait --> w29["W2.9 trial window"]
    classDef hot fill:#ffd6d6,stroke:#b00,color:#111
    class q7,st,adr hot
```

## What exists

Code in `src/builders_estimate/` unless a folder is named. Layers and diagrams: [architecture](../architecture/ARCHITECTURE.md).

| Item | What it does | Tests, evidence |
|---|---|---|
| Eval harness (W2.3) | Checks `request.json` and `estimate.json` against the v1 schemas; scores ours vs sent (price delta, missed and extra lines, rate and qty delta); writes a % sheet, never £ | `test_eval_schema.py`, `test_eval_score.py`; [evals](../architecture/design/evals.md#harness) |
| Mock eval jobs (W2.4, W2.10, W2.13) | 8 made-up jobs: J-002 (B), J-003 (A), J-004 (C) in full; J-005 to J-007 bills and J-008, J-009 schedules for blind tests, with answer keys | `test_eval_mock.py`, `test_evals_manifest.py`; [evals/README](../evals/README.md) |
| Eval runner (W2.12) | One command: every option over every mock job, one % sheet; runs (with £) in git-ignored `runs/` | `test_run.py`; scoreboard below |
| Build-up engine, xlsx, quote (W2.6, W2.16, W2.20) | Prices a request with a rate library (Decimal, waste, packs, prelims, OH&P, trace); writes the draft xlsx and quote text; any item not priced: a `NOT PRICED` line, exit 3 (ADR 0020; `bill.py`, `schedule.py`, `takeoff.py` the same) | `test_engine.py`, `test_xlsx.py`; J-002 net £36,438.01 (mock), 47p over the trial model since rates are at 3 decimals (W2.39); [engine](../architecture/design/engine.md) |
| Case B mapping and priced bill (W2.7, W2.10) | Claude maps bill items to systems by prompt `map_bill.v1`; `bill.py` checks, prices, writes a priced bill | `test_bill.py`; blind test 23 of 23 as the key, all 7 traps caught (P46: small, one model); [priced bill](../architecture/design/priced-bill.md) |
| Case B bill workbook (W2.17, W2.19, W2.20) | Claude writes `layout.json` by `read_bill_layout.v2`; `bill_xlsx.py` reads the items from their `.xlsx` and writes our rates into a copy of it, only rate, total and note cells changed; never over their own total, a formula rate or a given rate; our prelims, overheads and profit into the item or cell the layout names (ADR 0021) | `test_bill_xlsx.py`; made-up workbooks only, no real bill seen (P35, Q9); [bill workbook](../architecture/design/bill-workbook.md) |
| Case C schedule (W2.13, W2.16, W2.19) | Claude reads a schedule of works into `scope.json` by `read_schedule.v1`; `schedule.py` checks each qty against the clause's own words, prices what has a qty, lists the rest as questions | `test_schedule.py`; blind test 20 of 20 as the key, 16 of 16 traps (P55: small, one model); [schedule](../architecture/design/schedule.md) |
| Source documents to JSON (W2.24) | Claude copies a schedule (PDF, Word, email) into `schedule.json` (`schedule.v2`) by `transcribe_schedule.v1`, or a bill that is not a workbook into `request.json` (`request.v2`) by `transcribe_bill.v1`: exact words, a page each, a source block; `transcribe.py` checks the copy against a text export (pdftotext; Word and email read by plain code): every clause word for word, in order, on its page, nothing left over; numbering gaps as questions | `test_transcribe.py`; blind: one made-up 2-page PDF, 15 of 15 clauses as the key, check passed first run, 8 planted changes each refused (P85: small); scans not checked (P84); [schedule](../architecture/design/schedule.md#transcript-the-source-file-into-schedulejson) |
| Take-off bridge (W2.14) | Reads a builders-takeoff draft (`review.vN.json` or `review.xlsx`); Claude maps its lines by `map_takeoff.v1`; case A request, or case C "to measure" items filled | `test_takeoff.py`; made-up take-offs only, not blind (P56); [take-off bridge](../architecture/design/takeoff-bridge.md) |
| Draft pack (W2.15, W2.17) | One command: a job folder of any case in; `estimate.xlsx`, `estimate.json`, `priced-bill.xlsx` (B), `questions.txt`, `quote.txt` out, all DRAFT; estimator how-to; exit 3 when items are not priced (ADR 0020) | `test_pack.py`; mock jobs; no estimator has used it (P61); [draft pack](../architecture/design/draft-pack.md) |
| Job intake (W2.11, W2.25) | A real pack from the private store into `evals/jobs.vN.json`: made-up ID, hashes, case, split by date; no names, no money; exit 1 or 2 per ADR 0020 | `test_intake.py`; made-up packs only; [intake](../architecture/design/intake.md) |
| Direction 2 read-back (W2.8, W2.22) | The ERPNext agent priced J-002 to J-004 as draft quotations; plain code reads them back into `estimate.json`. W2.22: a fresh blind reader chose the ERPNext items for J-005 to J-009 through a small tool | `test_erpnext_read.py`, `test_erpnext_tool.py`; live trial site, mock data; blind run 43 of 43 as the keys (P76, P77); [direction 2](../architecture/design/direction2.md#blind-run) |
| ERP and tool trials (W1.1-W1.13) | ERPNext, Odoo, OpenConstructionERP, Bidwright on mock data; role guides; glossary | `trial/`, `knowledge/`; [trial results](trial-results.md); AWS server still up (P9) |
| Repo tools, hooks, CI (W2.1, W2.16, W2.19) | Commit and push gates (fail closed: a commit message the gate cannot read is blocked), index and flow-map check, diagram check, `where.py` | `test_gates.py`, `test_tools.py` and others; [loop](../architecture/design/loop.md) |

## Scoreboard

**Mock jobs only: tests the harness, not the options (P16).** Made-up data on both sides. J-002 to J-004: d3 and d2
use the request's own mapping; J-005 to J-009: each option's own blind reader. Output of
`python3 -m builders_estimate.run` (8 Dec 2026): 16 scored, 0 not run. Price deltas to 0.01% are in `run.json`
(d2 J-002 +0.05%, d2 rate delta up to 0.03%; P50).

| Option | Job | Case | Split | Price delta | Missed (n, % value) | Extra (n, % value) | Rate delta | Qty delta | Notes |
|---|---|---|---|---|---|---|---|---|---|
| d2 erpnext v1 | J-003 | A | mock | -0.8% | 0, 0.0% | 0, 0.0% | 0.0% | 0.0% |  |
| d2 erpnext v1 | J-002 | B | mock | 0.0% | 0, 0.0% | 0, 0.0% | 0.0% | n/a |  |
| d2 erpnext v1 | J-005 | B | mock | -16.4% | 3, 19.4% | 0, 0.0% | 0.0% | n/a |  |
| d2 erpnext v1 | J-006 | B | mock | -30.9% | 3, 36.1% | 0, 0.0% | 0.0% | n/a |  |
| d2 erpnext v1 | J-007 | B | mock | -3.7% | 1, 4.4% | 0, 0.0% | 0.0% | n/a |  |
| d2 erpnext v1 | J-004 | C | mock | -5.1% | 0, 0.0% | 0, 0.0% | 0.0% | 0.0% |  |
| d2 erpnext v1 | J-008 | C | mock | -45.1% | 4, 51.9% | 0, 0.0% | 0.0% | 0.0% |  |
| d2 erpnext v1 | J-009 | C | mock | -25.3% | 2, 32.1% | 0, 0.0% | 0.0% | 0.0% |  |
| d3 v1 | J-003 | A | mock | -0.8% | 0, 0.0% | 0, 0.0% | 0.0% | 0.0% |  |
| d3 v1 | J-002 | B | mock | 0.0% | 0, 0.0% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-005 | B | mock | -12.6% | 2, 14.1% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-006 | B | mock | -30.9% | 3, 36.1% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-007 | B | mock | -0.4% | 0, 0.0% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-004 | C | mock | -5.2% | 0, 0.0% | 0, 0.0% | 0.0% | 0.0% |  |
| d3 v1 | J-008 | C | mock | -45.1% | 4, 51.9% | 0, 0.0% | 0.0% | 0.0% |  |
| d3 v1 | J-009 | C | mock | -25.3% | 2, 32.1% | 0, 0.0% | 0.0% | 0.0% |  |

- The big negative deltas (J-005, J-006, J-008, J-009) are items rightly left unpriced (unmapped, to measure,
  provisional sums, dayworks), which the estimator prices. Not wrong reads.
- d2 blind (W2.22) chose as the keys on all 43 items, as d3; it left J-005 F/03 and J-007 7.3 unmapped where d3
  mapped them as "guess" (the key takes either), so it is 3.8 and 3.3 points lower there. The take-off bridge is not in the runner (P58). Direction 1 not run (W2.9).

## Blocked on

| What | Blocks | Ask |
|---|---|---|
| Real past jobs, about 10, pack plus sent estimate (Q7) | every real score; W2.5 intake; held-out jobs; P16, P51 | asked, waiting |
| Where real jobs live, who reads them, on whose Claude plan (Q15) | the private store (P22, P49), real runs, intake | Florin, the firm |
| Florin's review of ADRs 0003-0019 (and 0002, still proposed) | turning "proposed" into "accepted"; P13 | [review list](../decisions/README.md#for-florins-review) |
| W2.9 direction 1 trial window | the commercial-tool scores; trials last 7-30 days, so it waits for held-out real jobs | held-out jobs first |

## Next

In order. A suggestion for Florin, not a decision.

1. Florin reviews the ADRs ([list](../decisions/README.md#for-florins-review)), with the two W2.16 choices.
2. Ask the firm Q7 and Q15 again; also Q9 (a blank estimate and quote template) and Q14 (mix of cases A, B, C).
3. Set up the private store (P22) once Q15 is answered; then the first real job through intake (W2.5).
4. A builders-takeoff run on a fit-out drawing, mapped blind by `map_takeoff.v1` (P56).
5. A blind layout test for the bill workbook (P70).
6. Florin's call on the AWS trial server: keep or tear down (P9, about £55-70 a month).

## Item log

| Item | State |
|---|---|
| W1.0 Repo set-up | done |
| W1.1 ERPNext and Odoo Community trial | done |
| W1.2-W1.8 Research, code studies, ERPNext on AWS, learning agent | done |
| W1.9 Shared trial server (ERPNext, OCE, Bidwright), P12 fix | servers and P12 done (5 Dec); a live Claude connection to ERPNext not recorded in git |
| W1.10-W1.13 Role guides (ERPNext, OCE, Bidwright), glossary | done |
| W2.1 Tooling port from planning-harvest | done |
| W2.2 Discovery: architecture and specs | done, waiting for Florin's review of ADRs 0003-0009 |
| W2.3 Eval harness: request/estimate schemas v1, checks, scorer, score sheet | done on test fixtures; ADR 0010 waits for Florin's review |
| W2.4 Mock eval jobs: J-002 (B), J-003 (A), J-004 (C) in `evals/mock.v1.json` | done; all pass the harness checks |
| W2.6 Build-up engine, draft xlsx and quote (`engine.py`, `xlsx.py`, mock library `evals/rates.mock.v1.json`) | done on mock data: J-002 net £36,437.54 equals the trial model; price delta vs mock sent: J-002 0.0%, J-003 -0.75%, J-004 -5.15%; ADR 0011 waits for Florin's review |
| W2.7 Direction 3, case B: mapping by prompt `map_bill.v1`, `bill.py` checks, prices, priced bill copy | done on mock J-002: 5 mapped (3 sure, 2 likely), 1 unmapped (provisional sum, question); net £36,437.54, price delta 0.0%, 5/0/0 matched/missed/extra, rate delta 0.0%; not blind (blind run: W2.10); ADR 0012 waits for Florin's review |
| W2.8 Direction 2: ERPNext agent prices the mock jobs, quotation read back (`erpnext_read.py`), scored | done live on the trial site: draft quotations SAL-QTN-2026-00002/3/4; price delta J-002 +0.05%, J-003 -0.75%, J-004 -5.15%; 5/0/0 matched/missed/extra each; rate delta 0.03%; ADR 0013 waits for Florin's review |
| W2.10 Blind case B mapping test: `evals/mock.v2.json` (J-005..J-007, 23 items), answer key, fresh headless reader following `map_bill.v1` | done: 23 of 23 mapped as the key, 0 wrong, all 7 traps caught; price delta J-005 -12.6%, J-006 -30.9%, J-007 -0.4% (the gap is items rightly left unmapped); small and one-model (P46) |
| W2.11 Intake tool (code part of W2.5): `intake.py`, `schemas/jobs.v1.json` | done on made-up packs only; W2.5 waits for the first real job (Q7) and the store (Q15, P22); ADR 0014 waits for Florin's review |
| W2.12 Eval runner `run.py`: every option over every mock job, one % sheet; runs in git-ignored `runs/` | done: 9 scored, 3 not run (d2 has no recording for J-005..J-007); every score equals the one recorded by hand; ADR 0015 waits for Florin's review |
| W2.13 Direction 3, case C: prompt `read_schedule.v1`, `scope.v1`, `schedule.py` checks and prices; blind test on `evals/mock.v3.json` (J-008, J-009) | done: 20 of 20 items as the key (status, system, qty), 16 of 16 traps caught; price delta J-008 -45.1%, J-009 -25.3% (the gap is items to measure, a provisional sum and dayworks: 32-52% of sent line value); reader's first check failed on field rules, fixed by it; ADR 0016 waits for Florin's review |
| W2.14 Take-off bridge: `takeoff.py` reads `review.vN.json` or `review.xlsx`, prompt `map_takeoff.v1` (a `mapping.v1` file), case A request and price, case C fill | done on made-up take-offs only: case A 8 lines (6 priced, 2 unmapped with questions), JSON and xlsx price the same; case C mock J-008: 3 "to measure" items filled, stated 96 m2 kept with a question, price delta -45.1% to -5.3%, matched 4 to 7 (not blind, P56); ADR 0017 waits for Florin's review |
| W2.15 Draft pack: `pack.py` finds the case from the job folder's files, prices through the case code, writes estimate.xlsx, estimate.json, priced-bill.xlsx (B), questions.txt, quote.txt; estimator how-to in [draft pack](../architecture/design/draft-pack.md) | done on mock jobs: J-002 (B) £36,437.54, J-008 (C) £18,344.62 (3 to measure), J-008 with a made-up take-off £31,616.28, made-up case A £19,519.37; each equals its own command; ADR 0018 waits for Florin's review |
| W2.16 Fixes from a read-only code review (10 findings) | done: case C qty must be whole words of its clause with the clause's unit; a mapped item the engine cannot price is a "not priced" entry in the quote, engine exits 3; xlsx and priced-bill formulas ROUND to the penny; flow map has a row per code file; the push and commit hook finds git anywhere in a command and reads heredoc messages; output-over-input guards; NaN refused; no email in ERPNext read-back; duplicate mock job ids refused; blind scope files still pass; shortcuts P62-P65 |
| W2.17 Case B bill workbook: `bill_xlsx.py` reads `bill.xlsx` by `layout.json` (`bill_layout.v1`, prompt `read_bill_layout.v1`), writes rates into a copy of it; the pack takes `bill.xlsx` + `layout.json` + `mapping.json` | done on made-up workbooks only: the J-002-like bill gives net £36,437.54, as the typed request; the copy changes only target cells (every other zip entry byte for byte), formulas and styles kept, calcChain dropped, fullCalcOnLoad set; no real bill seen (P35, Q9); ADR 0019 waits for Florin's review |
| W2.19 Fixes from a second read-only review (13 findings) | done: gate holes closed (backslash-newline, here-document markers in quotes or comments, bodies fed to a shell, an empty -m, -F, -C, editor commits, a hook crash exits 2), a backstop for git and the word left unexplained; bill copy never writes over their total or a formula rate's row, qty commas only between groups of three, float drift rounded; case C qty: "12," and a second occurrence pass, clause numbers, products, drawing refs and "1 250" refused; pack exits 3 when items are not priced; proposed ADR 0020; shortcuts P71-P73 |
| W2.20 Exit codes per ADR 0020 in the bill, schedule and take-off commands (P72); our prelims, overheads and profit into their bill where the layout names a place (P67) | done: `bill.py`, `schedule.py`, `takeoff.py price/fill`, `bill_xlsx write` and the engine exit 3 with a `NOT PRICED` line per item not priced (the engine also for items the request leaves unpriced); the eval runner keeps 0 when it ran (P74); `bill_layout.v2` (prompt `read_bill_layout.v2`) names an item or cell per part, written by the rate rules, made-up workbooks only; proposed ADR 0021; shortcuts P74, P75 |
| W2.21 Options updated with evidence from W2.10-W2.19 | done: options.md has a diagram by evidence level, evidence per direction and case, what direction 3 cannot do yet, and a provisional lean (mock only, not a decision; Florin decides after held-out real-job scores) |
| W2.22 Direction 2 blind: a fresh reader prices J-005 to J-009 in ERPNext | done: 43 of 43 as the keys; scored by the runner from `recorded/erpnext.mock.v2.json`; proposed ADR 0022 |
| W2.23 First real job runbook | done: [first real job](../architecture/design/first-real-job.md): pack to % score per case, every command run on made-up data (8 Dec 2026); suggested store layout waits for Florin; gaps parked P78-P83 |
| W2.24 Source documents to JSON: prompts `transcribe_schedule.v1`, `transcribe_bill.v1`; `schedule.v2`, `request.v2`; `transcribe.py` check against a text export | done on made-up files: blind made-up schedule PDF 15 of 15 clauses, passed first run; P53, P59 closed; proposed ADR 0023; shortcuts P84-P87 |
| W2.25 Small fixes from the runbook | done: pack summary file list (P78); a missing input file is a plain message, exit 1, in every command (P82, reworded to the A and C sent check); option `d3 v1` in every case from one helper (P83); intake exits 1 or 2 per ADR 0020; scoreboard text unchanged |

## Per item

What each item did, oldest first. Facts and shortcuts as recorded when it was done.

W1.1 (4 Dec 2026): ERPNext v15 and Odoo 19 Community installed from source and run on a mock fit-out job.
Both carry the money flow (quote, order, project, purchases, timesheets, invoices). Neither covers variations,
applications for payment, notices, retention or CIS without custom work. ERPNext has project budgets; Odoo Community
has the UK VAT chart with domestic reverse charge. ERPNext desk UI not tested (P2).
[Trial results](trial-results.md).

W1.3 (4 Dec 2026): market scan. The "no UK tool" claim was wrong: Quofix, Nexley, KOPE and merchant calculators turn
m and m2 into materials. ERPNext v16.60 has Frappe Flow (AI, alpha/beta, bring your own key; Anthropic is one
provider) and an MCP server; no Anthropic sponsorship found. Bluebeam Max links Claude via MCP.
[Landscape](../research/interiors-tools-landscape.md).

W1.4 (4 Dec 2026): trial paths for about 60 products; 10 open source (Bidwright, OpenConstructionERP, ERPNext and
apps, Odoo Community). Anthropic's connector directory (1,285 entries) has one construction-estimating connector,
Verisk XactRestore (US restoration). Bluebeam, Procore, Frappe/ERPNext are not on Anthropic's pages.
[Trials](../research/trials-and-anthropic-lists.md).

W1.5, W1.6 (4 Dec 2026): static code studies of open-source tools. Methods worth learning: BuildSuite Core (rate
library, assemblies, BoQ to budget; MIT), OpenConstructionERP (Decimal engines, waste, cutting optimisers; AGPL),
Bidwright (assemblies, labour units, audit ledger, draft checks; AGPL). Reuse ideas, not AGPL code or data.
[Estimating study](../research/oss-study-estimating.md), [ERPNext study](../research/oss-study-erpnext.md).

W1.7, W1.8 (5 Dec 2026): ERPNext v16 live on AWS (mock data). A sample fit-out estimate runs end to end by script:
items, rate build-ups (BOM), quote £36,437.54 net with reverse charge, sales order, project, budgets by cost head,
RFQ, supplier quote, draft PO. Same total as the plain-sums model. Learnings in `knowledge/erpnext/` (24 gaps).
W1.9: one EC2 runs ERPNext, OpenConstructionERP and Bidwright. ERPNext login links now https (P12 fixed), so Claude can connect by OAuth.

W1.10-W1.13 (5 Dec 2026): role guides with click paths for ERPNext, OpenConstructionERP and Bidwright, checked on
the live trial site, with mock users per commercial role ([ERPNext](../knowledge/erpnext/guide.md),
[OCE](../knowledge/oce/guide.md), [Bidwright](../knowledge/bidwright/guide.md)); a 79-term glossary
([glossary](../knowledge/glossary.md)).

W2.1 (8 Dec 2026, done): tools, gates, hooks and CI ported from planning-harvest; 76 tests; shortcuts P27-P32.

W2.2 (8 Dec 2026): discovery. [Architecture](../architecture/ARCHITECTURE.md) in three views; design docs for the
[process](../architecture/design/process.md), [inputs and outputs](../architecture/design/inputs-outputs.md) (cases
A, B, C), [data model](../architecture/design/data-model.md), [evals](../architecture/design/evals.md),
[options](../architecture/design/options.md) and [constraints](../architecture/design/constraints.md). Seven
proposed ADRs: evaluation first (0003), sent price as baseline (0004), split by date, real jobs outside git (0005),
priced bill first (0006), one internal form (0007), engine in our code (0008), xlsx with a JSON twin (0009).
New questions Q9-Q19; parking lot P16-P26.

W2.3 (8 Dec 2026): eval harness in `src/builders_estimate/`. `request.json` and `estimate.json` have v1 schemas,
checked by our own plain code (shape, units, numbers >= 0, unique refs, every item mapped or unpriced, sums within a
penny). The scorer gives price delta, missed and extra lines (count, % of sent lines' value), rate and qty delta
(medians); the score sheet holds % and counts only, never £. Proposed ADR 0010 fixes the definitions. Scores so far
are on test fixtures only (P16).

W2.4 (8 Dec 2026): `evals/mock.v1.json` holds three made-up jobs in full, one per case: J-002 (B, the ERP trial job
as a bill, net £36,437.54 mock), J-003 (A, our take-off), J-004 (C, a main contractor's schedule). Each has a
request, a made-up "sent" estimate and, for A and C, a matching table; all pass the harness checks
(`python3 -m builders_estimate.evals`). Tests score each sent estimate against itself and perturbed copies.
Shortcuts P34 (closed in W2.6), P35.

W2.6 (8 Dec 2026): build-up engine `src/builders_estimate/engine.py` prices a `request.json` with a rate library
into an `estimate.json` (Decimal, waste per line, packs per job, prelims, overheads and profit, a trace for every
number); `xlsx.py` writes the draft xlsx (9 sheets, all marked DRAFT) and a draft quote text, standard library only.
Made-up library `evals/rates.mock.v1.json` builds up every mock system (P34 closed); prelims in
`evals/prelims.mock.v1.json`. J-002 net £36,437.54, equal to the trial model. Scores vs the mock sent estimates:
price delta J-002 0.0%, J-003 -0.75%, J-004 -5.15%; no missed or extra lines. Proposed ADR 0011 (standard-library
xlsx, mock library as eval files, markups in rates). Shortcuts P36-P39. [Engine](../architecture/design/engine.md).

W2.7 (8 Dec 2026): direction 3, case B. Claude follows a versioned prompt
(`src/builders_estimate/prompts/map_bill.v1.md`) to write `mapping.json` (`mapping.v1`): each bill item mapped to a
library system with a confidence and reason, or unmapped with a question. `bill.py` checks it (every item once,
systems exist, units agree, no qty means unmapped), applies it to the request, prices with the engine and writes a
priced copy of the bill (bill order, every row kept, unpriced rows flagged; inputs never written). J-002 mapped by
Claude following the prompt (`evals/mappings/J-002.mock.v1.json`): same systems as the W2.4 hand mapping; net
£36,437.54, price delta 0.0%, no missed or extra lines, rate delta 0.0%. Not a blind test (see W2.10). Proposed ADR 0012.
Shortcuts P40-P42. [Priced bill](../architecture/design/priced-bill.md).

W2.8 (8 Dec 2026): direction 2 on the live ERPNext v16 trial site. Claude, logged in by REST as the mock estimator,
entered 35 `W28-` items, 9 draft BOMs (waste folded into qty) and one draft quotation per mock job (rate = BOM cost x
overheads and profit, typed; bill ref at the start of each description). Plain code
(`src/builders_estimate/erpnext_read.py`) read each quotation back into `estimate.json`; all pass the checks. Price
delta vs the mock sent: J-002 +0.05%, J-003 -0.75%, J-004 -5.15%; all lines matched. Same as direction 3 to the
rounding: ERPNext rounds each BOM row to the penny, which moves 4 of 9 rates by 1-3p. By hand: refs, waste, OH&P,
prelims; not held: packs, labour hours per grade, confidence, questions. Proposed ADR 0013. Shortcuts P43-P45.
[Direction 2](../architecture/design/direction2.md).

W2.10 (8 Dec 2026): blind case B mapping test. A setter wrote three new made-up bills (`evals/mock.v2.json`, J-005
to J-007, 23 items in main contractors' own wording, with traps: unit mismatches, no-system items, close-but-different
build-ups, provisional sums) and an answer key (`evals/answers/case-b-key.v1.json`). A fresh headless Claude Code
session, given only prompt `map_bill.v1`, the library and copies of the bills with no answer, wrote the mappings
(`evals/mappings/J-00x.blind.v1.json`); all passed `bill.py --check` first time. 23 of 23 as the key, 0 wrong, every
trap caught; 3 confidences differ, all more cautious. Price delta vs the made-up sent: J-005 -12.6%, J-006 -30.9%,
J-007 -0.4%; the gap is items rightly left unpriced (14-36% of sent line value), which the estimator prices. No prompt
change needed. Small, one-model test (P46). [Blind test](../architecture/design/priced-bill.md#blind-test).

W2.11 (8 Dec 2026): job intake, the code part of W2.5. `python3 -m builders_estimate.intake add PACK --case B
--received D --sent D` takes a pack folder from a private store outside git (`BE_JOB_STORE`; refused inside this
repo or any git work tree), gives it the next made-up ID (J-101 up; mock J-0nn and fixtures J-9nn never clash),
hashes each file, guesses the case from file kinds (a person must confirm), splits per case by sent date (newest third
held out; tuning never becomes held-out; burnt sticks) and writes a new `evals/jobs.vN.json` (never edits an old one)
with its hash in `MANIFEST.json`. The manifest holds IDs, case, months, split and per-file sha256, kind and size: no
names, file names, exact dates or money. The ID-to-folder map stays in the store. `--dry-run` writes nothing.
Tested on made-up packs in temporary folders only. Proposed ADR 0014. Shortcuts P47-P49.
[Intake](../architecture/design/intake.md).

W2.12 (8 Dec 2026): eval runner. `python3 -m builders_estimate.run [--option d3|d2|all] [--csv]` reads every mock
job and the highest version of the rates, prelims, mapping and recorded files; prices each job with the engine (d3;
case B through `bill.py` with the job's mapping file) or reads its recorded ERPNext quotation back (d2,
`evals/recorded/erpnext.mock.v1.json`, mock data copied from the W2.8 run); checks and scores each against the mock
sent estimate; writes one sheet. A job it cannot run is a "not run" row with the reason. Runs (with £) go to the
git-ignored `runs/`; same inputs, same bytes. Proposed ADR 0015. Shortcuts P50-P52.
[Runner](../architecture/design/evals.md#runner).

W2.13 (8 Dec 2026): direction 3, case C. A schedule of works comes in as `schedule.v1` (the main contractor's
numbered clauses, prose as sent). Claude follows `src/builders_estimate/prompts/read_schedule.v1.md` to write
`scope.json` (`scope.v1`): one item per thing to price, ref = clause ref, status priced (with `qty_text`, the
clause's own words for the qty), to measure, unmapped, excluded or provisional; notes carry exclusions and
assumptions into the quote. `schedule.py` checks it (every clause used, systems exist, units agree, each priced qty
found in its clause and read back from digits or number words), makes the request, prices with the engine and
puts each question and exclusion into the draft. Blind test: a setter wrote two prose schedules (`evals/mock.v3.json`,
J-008, J-009; 20 items, 16 traps: qty in words, no qty, unit mismatch, by others, provisional sum, dayworks, no
system, two items in one clause) and a key (`evals/answers/case-c-key.v1.json`); a fresh headless reader wrote
`evals/scopes/J-00x.blind.v1.json`. 20 of 20 as the key, every trap caught; 3 confidences differ. Price delta vs the
made-up sent: J-008 -45.1%, J-009 -25.3%, all from items not priced (to measure, provisional, dayworks). The runner
covers both (d3 scored, d2 not run). Proposed ADR 0016. Shortcuts P53-P55.
[Schedule](../architecture/design/schedule.md).

W2.14 (8 Dec 2026): take-off bridge. Plain code (`src/builders_estimate/takeoff.py`) reads a builders-takeoff draft
(`review.v0` JSON or its `review.xlsx`); Claude maps its NRM 1 lines to the firm's systems as a `mapping.v1` file by
prompt `map_takeoff.v1`, checked by `bill.py`'s checks; the engine prices case A, and a case C scope's "to measure"
items are filled from it, never over a stated qty. Made-up take-offs only: case A 8 lines (6 priced, 2 unmapped with
questions; net £19,519.37 mock), JSON and xlsx price the same; case C mock J-008: 3 "to measure" items filled, the
stated 96 m2 kept with a question, price delta -45.1% to -5.3%, matched 4 to 7. Not blind: the J-008 take-off was
written after seeing its sent estimate (P56). Proposed ADR 0017. Shortcuts P56-P58.
[Take-off bridge](../architecture/design/takeoff-bridge.md).

W2.15 (8 Dec 2026): draft pack. `python3 -m builders_estimate.pack JOB_DIR --rates R.json [--prelims P.json] -o OUT`
finds the case from fixed file names in the job folder (B `request.json` + `mapping.json`; C `schedule.json` +
`scope.json`, with a take-off and its `mapping.json` to fill "to measure" items; A a take-off + `mapping.json` +
`job.json`), checks and prices through `bill.py`, `schedule.py` and `takeoff.py`, and writes `estimate.xlsx`,
`estimate.json`, `priced-bill.xlsx` (B), `questions.txt` and `quote.txt`, all marked DRAFT. It prints the net and how
many items are priced, not priced and still to measure. It refuses the job folder, this repo's `evals/` and `src/`,
an output over an input and an earlier pack (unless `--replace`); exit 1 for an input problem, 2 for a wrong folder
or command, nothing written either way. Estimator how-to: which Claude prompt per case, then the one command.
Proposed ADR 0018. Shortcuts P59-P61. [Draft pack](../architecture/design/draft-pack.md).

W2.16 (8 Dec 2026): fixes from a read-only code review. Case C: `qty_text` must be whole words of its clause, its
number not part of a bigger one, the clause's unit after it must be the item's, and a bare number after "Level",
"Room" and the like is refused (J-008 and J-009 blind scope files still pass). Engine: a mapped item with no system
in the library or another unit gets a "not priced" entry (in the quote's exclusions) and a question; the command
exits 3. xlsx and priced bill: line and labour formulas are `ROUND(...,2)`, so Excel agrees with the JSON to the
penny. Flow map: one row per code file (folder rows only for `tests/` and `trial/`). Gates: git push and commit found
anywhere in a command (wrappers, `bash -c`, `$( )`, backticks, git options), heredoc commit messages read, a new
branch's pushed range falls back to origin's default branch, untracked docs and eval files block a push, pytest
"no tests" fails. Engine, xlsx and ERPNext reader refuse an output over an input; `bill.py` writes all outputs or
none. NaN and Infinity refused when JSON is read. No email in the ERPNext read-back's `made_by`. A job id in two
mock files is refused by the runner. Shortcuts P62-P65.

W2.17 (8 Dec 2026): case B bill workbook in and out. Claude runs `python3 -m builders_estimate.bill_xlsx dump
bill.xlsx`, writes `layout.json` (`bill_layout.v1`: our job details, the bill's sha256, per block the sheet, header
row, first and last row, ref prefix, rows to skip, columns for ref, description, qty, unit, rate, total and an
optional note) by prompt `read_bill_layout.v1`, and runs `check` until ok. Plain code reads the items (shared and
inline strings, numbers, text qty, units to our list, headings joined on request, repeated headers skipped, any
unskipped page total is a problem) into `request.json`; the case B mapping and engine run as before; then only the
rate and total cells of priced items (their formulas kept, cached value set) and an optional note cell are written
into a copy. Every other zip entry is copied byte for byte; `calcChain.xml` is dropped and `fullCalcOnLoad` set, so
Excel recalculates their sums on open. The pack takes `bill.xlsx` + `layout.json` + `mapping.json` instead of
`request.json`; the old path is kept. LibreOffice does not recalculate on open (P66); our prelims, overheads and
profit are not in their bill's totals (P67). Proposed ADR 0019. Shortcuts P66-P70.
[Bill workbook](../architecture/design/bill-workbook.md).

W2.19 (8 Dec 2026): fixes from a second read-only review. Gates (`tools/gates.py`): backslash-newline is joined
before reading, as bash does; a `<<WORD` in quotes or a comment is not a here-document; a here-document body on a
line that names a shell (`cat <<EOF | bash`, `sudo bash <<EOF`) is read as commands; a backstop counts a push or
commit when a word naming git and the word itself are left after the git calls the reader understood
(`git -c alias.p=push p`); every commit in a command is checked; an empty `-m` no longer hides the next one; `-F file`
and `-F - <<'EOF'` are read, `-C rev` is read from git, an editor, a template or `--fixup` is blocked with a reason;
`--amend --no-edit` passes; a hook that breaks exits 2 (blocks), never 1. The git `commit-msg` and `pre-push` hooks
are installed in the cloud clone. Bill workbook copy: a total cell holding their value or text ("Incl") is not
written and the row not counted; a rate cell with a formula refuses the whole row; qty text takes commas or spaces
only between groups of three; number cells rounded to 6 places. Case C: a comma after a number is punctuation, any
occurrence of qty_text may pass, clause numbers (1.5.2), products (2 x 30), drawing refs (A-10) and "1 250" refused.
Exit codes: one scheme for the estimating commands, the pack exits 3 when items are not priced (proposed ADR 0020).
Shortcuts P71-P73; P63 updated.

W2.20 (8 Dec 2026): exit codes and our additions in their bill. ADR 0020 now holds for `bill.py`, `schedule.py`,
`takeoff.py price` and `fill`, and `bill_xlsx.py write`: the draft is written, and the exit is 3 with one
`NOT PRICED: ref: why` line per item not priced
(`src/builders_estimate/engine.py:not_priced_exit`). The engine command now also exits 3 for
an item the request leaves unpriced, so the engine and the bill command give one answer on J-002 (a provisional sum).
The eval runner keeps its own rule (0 when the run is written; P74). Case B: `bill_layout.v2` (v1 refuses unknown
fields, so a new version; v1 still read) adds `additions`: `prelims`, `overheads`, `profit`, each an item ref (a lump
sum of qty 1 or no qty) or a `Sheet!cell`; two parts at one place are summed. Written by the rate rules (never over
their value, text or a formula cell); not written is reported and the pack exits 3; not named, the summary gives the
amount as before. New prompt `read_bill_layout.v2`. Proposed ADR 0021. Shortcuts P74, P75; P67, P72 closed.

W2.22 (8 Dec 2026): direction 2 blind. A fresh headless Claude Code session (claude-opus-5-5), given a short task
prompt and copies of the J-005 to J-007 bills and J-008, J-009 schedules (no keys, no sent), priced all five in
ERPNext through a small tool (`trial/erpnext_tool.py`: `items`, `quote`, `read`). The reader chose each item and
qty, or a status with a note; plain code checked the lines, typed the rates from W2.8's BOMs and wrote one draft
quotation per job ("W2.22 <job>"), with items not quoted as `Not priced:` paragraphs in the terms. Three of five
passed the tool's check first time; two "to measure" bill items were re-filed as unmapped. Read back into
`evals/recorded/erpnext.mock.v2.json` (W2.8's three unchanged plus the five) and scored by the runner: 16 scored, 0
not run. Choices 43 of 43 as the keys, every trap caught, as direction 3's blind readers. Price delta J-005 -16.4%
(d3 -12.6%), J-006 -30.9%, J-007 -3.7% (d3 -0.4%), J-008 -45.1%, J-009 -25.3%: d2 left two "close" items unmapped
where d3 mapped them as "guess"; the rest equal to the rounding. Proposed ADR 0022. P44 closed; P52 reworded;
shortcuts P76, P77. [Blind run](../architecture/design/direction2.md#blind-run).

W2.24 (8 Dec 2026): source documents to JSON. New prompts `transcribe_schedule.v1` and `transcribe_bill.v1`: Claude
copies a schedule of works (PDF, Word, email) or a bill that is not a workbook (PDF, scan) word for word into
`schedule.json` (`schedule.v2`) or `request.json` (`request.v2`): v1 plus a page per clause or item and a `source`
block (file sha256, pages, prompt, the text export used, text skipped on purpose, questions). v1 files are still
read everywhere. Plain code (`transcribe.py`, stdlib) cannot read a PDF's words, so it checks against a text
export: pdftotext's output, run by Claude on the firm's machine; a Word file and an email are read by plain code
itself. Each clause must be in the text word for word, in order, on its page, its ref printed before it, and no
word of a schedule left over; a bill line with a qty in no item is refused; numbering gaps are questions. Without
an export the output says the words are NOT CHECKED. Blind check: a made-up 2-page schedule PDF (15 clauses, a gap
in the numbering, a clause across the page break, number words, m² and £), a fresh headless reader: 15 of 15
clauses, refs and pages as the key, the check passed first run; 8 changes planted in its copy afterwards (numbers,
number words, a dropped clause, a swap, a summary, a page) each refused. Two faults found and fixed (an empty
question ref; the prompt's return date rule). Proposed ADR 0023. P53 and P59 closed; shortcuts P84-P87.

W2.25 (8 Dec 2026): small fixes from the first-real-job runbook. The pack summary reused a variable, so its file
list read `-> OUT/p, r, e, l, i, m, s` when our prelims or OH&P were not placed in their bill (P78, fixed). `score`,
`erpnext_read`, `xlsx` and `intake check` gave a traceback on a missing input file; now a plain `cannot read: ...`
and exit 1 (ADR 0020: an input has a problem); `tests/test_commands.py` tries a missing file on every command. P82
is reworded to its other half (no sent check against a schedule or take-off for cases A and C). One option name:
`engine.option_name` gives `d3 v1` (or `d2 erpnext v1`) to the pack, bill, schedule, take-off, engine and runner, so
a real job's row lines up with the mock rows; the case stays its own column (P83 closed; the runner's board text is
the same). Intake now exits 2 when the command, an argument or a place is wrong and 1 when a file it reads has a
problem, as ADR 0020 says ([intake](../architecture/design/intake.md#exit-codes)).
