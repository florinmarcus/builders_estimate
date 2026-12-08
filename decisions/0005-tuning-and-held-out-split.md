# 0005: Tuning and held-out jobs: split by date at intake; real jobs outside git

Status: Proposed (decided by Claude in discovery W2.2, 8 Dec 2026); waiting for Florin's review

## Context

- Each option is set up on some jobs and tested on others. If we test on jobs we tuned on, scores flatter us.
- Real jobs are confidential and may not go in a public repo (rules 1-2). Few jobs will come (target about 100,
  maybe 1 at first).
- Past jobs were priced with the rates of their day.

## Decision

```mermaid
flowchart LR
    in["job arrives"] --> id["made-up ID,<br/>sha256 per file"] --> s{"per case,<br/>newest third?"}
    s -- yes --> ho["held-out"]
    s -- no --> tu["tuning"]
    ho & tu --> m[("evals/jobs.vN.json")]
```

- Split at intake by a script, never by hand. Per case (A, B, C), the newest third by return date is held out
  (at least one once a case has 2 jobs). A single job is tuning only.
- Whole jobs only; no job is in both sets.
- Held-out jobs are not read, tuned on or looked into before a frozen option runs on them. Looking after a change
  "burns" them: they move to tuning in a new manifest version.
- Real packs, sent prices and runs live in a private store outside git. In git: `evals/<name>.vN.json` manifests
  with made-up IDs, case, split, return month, file hashes; scores as % only. Mock jobs in full.
- Files are versioned, never edited; a change is a new version.

## Options considered

- **By date (chosen).** Mirrors real use (tuned on the past, used on the next tender); newer rates stay out of
  tuning.
- **Random split.** Fairer on mix, but leaks newer rates and wording into tuning.
- **Leave-one-out.** Best with very few jobs, but every option is re-tuned per job: too costly for hand-scored tools.

## Consequences

- Below 6 held-out jobs per case no paired test can reach p < 0.05: we compare job by job, no statistics (P18).
- Where the private store lives and who may read it waits for the firm (P22, Q15).
- A job priced long ago may differ from today's rates: noted per job (P25).
