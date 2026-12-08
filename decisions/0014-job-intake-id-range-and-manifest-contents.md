# 0014: Job intake: real-job IDs J-101 to J-899; what the manifest may hold; sticky split rules

Status: Proposed (decided by Claude in W2.11, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0005](0005-tuning-and-held-out-split.md) (split by date at intake; real jobs outside git), which it
makes exact. Design: [intake](../architecture/design/intake.md).

## Context

- W2.11 codes the intake before the first real job comes, so it can be taken in with one command (W2.5 waits for
  the job, Q7, and the store, Q15, P22).
- Mock jobs use `J-0nn` (J-002 to J-007) and test fixtures `J-9nn`. Real jobs need IDs that never clash.
- ADR 0005 says the manifest holds "made-up IDs, case, split, return month, file hashes", but not exactly which
  fields, nor what happens to the split when jobs come one at a time.

## Decision

```mermaid
flowchart LR
    pack[("pack, private store")] --> in["intake.py"]
    in --> side[("intake-private.json, store:<br/>ID -> folder, exact dates")]
    in --> man[("evals/jobs.vN.json, git:<br/>ID, case, months, split, burnt,<br/>sha256 + kind + bytes")]
```

- **IDs.** Real jobs are `J-101` upward, to `J-899`. An ID is never reused. It says nothing about the firm, the
  client or the job.
- **The manifest may hold only**: made-up ID, case (given by a person) and the code's guess, received and sent
  month, split, burnt, the version the job was added in, a sha256 of the pack, and per file its sha256, kind
  (pdf, cad, sheet, word, email, other) and size in bytes. No folder or file names, no exact dates, no money, no
  free text from a person. The schema (`jobs.v1`) refuses any other field.
- **Private, in the store**: `intake-private.json` maps ID to the original folder, with exact dates.
- **Store guard.** The store is refused inside this repo or any git work tree.
- **Split rules (sticky).** Per case, the newest k jobs by exact sent date are held out, k = floor(n x share) with at
  least 1 once a case has 2 jobs (share 1/3, ADR 0005). Only a job new in this version, or already held-out, can be
  held out: tuning never becomes held-out. A held-out job pushed out by newer jobs moves to tuning (it was never
  looked at). Burnt is tuning for good. Each change is a new version file; old files are never edited.
- **Case.** The code guesses (spreadsheet: B, else A); nothing is written until a person gives the case.

## Options considered

- **J-1nn, sticky split (chosen).** No clash with mock or fixtures; a held-out set can only shrink by burning or
  ageing, never gain a job someone may have looked at.
- **Re-split every version from scratch.** Simpler, but a tuning job could become held-out after being looked at.
- **Exact dates and file names in git.** Easier to check, but dates and names can point to a public tender or a
  client (rules 1-2).
- **A random ID.** Hides intake order, but harder to read and to keep apart from mock IDs; order is not sensitive.

## Consequences

- The split can be re-run only with the store (exact dates); git shows months.
- Taking in jobs one by one, the order matters (P48): the first batch of past jobs goes in together (`--queue`).
- File counts, kinds and sizes are in git; they say little, but are not nothing (P49).
- W2.5 now needs only the first real job and a place for the store.
