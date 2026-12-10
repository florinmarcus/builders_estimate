# Direction 3, case B: the priced bill

A main contractor sends a bill of quantities. Claude maps each bill item to one of the firm's systems and writes a
`mapping.json`. Plain code checks the mapping, prices with the [engine](engine.md), and writes the rates into a
copy of the bill. An estimator checks it all. Built in W2.7 on mock data
([ADR 0012](../../decisions/0012-case-b-mapping-file-by-a-versioned-prompt.md); case B first:
[ADR 0006](../../decisions/0006-input-cases-and-priced-bill-first.md)).

```mermaid
flowchart LR
    subgraph c["Claude, on the firm's plan (rule 6)"]
        p["prompt map_bill.v1"] --> rd["reads the bill<br/>and the system library"]
    end
    subgraph code["plain code, no model"]
        chk{"check_mapping<br/>all items, systems exist,<br/>units agree, no duplicates"}
        app["apply_mapping<br/>-> request.json"]
        eng["engine.price"]
        pb["priced bill copy<br/>.xlsx, bill order"]
        sc["score vs sent"]
    end
    bill[("bill<br/>(input, never edited)")] --> rd
    lib[("system library<br/>rates.v1")] --> rd
    rd --> map[("mapping.json<br/>item -> system,<br/>or unmapped + question")]
    map --> chk
    chk -- "problems" --> rd
    chk -- "ok" --> app --> eng --> est[("estimate.json")]
    est --> pb
    est --> sc
    pb --> e(["estimator checks<br/>mapping, rates, questions"])
    est --> e
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class e human
```

- Claude reads; plain code checks, prices and writes; the estimator decides. Nothing is sent (rule 5).
- The bill file is read only. The priced bill is a new file. The run refuses an output path that is an input.
- The bill items come from `request.json`, or from the main contractor's own workbook by a layout file
  ([bill workbook](bill-workbook.md)); then the priced bill is a copy of their workbook.

## Steps

1. In a Claude Code session on the firm's plan, Claude follows
   [`src/builders_estimate/prompts/map_bill.v1.md`](../../src/builders_estimate/prompts/map_bill.v1.md): read each
   bill item and the library's systems; write one entry per item, mapped (system, confidence, why) or unmapped
   (reason, question, to whom).
2. Claude runs the check (`--check`) and fixes what it reports. It never forces a map to pass a check: a unit that
   differs, a missing qty or no fitting system means "unmapped" and a question.
3. Plain code applies the mapping to the request (its own `mapping` and `unpriced` are replaced), prices it with the
   engine, and writes `estimate.json`, the priced bill copy and, on request, the draft xlsx and quote.
4. The estimator checks every "likely" and "guess" mapping, the unmapped items and the questions, then returns the
   bill themselves.

## Transcript

