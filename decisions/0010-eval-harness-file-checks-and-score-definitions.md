# 0010: Eval harness: own checker for the v1 schemas; exact score definitions

Status: Proposed (decided by Claude in W2.3, 8 Dec 2026); waiting for Florin's review

## Context

- ADR 0007 makes `request.json` and `estimate.json` a contract, checked by plain code. ADR 0004 names the scores
  but not every detail: "% of what?", what a matched line with another unit counts as, how cases A and C match.
- Rule 6: plain code only. The project has no runtime dependencies yet.

## Decision

```mermaid
flowchart LR
    f[("schemas/*.v1.json<br/>JSON Schema words")] --> c["our checker<br/>10 keywords + plain checks"]
    c -- clean --> s["score: %, counts"] --> sh["sheet: no £"]
```

- **Schemas** in JSON Schema words, versioned files under `src/builders_estimate/schemas/`. Read by our own small
  checker (ten keywords), not a library; a test fails if a schema uses a keyword the checker does not know.
- **Checks** beyond the schema in plain code: unique refs, real dates, links resolve, every item mapped or unpriced,
  sums within a penny. Money read as Decimal. A file with a problem is not scored.
- **Matching**: a saved matching table first (cases A, C), then identical ref (case B). No description guessing.
- **Missed and extra value**: % of the sent lines' total (measured work), not of the net total.
- **Rate and quantity delta**: median of absolute % differences over matched lines. Pairs with different units,
  or a sent rate or qty of 0, are left out; unit clashes are noted on the sheet. Quantity delta n/a for case B.
- **Sheet**: % and counts only; summary per option and case, held-out jobs only; it refuses a £ sign.

## Options considered

- **Own checker (chosen).** No dependency; small; the schema files still document the contract in a standard form.
- **The `jsonschema` library.** Full standard, but a new runtime dependency for ten keywords.
- **Python dataclasses only, no schema files.** Less to keep in step, but no contract a converter for another tool's
  export can read.
- **% of net total for missed and extra.** Simpler, but prelims, overheads and profit would dilute a missed line.

## Consequences

- Adding a schema keyword means adding it to the checker first (the test says so).
- Matching by description for cases A and C stays with a person and the saved table (P20).
- Hours and run cost are not on the coded sheet yet (P33).
