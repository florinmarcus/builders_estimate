# Take-off bridge: a builders-takeoff draft into our request

The sibling repo builders-takeoff (a Claude plugin, on the firm's own plan) drafts a quantity take-off from drawings,
measured to NRM 1. This flow reads that draft by plain code, has Claude map its lines to the firm's systems by a
versioned prompt, and gives the engine a case A request, or fills a case C scope's "to measure" items. Built in
W2.14 on made-up take-offs only ([ADR 0017](../../decisions/0017-take-off-bridge-reads-the-review-file.md)).

```mermaid
flowchart LR
    dr[("drawings, spec<br/>(firm's storage)")] --> plug
    subgraph sib["builders-takeoff (sibling)"]
        plug["plugin on the firm's<br/>Claude plan: draft-takeoff<br/>skill, measures to NRM 1"]
    end
    plug --> tf[("draft take-off<br/>review.vN.json + review.xlsx")]
    subgraph code["plain code, no model (takeoff.py)"]
        rd["read_takeoff<br/>JSON or xlsx -> lines"]
        chk{"check_mapping<br/>(bill.py's checks)"}
        ra["case A: to_request<br/>-> price_case_a"]
        fc["case C: fill_scope<br/>-> price_case_c"]
    end
    tf --> rd --> ln[("take-off lines<br/>ref, element, NRM 1 code,<br/>description, qty, unit,<br/>basis, source, working,<br/>questions")]
    subgraph cl["Claude, firm's plan (rule 6)"]
        mp["prompt map_takeoff.v1"]
    end
    ln --> mp --> m[("mapping.json<br/>mapping.v1: line -> system<br/>or unmapped + question")]
    m --> chk
    chk -- "problems" --> mp
    chk -- "ok" --> ra & fc
    sc[("scope.json (case C)<br/>to measure items")] --> fc
    ra --> rq[("request.json case A")] --> eng["engine.price"]
    fc --> rc[("request.json case C<br/>to measure filled")] --> eng
    eng --> est[("draft estimate.json<br/>+ take-off questions,<br/>guesses, workings")]
    est --> e(["estimator checks"])
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class e human
```

- Claude reads and maps; plain code reads the file, checks, fills and prices; the estimator decides. Nothing is
  sent (rule 5). The take-off itself runs in builders-takeoff, never on our server.
- No new schema: the mapping is a `mapping.v1` file, the same as case B, checked by the same code
  (`src/builders_estimate/bill.py:check_mapping`).

## The take-off file we read

Checked in the sibling repo at commit c4d57f7 (7 Dec 2026). Its deliverable is two files in the job folder
(sibling ADR 0023, accepted; plugin skill `draft-takeoff`, steps 10 and 13):

| File | What it is | Where it comes from (sibling) |
|---|---|---|
| `review.vN.json` | the source of truth, schema `review.v0`; v1 by the plugin, v2.. after the builder's changes | `takeoff/review.schema.v0.json`; checked by `takeoff/review.py`, function `validate` |
| `review.xlsx` | the estimator's workbook, made from the latest version; never read back by the sibling | `takeoff/views.py`, functions `xlsx_sheets` and `to_xlsx` (zipfile, inline strings) |

`review.v0` JSON, the fields we use:

| Part | Fields |
|---|---|
| top | `schema` (`review.v0`), `version`, `saved_at`, `made_by` (`step1` or `step2`) |
| `header.job` | `id`, `title` (the take-off's own job id, not ours) |
| `header.drawings[]` | `id` (D1..), `file`, `sha256`, `pages`, `number`, `revision`, `scale`, `scale_check` |
| `header.specifications[]` | `id` (S1..), `file`, `title`, `revision`, `pages`, `sha256` (optional) |
| `sections[]` | 15 fixed sections in build order (preliminaries ... provisional sums), `status` applies or not applicable |
| `sections[].lines[]` | `ref` (`9.1`), `description`, `quantity`, `unit` (m, m2, m3, nr, item, t), `source` (`drawing`, `page`, `how_measured`, `basis`: dimensioned, scaled, counted, assumed, provisional, builder; `also`), `nrm1_code` (optional), `changes[]` (builder's: field, was, now; `removed`) |
| `questions[]` | `id` (Q1..), `section`, `line_ref` (optional), `text`, `answers[]` (open = no answers) |

`review.xlsx` tabs: Summary (row 1 title; rows Job, Version, Saved, Made by), one tab per section that applies
(`"9 Internal walls and stairs"`), Questions, Not applicable. Section tab columns: Ref, Description, Specification,
Quantity, Unit, Basis, Drawing, Page, How measured, NRM 1 code, Question. Basis shows as words ("written on drawing",
"scaled from drawing", "counted", "GUESS", "provisional sum", "builder"). Rows with no Ref are section questions or
notes. Removed lines are left out; quantities are number cells.

- **We prefer the JSON**: it has the drawing files' hashes, so request items name their document and page. The
  workbook has no hashes, so its lines carry the drawing only as text.
- Builder changes are applied the sibling's way (quantity, unit, description replace the field; how measured and
  basis replace the source's); removed lines are left out; answered questions are not carried.
- The sibling's `extract/draft.py` writes a `takeoff.csv` for its own evals. That is not the deliverable and is not
  read here.
- Our tests build made-up take-offs in this format. Checked once by hand (not in CI, the sibling is not a
  dependency): both pass the sibling's own `validate`, and its real `to_xlsx` output reads to the same lines as the
  JSON.

## NRM 1 and NRM 2: the gap (P8)

- **NRM 1** is the RICS rules for cost estimates and cost plans: measured by element (for fit-out work, group
  elements 2.7 internal walls and partitions, 2.8 internal doors, 3 internal finishes). builders-takeoff measures to
  it.
- **NRM 2** is the RICS rules for bills of quantities: measured by work section, with finer rules on what to
  deduct, how to split by height or type, and what is included. Main contractors' bills to the firm are usually
  NRM 2 (an assumption, [inputs and outputs](inputs-outputs.md)).
- **The firm prices by its own systems** (m2 of partition type, m of bulkhead, nr of doors), by its own rules (P19).
- So a take-off line can be coarser or finer than a system, in another unit, or measured by a rule the firm would
  not use (openings deducted or not). The bridge does no conversion: Claude maps a line only when the unit is the
  system's (`map_takeoff.v1`), says in `why` when the NRM 1 rule differs, and marks it `guess` or unmapped. The
  sibling's sections are a house build (15 fixed sections); fit-out lines fall mostly in internal walls, windows and
  doors, finishes and fittings.
- NRM is RICS copyright: section numbers only, here and in the prompt (rule 4).

## Steps

1. builders-takeoff makes the draft in the firm's folder (sibling: `draft-takeoff` skill). The estimator may make
   step 2 changes (review.v2.json ...).
2. Claude runs `python3 -m builders_estimate.takeoff lines TAKEOFF` and follows
   [`map_takeoff.v1`](../../src/builders_estimate/prompts/map_takeoff.v1.md): one `mapping.v1` entry per line,
   `item` = the line's ref, mapped to a system with the same unit, or unmapped with a question.
3. `takeoff check` runs `check_mapping` against a request made from the lines (every line once, systems in the
   library, units agree). Claude fixes what it reports; it never forces a map.
4. **Case A** (`price`): plain code makes a `request.v1` case A, one item per line (ref, source `take-off`, qty,
   unit, document and page), applies the mapping (`bill.py`'s rule) and prices with the engine.
5. **Case C** (`fill`): the scope file is checked as usual; for each "to measure" item, plain code sums the take-off
   lines mapped to its system, **only when no other scope item uses that system**; the item is then priced at that
   qty with the less sure of the scope's and the lines' confidence. Otherwise it stays a question that says why.
6. **Never over a stated qty**: a priced scope item keeps the schedule's qty; if the take-off total for its system
   differs, that is a question. Take-off lines on a system no scope item uses (e.g. work the main contractor
   excluded) are listed, not priced.
7. In both cases the draft carries the take-off: a trace line per used line (its source, working, basis, NRM 1
   code), each open question (case A all; case C those on used lines and their sections), and an assumption for
   each guessed line.

## Tests (made up)

| Test | Take-off | Result |
|---|---|---|
| Case A | made-up office floor, v2 (8 lines: one removed, one qty changed, one guess, one provisional sum) | request passes `check_request`; 6 lines priced, 2 unmapped with questions; net £19,519.74 (mock; £19,519.37 before W2.39's 3-dp rates); JSON and xlsx price the same |
| Case C | made-up take-off of mock J-008's drawing (10 lines), scope `J-008.blind.v1` unchanged | 2.3, 3.2, 4.2 filled; 2.1 kept at 96 m2 with a question (take-off 98.4); grid ceiling lines unused (excluded); price delta -45.1% to -5.3%, matched 4 to 7, missed value 51.9% to 5.2% (only the provisional sum) |

The case C take-off was written after seeing J-008's sent estimate, so it is not a blind test (P56).

## Commands

```
python3 -m builders_estimate.takeoff lines TAKEOFF
python3 -m builders_estimate.takeoff check TAKEOFF --job J-010 --mapping M.json --rates R.json
python3 -m builders_estimate.takeoff price TAKEOFF --job J-010 --return-by 2026-12-22 [--vat V] --mapping M.json \
    --rates R.json [--prelims P.json] -o EST.json [--xlsx DRAFT.xlsx] [--quote QUOTE.txt]
python3 -m builders_estimate.takeoff fill TAKEOFF --schedule evals/mock.v3.json --job J-008 \
    --scope evals/scopes/J-008.blind.v1.json --mapping M.json --rates R.json -o EST.json
```

TAKEOFF is a `review.vN.json`, its folder (the highest version) or a `review.xlsx`. Real take-offs and their
outputs stay in the firm's storage or the private store, never git.

Exit codes ([ADR 0020](../../decisions/0020-command-exit-codes.md), W2.20): 0 done (price and fill: every item priced); 1 an input
has a problem (listed; nothing written); 2 the command is wrong or an output is an input (nothing written); 3 price or
fill wrote the draft, but some items are not priced (unmapped lines, or "to measure" items the take-off did not
fill): a `NOT PRICED:` line each (`src/builders_estimate/engine.py:not_priced_exit`).

## Where in the code

- Reading: `src/builders_estimate/takeoff.py:read_takeoff`, `src/builders_estimate/takeoff.py:read_review`,
  `src/builders_estimate/takeoff.py:read_xlsx`, `src/builders_estimate/takeoff.py:read_workbook`.
- Case A: `src/builders_estimate/takeoff.py:to_request`, `src/builders_estimate/takeoff.py:price_case_a`,
  `src/builders_estimate/bill.py:check_mapping`, `src/builders_estimate/bill.py:apply_mapping`.
- Case C: `src/builders_estimate/takeoff.py:fill_scope`, `src/builders_estimate/takeoff.py:price_case_c`,
  `src/builders_estimate/schedule.py:price_with_scope` (takes the filled request).
- Carried into the draft: `src/builders_estimate/takeoff.py:_carry`. Command line:
  `src/builders_estimate/takeoff.py:main`.
- Prompt: `src/builders_estimate/prompts/map_takeoff.v1.md`. Tests: `tests/test_takeoff.py`.

## Open points

P8 (NRM 1 vs NRM 2 and the firm's own rules), P19 (case A rules), P39 (no unit conversion), P56 (no blind or real
take-off run yet), P57 (a shared system across scope items is not split), P58 (the bridge is not in the eval runner
and pins no sibling version).
