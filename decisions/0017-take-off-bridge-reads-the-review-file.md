# 0017: Take-off bridge: plain code reads builders-takeoff's review file; Claude maps its lines as a mapping.v1 file; case C fills only an unshared "to measure" item

Status: Proposed (decided by Claude in W2.14, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0006](0006-input-cases-and-priced-bill-first.md) (order B, C, A), [0007](0007-one-internal-form-for-all-input-cases.md)
(one internal form), [0012](0012-case-b-mapping-file-by-a-versioned-prompt.md) (mapping file by a versioned prompt)
and [0016](0016-case-c-scope-file-by-a-versioned-prompt.md) (case C scope file). Design:
[take-off bridge](../architecture/design/takeoff-bridge.md).

## Context

- Case A needs a take-off; case C's "to measure" items wait for one (was P54: 32-52% of the sent value on the blind
  mock jobs). The sibling repo builders-takeoff already drafts take-offs, measured to NRM 1, on the firm's plan.
- Its deliverable (sibling ADR 0023, accepted) is `review.vN.json` (schema `review.v0`, the source of truth) and
  `review.xlsx` made from it. Lines have a ref, quantity, unit, source (drawing, page, how measured, basis), an
  optional NRM 1 code and open questions; builder changes are kept as a history.
- The firm prices by its own systems, not by NRM 1 elements (P8, P19). Rule 6: no model on our server.
- The worst bridge mistakes: a take-off qty priced over a qty the main contractor stated; one take-off total split
  between two scope items by a guess; a guess line priced as if measured, with its question lost.

## Decision

- **Read the review file by plain code**, `review.v0` JSON first (it has the drawings' hashes), `review.xlsx` too
  (tabs and columns of the sibling's `to_xlsx`), standard library only (`src/builders_estimate/takeoff.py`). Only
  the review schema versions listed in `READS` are read; another version is refused, not guessed. Builder changes
  are applied, removed lines left out, answered questions dropped.
- **Mapping is a `mapping.v1` file**, as in case B: one entry per take-off line (`item` = the line's ref), checked
  by the same `check_mapping`. Claude writes it following a new versioned prompt,
  `src/builders_estimate/prompts/map_takeoff.v1.md`: same output as `map_bill.v1`, with rules for NRM 1 lines
  (several lines may share a system, one line never maps to two, no unit conversion, a different NRM rule is a
  `guess` or unmapped).
- **Case A**: one request item per line (source `take-off`, the take-off's own ref, document and page), the mapping
  applied, priced by the engine.
- **Case C**: a "to measure" scope item is filled with the sum of the take-off lines mapped to its system **only
  when no other scope item uses that system**; confidence is the less sure of the scope item's and the lines'.
  **A stated qty is never changed**; a take-off total that differs from it is a question. Everything not filled
  stays a question that says why.
- **The take-off travels with the draft**: a trace line per used line (source, working, basis, NRM 1 code), the open
  questions, an assumption for each guessed line.

## Options considered

- **A new schema for take-off mappings (line -> system, or scope item -> lines).** Could split one system between
  scope items, but a second mapping shape and checker for one case; the plain rule plus a question is safer until
  a real job shows the need (P57).
- **Claude writes request.json straight from the take-off.** No new code, but no check that every line was looked
  at, and the prompt, library version and questions are not recorded (as rejected in ADR 0012).
- **Import builders-takeoff as a library (its `takeoff.api`).** Its own validation for free, but a dependency on a
  sibling wheel and its pinning; our reader needs a handful of fields. Revisit if the format moves often (P58).
- **Read only the xlsx (what the estimator sees).** Edits in Excel are not read back by the sibling either, and the
  workbook has no file hashes.

## Consequences

- No new schema and no new eval file kind; one new prompt and one module.
- Case C drafts can price "to measure" items once a take-off exists; on a made-up take-off of mock J-008 the price
  delta goes from -45.1% to -5.3% (not blind: P56).
- NRM 1 vs the firm's rules stays a mapping judgement, recorded per line as confidence and why (P8, P19).
