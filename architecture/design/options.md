# Options: the three directions

Three ways to give the estimators a draft. We pick by score, not by opinion ([evals](evals.md),
[ADR 0003](../../decisions/0003-evaluation-first.md)). Evidence so far, up to W2.22 (8 Dec 2026): direction 3 runs
all three cases on made-up data, with blind reading tests for cases B and C; direction 2 (ERPNext) priced all eight
mock jobs live, five of them blind (W2.22); direction 1 is not tried. **No real job yet (Q7): every score is mock only and tests the harness, not the
options (P16).**

```mermaid
flowchart TB
    subgraph d1["1 Commercial tool, by hand"]
        bb["Bluebeam Revu Max<br/>case A take-off, MCP to Claude<br/>not tried (W2.9)"]
        est1["one of Quofix, Nexley,<br/>Chalkstring: not tried (W2.9)"]
    end
    subgraph d2["2 Open source, customised"]
        erp["ERPNext v16 + Claude agent<br/>J-002..J-004 live (W2.8);<br/>blind J-005..J-009, 43 of 43 (W2.22)"]
        bw["Bidwright, OCE<br/>on the trial server (W1.9-W1.12)<br/>no mock job priced"]
    end
    subgraph d3["3 Our own: Claude reads, engine prices"]
        b3["case B: bill mapping<br/>blind 23 of 23 (W2.10);<br/>workbook, made-up (W2.17)"]
        c3["case C: schedule to scope<br/>blind 20 of 20 (W2.13)"]
        a3["case A: take-off bridge<br/>made-up, not blind (W2.14)"]
        pk["draft pack, one command (W2.15)"]
    end
    d1 & d2 & d3 --> ej[("estimate.json")] --> h["runner + harness:<br/>mock scores only (P16)"]
    h -.-> real{"held-out real jobs<br/>(Q7): none yet"}
    subgraph key["key"]
        k1["built, mock-tested"]:::mock
        k2["tried live on trial server"]:::live
        k3["not tried"]:::none
    end
    class b3,c3,a3,pk mock
    class erp,bw live
    class bb,est1 none
    classDef mock fill:#d6f5d6,stroke:#060,color:#111
    classDef live fill:#fff2cc,stroke:#b80,color:#111
    classDef none fill:#eeeeee,stroke:#888,color:#111,stroke-dasharray:4 3
```

## What each direction has shown

Exact figures from the linked docs. Price delta is ours vs the made-up "sent" estimate, net before VAT. "Mock" means
made-up data on both sides, often by the same model.

### Direction 3: our own (Claude reads, plain code prices)

