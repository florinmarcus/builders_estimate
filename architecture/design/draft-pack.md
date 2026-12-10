# Draft pack: one job folder in, the estimator's draft pack out

One command turns a job folder into everything the estimator checks: the draft estimate (xlsx and its JSON twin), a
priced bill copy (case B), the question list and the draft quote text. Claude does the reading first, on the firm's
plan, by the prompt for the case. The command is plain code: it finds the case from the files, checks them, calls the
existing case code and writes the pack. The estimator checks, changes and sends himself. We never send. Built in
W2.15 on mock jobs ([ADR 0018](../../decisions/0018-draft-pack-job-folder-and-one-command.md)).

```mermaid
flowchart LR
    mc(["main contractor's<br/>tender pack"]) --> jf
    subgraph jf["job folder (firm's storage)"]
        fb[("B: bill.xlsx + layout.json,<br/>or request.json;<br/>+ mapping.json")]
        fc[("C: schedule.json<br/>+ scope.json<br/>(+ take-off + mapping.json)")]
        fa[("A: review.vN.json or review.xlsx<br/>+ mapping.json + job.json")]
    end
    subgraph cl["Claude, firm's plan (rule 6)"]
        pb["read_bill_layout.v2<br/>map_bill.v1"]
        pc["read_schedule.v1<br/>(+ map_takeoff.v1)"]
        pa["map_takeoff.v1"]
    end
    tko["builders-takeoff<br/>draft take-off"] --> fa & fc
    pb --> fb
    pc --> fc
    pa --> fa
    subgraph code["plain code: python3 -m builders_estimate.pack"]
        det{"which case?<br/>(files, or --case)"}
        chk{"checks<br/>(bill.py, schedule.py,<br/>takeoff.py)"}
        pr["price: engine"]
    end
    fa & fb & fc --> det --> chk
    chk -- "problems: exit 1,<br/>nothing written" --> cl
    chk -- "ok" --> pr --> out
    subgraph out["draft pack folder (-o)"]
        x[("estimate.xlsx")]
        j[("estimate.json")]
        bq[("priced-bill.xlsx (case B):<br/>their bill + our rates<br/>(+ prelims, OH&P where named),<br/>or our layout")]
        q[("questions.txt")]
        qt[("quote.txt<br/>DRAFT")]
    end
    out --> e(["estimator checks, changes,<br/>sends himself"])
    e -.-> mc
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class e,mc human
```

- Claude reads; plain code checks, prices and writes; the estimator decides and sends. Nothing is sent by us
  (rule 5). No model runs in the command (rule 6).
- No new pricing logic: the command calls `bill.py`, `schedule.py`, `takeoff.py`, `engine.py` and `xlsx.py`.

## Job folder: the files per case

Fixed file names, so one command needs no flags per case. Inputs are only read, never written.

