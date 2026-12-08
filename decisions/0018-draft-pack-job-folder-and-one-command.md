# 0018: Draft pack: a job folder with fixed file names; one plain-code command finds the case and writes the pack

Status: Proposed (decided by Claude in W2.15, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0009](0009-draft-estimate-as-xlsx-with-a-json-twin.md) (xlsx with a JSON twin),
[0012](0012-case-b-mapping-file-by-a-versioned-prompt.md) (case B mapping file),
[0016](0016-case-c-scope-file-by-a-versioned-prompt.md) (case C scope file) and
[0017](0017-take-off-bridge-reads-the-review-file.md) (take-off bridge). Design:
[draft pack](../architecture/design/draft-pack.md).

## Context

- Each case has its own command with its own flags (`bill`, `schedule`, `takeoff price`, `takeoff fill`). An
  estimator should not need to know which one, or which flags.
- The estimator wants one folder of drafts to check: the estimate, the priced bill (case B), the questions and the
  quote text. Rule 5: drafts only, never sent. Rule 6: no model in the command.
- The worst mistakes: a pack written over an estimator's edited files, over an input, or into the public repo; a
  case guessed wrong when the folder holds files of two cases.

## Decision

- **A job folder with fixed file names per case**: B `request.json` + `mapping.json`; C `schedule.json` +
  `scope.json` (+ `review.vN.json` or `review.xlsx` + `mapping.json` to fill "to measure" items); A the take-off +
  `mapping.json` + `job.json` (our job ID, return date, VAT; the take-off holds none of them). Other files are left
  alone.
- **The case comes from the files**, or `--case`. Two cases' files, a missing file, or a `mapping.json` that fits no
  take-off: refused, never guessed.
- **One command, `python3 -m builders_estimate.pack`**, calls the existing case code; it holds no pricing logic.
- **Fixed pack names** in an out folder: `estimate.xlsx`, `estimate.json`, `priced-bill.xlsx` (B), `questions.txt`,
  `quote.txt`. Refused: the job folder itself, this repo's `evals/` or `src/`, any output over an input, and an earlier
  pack unless `--replace`. Nothing is written until every check passes.
- **Exit codes**: 0 written; 1 an input has a problem (Claude fixes its file); 2 the command or folder is wrong.

## Options considered

- **Flags per input file (`--request`, `--scope` ...).** No naming rule, but the estimator must know the case and
  every flag; that is what we have now.
- **A job manifest file (`job.json` for every case) naming the inputs.** Explicit, but one more file Claude must get
  right in every case; only case A needs job details the inputs lack.
- **File names carrying the job ID (`J-002.estimate.xlsx`).** Clearer when packs are mixed, but one pack per folder is
  the rule here and fixed names keep the how-to short.

## Consequences

- One how-to for the estimator; the per-case commands stay for Claude and the tests.
- The bill and the schedule are still typed into JSON by Claude with no prompt of their own (P59).
- File names and layout are our guess until an estimator uses them (P61).