| Case | What was done | Result | Link | Limits |
|---|---|---|---|---|
| B (bill) | W2.7: Claude mapped mock J-002 by prompt `map_bill.v1`; `bill.py` checked, priced, wrote a priced bill copy | price delta 0.0%; 5 / 0 / 0 matched, missed, extra; not blind | [priced bill](priced-bill.md) | the request already held a hand mapping Claude could see |
| B (bill), blind | W2.10: a setter wrote 3 bills (J-005 to J-007, 23 items, 7 traps) and a key; a fresh headless reader mapped them | 23 of 23 as the key, 0 wrong, 7 of 7 traps caught; price delta J-005 -12.6%, J-006 -30.9%, J-007 -0.4%; the gap is items rightly left unmapped (14-36% of sent line value) | [blind test](priced-bill.md#blind-test) | small, one model for setter and reader, 9-system library, clean text bills; now in git, so no longer blind (P46) |
| B (workbook) | W2.17: Claude writes `layout.json`; plain code reads their `.xlsx` and writes our rates into a copy | made-up J-002-like bill: net £36,438.01, as the typed request; only target cells change | [bill workbook](bill-workbook.md) | made-up workbooks only, no real bill seen (P35, Q9); P66-P71 below |
| C (schedule) | W2.6: engine priced mock J-004 from its request | price delta -5.15%; no missed or extra lines | [engine](engine.md) | request typed, not read |
| C (schedule), blind | W2.13: a setter wrote 2 prose schedules (J-008, J-009, 20 items, 16 traps) and a key; a fresh headless reader wrote `scope.json` by `read_schedule.v1` | 20 of 20 as the key (status, system, qty), 16 of 16 traps; price delta J-008 -45.1%, J-009 -25.3%; the gap is items to measure, a provisional sum and dayworks (32-52% of sent line value) | [case C blind test](schedule.md#blind-test) | small, one model (P55); its first check failed on field rules, fixed by the reader; clauses typed as text (W2.24 adds the transcript by prompt, checked against the source's text) |
| A (take-off) | W2.6: engine priced mock J-003 from its request | price delta -0.75%; no missed or extra lines | [engine](engine.md) | request typed, not read |
| A; C to measure | W2.14: `takeoff.py` reads a builders-takeoff draft; Claude maps its lines by `map_takeoff.v1` | made-up office take-off: 8 lines, 6 priced, 2 unmapped with questions, net £19,519.74; J-008 "to measure" filled: price delta -45.1% to -5.3%, matched 4 to 7 | [take-off bridge](takeoff-bridge.md) | made-up take-offs; the J-008 one written after seeing its sent estimate, so not blind (P56); not in the runner (P58); NRM 1 lines vs the firm's NRM 2 bills (P8); case A rules are guesses (P19) |
| all | W2.15: one command turns a job folder into `estimate.xlsx`, `estimate.json`, `priced-bill.xlsx` (B), `questions.txt`, `quote.txt`, all DRAFT | each pack's net equals its case's own command (J-002 £36,438.01, J-008 £18,344.48; 3-dp rates since W2.39) | [draft pack](draft-pack.md) | no estimator has used it (P61); a PDF bill or a schedule is copied into JSON by Claude by prompt and checked against the source's text (W2.24); not tried on a real file (P84, P85) |

The runner scores d3 on all 8 mock jobs (W2.12; [scoreboard](evals.md#scoreboard-8-dec-2026)).

### Direction 2: open source, customised

| Candidate | Case | What was done | Result | Link | Limits |
|---|---|---|---|---|---|
| ERPNext v16 + Claude agent | B | W2.8: the agent entered items, draft BOMs and a draft quotation for J-002 by REST; plain code read it back | price delta +0.05%; 5 / 0 / 0; rate delta 0.03% | [direction 2](direction2.md), [ADR 0013](../../decisions/0013-direction-2-erpnext-quotation-read-back.md) | used the request's own mapping: not blind (the blind run is below); scripted REST calls, not a free run through ERPNext's MCP server (P76) |
| ERPNext | A | W2.8, J-003 | price delta -0.75%; 5 / 0 / 0 | as above | as above |
| ERPNext | C | W2.8, J-004 | price delta -5.15%; 5 / 0 / 0 | as above | as above |
| ERPNext | B, C blind jobs | W2.22: a fresh reader chose the ERPNext items for J-005 to J-009 through a small tool; plain code typed the rates and read the drafts back | 43 of 43 as the keys, as d3; price delta J-005 -16.4%, J-006 -30.9%, J-007 -3.7%, J-008 -45.1%, J-009 -25.3% (d3: -12.6%, -30.9%, -0.4%, -45.1%, -25.3%) | [blind run](direction2.md#blind-run), [ADR 0022](../../decisions/0022-direction-2-blind-reader-chooses-items-plain-code-types-rates.md) | same model as the setter; our checks in the tool, not ERPNext's (P77); no free MCP run (P76); two "close" items left unmapped where d3 guessed |
| Bidwright | none | W1.5, W1.12: code study; installed on the trial server, role guide | good ideas (assemblies, labour units, line ledger, pack check); USD, no VAT or CIS; AGPL | [study](../../research/oss-study-estimating.md), [guide](../../knowledge/bidwright/guide.md) | no mock job priced; tried only if ERPNext fails |
| OpenConstructionERP | none | W1.5, W1.11: code study; installed on the trial server, role guide | Decimal engines, waste, cutting optimisers, UK pack; very large; AGPL; UK rates from a foreign base, licence "pending" | [study](../../research/oss-study-estimating.md), [guide](../../knowledge/oce/guide.md) | as Bidwright |

ERPNext's scores equal direction 3's to the rounding. That is expected: same mapping, same library, same prelims.
In W2.8 ERPNext held the pricing only; the reading (mapping) came from the request. W2.22 tested the reading step
blind: the reader inside ERPNext chose as the keys on all 43 items, as d3's readers did; it was more cautious on two
"close" items. The checks that kept it to the rules were ours, in the tool (P77). Set-up time: none on top of the W1.7 site and the W1.8 roles ([direction 2](direction2.md)).

**What ERPNext could not hold** (W2.8, gap ids from [gaps.yaml](../../knowledge/erpnext/gaps.yaml), 24 gaps in all):

| Topic | What happened |
|---|---|
| Bill refs (G01) | no ref field on a quote line; typed at the start of each description, parsed back |
| Waste (G02) | no waste field; folded into BOM row qty, so net qty and waste % are not visible |
| Packs (G03) | no pack rounding; no material order list comes back |
| Rate from build-up (G04) | a quote line has no BOM link; the agent typed rate = BOM cost x 1.1448 |
| Prelims, OH&P (G06) | no home; prelims as one lump-sum line, OH&P inside each typed rate |
| Labour | a BOM row like a material; no hours per grade on the quotation; reader brings no labour or materials (P43) |
| BOM rounding | each row rounded to the penny: 4 of 9 sell rates differ from the engine by 1-3p; J-002 is £17.70 over |
| Confidence, questions | no field for either; both come from the request |
| VAT | text in the quotation terms only; no tax template (P45) |
| Snapshot | draft BOMs, one per system for all jobs; no per-job snapshot (G05, P45) |

### Direction 1: commercial tools

Not tried. W2.9 (one trial window, run by hand on held-out jobs) waits for held-out real jobs and Florin. Facts below
are from vendor pages seen on 4 Dec 2026, as recorded in research; prices and trial terms move and are re-checked on
the day.

| Candidate | Case | Facts from research | Source |
|---|---|---|---|
| Bluebeam Revu Max | A (measures only) | 14 days free, work email, no card; Max has an MCP server for Claude Desktop (Revu 21.9+), per Bluebeam's support page: document search, summaries, markup edits; quantities not mentioned; not on Anthropic's directory; Quantity Link to Excel; measures only, no materials | [trials](../../research/trials-and-anthropic-lists.md) [17][19][50], [landscape](../../research/interiors-tools-landscape.md) [19][20] |
| Quofix | A (drylining) | turns walls into board, stud, track; £9.99 a package, £49.99/mo; CSV, Excel and Cubit import CSV; trial terms not confirmed | [landscape](../../research/interiors-tools-landscape.md) [1], [trials](../../research/trials-and-anthropic-lists.md) [8] |
| Nexley | A; B not confirmed | 7 days free after a 20-minute set-up call, then £799/mo; BoQ export as xlsx; AI model not named | [trials](../../research/trials-and-anthropic-lists.md) [9] |
| Chalkstring | not confirmed | 30 days free, UK specialist contractors only, a sample of rates first, no card; export not confirmed | [trials](../../research/trials-and-anthropic-lists.md) [12] |
| Causeway, Access, Togal | none | demo only, no hands-on found | [trials](../../research/trials-and-anthropic-lists.md) |

- Case B: "none of the UK tools found reads a main contractor's BoQ and maps its lines to systems (Nexley and MyQS
  come closest; not confirmed in depth)" ([landscape](../../research/interiors-tools-landscape.md) section 7).
- Case C: not looked at in research.

## What direction 3 cannot do yet

From the [parking lot](../../requirements/parking-lot.md).

| Item | Limit |
|---|---|
| P16 | every score is on mock jobs, made up on both sides |
| P46, P55 | blind tests are small and one-model (setter and reader the same model); 23 and 20 items on a 9-system library; may be too easy |
| P56, P58 | take-off bridge: made-up take-offs only, not blind, not in the runner |
| P84, P85 | a PDF, Word or email schedule, or a PDF bill, is copied by Claude by prompt and checked against a text export (W2.24): one clean made-up PDF run blind; scans not checked |
| P35 | mock jobs have no documents: no run has read a drawing, spec or bill file |
| P66 | bill copy: LibreOffice shows their old totals until recalculated |
| P75 | bill copy: our prelims, overheads and profit go into their bill only where the layout names one item or cell (ADR 0021) |
| P68 | bill copy: no DRAFT mark without a note column |
| P69 | bill reader: one row per item; `.xls`, `.xlsm`, `.ods` and PDF bills not read |
| P70 | bill layout: a titled but wrong column is caught only by Claude's compare |
| P71 | bill copy: a cell inside a merged range is written, no check |
| P39 | no unit conversion: a unit mismatch is a question, not a price |
| P42 | the estimator's accept or change per mapping is not recorded |
| P61 | no estimator has used the draft pack |

## Candidates

| Direction | Candidate | Set-up it needs | Into the harness by | State |
|---|---|---|---|---|
| 1 | Bluebeam Revu (Max) | take-off templates per system; 14-day free trial, work email | Quantity Link to Excel, then a converter; by hand | not tried (W2.9) |
| 1 | Quofix | drylining systems, the firm's rates | CSV export, then a converter | not tried (W2.9) |
| 1 | Nexley | 20-minute set-up call; the firm's outputs per m2 | xlsx BoQ export | not tried (W2.9) |
| 1 | Chalkstring | a sample of the firm's rates before the trial | export not confirmed: may be typed | not tried (W2.9) |
| 2 | ERPNext v16 + Claude agent | Items, BOMs (build-ups), price lists from the tuning jobs; custom fields for waste and bill refs | agent writes a draft Quotation; plain code reads it back | 8 mock jobs, live; 5 blind (W2.8, W2.22) |
| 2 | Bidwright | UK units, GBP, VAT; the firm's assemblies and labour units | its API, read back | on the trial server; no mock job |
| 2 | OpenConstructionERP | the firm's own prices | its API, read back | on the trial server; no mock job |
| 3 | Our own | the firm's systems and rates as files; prompts per case | writes estimate.json itself | 8 mock jobs, blind B and C reading ([ADR 0008](../../decisions/0008-rate-build-up-engine-in-our-own-code.md), [0012](../../decisions/0012-case-b-mapping-file-by-a-versioned-prompt.md), [0016](../../decisions/0016-case-c-scope-file-by-a-versioned-prompt.md)) |

## Order of trials

1. **Direction 3 and the harness first**, on mock jobs: done for all three cases (W2.3-W2.17).
2. **Direction 2: ERPNext first**: three mock jobs done (W2.8), five blind (W2.22). Not yet: a free run through
   ERPNext's MCP server (P76). Bidwright and OCE only if ERPNext's set-up fails on the tuning jobs.
3. **Direction 1 last, in one short trial window**, once there are held-out jobs to run: trials expire in 7 to 30
   days. Bluebeam for case A; one estimating tool, chosen by the firm's trade mix (drylining-heavy: Quofix or Nexley;
   broader: Chalkstring). Prices and trial terms re-checked on the day (they move).

## Fair play

- All options get the same tuning jobs, the same rates, and the same held-out jobs.
- Set-up time is a score, not hidden: a tool that needs 3 weeks of set-up per firm says so on the sheet.
- AGPL code (Bidwright, OCE) runs as a separate app on a trial server; we never copy its code into ours.
- Rule 6 holds for real data: no model runs on our server. The trial server's Bidwright local model is a mock-data
  exception only (P9).
- Direction 3 is ours, and its mock jobs, keys and blind readers were made by the same model: we mark our own
  homework until real held-out jobs come ([ADR 0003](../../decisions/0003-evaluation-first.md)).

## Provisional lean (mock data only — not a decision)

**No decision is taken. The decision is Florin's, with the firm, after real-job scores.** No ADR is written for this.

What the mock evidence points to, today:

- **Direction 3 as the main line.** It is the only direction run on all three cases, the only one with blind reading
  tests (B: 23 of 23, C: 20 of 20), and it holds what ERPNext could not (bill refs, waste, packs, labour, confidence,
  questions). One command already writes the estimator's draft pack.
- **Direction 2 (ERPNext) adds no price accuracy on mock data.** Given the same mapping, it priced the same to the
  rounding, with more steps by hand. Its place may be the job budget after a won bid, getting sell rates and budgets
  from us, as proposed ADR 0008 says. W2.22 ran it blind: it read as well as direction 3 and priced
  no closer (two cautious unmapped items left J-005 and J-007 3-4 points further off). A guess until a budget
  hand-off is scored.
- **Direction 1 is unknown.** No trial yet. Research found no UK tool that maps a main contractor's BoQ to systems
  (not confirmed in depth), so case B is where it is least likely to compete. A guess until W2.9.

Why it means little yet: made-up data on both sides, small one-model tests, no document ever read, no estimator
has used a pack (P16, P35, P46, P55, P61).

**What would change it:** the first real jobs, scored through the runner on the held-out split, with every option
set up on the same tuning jobs and frozen before the run ([ADR 0003](../../decisions/0003-evaluation-first.md),
[ADR 0005](../../decisions/0005-tuning-and-held-out-split.md)). Per case, job by job ("better on k of n jobs", no
pooling, [evals](evals.md#few-jobs-comparison-not-statistics)): if direction 1 or 2 is closer to the sent price, misses
less value, or saves more estimator time once set-up hours count, the lean moves to it for that case.

## Open points

P9, P16, P21, P43, P45, P46, P55, P56, P58, P61, P66-P71, P76, P77, P84-P87. Questions Q3, Q7, Q8, Q14, Q15.
