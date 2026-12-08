# 0013: Direction 2: the ERPNext agent writes a draft quotation; plain code reads it back into estimate.json

Status: Proposed (decided by Claude in W2.8, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0003](0003-evaluation-first.md) (one harness for all directions), [0007](0007-one-internal-form-for-all-input-cases.md)
(one internal form) and [0010](0010-eval-harness-file-checks-and-score-definitions.md) (checks and scores). Design:
[direction 2](../architecture/design/direction2.md).

## Context

- Direction 2 must be scored on the same sheet as direction 3, so its output must become `estimate.json`.
- Rule 6: no model on our server. Claude drives ERPNext by its REST API; whatever turns ERPNext data into our form
  must be plain code.
- ERPNext has no bill ref, waste, packs, prelims or OH&P fields (gaps G01-G06). Something must carry the bill ref
  from the request to the quote line and back.
- The trial site holds earlier mock records (W1.8, W1.10) that must not change.

## Decision

- **The agent's output is a draft ERPNext Quotation** (docstatus 0), one per job, never submitted or emailed. Its
  build-ups are draft BOMs; the line rate is the BOM cost x the library's markups, typed by the agent.
- **The bill ref rides at the start of the line description**, `ref: text`. The reader refuses a line without it.
- **The reader is plain code in `src/`** (`builders_estimate/erpnext_read.py`), standard library, no network: it
  takes the quotation JSON and the request and returns a checked `estimate.json` or a list of problems. The fetch
  lives in the trial script. Tests use a trimmed recorded read-back of the mock J-002 quotation.
- **Prelims are lines with a named item code**; they go to `totals.prelims`. Overheads and profit stay inside the
  rates (the mock library's "in rates").
- **The run's records carry a prefix**: item codes `W28-`, titles and names "W2.8 mock". A later run uses its own
  prefix, so runs never change each other's records.

## Options considered

- **A custom field for the bill ref on Quotation Item.** Cleaner, but needs System Manager and changes the trial
  site's schema for everyone; the estimator role cannot add it. Kept for a real direction 2 build (G01 fill).
- **Read the estimate from the BOMs, not the quotation.** Would bring materials and labour, but the quotation is
  what an estimator checks and sends; the BOMs can be added to the reader later (P43).
- **Reader inside the trial script.** Simpler, but could not be tested offline or reused for another ERPNext site.

## Consequences

- Direction 2 lands on the same score sheet with no new schema.
- A typo in a description ref shows up as a reader problem or a missed and extra line, not a silent mismatch.
- `estimate.json` from direction 2 has no materials, labour or per-line build-up yet (P43).
