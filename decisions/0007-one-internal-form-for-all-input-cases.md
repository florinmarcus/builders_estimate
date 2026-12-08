# 0007: One internal form for all input cases

Status: Proposed (decided by Claude in discovery W2.2, 8 Dec 2026); waiting for Florin's review

## Context

- Three input cases (ADR 0006), three directions (ADR 0003). Without a shared form, each pair needs its own scorer.
- Claude reads documents; plain code must check what Claude produced (rule 6).

## Decision

- Every price request becomes one `request.json`: request facts, documents (by hash), items (bill line, take-off
  item or schedule line, each with qty, unit, source page), mapping to the firm's systems with a confidence, and the
  items we could not price.
- Every option's result becomes one `estimate.json`: lines, materials, labour, totals, assumptions, questions, and a
  trace of each number.
- The harness scores `estimate.json` only. Each option has a small adapter into it.
- Plain code checks both files: units known, quantities positive, every item priced or listed as unpriced, totals
  add up.

## Options considered

- **One form (chosen).** One scorer; cases and directions can be mixed and compared.
- **Score each tool's own export.** No adapters, but a new scorer per tool and per case.

## Consequences

- The schema is a contract: changes are versioned (a field added, never renamed in place).
- Commercial tools need their exports converted or typed (by hand where no export exists).
- Fields: [data model](../architecture/design/data-model.md).
