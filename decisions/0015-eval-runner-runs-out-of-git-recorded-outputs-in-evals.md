# 0015: Eval runner: runs stay out of git; live options are scored from recorded outputs in evals/; not-run rows

Status: Proposed (decided by Claude in W2.12, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0003](0003-evaluation-first.md) (one harness for all directions), [0010](0010-eval-harness-file-checks-and-score-definitions.md)
(checks, scores, % sheet) and [0013](0013-direction-2-erpnext-quotation-read-back.md) (ERPNext read-back). Design:
[evals, runner](../architecture/design/evals.md#runner).

## Context

- Each option was scored by its own command (engine, bill, trial script). W2.12 needs one command that runs every
  option over every mock job into one sheet.
- A run writes `estimate.json` files, which hold £. The sheet holds % only.
- Direction 2 needs a live ERPNext site and the network. `src/` has no network (rule 6 spirit, ADR 0013), and the
  live outputs were only in the git-ignored `trial/out/`.
- A job an option cannot run must not vanish from the sheet: a missing row reads as "fine".

## Decision

- **Runs go to `runs/`, git-ignored, also for mock jobs.** Each run writes the estimates, `run.json` (input files
  with sha256, each job's status and problems, scores to 0.01%) and the sheet. Mock runs are rebuilt from versioned
  inputs by one command, so git needs only the % scoreboard, copied into the docs by hand. Real jobs will run into
  the private store (P22).
- **A live option is scored from a recorded output kept as a versioned eval file**, `evals/recorded/<system>.mock.vN.json`,
  with its sha256 in `MANIFEST.json`, mock data only. The runner reads it with plain code and never calls the live
  system. `recorded/erpnext.mock.v1.json` holds the W2.8 quotations for J-002 to J-004, trimmed to the reader's
  fields (mock company, mock customer, `example.com` user). A new live run is a new version.
- **Inputs by rule, not by flag**: every `mock.vN.json`; the highest version of rates, prelims and recorded files;
  per case B job the highest-version mapping file `mappings/<job>.<tag>.vN.json`, else the request's own mapping.
  Two tags at the same version is a problem, not a guess.
- **"Not run" is a row**: option, job, case, split, a short reason with no money; full problems in `run.json`.
  Summary rows leave it out.
- **Option names on the sheet**: `d3 v1` (our engine, all cases) and `d2 erpnext v1`.

## Options considered

- **Commit mock runs.** Gives a diffable history, but puts £ files in git next to real-job habits, and duplicates
  what one command rebuilds. Rejected; the scoreboard in the docs is the record.
- **Write runs to the session scratch.** Lost on restart and outside the repo's tools. Rejected.
- **Call ERPNext from the runner.** Needs the network and a live site in `src/`; runs would not be repeatable.
  Rejected; the trial script stays the only live caller.
- **Mark d2 jobs "not run" until a re-run.** Would hide W2.8's results; the recorded quotations hold mock data only.

## Consequences

- One command, same bytes each time; tests pin the scores already recorded by hand.
- d2 scores reflect the last recorded live run, not the site today (P52).
- The sheet's one decimal place hides d2's 1-3p rounding; `run.json` shows it (P50).
