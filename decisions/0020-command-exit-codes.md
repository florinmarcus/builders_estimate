# 0020: Command exit codes

Status: Proposed (decided by Claude in W2.19, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0018](0018-draft-pack-job-folder-and-one-command.md) (draft pack: exit 0, 1, 2) and the W2.16 choice
listed for review in the [ADR README](README.md) (the engine exits 3 when a mapped item cannot be priced). Designs:
[draft pack](../architecture/design/draft-pack.md), [engine](../architecture/design/engine.md).

## Context

- Claude runs our commands and reads the exit code first. The same case gave two answers: the engine command exited
  3 when an item was not priced (W2.16), the draft pack command exited 0 for the same job.
- An exit 0 reads as "done". A draft with items not priced is not done: the estimator must see what is missing.
- `tools/render_diagrams.py` uses 3 for "no Mermaid CLI here", a different meaning.

## Decision

One scheme for the commands in `src/builders_estimate/`:

| Code | Means | Written |
|---|---|---|
| 0 | done: every item priced | the draft |
| 1 | an input has a problem (cannot read it, a check fails); the message lists every problem | nothing |
| 2 | the command is wrong or refused (a missing argument, an output that is an input, a pack that exists) | nothing |
| 3 | the draft is written, but some items are not priced; the output names them | the draft |

- `pack.py` now follows it: exit 3 when any item is not priced, or, for a copy of the main contractor's own
  bill.xlsx, when a rate of ours is not written in the copy (their cell holds a rate, a formula or their own total).
  The pack is still written.
- The engine command already does (W2.16).
- `tools/` keep their own codes: they are repo tools, not estimating commands (`render_diagrams.py` 3: no Mermaid
  CLI; `gates.py hook` 2: blocked, as Claude Code reads it).

## Options considered

- **Exit 0 and print the count** (the pack before): easy to miss; Claude and scripts read 0 as done.
- **Exit 1 when anything is not priced**: 1 means "nothing written, fix your file"; here the draft is written and
  useful.
- **3, as the engine** (chosen): one meaning across the estimating commands.

## Consequences

- Scripts that run the pack must treat 3 as "written, check the not-priced items", not as a failure.
- `bill.py`, `schedule.py`, `takeoff.py` (price and fill) and `run.py` still exit 0 when items are not priced: they
  move to this scheme in a later item (P72).