| Case | Files | Who makes them |
|---|---|---|
| B: a bill workbook | `bill.xlsx` (the main contractor's own, as sent), `layout.json` (`bill_layout.v2`: where the items are, and where our prelims, overheads and profit go; v1 still read) and `mapping.json` (`mapping.v1`) | Claude follows `read_bill_layout.v2` for `layout.json` ([bill workbook](bill-workbook.md)), then `map_bill.v1` for `mapping.json` |
| B: a bill in another form (PDF, scan) | `request.json` (`request.v2`: the bill items, ref, description, qty, unit as the bill prints them, a page each, and a source block; `request.v1` still read) and `mapping.json` | Claude follows `transcribe_bill.v1` for `request.json` and runs its check against the bill's text ([transcript](priced-bill.md#transcript)), then follows `map_bill.v1` for `mapping.json` |
| C: a schedule of works | `schedule.json` (`schedule.v2`: the clauses as sent, a page each, and a source block; `schedule.v1` still read) and `scope.json` (`scope.v1`) | Claude follows `transcribe_schedule.v1` for `schedule.json` and runs its check against the source's text ([transcript](schedule.md#transcript-the-source-file-into-schedulejson)), then follows `read_schedule.v1` for `scope.json` |
| C with a take-off | as C, plus `review.vN.json` (or `review.xlsx`) and `mapping.json` | builders-takeoff writes the take-off; Claude follows `map_takeoff.v1` for `mapping.json` (its lines, not the scope's) |
| A: drawings only | `review.vN.json` (highest N), or `review.xlsx`, plus `mapping.json` and `job.json` | builders-takeoff writes the take-off; Claude follows `map_takeoff.v1`; the estimator or Claude writes `job.json` |

`job.json` (case A only; the take-off does not hold our job details):

```
{"id": "J-010", "return_by": "2026-12-22", "vat_treatment": "domestic reverse charge"}
```

`form_of_contract` may be added. Other files in the folder (the drawings, the bill PDF, notes) are left alone.

How the case is found:

| Files present | Case |
|---|---|
| `schedule.json` | C (with a take-off when one is there) |
| `layout.json` (with `bill.xlsx`), no `schedule.json` | B, items read from the workbook |
| `request.json`, no `schedule.json` | B |
| `request.json` and `layout.json` both | refused: keep one |
| a take-off, no `schedule.json`, no `request.json` | A |
| `schedule.json` and `request.json` or `layout.json` | refused: give `--case` |
| none of these | refused: the message lists the files each case needs (and names `read_bill_layout.v2` when `bill.xlsx` is there) |

`--case A|B|C` names the case; then only that case's files are read. A file a case needs that is missing, or a file
that makes no sense for it (`mapping.json` in case C with no take-off), is refused with a message saying which.

## The draft pack

| File | What | Made by |
|---|---|---|
| `estimate.xlsx` | the draft estimate: Summary, Lines, Build-ups, Materials, Labour, Assumptions, Questions, Trace, Quote draft; every sheet starts with DRAFT | `src/builders_estimate/xlsx.py:write_xlsx` |
| `estimate.json` | its JSON twin, `estimate.v1`, checked before anything is written | `src/builders_estimate/engine.py:dumps`, `src/builders_estimate/schema.py:check_estimate` |
| `priced-bill.xlsx` | case B only. From `bill.xlsx`: a copy of the main contractor's workbook, our rate and total in their cells, our prelims, overheads and profit where `layout.json` names a place (W2.20), every other cell kept; written first, so a refusal leaves no pack. From `request.json`: our own layout, every bill item in bill order, NOT PRICED rows with the reason | `src/builders_estimate/bill_xlsx.py:write_rates`, `src/builders_estimate/bill.py:write_priced_bill` |
| `questions.txt` | every question, grouped: tender queries for the main contractor, then for the estimator; items to measure first in their group | `src/builders_estimate/pack.py:questions_text` |
| `quote.txt` | the draft quote: price, inclusions, exclusions, qualifications, tender queries, validity; starts "DRAFT QUOTE - NOT SENT" | `src/builders_estimate/xlsx.py:quote_text` |

The command prints a short summary, for example (mock J-002):

```
DRAFT pack for J-002 (case B): net £36,438.01; 5 priced, 1 not priced (0 to measure); 1 question
  -> OUT/estimate.xlsx, estimate.json, priced-bill.xlsx, questions.txt, quote.txt
  Nothing is sent. An estimator checks every line, question and the quote text, and sends it himself.
```

## Unmapped and to-measure items

- **Unmapped** (no system fits, units differ, a provisional sum, dayworks): not priced. Each is a row in
  `questions.txt` with the reason and the question Claude wrote, to the main contractor or the estimator, and an
  "Exclusions and items not priced" line in the quote for the estimator to decide. In case B its bill row says
  NOT PRICED.
- **To measure** (case C, a clause with work but no qty): not priced, unless a take-off in the folder fills it
  (`src/builders_estimate/takeoff.py:fill_scope`: only when no other scope item uses the system; a stated qty is never changed). What is
  still to measure is listed first in `questions.txt` and counted in the summary.
- **Excluded** (case C, by others): an exclusion line in the quote; not priced; not a question unless Claude asked
  one.
- Nothing is ever priced at a guessed qty. The net total covers only what is priced: the summary says how many are
  not.

## Option name

`estimate.json` names the option `d3 v1` in every case, as the eval runner does
(`src/builders_estimate/engine.py:option_name`; [naming rule](evals.md#runner)): the case is its own column on the
score sheet, so a real job's score row lines up with the mock rows.

## Exit codes

| Code | Means | Written |
|---|---|---|
| 0 | the draft pack is written, every item priced | the pack |
| 1 | an input has a problem: cannot read it, the mapping or scope check fails, nothing could be priced. The message lists every problem; Claude fixes its file and runs again | nothing |
| 2 | the command or folder is wrong: no folder, case not found or two cases, a needed file missing, the out folder is the job folder or inside `evals/` or `src/` of this repo, an output would overwrite an input, or the pack files already exist (give `--replace`) | nothing |
| 3 | the draft pack is written, but some items are not priced (or, with their own bill.xlsx, a rate of ours is not written in the copy: their cell holds a rate, a formula or their own total); the summary names them (ADR 0020, W2.19; the engine, bill, schedule and take-off commands use 3 the same way, W2.20) | the pack |

- The out folder may not exist yet; it is made. It must not be the job folder, so drafts and inputs stay apart.
- Real jobs: the job folder and the pack stay in the firm's storage or the private store, never git (rule 1).

## How an estimator uses it

1. Make a folder for the job. Put the main contractor's files in it.
2. Open Claude (the firm's own plan) in that folder and ask, by what came in:
   - **A bill of quantities as a spreadsheet (case B).** Save it in the folder as `bill.xlsx`. "Follow the prompt
     `read_bill_layout.v2` to write `layout.json`, then `map_bill.v1` to write `mapping.json`." Claude runs both
     checks until they pass.
   - **A bill in another form (PDF).** "Follow the prompt `transcribe_bill.v1` to write `request.json`, then
     `map_bill.v1` to write `mapping.json`." Claude runs both checks until they pass, and lists its questions.
   - **A schedule of works or a scope letter (case C).** "Follow the prompt `transcribe_schedule.v1` to write
     `schedule.json`, then `read_schedule.v1` to write `scope.json`." If you also have a take-off of the drawings, put it in the folder and
     ask Claude to follow `map_takeoff.v1` for `mapping.json`: the items to measure are then filled from it.
   - **Drawings only (case A).** Run builders-takeoff on the drawings first (it writes `review.v1.json` and
     `review.xlsx`; check and change it there). Then ask Claude to follow `map_takeoff.v1` for `mapping.json`, and
     write `job.json` with the job number, return date and VAT treatment.
3. Run the one command (Claude can run it for you):

   ```
   python3 -m builders_estimate.pack JOB_FOLDER --rates RATES.json --prelims PRELIMS.json -o PACK_FOLDER
   ```

   It says which case it found, the net total, how many items are priced, not priced and to measure, and how many
   questions. If it stops with a problem, Claude fixes its file and you run it again.
4. Open `estimate.xlsx` and `questions.txt` in the pack folder. Check every line, above all "likely" and "guess"
   mappings, items not priced and items to measure. Change what is wrong. Ask the main contractor the tender queries
   you agree with.
5. Case B: from `bill.xlsx`, `priced-bill.xlsx` is their own bill with our rates, and our prelims, overheads and
   profit where the layout names a place (the summary says where). Check it, add what the summary says was not
   written, and return it. From `request.json`, copy
   its rates into the main contractor's own bill.
6. Edit `quote.txt` into your own quote: name, address, exclusions, validity. Send it yourself. The pack is a draft:
   nothing in it is sent by this tool.

## Command

```
python3 -m builders_estimate.pack JOB_DIR --rates R.json [--prelims P.json] -o OUT_DIR [--case A|B|C] [--replace]
```

## Tests (mock and made up)

`tests/test_pack.py` builds job folders in a temporary folder from the mock eval files: case B mock J-002 with its
mapping, case C mock J-008 with its blind scope (and with a made-up take-off), case A the made-up take-off of
`tests/test_takeoff.py`. Each pack's files exist, the xlsx and quote say DRAFT, and the net equals the one the case's
own command writes. Bad folders give a clear message and exit 1 or 2, with nothing written.
`tests/test_bill_xlsx.py` runs the pack on a made-up J-002-like `bill.xlsx` + `layout.json`: the same totals as
the typed `request.json`, and `priced-bill.xlsx` is their workbook with our rates; and on a made-up bill with a
preliminaries bill, our prelims written into its lump-sum item and named in the summary (W2.20).

| Job folder | Summary (mock £, 8 Dec 2026; re-run 10 Dec 2026 with 3-dp rates, W2.39) | Equals |
|---|---|---|
| B: mock J-002, `mappings/J-002.mock.v1.json` | net £36,438.01; 5 priced, 1 not priced (0 to measure); 1 question | `bill` command |
| B: made-up J-002-like `bill.xlsx` + `layout.json`, the same mapping | net £36,438.01; 5 priced, 1 not priced; priced-bill.xlsx: 5 rates written in their workbook | the typed request |
| C: mock J-008, `scopes/J-008.blind.v1.json` | net £18,344.48; 4 priced, 4 not priced (3 to measure), 3 excluded; 5 questions | `schedule` command |
| C with the made-up take-off of J-008 | net £31,616.24; 7 priced, 1 not priced (0 to measure), 3 excluded; 4 questions | `takeoff fill` |
| A: made-up office take-off (JSON, and its xlsx) | net £19,519.74; 6 priced, 2 not priced (0 to measure); 5 questions | `takeoff price` |

## Where in the code

- Case found and files read: `src/builders_estimate/pack.py:find_case`, `src/builders_estimate/pack.py:load_job`
  (case B from the workbook: `src/builders_estimate/bill_xlsx.py:load_bill`).
- Priced through the case code: `src/builders_estimate/pack.py:price_job`, which calls
  `src/builders_estimate/bill.py:price_with_mapping`, `src/builders_estimate/schedule.py:price_with_scope`,
  `src/builders_estimate/takeoff.py:price_case_a`, `src/builders_estimate/takeoff.py:price_case_c`.
- Written: `src/builders_estimate/pack.py:write_pack`, `src/builders_estimate/pack.py:check_out`,
  `src/builders_estimate/pack.py:questions_text`, `src/builders_estimate/xlsx.py:write_xlsx`,
  `src/builders_estimate/xlsx.py:quote_text`, `src/builders_estimate/bill.py:write_priced_bill`,
  `src/builders_estimate/bill_xlsx.py:write_rates`.
- Summary and command line: `src/builders_estimate/pack.py:summary`, `src/builders_estimate/pack.py:main`.
- Tests: `tests/test_pack.py`.

## Open points

P87 (the pack checks a transcript's shape and source block, not its words: run the transcribe check first), P60 (pack checks only the repo's `evals/` and `src/`), P61
(layout and file names not yet tried by an estimator).
