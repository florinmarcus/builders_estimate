# 0003: Evaluation first: one harness scores all three directions

Status: Proposed (decided by Claude in discovery W2.2, 8 Dec 2026); waiting for Florin's review

## Context

- Three estimators cannot price every request. The firm agreed to test three directions: a commercial tool, open
  source customised by us, or our own build ([options](../architecture/design/options.md)).
- Each direction has evidence (research W1.2-W1.6, ERPNext W1.8, trial sites W1.9-W1.12), but none has been run on a
  real job. Opinions differ more than facts.
- The firm was asked for past jobs (pack plus what they sent back). None received yet.

## Decision

```mermaid
flowchart LR
    h["1 harness + mock jobs"] --> d3["2 direction 3<br/>through it"] --> d2["3 ERPNext agent"] --> d1["4 commercial tools<br/>by hand"] --> pick["5 pick by score"]
```

- Build the eval harness before any solution: internal form, scorer, score sheet, mock jobs for cases A, B, C.
- Every option runs in two phases: set-up on tuning jobs, then one frozen run on held-out jobs.
- The choice between directions is made on the score sheet, with Florin and the firm.

## Options considered

- **Evaluation first (chosen).** A fair comparison; the harness is reused for every later change.
- **Build our own first, compare later.** Faster to a demo; but we would mark our own homework.
- **Pick a commercial tool now.** Cheapest if one fits; but trials are 7-30 days and we have no jobs to test on yet.

## Consequences

- W2.3 (harness) and W2.4 (mock jobs) come before solution work.
- The first real job unblocks the first real score; until then all scores are on mock data and mean little (P16).
- Commercial tools are scored by hand on the same sheet ([evals](../architecture/design/evals.md)).
