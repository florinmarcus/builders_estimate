# 0021: Bill layout v2: our prelims, overheads and profit go into their bill where the layout names a place

Status: Proposed (decided by Claude in W2.20, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0019](0019-case-b-bill-workbook-layout-file-and-cell-edits.md) (case B bill workbook: layout file, cell
edits; its consequence "our prelims, overheads and profit are added by the estimator", P67) and
[0020](0020-command-exit-codes.md) (exit codes). Design: [bill workbook](../architecture/design/bill-workbook.md).

## Context

- The engine keeps prelims, overheads and profit apart from the line rates (overheads and profit are £0 when the
  library puts markups "in rates"). The copy of their bill held our measured rates only, so its totals were short.
  The estimator added them by hand from the pack summary.
- Bills ask for them in different places: an item in a preliminaries bill, an "overheads and profit" line, a blank
  line on the summary page, or nowhere (spread into the rates).
- `bill_layout.v1` refuses unknown fields: a v1 file cannot carry a new field without a new version.

## Decision

- **A new layout version, `bill_layout.v2`**: v1 plus one optional field, `additions`. `prelims`, `overheads` and
  `profit` may each name `{"ref": "<item ref>"}` (an item read from the bill) or `{"cell": "Sheet!F12"}`. Two parts
  at one place get their sum. v1 files are still read; a v1 file with `additions` is a problem. New prompt
  `read_bill_layout.v2`; v1 is not edited.
- **Same rules as a rate.** Never over their own value or text; a formula in a cell we set as a value is never
  written over; a total's formula is kept, its cached value set. An item must be a lump sum: qty 1 (rate and total)
  or no qty (total only, when it is not a formula). Not written: reported with why, and the pack exits 3 (ADR 0020).
- **The item that holds an addition is mapped `unmapped`** (not priced as a line) and not counted as "not priced"
  once our amount is in it. If the estimate prices it as a line, or a named cell is also an item's rate or total
  cell, the write is refused (exit 1).
- **Not named: as before.** Nothing is written; the pack summary gives the amount for the estimator to add.

## Options considered

- **Keep adding by hand (ADR 0019 as is).** No new version; but the copy's totals are short, and a missed addition
  is a bid too low.
- **Spread prelims, overheads and profit into the rates.** Their totals would add up with no layout change, but the
  rates would no longer be our build-up rates, the bill's own prelims items would stay empty, and the firm may not
  price that way (Q9).
- **Widen `bill_layout.v1` in place.** Fewer files, but a schema is versioned so that a file always means one thing.
- **One "addition" cell for all three.** Simpler, but bills that ask for prelims and OH&P apart could not be filled;
  naming two parts at one place gives the same result when wanted.

## Consequences

- One more schema version and prompt version; the pack and `bill_xlsx write` take both.
- The copy's totals include our prelims, overheads and profit when the layout places them; the summary names where.
- Not placed (P75): a bill that wants them spread into the rates, a percentage addition line, a preliminaries bill of
  many items. Our own `estimate.json` and quote still list the item holding our prelims as "not priced".
- Tested on made-up workbooks only; the firm's own returned bills (Q9) will show where they put them.
