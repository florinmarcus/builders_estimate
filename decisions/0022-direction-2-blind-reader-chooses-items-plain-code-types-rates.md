# 0022: Direction 2 blind: the reader chooses ERPNext items through a small tool; items not quoted ride in the quotation terms

Status: Proposed (decided by Claude in W2.22, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0013](0013-direction-2-erpnext-quotation-read-back.md) (draft quotation, plain-code read-back) and
[ADR 0015](0015-eval-runner-runs-out-of-git-recorded-outputs-in-evals.md) (score from a recording). Design:
[direction 2, blind run](../architecture/design/direction2.md#blind-run).

## Context

- W2.8 priced J-002 to J-004 in ERPNext with the request's own mapping: ERPNext's reading step was never tested
  (P44). Direction 3 had blind readers (W2.10, W2.13).
- A fair blind test needs a fresh reader that chooses the ERPNext item and qty per bill item or clause, with no
  answer in sight, and a result the runner can score and compare to the answer keys.
- ERPNext has no field for an item not quoted, its question or its status (G01). W2.8 left unpriced items out of
  the quotation, and took them from the request. A blind bill or schedule has no such list.
- A case C schedule job has no request to read a quotation against.

## Decision

- **The reader chooses; plain code types.** The reader (a fresh headless Claude Code run on the developer's plan,
  rule 6) may only read the job copies and call `trial/erpnext_tool.py` (`items`, `quote`, `read`). It gives, per
  bill item or clause, the item and qty, or a status (unmapped, to measure, excluded, provisional, note) with a
  note. The tool checks the lines (every bill item once, every clause used, units agree, a case C qty in the
  clause's own words) and sets the rate from the item's ERPNext BOM cost x the markups, as W2.8 did.
- **Items not quoted ride in the quotation terms**, one `Not priced: <ref> (<status>[, <item>][, to <who>]): <text>`
  paragraph each, after the VAT note. No zero lines: a zero line would score as a matched line at rate 0. The
  reader (`erpnext_read.terms_notes`) turns them into assumptions and questions.
- **A schedule job is read against a request made from the schedule and the quotation**
  (`erpnext_read.schedule_request`): each quoted line an item; every ref's clause must be in the schedule.
- **One recording per run, all jobs in it**: `recorded/erpnext.mock.v2.json` holds W2.8's three read-backs
  unchanged and the five blind ones, with a `blind` list. The runner uses the highest version.
- **Records**: drafts titled "W2.22 <job>"; W2.8's items, BOMs and customer used, not changed.

## Options considered

- Zero-rate lines for items not quoted: rejected (scored as matched at rate 0; a 0 line can be sent by mistake).
- A free run through ERPNext's own MCP server: not tried; the tool keeps the reader's permissions small and the
  rate typing in plain code (P76).
- Give the reader the same prompts as direction 3 (`map_bill.v1`, `read_schedule.v1`): not done; a short task
  prompt with the same core rules, so the test is of the reader inside ERPNext, not of our prompts.

## Consequences

- d2 and d3 now both have blind runs on J-005 to J-009, scored on one sheet and against the same keys.
- The tool's checks copy part of direction 3's (`bill.py --check`, `schedule.py` qty check): the ERPNext side gets
  our plain-code checks, not ERPNext's own. A firm using ERPNext alone would not have them (P77).
- Confidence is not held (no field), so d2 lines have none; the terms hold the questions as text only.
