# First real job: from the firm's pack to scores

One page to follow when the first real past job comes (Q7). It goes from the firm's tender pack to a % score in
git, with every command. Each command here was run on mock or made-up data on 8 Dec 2026 (W2.23); none has seen a
real job yet. Nothing here is new code: it strings together [intake](intake.md), the
[draft pack](draft-pack.md) and the [score](evals.md#harness).

```mermaid
flowchart TB
    job(["1. the firm's past job:<br/>tender pack + what they sent"]) --> st
    st[("2. private store, outside git<br/>packs/FOLDER/tender/, packs/FOLDER/sent/<br/>place: Florin, P22, Q15")]
    st --> in["3. intake add / write:<br/>made-up ID J-1NN, case, split"]
    in --> man[("evals/jobs.vN.json in git:<br/>no names, no dates, no £")]
    in --> cl["4. Claude, on whose plan? (Q15, P21)<br/>tender files only, in work/J-1NN/<br/>B: read_bill_layout.v2, map_bill.v1<br/>C: read_schedule.v1 / A: map_takeoff.v1"]
    cl --> fr["5. freeze: sha256 of<br/>Claude's files"]
    fr --> pk["6. pack command: the draft<br/>exit 0, or 3 = not all priced<br/>-> out/J-1NN/"]
    pk --> ty["7. type what they sent<br/>into sent.estimate.json<br/>(no tool: a gap)"]
    ty --> sc["8. score command:<br/>% and counts only"]
    sc --> row[("9. % row into git:<br/>evals.md scoreboard")]
    man -. "held-out: run once;<br/>looked at, then changed: burn" .-> sc
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class job,ty human
```

- Real files stay in the store. Git gets only the manifest (`evals/jobs.vN.json` and its line in
  `evals/MANIFEST.json`) and the % row (rules 1-2, [ADR 0005](../../decisions/0005-tuning-and-held-out-split.md),
  [0014](../../decisions/0014-job-intake-id-range-and-manifest-contents.md),
  [0015](../../decisions/0015-eval-runner-runs-out-of-git-recorded-outputs-in-evals.md)).
- The reading Claude never sees what the firm sent. Type the sent estimate only after Claude's files are frozen.
- The runner (`run.py`) reads mock jobs only (P51). A real job is scored one job at a time with `score`.

## Before the first job

### Decisions needed (Florin, the firm)

| What | Why | Where it stands |
|---|---|---|
| Where the private store lives, who may open it, backup and deletion | intake refuses to run without a store; P22, P49 | Q15, not answered |
| Whose Claude plan reads the real pack | rule 6 says the firm's plan; P21 | Q15, not answered |
| ADR review: 0004 (sent price is the baseline), 0005 (split), 0010 (scores), 0014 (intake), 0015 (runs out of git), 0018 (pack), 0020 (exit codes) | the steps below follow them; all are still "proposed" | [review list](../../decisions/README.md#for-florins-review) |
| The store layout below | a suggestion from this page, not a decision | Florin's yes |

### Ask the firm with the pack

| Q | Ask | Why for this job |
|---|---|---|
| Q7 | The tender pack as received, plus what they sent back | the job itself |
| Q15 | Where it may be kept, who reads it, on whose Claude plan | the store and the plan |
| Q9 | What they sent: a priced bill, a lump sum with a breakdown, a quote letter; a blank template | how to type the sent estimate |
| Q12 | Do they keep the estimator's working file, or only the price sent? | line scores need lines |
| Q13 | Was the sent price changed later? Won or lost? | which price is the baseline (ADR 0004) |
| Q16 | Rates with a date (price lists, supplier quotes) | past jobs at past rates (P25) |
| Q17 | Prelims, overheads and profit: own lines, or in the rates? | how to type the sent totals |
| Q8 | Their own rate library, and in what | the rate library below |
| Q11 | Hours an estimator spent on this job | time saved (P17, P33) |
| Q14 | Which case it is, and the usual mix | which steps below |
| Q10 | Case A only: how they measure and deduct openings | reading the take-off |

### Set-up

```
cd REPO                                  # a clone of this repo
uv sync                                  # exactly uv.lock
export PYTHONPATH=$PWD/src               # or put "uv run" before each python3 below
export BE_JOB_STORE=/path/outside/git    # the store: refused inside this repo or any git work tree
mkdir -p "$BE_JOB_STORE"/packs "$BE_JOB_STORE"/work "$BE_JOB_STORE"/out "$BE_JOB_STORE"/score "$BE_JOB_STORE"/rates "$BE_JOB_STORE"/tmp
```

Store layout (suggested; intake needs only that the pack is a folder inside the store):

| Folder | Holds | Who writes |
|---|---|---|
| `intake-private.json` | ID to folder name, exact dates | intake only; never copy it out |
| `packs/FOLDER/tender/` | the main contractor's files, as received | a person; never changed after intake |
| `packs/FOLDER/sent/` | what the firm sent back (xlsx, PDF) | a person; never shown to the reading Claude |
| `rates/rates.firm.v1.json` | the firm's rate library | see below |
| `work/J-1NN/` | the job folder for the pack: copies of tender files + Claude's JSON | Claude |
| `out/J-1NN/` | the draft pack | the pack command |
| `score/J-1NN/` | `sent.estimate.json`, `matches.json` (A, C), `inputs.sha256`, the % row | a person, Claude |
| `tmp/` | a bill's items for the mapping check | commands |

- Keep Claude's files out of `packs/`: intake hashes every file in the pack folder, sub-folders too, and `write`
  refuses a pack that changed since `add`.
- Name every folder you make by the made-up ID. Command messages print paths, so a path with a firm or client name
  would show it.

### The firm's rate library

The real library stays in the store, never in git. The format is `rates.v1`, as `evals/rates.mock.v1.json`
([engine](engine.md#inputs)): `schema`, `name`, `version`, `priced_on`, `note`, `markups` (`overheads_pct`,
`profit_pct`, `show`: `in rates` or `apart`), optional `prelims_default_pct`, `resources` (code, name, kind:
material, labour, plant or subcontract; unit; price; optional pack and pack name) and `systems` (code, name, unit,
version, lines of resource, `qty_per_unit`, optional `waste_pct` on materials). Units: m, m2, m3, nr, item, hour,
week, kg, t.

- **How the firm gets its £ per m2 is not known** (Q20). It may be a full build-up, an all-in rate from memory, a
  rate copied from a past job, or a supplier or labour-only quote. Each case below is a guess until Q20 is answered.
  Whatever the way, the rate is an input: the tool never makes one up.
- **No tool makes it from the firm's own rates** (a gap). Claude types it from what the firm gives (Q8), in a
  session on the firm's plan.
- **If the firm has build-ups** (materials, labour hours per m2): one resource per material and labour grade, one
  system per build-up.
- **If the firm has only all-in unit rates** (£ per m2): one `subcontract` resource per rate, at that price, and a
  system with one line, `qty_per_unit` 1. If the rates already hold overheads and profit, set both to 0. Tried on a
  made-up library: the pack wrote the rates unchanged.
- `priced_on` is the date of the rates. If they are today's rates and the job is a year old, the price delta mixes
  in price drift (P25, Q16).
- `prelims_default_pct`: with no prelims file for the job, prelims are this % of the measured cost (the mock is 20).
  A `prelims.v1` file per job is the other way; do not copy the job's prelims from what the firm sent.

Check it (no command of its own: `schema.py` does not know `rates.v1`, a gap):

```
python3 -c 'import sys; from builders_estimate.schema import load_json; from builders_estimate.engine import check_library as c; p = c(load_json(sys.argv[1])); print("\n".join(p) or "ok"); sys.exit(1 if p else 0)' "$BE_JOB_STORE"/rates/rates.firm.v1.json
```

Prints `ok`, exit 0; else one line per problem, exit 1 (for example `systems EST-PAR70: resource 'MAT-X' is not in
resources`). The pack runs the same check before it prices.

## Step by step

`FOLDER` is the firm's own folder name (stays in the store). `J-1NN` is the ID intake gives. `RATES` is
`$BE_JOB_STORE/rates/rates.firm.v1.json`. Exit codes: [ADR 0020](../../decisions/0020-command-exit-codes.md) for the
estimating commands (0 done, 1 input problem, 2 command or folder wrong, 3 written but not all priced). Intake uses
the same 0, 1 and 2 ([intake](intake.md#exit-codes)): 2 when the command, an argument or a place is wrong, 1 when a
file it reads has a problem. A missing input file is a plain message and exit 1 in every command, never a traceback.

### 1. Intake (every case)

1. Copy the main contractor's files into `packs/FOLDER/tender/` and what the firm sent into `packs/FOLDER/sent/`.
2. Dry run, then the real one. Dates are the day the pack came and the day the firm sent its price.

   ```
   python3 -m builders_estimate.intake add "$BE_JOB_STORE/packs/FOLDER" --case B --received 2026-10-02 --sent 2026-10-20 --dry-run
   python3 -m builders_estimate.intake add "$BE_JOB_STORE/packs/FOLDER" --case B --received 2026-10-02 --sent 2026-10-20
   python3 -m builders_estimate.intake check evals/jobs.v1.json
   ```

   Expected (made-up pack, exit 0): `J-101: 3 file(s) (2 pdf, 1 sheet); case B (guess B); sent 2026-10`, then
   `jobs.v1.json: 1 job(s); added J-101` and `J-101 case B sent 2026-10: tuning`. The check prints `ok`.
3. Several past jobs at once: `add ... --queue` for each, then `python3 -m builders_estimate.intake write`. The split
   depends on intake order, so take a batch in together (P48).
4. By eye: the file count and kinds match the pack; the case is right (the guess counts the sent xlsx as a bill, so
   it often says B: the person decides). Open `evals/jobs.vN.json`: IDs, months, hashes, kinds, sizes only.
5. Into git (the manager commits, item W2.5): `evals/jobs.vN.json` and `evals/MANIFEST.json`. Nothing else.

### 2. Claude reads the pack (per case)

Open Claude (the agreed plan, Q15) in `work/J-1NN/` only. Copy into it only the tender files the case needs. Never
point it at `packs/FOLDER/sent/` or `score/`. Claude follows the prompt files in
`src/builders_estimate/prompts/` and runs their checks until they pass. Every file's `id`, `request` or `job` field
is the made-up ID `J-1NN`.

**Case B, a bill workbook.** Save the bill as `work/J-1NN/bill.xlsx` (`.xls`, `.xlsm` and `.ods` are not read:
P69). Claude follows `read_bill_layout.v2` for `layout.json`, then `map_bill.v1` for `mapping.json`.

```
python3 -m builders_estimate.bill_xlsx dump "$BE_JOB_STORE/work/J-1NN/bill.xlsx" --rows 60
python3 -m builders_estimate.bill_xlsx check "$BE_JOB_STORE/work/J-1NN/bill.xlsx" "$BE_JOB_STORE/work/J-1NN/layout.json"
python3 -m builders_estimate.bill_xlsx read "$BE_JOB_STORE/work/J-1NN/bill.xlsx" "$BE_JOB_STORE/work/J-1NN/layout.json" -o "$BE_JOB_STORE/tmp/J-1NN.request.json"
python3 -m builders_estimate.bill "$BE_JOB_STORE/tmp/J-1NN.request.json" --mapping "$BE_JOB_STORE/work/J-1NN/mapping.json" --rates RATES --check
```

- `check` lists each item read (sheet and row, ref, qty, unit, description), exit 0; e.g. `ok, 8 items, 2 heading
  rows, 3 rows skipped`. By eye: the first and last item of each sheet and every provisional sum against the
  workbook; a swapped rate and total column is caught only by eye (P70).
- The mapping check prints `ok, 5 mapped, 3 unmapped`, exit 0. Keep `request.json` out of `work/`: the pack
  refuses a folder with both it and `layout.json`.

**Case B, a bill as PDF or paper.** Claude transcribes the items into `work/J-1NN/request.json` (`request.v2`) by
`transcribe_bill.v1` and checks it with `python3 -m builders_estimate.transcribe check .../request.json --text
EXPORT.txt` (P84, P86), then `map_bill.v1`. Check with `python3 -m builders_estimate.schema .../request.json` (prints `ok`) and
the `bill ... --check` line above on `work/J-1NN/request.json`. By eye: every item, qty and unit against the PDF.

**Case C, a schedule of works.** Claude transcribes the clauses as sent into `work/J-1NN/schedule.json`
(`schedule.v2`) by `transcribe_schedule.v1`, checks it with `python3 -m builders_estimate.transcribe check
.../schedule.json --text EXPORT.txt` (P84), then follows `read_schedule.v1` for `scope.json`.

```
python3 -m builders_estimate.schema "$BE_JOB_STORE/work/J-1NN/schedule.json" "$BE_JOB_STORE/work/J-1NN/scope.json"
python3 -m builders_estimate.schedule "$BE_JOB_STORE/work/J-1NN/schedule.json" --scope "$BE_JOB_STORE/work/J-1NN/scope.json" --rates RATES --check
```

- Expected (mock J-008 renamed): `ok, 4 priced, 3 to measure, 2 excluded, 1 provisional`, exit 0. By eye: every
  clause typed word for word; every qty Claude read is in the clause's own words (P73).
- With a take-off of the drawings: put `review.vN.json` (or `review.xlsx`) in `work/J-1NN/` and Claude follows
  `map_takeoff.v1` for `mapping.json` (check as case A). The pack then fills the "to measure" items.

**Case A, drawings only.** Run builders-takeoff on the drawings first (its own repo and how-to; not tried on a real
fit-out drawing yet, P56). Put its `review.vN.json` or `review.xlsx` in `work/J-1NN/`. Claude follows
`map_takeoff.v1` for `mapping.json`, and writes `job.json`:
`{"id": "J-1NN", "return_by": "YYYY-MM-DD", "vat_treatment": "domestic reverse charge"}`.

```
python3 -m builders_estimate.takeoff lines "$BE_JOB_STORE/work/J-1NN/review.v1.json"
python3 -m builders_estimate.takeoff check "$BE_JOB_STORE/work/J-1NN/review.v1.json" --job J-1NN --mapping "$BE_JOB_STORE/work/J-1NN/mapping.json" --rates RATES
```

Expected (made-up take-off): `ok, 6 mapped, 2 unmapped`, exit 0. By eye: the take-off's quantities against the
drawings, as builders-takeoff's own review asks.

### 3. Freeze Claude's files

Before anyone opens what the firm sent, record the hashes of the inputs:

```
mkdir -p "$BE_JOB_STORE/score/J-1NN"
sha256sum "$BE_JOB_STORE"/work/J-1NN/* "$BE_JOB_STORE"/rates/rates.firm.v1.json > "$BE_JOB_STORE/score/J-1NN/inputs.sha256"
```

A tuning job may be changed and run again later, but then it is a new run: say so on the score row.

### 4. The draft pack

```
python3 -m builders_estimate.pack "$BE_JOB_STORE/work/J-1NN" --rates RATES -o "$BE_JOB_STORE/out/J-1NN"
```

Add `--prelims P.json` when there is a `prelims.v1` file for the job. Expected (made-up case B bill, exit 3; run before W2.39, so 3-dp rates may move the totals by pennies):

```
DRAFT pack for J-101 (case B): net £35,482.57; 5 priced, 3 not priced (0 to measure); 4 questions
  -> OUT/p, r, e, l, i, m, s
  priced-bill.xlsx is a copy of their bill.xlsx: 5 rates written, measured items £29,568.74. It has no DRAFT line (their layout is kept).
  Our prelims (£5,913.83) are not in its totals: the estimator adds them where the bill asks.
  Nothing is sent. An estimator checks every line, question and the quote text, and sends it himself.
```

- The `-> OUT/p, r, e, l, i, m, s` line is a display bug (the file list is lost when our prelims are not placed in
  their bill); all five files are written. Without that, the line lists `estimate.xlsx, estimate.json,
  priced-bill.xlsx, questions.txt, quote.txt`.
- Exit 3 is normal on a real job: the pack is written, some items are not priced; `questions.txt` names them.
  Exit 0: every item priced. Exit 1 or 2: nothing written; see [troubleshooting](#troubleshooting).
- Made-up runs: case C exit 3 (`4 priced, 4 not priced (3 to measure), 3 excluded`), case C with a take-off exit 3
  (`7 priced, 1 not priced`), case A exit 3 (`6 priced, 2 not priced`).
- By eye: `questions.txt`, every "likely" and "guess" line in `estimate.xlsx`, the not priced items. The pack is a
  draft: it goes to no one (rule 5). It is the run we score, not a price to send.

### 5. Type the sent estimate

**No tool turns the firm's sent xlsx or PDF into `sent.estimate.json`** (a gap). The manual route:

1. A new Claude session (or a person), after step 3. Open `packs/FOLDER/sent/` and type `score/J-1NN/sent.estimate.json`
   in `estimate.v1` ([schema](../../src/builders_estimate/schemas/estimate.v1.json)):
   `estimate`: `request` J-1NN, `case`, `option` `"sent"`, `version` 1, `made_by` "typed from the sent estimate".
2. One line per priced line they sent: `ref`, `description`, `qty`, `unit`, `unit_rate`, `total`. Units into the
   list (m², sq m: m2; No: nr; sum, LS: item with qty 1).
3. Refs. Case B: the same refs our reader gives the bill items (as `bill_xlsx check` lists them, with the prefix,
   e.g. `2/A`): lines are matched by equal ref. Cases A and C: their own line numbers (or S1, S2 ...), and a
   `score/J-1NN/matches.json` `{"our ref": "their ref"}`, proposed by Claude, confirmed by a person (P20).
4. `totals`: `lines` (the sum of the lines), `prelims`, `overheads`, `profit` where they show them apart (Q17), and
   `net_total` before VAT, equal to the price on their quote. Each sum must agree within a penny.
5. Only a lump sum sent (Q12): one `item` line with the whole sum. Then only the price delta means something; say
   so on the row.

Check it:

```
python3 -m builders_estimate.schema "$BE_JOB_STORE/score/J-1NN/sent.estimate.json"
python3 -c 'import sys; from builders_estimate.schema import load_json, check_estimate_against_request as c; p = c(load_json(sys.argv[1]), load_json(sys.argv[2])); print("\n".join(p) or "ok"); sys.exit(1 if p else 0)' "$BE_JOB_STORE/score/J-1NN/sent.estimate.json" "$BE_JOB_STORE/tmp/J-1NN.request.json"
```

The first prints `...: ok`, exit 0. The second (case B only) checks every sent line prices a bill item; prints
`ok`, exit 0. By eye: the net total against their quote, and three lines picked at random against their file.

### 6. Score

```
python3 -m builders_estimate.score "$BE_JOB_STORE/out/J-1NN/estimate.json" "$BE_JOB_STORE/score/J-1NN/sent.estimate.json" --split tuning > "$BE_JOB_STORE/score/J-1NN/row.md"
```

Cases A and C add `--matches "$BE_JOB_STORE/score/J-1NN/matches.json"`. `--split` is the job's split in the manifest.
Expected (made-up case B, exit 0):

```
| Option | Job | Case | Split | Price delta | Missed (n, % value) | Extra (n, % value) | Rate delta | Qty delta | Notes |
|---|---|---|---|---|---|---|---|---|---|
| d3 v1 | J-101 | B | tuning | +3.0% | 1, 1.1% | 0, 0.0% | 3.5% | n/a |  |
```

- The row holds %, counts, the made-up ID and the case. The sheet code refuses a £ sign. The Notes column lists
  sent refs with a unit clash: check it holds no words from the job.
- Into git (the manager commits): this row, by hand, into a "Real jobs" table in the
  [evals scoreboard](evals.md#scoreboard-8-dec-2026) and the status scoreboard, with the run's date and whether it
  is a first run or a re-run after a change. Nothing else from the store.

### What may go into git

| Yes | No, never |
|---|---|
| `evals/jobs.vN.json`, its line in `evals/MANIFEST.json` | the pack, the sent files, the firm's folder or file names |
| the % row: option, made-up ID, case, split, %, counts | `intake-private.json`, exact dates |
| a plain note of what went wrong, with no job words (a new P row) | `layout.json`, `mapping.json`, `scope.json`, `schedule.json`, `request.json`, `job.json` (they hold the job's words) |
| | `estimate.json`, `estimate.xlsx`, `priced-bill.xlsx`, `quote.txt`, `questions.txt`, `sent.estimate.json` (£ and words) |
| | the rate library, prices, any name of a firm, client, person or site |

## First run: what to expect

- **One job is tuning only.** A case needs 2 jobs before one is held out (ADR 0005, 0014). So the first job gives a
  tuning score: it shows where the draft falls short, not how good an option is. No held-out score, no summary row.
- **Held-out jobs, later.** Do not open a held-out pack, draft or sent estimate before the options are frozen. Run
  each frozen option once, score, record. If anyone looks into a held-out job and then changes a prompt, rule or
  library, burn it first: `python3 -m builders_estimate.intake burn J-1NN` (refused, exit 2, for a job that is not
  held-out). Burnt is tuning for good.
- **What good looks like.** No target is set: what counts as close waits for Q19 (ADR 0004). Read the row job by
  job (P18): a price delta near 0 with few missed lines; missed value low; rate delta shows the library, qty delta
  (A, C) the take-off. A big negative price delta with many "not priced" items means the library lacks systems or
  the prelims default is off, not a bad read.
- **Known limits.**

| Limit | Park |
|---|---|
| Every score so far is mock; this is the first real one | P16 |
| Mock jobs have no documents: no reader has met a real drawing, spec or bill | P35 |
| The runner reads mock jobs only; a real job is scored one at a time | P51 |
| Schedule and PDF bill transcripts: words checked only against a text export; scans not checked; the pack checks shape only | P84, P86, P87 |
| Bill copy: old cached totals in LibreOffice; no DRAFT line; one row per item; `.xls` not read; a swapped column caught only by eye; merged item cells | P66, P68, P69, P70, P71 |
| Our prelims, overheads and profit go into their bill only where the layout names one place | P75 |
| Case C quantities: some readings accepted as stated | P73 |
| A and C line matching: one person confirms, no second checker | P20 |
| Rates of today against a past job: price drift mixed in | P25 |
| No hours or run cost on the sheet: log them by hand | P17, P33 |
| Pack layout and file names not yet tried by an estimator | P61 |

## Troubleshooting

| Message (start) | Exit | Means | Do |
|---|---|---|---|
| `refused: no store: give --store DIR or set BE_JOB_STORE` | 2 | intake has no store | set `BE_JOB_STORE` |
| `refused: the store is inside this repo` / `inside a git work tree` | 2 | the store would end up in git | move the store |
| `refused: the pack must be a folder inside the store` / `is not an existing folder` | 2 | wrong path | give `packs/FOLDER` under the store |
| `refused: give --case A, B or C` | 2 | a person must confirm the case | add `--case` |
| `refused: this folder was taken in already as J-1NN` / `the same files were taken in already` | 2 | already in | use that ID |
| `refused: J-1NN: its pack is missing or changed since it was taken in` | 1 | a file in `packs/FOLDER` changed (often Claude's files put there) | move them to `work/J-1NN`, or take the pack in again |
| `refused: the pack has no files` / `the pack holds a symbolic link` | 1 | the pack folder's files | copy the real files in |
| `refused: sent is in the future` / `sent is before received` | 2 | dates wrong | check the dates |
| `refused: J-1NN is tuning, not held-out: nothing to burn` | 2 | only held-out jobs burn | nothing to do |
| `cannot read: ...` from intake | 1 | a file intake reads (a manifest, `intake-private.json`) is missing or not JSON | check the path; do not edit `intake-private.json` by hand |
| `no pack written: ... cannot tell the case from the files` | 2 | the job folder lacks the files of any case | the message lists each case's files |
| `no pack written: ... both request.json and layout.json` | 2 | two sources for the bill items | keep one |
| `no pack written: ... already holds estimate.xlsx ...` | 2 | an earlier pack is there | `--replace`, if no one edited it |
| `no pack written: ... the out folder is the job folder` / `inside this repo's evals/` | 2 | drafts and inputs stay apart; never in the repo | use `out/J-1NN` |
| `no pack written: cannot price: mapping is for J-..., request is J-1NN` | 1 | `mapping.json` names another job | set its `request` to J-1NN |
| `no pack written: cannot price: mapping: mapping read library X, pricing uses Y` | 1 | Claude mapped against another library | give the same `--rates`, or map again |
| `no pack written: ... the layout was read from another file` | 1 | `bill.xlsx` changed after the layout was written | read the layout again |
| `- 2.1: system EST-... is not in the library` / `bill item 2/A: has no entry` | 1 | a check failed | Claude fixes its file and runs the check again |
| `DRAFT pack ...`, exit 3 | 3 | written; some items not priced | normal; read `questions.txt` |
| `- sent: totals.net_total ... is not lines + prelims + overheads + profit` | 1 | the typed sent totals do not add up | fix the typing |
| `- not the same job: J-1NN case A vs J-1NN case B` | 1 | the two files are of different jobs | check the paths |
| `- cannot read: [Errno 2] No such file or directory: ...` from `score` | 1 | a path is wrong | check the path |
| `schema field is 'rates.v1'; expected one of ...` | 1 | `schema.py` does not check libraries | use the library check above |

## Where in the code

- Intake: `src/builders_estimate/intake.py:add`, `src/builders_estimate/intake.py:write`,
  `src/builders_estimate/intake.py:burn`, `src/builders_estimate/intake.py:store_path`,
  `src/builders_estimate/intake.py:scan_pack`.
- Library check: `src/builders_estimate/engine.py:check_library`.
- Reading checks: `src/builders_estimate/bill_xlsx.py:check_layout`, `src/builders_estimate/bill.py:check_mapping`,
  `src/builders_estimate/schedule.py:check_scope`.
- Pack: `src/builders_estimate/pack.py:main`, `src/builders_estimate/pack.py:summary`.
- Sent estimate checks: `src/builders_estimate/schema.py:check_estimate`,
  `src/builders_estimate/schema.py:check_estimate_against_request`.
- Score: `src/builders_estimate/score.py:score_files`, `src/builders_estimate/sheet.py:markdown`.

## Open points

P16, P20, P21, P22, P49, P51, P61, P79-P82, P84-P87; questions Q7, Q9, Q12, Q13, Q15, Q16, Q17. Gaps found writing
this page were parked as P78-P83; W2.25 closed P78 and P83 and half of P82.