A bill that is not a workbook (a PDF, a scan) is copied into `request.json` by Claude, by the prompt
`transcribe_bill.v1` (W2.24, [ADR 0023](../../decisions/0023-source-documents-transcribed-by-a-versioned-prompt-checked-against-a-text-export.md)).
Same flow and same check as the [schedule transcript](schedule.md#transcript-the-source-file-into-schedulejson);
a bill workbook is read by its layout file instead ([bill workbook](bill-workbook.md)).

```mermaid
flowchart LR
    src[("bill PDF or scan<br/>(input, never edited)")] --> p["Claude: prompt<br/>transcribe_bill.v1<br/>copy, never summarise"]
    src -- "pdftotext" --> tx[("text export")]
    p --> rq[("request.json v2<br/>items: ref, ref_text, page,<br/>exact description, qty + qty_text<br/>+ source block")]
    rq --> chk{"transcribe check<br/>(plain code)"}
    tx --> chk
    chk -- "problems" --> p
    chk -- "ok" --> mb["map_bill.v1<br/>-> mapping.json"]
```

- `request.v2` is `request.v1` plus the `source` block and, per item, `ref_text` (the letter as printed, when `ref`
  adds a page: `2/A`) and `qty_text` (the qty as printed: `1,250`). Mapping and unpriced stay empty.
- Checked without the text (`src/builders_estimate/transcribe.py:check_source`): `qty_text` reads as `qty`, its unit
  (when printed) is the item's unit; a page per item of a PDF; case B; every item from the bill.
- Checked with the text (`src/builders_estimate/transcribe.py:check_words`): each description word for word and in
  order. A table's text export puts the ref, qty and unit among the description's words, so only those (at most 8)
  may come between them; any other word is a difference. The item's ref and qty must be printed with it. A line of
  the text that holds a qty and a unit but is in no item is refused (an item left out). Other text (headings,
  preambles, column titles, page totals) may be left out: unlike a schedule, not every word must be used (P86).
- Item letters skipped (A, B, D) are QUESTION lines; I and O are not counted, as bills leave them out.
- The pack takes `request.v2` as it takes `request.v1` (`src/builders_estimate/schema.py:check_request`).

## mapping.json (`mapping.v1`)

Schema: `src/builders_estimate/schemas/mapping.v1.json`, checked by `schema.py`'s own checker (same keywords).

| Field | Holds |
|---|---|
| schema, request | `mapping.v1`; the job ID (`J-002`) |
| library | name and version of the system library read |
| prompt | the prompt file and version followed (`map_bill.v1`) |
| made_by, made_on, note | who made it (Claude, which session kind), the date, what was read |
| items[] | one per bill item, in bill order |
| items[].item, status, unit | bill item ref; `mapped` or `unmapped`; the unit as read from the bill |
| mapped: system, confidence, why | the firm's system code; sure, likely or guess; one short reason |
| mapped: considered | optional: other system codes looked at and turned down |
| unmapped: reason, question, to | why not priced; the question; `estimator` or `main contractor` |

Confidence: **sure** = the bill names the same build-up as the system; **likely** = a detail is not stated but does
not change the build-up much (paint make, ironmongery); **guess** = the closest system, but a detail that changes
cost is not known. The prompt has the full rules.

## Checks (`check_mapping`)

- Shape (schema), then: right job; library name and version agree; every bill item has exactly one entry; no entry
  for an item not in the bill.
- Mapped: system, confidence and why given; system and every `considered` code exist in the library; the unit as
  read equals the bill's unit and the system's unit (no unit conversion, P39); the item has a qty.
- Unmapped: reason, question and to given; no system.
- One problem per line, in plain English; any problem stops the run, nothing is written.

## Priced bill copy

One sheet, "Priced bill", in the bill's own order, every row kept: ref, description, qty, unit, then our rate and
total (a live formula, `ROUND(qty*rate,2)`, so Excel's recalculation agrees with the JSON to the penny), our
system, a note. Unpriced rows keep their place, rate and total blank, note
"NOT PRICED: <reason>". Below the bill rows: measured items total (SUM formula), prelims, overheads, profit and net
total, marked as ours, not bill items. A "Questions" sheet lists the questions. Row 1 of each sheet: DRAFT.

This copy is made when the bill items come as `request.json` (mock jobs: no bill file exists, P35). When the main
contractor's own `.xlsx` is in the job folder with a `layout.json`, the items are read from it and the priced bill
is a copy of **their** workbook with our rates in their own cells, layout kept: [bill workbook](bill-workbook.md)
(W2.17).

## Human in the loop

| Point | Who | What |
|---|---|---|
| Mapping | Claude, then the check | each item mapped with a reason, or unmapped with a question |
| Mapping check | estimator | every "likely", "guess" and unmapped item (they are in the estimate's assumptions and questions) |
| Rates and totals | estimator | the priced bill and the draft xlsx (build-ups, trace) |
| Return | estimator | fills the recipient and sends the bill and quote themselves (rule 5) |

## Results on the mock jobs (8 Dec 2026)

J-002 (case B), the only mock case B job. Mapping by Claude following `map_bill.v1`, recorded in
`evals/mappings/J-002.mock.v1.json`. Read: the bill items in `evals/mock.v1.json` and the system names and units in
`evals/rates.mock.v1.json`. Not read: any document (none exist, P35). Not blind: the mock request already holds a
hand-written mapping from W2.4, which Claude could see. The blind test is [below](#blind-test) (W2.10).

| Item | Mapped to | Confidence | Request's own mapping (W2.4) |
|---|---|---|---|
| 2/B/1 ceiling | EST-CEIMF | sure | EST-CEIMF, sure |
| 2/B/2 lining | EST-LINDD | sure | EST-LINDD, sure |
| 2/B/3 skim and paint | EST-SKMDEC | likely | EST-SKMDEC, likely |
| 2/B/4 partition P1 | EST-PAR70 | sure | EST-PAR70, sure |
| 2/B/5 door set | EST-DOOR | likely | EST-DOOR, likely |
| 2/B/6 provisional sum | unmapped: question to the estimator | | unpriced |

Score against the made-up sent estimate (`score.py`): net £36,438.01 vs £36,437.54, price delta 0.0%; matched 5,
missed 0, extra 0; rate delta (median) 0.01% (3-decimal rates since W2.39; before, £36,437.54 and 0.0%); qty delta n/a (case B). Made-up data on both sides, and the same
library the sent estimate was built from: this tests the plumbing, not the option (P16).

## Blind test

W2.10 (8 Dec 2026). Three new made-up case B bills, mapped by a reader who never saw an answer. Two roles kept apart:

```mermaid
flowchart LR
    subgraph setter["setter (Claude worker)"]
        b[("mock.v2.json<br/>J-005..J-007 bills<br/>+ made-up sent")]
        k[("answers/case-b-key.v1.json<br/>item -> system or unmapped,<br/>traps")]
    end
    subgraph reader["blind reader (fresh headless session)"]
        r["prompt map_bill.v1<br/>+ library + bill copies"]
    end
    b -- "bill only:<br/>no mapping, no sent" --> r
    r --> m[("mappings/J-00x.blind.v1.json")]
    m --> chk{"bill.py --check"}
    chk --> pr["price + score.py<br/>vs sent"]
    m --> cmp["compare_to_key<br/>vs answer key"]
    k --> cmp
```

- **Setter** wrote 3 bills (23 items) in main contractors' own wording, with traps: 2 unit mismatches (bulkhead in
  m2, partition in m), 3 items with no library system (skirting, acoustic rafts, dayworks with a qty), 2 close but
  different (partition 4.2 m high, moisture resistant board), 2 provisional sums. The answer key and the made-up
  "sent" estimates were written before the run. The sent estimator priced the no-system and mismatch items by hand.
- **Reader**: a fresh headless Claude Code session (`claude -p`, model claude-opus-5-5), started in a scratch
  folder outside the repo. Its prompt named only `map_bill.v1.md`, `rates.mock.v1.json` and a copy of each bill
  (request with empty mapping and unpriced; no sent, no key). Tools allowed: Read of those files, Write in the
  scratch folder, and the `bill.py --check` command; Glob, Grep, web and subagents off. Its log shows it read only
  those 5 files. All three mappings passed the check first time. The setter copied them into git unchanged.

| Job | Items | Right (mapped) | Wrong | Unmapped right | Unmapped wrong | Traps caught | Net (ours) | Price delta | Matched / missed / extra | Missed value |
|---|---|---|---|---|---|---|---|---|---|---|
| J-005 retail unit | 8 | 5 | 0 | 3 | 0 | 3 of 3 | £29,436.50 | -12.7% | 5 / 2 / 0 | 14.1% |
| J-006 office L4 | 8 | 5 | 0 | 3 | 0 | 3 of 3 | £26,374.75 | -30.9% | 5 / 3 / 0 | 36.1% |
| J-007 clinic | 7 | 6 | 0 | 1 | 0 | 1 of 1 | £22,591.37 | -0.4% | 6 / 0 / 0 | 0.0% |

Rate delta (median) 0.0% on each job (0.02% and 0.01% on J-005 and J-007 since W2.39's 3-decimal rates; nets
re-run on 10 Dec 2026). Made-up data on both sides (P16).

- **Mapping: 23 of 23 as the key.** Every trap caught: both unit mismatches unmapped with a question (no
  conversion); skirting, rafts and dayworks unmapped; the 4.2 m partition and the moisture resistant board mapped
  to EST-PAR70 as "guess"; both provisional sums unmapped.
- **Confidence differs on 3 items** (not scored as wrong): F/07 decoration "likely" (key: sure; the reader read
  the mist coat as not in the system); B4.6 make good "likely" (key: sure; extent not stated); 7.5 FD30S door
  "guess" (key: likely; smoke seals). All on the cautious side.
- **The price gap is the unmapped items, not wrong maps.** J-005 misses the m2 bulkhead and the skirting, J-006 the
  partition in m, the rafts and the dayworks: right to leave unpriced, but 14-36% of the sent lines' value waits
  for the estimator. The two "guess" items price at the EST-PAR70 rate, under the sent hand rate (J-005 F/03,
  J-007 7.3): the estimator must check them, as the prompt says.
- **What this does not show** (P46): one setter and one reader of the same model; 23 items on a 9-system library;
  bills as clean text, not a contractor's spreadsheet. Now in git, these bills are no longer blind for a later run.

**Prompt: no change needed for v1.** Nothing was mapped wrongly. Two possible v2 points, not made: say whether a
mist coat counts as part of "two coats emulsion" (a library naming point), and ask for the height or area to be
named in the question for a unit mismatch (the reader did this unprompted).

## Commands

```
python3 -m builders_estimate.bill evals/mock.v1.json --job J-002 --mapping evals/mappings/J-002.mock.v1.json \
    --rates evals/rates.mock.v1.json --prelims evals/prelims.mock.v1.json \
    -o J-002.estimate.json --bill J-002.priced-bill.xlsx [--xlsx J-002.xlsx] [--quote J-002.txt]
python3 -m builders_estimate.bill evals/mock.v1.json --job J-002 --mapping M.json --rates R.json --check
```

With a mock file the score against the job's sent estimate is printed (percentages only). Outputs for real jobs go
to the private store, not git.

Exit codes ([ADR 0020](../../decisions/0020-command-exit-codes.md), W2.20): 0 written, every item priced; 1 an input
has a problem (listed; nothing written); 2 the command is wrong or an output is an input (nothing written); 3 written,
but some items are not priced (unmapped, or mapped but not priceable): a `NOT PRICED:` line each, the same code
as the draft pack (`src/builders_estimate/engine.py:not_priced_exit`). `--check`: 0 when the mapping passes.

## Where in the code

- Checks and apply: `src/builders_estimate/bill.py:check_mapping`, `src/builders_estimate/bill.py:apply_mapping`.
- Pricing and questions: `src/builders_estimate/bill.py:price_with_mapping`.
- Priced bill: `src/builders_estimate/bill.py:priced_bill_rows`, `src/builders_estimate/bill.py:write_priced_bill`,
  `src/builders_estimate/xlsx.py:write_workbook`.
- Run: `src/builders_estimate/bill.py:run`, `src/builders_estimate/bill.py:main`.
- Schema: `src/builders_estimate/schema.py:check_file` (shape of `mapping.v1`).
- Transcript (W2.24): `src/builders_estimate/transcribe.py:check`, `src/builders_estimate/transcribe.py:check_words`;
  prompt `src/builders_estimate/prompts/transcribe_bill.v1.md`; schema
  `src/builders_estimate/schemas/request.v2.json`; tests `tests/test_transcribe.py`.
- Blind test: `src/builders_estimate/evals.py:compare_to_key` (a mapping against the answer key),
  `src/builders_estimate/schema.py:check_request` with `mapped=False` (a bill not yet mapped).
- Tests: `tests/test_bill.py:test_j002_end_to_end_reproduces_the_sent_net`,
  `tests/test_bill.py:test_blind_mapping_passes_checks_and_scores_reproduce`,
  `tests/test_bill.py:test_compare_to_key_counts_wrong_and_wrongly_unmapped`,
  `tests/test_bill.py:test_each_mapping_problem_is_found`,
  `tests/test_bill.py:test_priced_bill_keeps_rows_in_order_and_fills_rates`,
  `tests/test_bill.py:test_unmapped_item_is_flagged_not_priced`, `tests/test_bill.py:test_bill_has_no_way_to_send`.

## Open points

P35 (no mock documents), P84 to P87 (transcript limits), P39 (unit conversion), P42 (no record of the estimator's mapping checks), P46 (the blind test is small and one-model), P20 (no second checker).
