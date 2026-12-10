# Evals

How we pick the best of the three directions: each one prices the firm's past jobs, and we compare its draft with
what the firm's own estimators sent. Same jobs, same scores, for all
([ADR 0003](../../decisions/0003-evaluation-first.md)). The harness (file checks, scorer, score sheet) is built
(W2.3, [below](#harness)); eight mock jobs are in `evals/mock.v1.json`, `mock.v2.json` and `mock.v3.json`
([below](#mock-jobs), W2.4, W2.10, W2.13); one command runs every option over them into one sheet ([runner](#runner),
W2.12); real jobs wait for the first pack (Q7).

```mermaid
flowchart LR
    subgraph priv["outside git (real jobs)"]
        jobs[("past jobs:<br/>tender pack + what was sent")]
        res[("runs: estimate.json,<br/>prices in £")]
    end
    subgraph git["in git"]
        man[("evals/jobs.vN.json<br/>made-up IDs, case, split,<br/>sha256 per file")]
        mock[("evals/mock.vN.json<br/>mock jobs in full")]
        sheet[("score sheet<br/>% only, no £")]
    end
    jobs --> split["split by date at intake:<br/>tuning | held-out"]
    split --> man
    man --> set["phase 1: set-up<br/>on tuning jobs"]
    set --> frz["freeze option vN"]
    frz --> ev["phase 2: eval<br/>held-out, once"]
    mock --> ev
    ev --> res --> sc["score vs<br/>sent price"] --> sheet
```

## Datasets

| Set | What | Where |
|---|---|---|
| Mock | made-up jobs, one per case A, B, C at least; full packs and a made-up "sent" estimate | `evals/mock.vN.json` in git |
| Tuning | real past jobs we may look at, learn from and set up on | outside git; IDs and hashes in the manifest |
| Held-out | real past jobs never used for set-up; scored once per frozen option | outside git; IDs and hashes in the manifest |

- **Files are versioned, never edited**: `evals/<name>.vN.json`. A change is a new version. Hashes in
  `evals/MANIFEST.json` (convention from planning-harvest; the folder is set up by W2.1).
- **Real jobs never go in git** (rules 1-2): no packs, no prices, no firm or client names. The manifest holds a
  made-up job ID, the case, the split, the return month, and a sha256 per file, so a run can prove which files it
  read. Real files live in a private store (where: P22, Q15).
- **Intake** is coded (W2.11, [intake](intake.md)): `python3 -m builders_estimate.intake add PACK --case B ...`
  writes the next `evals/jobs.vN.json`. No real job yet.
- **Split at intake, by date** ([ADR 0005](../../decisions/0005-tuning-and-held-out-split.md)): per case, the
  newest third of jobs is held out (at least one once a case has 2 jobs); the rest is tuning. Whole jobs only.
  A single job is tuning only: no held-out score.
- **Burnt held-out**: if we change an option after looking at a held-out result, that held-out set is burnt. It
  moves to tuning in a new manifest version; new jobs make the next held-out set.
- **Rate date**: a past job was priced with the rates of its day. We price it with the firm's rates as at its return
  date if they have them; else today's, and the drift is noted on the sheet (P25).

## Two phases per option

| Phase | Jobs | What we may do | Counted |
|---|---|---|---|
| 1 Set-up | tuning | load the firm's systems, rates and labour outputs; map their bill wording to systems; write prompts and rules; look at every error | set-up hours, licence cost |
| 2 Eval | held-out | run the frozen option once per job; no changes; no looking at a job before it runs | all scores below |

## Scores per job

| Score | How | Why |
|---|---|---|
| Price delta | (our net total - sent net total) / sent, before VAT; also the absolute value | the headline: would the price have been close? |
| Missed lines | firm's lines with no match in ours: count and share of the sent value | a missed partition costs more than a wrong rate |
| Extra lines | our lines with no match in theirs: count and value | double counting, wrong scope |
| Rate delta | on matched lines: median of absolute % difference in unit rate | separates "wrong rate" from "wrong quantity" |
| Quantity delta | on matched lines, cases A and C only (B has given quantities) | take-off quality |
| Estimator time saved | firm's usual hours for the job (Q11) minus hours to check and fix our draft, timed | the real goal: more tenders priced |
| Run cost | Claude use and licence per job | |

- **Line matching**: case B by bill item number (plain code). Cases A and C: Claude proposes matches by system and
  location; a person confirms; the matching table is saved with the run (P20). The scorer reads that table, then
  matches what is left by identical ref; no guessing by description.
- **Exact definitions** (as coded, [ADR 0010](../../decisions/0010-eval-harness-file-checks-and-score-definitions.md)):
  price delta on net totals before VAT, signed. Missed and extra value as % of the **sent lines' total** (measured
  work, without prelims, overheads and profit). Rate and quantity delta: median of the absolute % differences over
  matched lines; a matched pair whose units differ is left out of both and named in the notes; a sent rate or qty of
  0 is left out (no base). Quantity delta is "n/a" for case B.
- **The sent price is the reference, not the truth** ([ADR 0004](../../decisions/0004-sent-price-is-the-baseline.md)):
  it is what the firm's estimator decided. Won or lost is recorded, not scored. Two of the firm's estimators would
  also differ; Q19 asks how much, to know what "close" means.

## Commercial tools, scored by hand

```mermaid
flowchart LR
    pack["held-out pack"] --> op["a person runs the tool<br/>(set up on tuning jobs)"]
    op --> ex["export: CSV, xlsx, Quantity Link"]
    ex --> cv["typed or converted<br/>to estimate.json"]
    cv --> sc["same scores"]
    op -.-> t["timer: set-up and run hours"]
```

- Same jobs, same split, same sheet. Time is logged by hand. Where a tool has no export, lines are typed.
- Trials are short (7 to 30 days, [trials](../../research/trials-and-anthropic-lists.md)): set-up and held-out runs
  must fit in one trial window.

## Few jobs: comparison, not statistics

- With fewer than about 10 held-out jobs we report each job, side by side. No p-values, no "significant".
- A paired sign test needs at least 6 held-out jobs where one option wins every one to reach p < 0.05 (two-sided,
  6 of 6 gives p = 0.031). Below that, say "better on k of n jobs".
- Mixed cases (A, B, C) are never pooled into one number.

## Score sheet

One row per option and job; one summary row per option **and case**, held-out jobs only (medians; counts summed;
cases never pooled). Made by `src/builders_estimate/sheet.py` as Markdown or CSV.

| Option | Job | Case | Split | Price delta | Missed (n, % value) | Extra (n, % value) | Rate delta | Qty delta | Notes |
|---|---|---|---|---|---|---|---|---|---|
| d3 v1 | J-901 | B | mock | +5.0% | 1, 20.0% | 1, 5.0% | 7.5% | n/a | |
| d3 v1 | all (2 jobs) | B | held-out | median abs 2.5% | 2, n/a | 2, n/a | 7.5% | n/a | summary: medians, counts summed |

The rows above are made up (the test fixture J-901), to show the shape. The sheet holds % and counts only, never £:
it refuses a cell with a £ sign, and its numbers are built only from percentages. £ amounts stay with the runs,
outside git. Set-up hours, check hours, time saved and run cost are not on the coded sheet yet: logged by hand (P33).

## Harness

```mermaid
flowchart LR
    req[("request.json<br/>schemas/request.v1.json")] --> chk["schema.py<br/>check_request"]
    cand[("our estimate.json")] --> che["schema.py<br/>check_estimate"]
    sent[("sent estimate.json")] --> che
    chk & che -- "problems? stop,<br/>list them" --> x["fix the file"]
    che -- "both clean" --> m["score.py match_lines<br/>table, then same ref"]
    tab[("matching table<br/>cases A, C")] -.-> m
    m --> s["score.py score<br/>JobScore: % and counts"]
    s --> sh["sheet.py<br/>Markdown or CSV, no £"]
```

- **Files**: `src/builders_estimate/schemas/request.v1.json` and `estimate.v1.json`, written in JSON Schema words.
  Our own plain code reads them (no schema library, no new dependency); it knows ten keywords, and a test fails if a
  schema uses another. A change is a new version file, never an edit in place (ADR 0007).
- **Checks** return plain-English problems; none means the file passed. Shape: required fields, types, known units
  (m, m2, m3, nr, item, hour, week, kg, t), every number >= 0, enums, made-up job ID `J-nnn`, sha256 form. Then
  plain code: refs unique; real dates; every item mapped or listed as unpriced, no item both; an item with no qty is
  unpriced; links resolve (mapping, unpriced, document); line total = qty x rate, totals.lines = sum of lines,
  net total = lines + prelims + overheads + profit, labour total = hours x rate, all within a penny; order qty not
  below net qty. Money is read as Decimal; NaN and Infinity (which Python's json would accept) are refused when the
  file is read, with a plain problem (`src/builders_estimate/schema.py:load_json`, W2.16).
- **Cross check** (`check_estimate_against_request`): same job and case, every line prices a request item, every
  mapped item has a line.
- **Run**: `python3 -m builders_estimate.schema FILE.json ...` checks files;
  `python3 -m builders_estimate.score OURS.json SENT.json [--matches M.json] [--split S] [--csv]` prints a sheet
  row. Both exit 1 on a problem. `python3 -m builders_estimate.evals` checks the mock jobs file.

## Mock jobs

`evals/mock.v1.json` (W2.4): made-up jobs, one per case, each in full: the request, the estimate the firm "sent"
(made up) and, for cases A and C, the matching table `{"request item ref": "sent line ref"}`. Systems, rates,
totals and document hashes are invented (the hashes are of the text `mock file: <name>`; no file exists).

| Job | Case | What (made up) | Items | Sent lines | Sent net |
|---|---|---|---|---|---|
| J-002 | B | office fit-out, Level 2: the ERP trial job as a bill (`trial/estimate_model.py` rates) | 6 bill items, 1 provisional sum unpriced | 5, by bill item no. | £36,437.54 (mock) |
| J-003 | A | clinic fit-out: drawings and spec; our take-off `T-001`.. | 6, 1 unpriced (no qty) | 5, firm's own refs `E-01`.., all via the table | £20,979.32 (mock) |
| J-004 | C | retail unit: main contractor's schedule of works | 6 schedule lines, 2 unpriced; 1 take-off line for a line with no qty | 5, schedule refs; `T-001` via the table | £9,589.53 (mock) |

- `check_mock` runs every request and sent estimate through the [harness](#harness) checks, then: job id and case
  agree; case B has no table and its sent lines price request items; a table's keys are request items and its
  values sent lines, one to one.
- The firm's measure differs from our take-off on purpose (J-003 partitions and ceiling, J-004 lining), so a draft
  priced from the request shows a known price and quantity delta. Tests score each sent estimate against itself
  (all zero) and against perturbed copies with known numbers.
- Versioned, never edited: a change is a new version file (sha256 in `evals/MANIFEST.json`).

`evals/mock.v2.json` (W2.10): three more case B jobs only (J-005 retail unit, J-006 office Level 4, J-007 clinic;
23 bill items), for the [blind mapping test](priced-bill.md#blind-test). Each request is the bill as the main
contractor sent it: `mapping` and `unpriced` are empty, so `check_job` checks it with
`check_request(..., mapped=False)`. The made-up sent estimates price some items by hand, with no system. The answer
key is a separate file, `evals/answers/case-b-key.v1.json`, scored by
`src/builders_estimate/evals.py:compare_to_key`.
`python3 -m builders_estimate.evals evals/mock.v2.json` checks it.

`evals/mock.v3.json` (W2.13): two case C jobs only (J-008 dental practice schedule of works, J-009 office tender
letter; 20 items to find), for the [blind reading test](schedule.md#blind-test). A job holds the `schedule`
(`schedule.v1`, the clauses as sent) instead of a `request`: its request is made from a scope file
(`src/builders_estimate/evals.py:check_schedule_job` checks it). Sent lines use the clause refs (`6/a`, `6/b` when a
clause holds two items), so no matching table. Answer key: `evals/answers/case-c-key.v1.json`.

## Runner

W2.12. One command runs each option over every mock job, scores each against the mock sent estimate and writes one
score sheet.

```mermaid
flowchart LR
    subgraph ev["evals/ (in git, mock)"]
        mk[("mock.vN.json<br/>every version, every job")]
        rl[("rates.mock, prelims.mock<br/>highest version")]
        mp[("mappings/, scopes/<br/>job.tag.vN.json, highest N")]
        rc[("recorded/erpnext.mock.vN.json<br/>ERPNext read-backs")]
    end
    mk --> rn["run.py<br/>per option, per job"]
    rn --> d3["d3: engine.price<br/>case B: bill.py with the mapping file;<br/>schedule job: schedule.py with the scope file"]
    rn --> d2["d2: erpnext_read<br/>on the recorded quotation"]
    rl & mp -.-> d3
    rc -.-> d2
    d3 & d2 --> est[("estimate.json<br/>£, runs/ only")]
    est --> chk["schema checks"] --> sc["score.py<br/>vs mock sent"] --> sh["sheet.py<br/>% only"]
    d3 & d2 -- "input missing,<br/>problems" --> nr["not run row<br/>+ reason"] --> sh
```

- **Option**: one way to make the draft, named on the sheet. **Naming rule** (W2.25): `<option> v<N>`, the same in
  every case and from every command (`src/builders_estimate/engine.py:option_name`): the pack, `bill.py`,
  `schedule.py`, `takeoff.py`, the engine and the runner all write `d3 v1`; the case has its own column, never in the
  name, so a real job's row lines up with the mock rows. `d3 v1` = our engine (direction 3): cases A and C with
  the request's own mapping; case B through `bill.py` with the job's mapping file `mappings/<job>.<tag>.vN.json`
  (highest N; two tags at the same N is a problem), else the request's own mapping; a case C job holding a schedule
  (mock.v3) through `schedule.py` with its scope file `scopes/<job>.<tag>.vN.json` (none: not run). `d2 erpnext v1` = ERPNext
  (direction 2): plain code reads the job's recorded quotation back; a schedule job against a request made from the
  schedule and the quotation (`erpnext_read.schedule_request`, W2.22). The runner never calls ERPNext (no network in
  `src/`): a job with no recording is "not run". Direction 1 is run by hand ([above](#commercial-tools-scored-by-hand)).
- **Run**: one call of the command. It reads every `mock.vN.json` and the highest version of the rates, prelims and
  recorded files, and writes one folder. Same inputs, same bytes: no time stamps, sorted output. A job id in two
  mock files is an input problem and that job is not run (its estimate files would overwrite each other; W2.16).
- **Not run**: a job an option cannot price, read back or score gets a row with a short reason (no file, no
  mapping, problems: see run.json). Never dropped. Summary rows leave it out.
- **Exit codes**: 0 the run is written; 1 no job could be read (nothing written); 2 `--out` is inside the eval
  files. The runner does not use [ADR 0020](../../decisions/0020-command-exit-codes.md)'s 3: it scores drafts, it
  does not make one for an estimator, so a "not run" row or an item not priced is a result on the sheet, not a
  draft left incomplete (W2.20; for Florin's review with ADR 0020, P74).
- **Where runs go**: `--out`, default `runs/` at the repo root, **git-ignored**, also for mock jobs. A run folder
  holds `d3/<job>.estimate.json` and `d2/<job>.estimate.json` (£), `run.json` (every input with its sha256, each
  job's status, full problems, scores to 0.01%) and `sheet.md` or `sheet.csv`. Why out of git: the estimates hold £
  (rules 1-2 for real jobs), and mock runs are rebuilt from versioned inputs by one command, so git needs only the
  % sheet. Real jobs will run into the private store (P22).
- **Recorded outputs** (`evals/recorded/`): an option that needs a live system is run once, by hand or by its trial
  script, and its raw output kept as a versioned eval file. `recorded/erpnext.mock.v1.json` holds the three W2.8
  quotations (J-002 to J-004), trimmed to the fields the reader uses, copied from the live run's `trial/out/w28/`:
  mock company, mock customer, `example.com` user, mock rates only. `recorded/erpnext.mock.v2.json` (W2.22) holds
  those three unchanged plus the five blind ones (J-005 to J-009, listed under `"blind"`); the runner reads v2.
- **Precision**: the sheet shows % to one place (ADR 0010), so d2's 1-3p BOM rounding shows as 0.0% (P50);
  `run.json` holds two places.

```
python3 -m builders_estimate.run [--option d3|d2|all] [--evals DIR] [--out DIR] [--csv]
```

### Scoreboard (8 Dec 2026)

**Mock jobs: tests the harness, not the options (P16).** Made-up data on both sides. J-002 to J-004: d3 and d2 use
the request's own mapping. J-005 to J-009: each option's own blind reader (d3: W2.10, W2.13; d2: W2.22). Output of
`python3 -m builders_estimate.run`, 16 scored, 0 not run (re-run after W2.25's one naming rule: the same text):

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
| d3 v1 | J-003 | A | mock | -0.7% | 0, 0.0% | 0, 0.0% | 0.0% | 0.0% |  |
| d3 v1 | J-002 | B | mock | 0.0% | 0, 0.0% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-005 | B | mock | -12.7% | 2, 14.1% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-006 | B | mock | -30.9% | 3, 36.1% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-007 | B | mock | -0.4% | 0, 0.0% | 0, 0.0% | 0.0% | n/a |  |
| d3 v1 | J-004 | C | mock | -5.2% | 0, 0.0% | 0, 0.0% | 0.0% | 0.0% |  |
| d3 v1 | J-008 | C | mock | -45.1% | 4, 51.9% | 0, 0.0% | 0.0% | 0.0% |  |
| d3 v1 | J-009 | C | mock | -25.3% | 2, 32.1% | 0, 0.0% | 0.0% | 0.0% |  |

- Every score equals the one recorded by hand: [engine](engine.md#results-on-the-mock-jobs-8-dec-2026),
  [blind test](priced-bill.md#blind-test), [case C blind test](schedule.md#blind-test), [direction 2](direction2.md#results-on-the-mock-jobs-8-dec-2026-live-trial-site). To
  0.01% (run.json): d2 J-002 +0.05%, d2 rate delta 0.03% on J-002 to J-004; J-004 -5.15% (d2) and -5.16% (d3).
  Since W2.39 (rates to 3 decimals, 10 Dec 2026) d3 moved by pennies: J-003 -0.75% shows as -0.7% (was -0.8%),
  J-005 -12.65% as -12.7% (was -12.6%), and d3 rate deltas are 0.01% to 0.02% on J-002 to J-005, J-007, J-009.
- No summary rows: those are for held-out jobs only, and every job here is mock.
- d2 on J-005 to J-009 is the W2.22 blind ERPNext run (`recorded/erpnext.mock.v2.json`; [blind
  run](direction2.md#blind-run)): 43 of 43 choices as the keys, as d3's. It differs from d3 on J-005 and J-007 only:
  it left the two "close" items (F/03, 7.3) unmapped where d3 mapped them as "guess"; the key takes either. J-008
  and J-009 are the case C blind schedules: the gap is the items left to measure and the provisional sum and
  dayworks, not wrong reads.

## Where in the code

- Files and checks: `src/builders_estimate/schema.py:load_json`, `src/builders_estimate/schema.py:check_shape`,
  `src/builders_estimate/schema.py:check_request`, `src/builders_estimate/schema.py:check_estimate`,
  `src/builders_estimate/schema.py:check_estimate_against_request`, `src/builders_estimate/schema.py:check_file`.
- Scorer: `src/builders_estimate/score.py:match_lines`, `src/builders_estimate/score.py:score`,
  `src/builders_estimate/score.py:JobScore`, `src/builders_estimate/score.py:score_files`,
  `src/builders_estimate/score.py:main`.
- Sheet: `src/builders_estimate/sheet.py:table`, `src/builders_estimate/sheet.py:summary_cells`,
  `src/builders_estimate/sheet.py:markdown`, `src/builders_estimate/sheet.py:csv_text`.
- Mock jobs: `src/builders_estimate/evals.py:load_mock`, `src/builders_estimate/evals.py:check_job`,
  `src/builders_estimate/evals.py:check_mock`, `src/builders_estimate/evals.py:compare_to_key`,
  `src/builders_estimate/evals.py:check_schedule_job`, `src/builders_estimate/schema.py:check_schedule`,
  `src/builders_estimate/evals.py:main`; data in `evals/mock.v1.json`, `evals/mock.v2.json`, `evals/mock.v3.json`.
- Sheet rows: `src/builders_estimate/sheet.py:Row`, `src/builders_estimate/sheet.py:NotRun`,
  `src/builders_estimate/sheet.py:not_run_cells`.
- Runner: `src/builders_estimate/run.py:run`, `src/builders_estimate/run.py:run_d3`,
  `src/builders_estimate/run.py:_run_d3_schedule`,
  `src/builders_estimate/run.py:run_d2`, `src/builders_estimate/run.py:Inputs`,
  `src/builders_estimate/run.py:mapping_file`, `src/builders_estimate/run.py:versions`,
  `src/builders_estimate/run.py:latest`, `src/builders_estimate/run.py:score_record`,
  `src/builders_estimate/run.py:write`, `src/builders_estimate/run.py:main`; option names from
  `src/builders_estimate/engine.py:option_name`; recorded read-backs in
  `evals/recorded/erpnext.mock.v1.json`.
- Tests: `tests/test_eval_schema.py`, `tests/test_eval_score.py`, `tests/test_eval_mock.py`, `tests/test_run.py`,
  `tests/test_commands.py` (a missing input file: a plain message, exit 1, in every command);
  made-up fixtures in `tests/eval_fixtures.py`.

## Open points

P16, P17, P18, P20, P21, P22, P25, P33, P35, P50, P51, P52. Questions Q11, Q12, Q13, Q15, Q19.

## Decisions

[0003](../../decisions/0003-evaluation-first.md), [0004](../../decisions/0004-sent-price-is-the-baseline.md),
[0005](../../decisions/0005-tuning-and-held-out-split.md),
[0007](../../decisions/0007-one-internal-form-for-all-input-cases.md),
[0010](../../decisions/0010-eval-harness-file-checks-and-score-definitions.md),
[0015](../../decisions/0015-eval-runner-runs-out-of-git-recorded-outputs-in-evals.md),
[0022](../../decisions/0022-direction-2-blind-reader-chooses-items-plain-code-types-rates.md).
