# Case B: the main contractor's bill workbook, in and out

A main contractor sends the bill of quantities as an `.xlsx`. Claude looks at it and writes a small layout file:
where the items are. Plain code reads the items from it into `request.json`, the [priced bill](priced-bill.md) flow
maps and prices them as before, and plain code writes our rates and totals into a **copy of their own workbook**,
their layout kept, and our prelims, overheads and profit where the layout says the bill asks for them. Built in
W2.17 on made-up workbooks ([ADR 0019](../../decisions/0019-case-b-bill-workbook-layout-file-and-cell-edits.md));
prelims, overheads and profit added in W2.20
([ADR 0021](../../decisions/0021-bill-layout-v2-our-prelims-overheads-and-profit-into-their-bill.md)).

```mermaid
flowchart LR
    bill[("bill.xlsx<br/>main contractor's own<br/>(input, never edited)")]
    subgraph c["Claude, on the firm's plan (rule 6)"]
        pl["prompt read_bill_layout.v2<br/>looks at the dump"]
        pm["prompt map_bill.v1"]
    end
    subgraph code["plain code, no model: bill_xlsx.py"]
        dump["dump<br/>sha256, sheets, merges,<br/>first rows"]
        chk{"check_layout<br/>+ read_bill<br/>sheets, header titles,<br/>units, qty, refs unique,<br/>totals not skipped"}
        rd["to_request<br/>-> request.json items"]
        wr["write_rates<br/>copy: only rate, total<br/>(+ note) cells change;<br/>never over their figures"]
        add["plan_additions<br/>prelims, overheads, profit<br/>into the item or cell<br/>the layout names"]
    end
    subgraph today["as today: bill.py, engine.py"]
        map[("mapping.json")]
        eng["check_mapping<br/>engine.price"]
    end
    bill --> dump --> pl --> lay[("layout.json<br/>sheets, header row,<br/>columns, skip_rows,<br/>additions (optional)")]
    lay --> chk
    bill --> chk
    chk -- "problems" --> pl
    chk -- "ok" --> rd --> pm --> map --> eng --> est[("estimate.json")]
    rd --> eng
    est --> wr
    bill --> wr
    wr --> add --> pb[("priced-bill.xlsx<br/>their layout, our rates<br/>(+ additions named);<br/>Excel recalculates on open")]
    pb --> e(["estimator checks,<br/>returns it himself"])
    add -- "not named, or their<br/>cell is taken: summary<br/>gives the amount" --> e
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class e human
```

- Claude reads; plain code checks, reads every item and writes; the estimator decides. Nothing is sent (rule 5).
- The input workbook is only read. The copy is a new file; a path equal to the input is refused.

## Steps

1. The estimator puts the bill in the job folder as `bill.xlsx`.
2. Claude follows [`read_bill_layout.v2`](../../src/builders_estimate/prompts/read_bill_layout.v2.md): runs `dump`,
   writes `layout.json` (with `additions` when the bill asks for our prelims, overheads and profit somewhere), runs
   `check` until it says ok, and compares a few items with the dump. A `bill_layout.v1` file (prompt
   [`read_bill_layout.v1`](../../src/builders_estimate/prompts/read_bill_layout.v1.md)) is still read.
3. Claude follows `map_bill.v1` on the items read (`read` prints them) and writes `mapping.json`.
4. The [draft pack](draft-pack.md) command reads the items by the layout, prices as case B always does, and writes
   `priced-bill.xlsx` as a copy of `bill.xlsx` with our rates, and our prelims, overheads and profit where the layout
   names a place.
5. The estimator checks the rates and additions, adds what the summary says was not written, and returns the bill
   himself.

## layout.json (`bill_layout.v2`, or v1)

Schema: `src/builders_estimate/schemas/bill_layout.v2.json` (v1: `bill_layout.v1.json`, still read), checked by
`schema.py`'s own checker, then `src/builders_estimate/bill_xlsx.py:check_layout`. v2 is v1 plus one optional field,
`additions`: v1 refuses unknown fields, so a v1 file holding it is a problem, not quietly read.

| Field | Holds |
|---|---|
| schema, prompt, made_by, made_on, note | `bill_layout.v2`; `read_bill_layout.v2`; who, when, what was odd |
| job | our job ID, return date, VAT treatment (form of contract, note): the bill does not hold them (as `job.json` in case A) |
| bill | the file name as sent and its sha256: a new revision needs a new layout |
| units | optional: this bill's own unit words -> our unit, for words the reader does not know |
| blocks[] | one run of bill rows: sheet, header_row, first_row, last_row (optional), ref_prefix, skip_rows, headings (`join` or `ignore`), columns |
| blocks[].columns | letters for ref, description, qty, unit, rate, total; note optional (a blank remarks column) |
| additions | v2, optional: `prelims`, `overheads`, `profit`, each `{"ref": "1/A"}` (an item read from the bill) or `{"cell": "Summary!F12"}`; exactly one of the two. Two parts at one place: their sum goes there |

A sheet not named (cover, preamble, collection, summary) is not read and not written.

## Reading (`read_bill`)

Every row from first_row to last_row of each block, in order:

| Row | Read as |
|---|---|
| in skip_rows | skipped (page totals, carried forward, collection lines) |
| all named cells empty | blank, ignored |
| same titles as the header row | a repeated page header, skipped |
| a qty or a unit | an **item**: ref (with ref_prefix), description (after the heading when `headings: join`), qty, unit |
| a total that is not 0, no qty, no unit | **a problem**: a page total not in skip_rows |
| text only | a heading; `join` puts the latest run of heading rows before the next items' descriptions |

- Text from shared strings, inline strings and numbers; formulas by their cached value (`src/builders_estimate/takeoff.py:read_workbook`).
- Qty: a number, or number text (`"12.5"`, `"1,250"`, `"12,500.5"`, `"1 250"`); empty is no qty (not priced).
  A comma or space only between groups of three digits: `"12,5"`, `"1.250,5"`, `"1,2,3"` are problems, not 125,
  1.2505 or 123 (W2.19). Other text is a problem. A number cell with more than 6 decimal places is float drift and
  is rounded to 6 (`12.300000000000001` is 12.3; `QTY_DP` in `src/builders_estimate/bill_xlsx.py:_qty`).
- Units: the usual words to ours (`lm` -> m, `m²`, `sq m` -> m2, `No.`, `each` -> nr, `sum` -> item, `hr`, `wk`,
  `tonne`), then the layout's own `units`. Unknown: a problem naming the row.
- Refs must be unique across the bill: refs that repeat per page need a ref_prefix per block.
- Checked first: the layout's shape and dates; the workbook's sha256 equals the layout's; each sheet exists; each
  named column (not note) has a title in the header row, so a wrong letter shows; no column named twice.
- Any problem: no item is read, the pack writes nothing (exit 1). One problem per line, in plain English.
- The check cannot tell a column that has a title but is the wrong one; Claude compares the items `check` lists
  with the dump (P70).

## Writing into a copy (`write_rates`)

| Cell of a bill item | Written |
|---|---|
| rate, priced item | our unit rate, as a number; the cell's own style kept. Not written if the bill already gives a rate, or the rate cell holds a formula: then neither rate nor total is written, and the row is not counted as priced (reported) |
| total, priced item | our total, when the cell is empty or holds a formula (`C5*E5`, or a shared formula: kept as it is, only its cached value is set). A cell holding their own value or text (`5000`, `Incl`) is never written over: our rate is written, the total is left, reported "not written: their total holds a value", and the row is not counted as priced or measured (W2.19) |
| note (if the layout names one) | "DRAFT: NOT PRICED: reason. question" for unpriced items; "DRAFT: mapping likely: estimator to check" for not-sure maps; never over text already there |
| rate and total, unpriced item | left as they are (a provisional sum the main contractor priced stays) |
| any other cell, sheet or file part | not changed |

- The sheet XML is edited as text: only the target `<c>` elements change; rows, merged cells, column widths, styles,
  shared strings and other sheets are kept byte for byte. A missing target cell is added in column order.
- Every other zip entry is copied byte for byte, in the same order, except:
  - `xl/workbook.xml`: `fullCalcOnLoad="1"` on `calcPr`, so Excel recalculates every formula on open: the bill's
    own page totals and collection still hold the old cached values (0 in an unpriced bill).
  - `xl/calcChain.xml` is dropped, with its content type and relationship. It is Excel's cache of the order to
    calculate formulas; Excel rebuilds it. A stale one can make Excel say the file is damaged and offer to repair
    it; leaving it out is always valid.
- Written to a temporary file, then moved into place: a failed write leaves nothing.
- The copy has no DRAFT line (their layout is kept): only the note cells and the pack say DRAFT (P68).

### Our prelims, overheads and profit (`plan_additions`, W2.20)

The engine keeps prelims, overheads and profit apart from the line rates (overheads and profit are £0 when the
library puts markups "in rates"). With rates only, they are not in the bill's totals. A v2 layout can name where the
bill asks for them:

| Place named | Written |
|---|---|
| `{"cell": "Summary!F12"}` | the amount (the sum, when two parts name it), when the cell is empty or 0. Not written if it holds their own value or text, or a formula |
| `{"ref": "1/A"}`, qty 1 | the amount as its rate and its total (a formula in the total is kept, its cached value set) |
| `{"ref": "1/A"}`, no qty | the amount as its total, when the total is not a formula (a formula of an empty qty would give 0 on open) |
| `{"ref": ...}`, any other qty, a rate given, a formula rate, their own total | not written |
| a part of £0 (markups in our rates) | nothing; an item named for it gets the note "£0 here, in our rates" |
| a part not named | nothing, as before W2.20 |

- Same rules as a rate: never over their own figure or text; a formula in a cell we set as a value is never written
  over. Not written: reported with why, and the pack and `write` exit 3
  ([ADR 0020](../../decisions/0020-command-exit-codes.md)).
- The pack summary names each part written and where; parts not written, or not named, are summed in one line:
  "Our prelims, overheads and profit (£...) are not in its totals: the estimator adds them where the bill asks."
- An item named for an addition is mapped `unmapped` (it is not priced as a line); it is not counted as "not priced"
  once our amount is in it. If the estimate prices it as a line, or a named cell is also a rate or total cell of an
  item, the write is refused (exit 1).
- LibreOffice does not recalculate on open by default, so its page totals and collection show the old values until
  recalculated (checked with LibreOffice on the made-up bill, 8 Dec 2026; P66).

## Commands

```
python3 -m builders_estimate.bill_xlsx dump BILL.xlsx [--rows 40] [--sheet NAME]
python3 -m builders_estimate.bill_xlsx check BILL.xlsx LAYOUT.json
python3 -m builders_estimate.bill_xlsx read BILL.xlsx LAYOUT.json [-o REQUEST.json]
python3 -m builders_estimate.bill_xlsx write BILL.xlsx LAYOUT.json ESTIMATE.json -o PRICED.xlsx
```

In a job folder, the [draft pack](draft-pack.md) command does read, price and write in one go. `write` exits 0 when
every item is priced and every rate and named addition is written; 3 when the copy is written but something is not
(ADR 0020); 1 on a problem in the bill or layout; 2 when the output is an input.

## Tests (made-up workbooks only)

`tests/test_bill_xlsx.py` builds its workbooks in the test: a plain J-002-like bill (inline strings, no calcChain),
and a full one: a cover, bill 2 with shared strings, merged heading rows, text qty, `m²`, `sq m`, `No.`, formulas
and a shared formula in the total column, a page total, a repeated header, a provisional sum the main contractor
priced, bill 3 on a second sheet, a collection sheet and calcChain.xml. Checked: the items read; unknown unit, wrong
column, missing sheet, page total not skipped, repeated refs, another file's layout, bad qty are problems; the copy
changes only the target cells (every other zip entry byte for byte, every other cell read the same, the edited
sheets equal once the target cells are taken out); formulas and styles kept; totals; the input's sha256 unchanged;
the pack from the bill workbook gives the same totals as the typed `request.json` (mock J-002: net £36,438.01).
Additions (W2.20), on a made-up bill with a preliminaries bill and a summary page: prelims into an item with no qty,
overheads and profit summed into one summary cell, an item of qty 1 (rate and total, formula kept); their value,
"Incl", a formula, qty 2 or their own total never written over; not named keeps the old summary; £0 parts in our
rates; layout problems (both ref and cell, an unknown ref or sheet, `additions` in a v1 file).

## Where in the code

- Layout: `src/builders_estimate/bill_xlsx.py:read_layout`, `src/builders_estimate/bill_xlsx.py:check_layout`.
- Reading: `src/builders_estimate/bill_xlsx.py:read_bill`, `src/builders_estimate/bill_xlsx.py:unit_of`,
  `src/builders_estimate/bill_xlsx.py:to_request`, `src/builders_estimate/bill_xlsx.py:load_bill`,
  `src/builders_estimate/takeoff.py:read_workbook`.
- Writing: `src/builders_estimate/bill_xlsx.py:plan_rates`, `src/builders_estimate/bill_xlsx.py:plan_additions`,
  `src/builders_estimate/bill_xlsx.py:write_rates`, `src/builders_estimate/bill_xlsx.py:edit_sheet`,
  `src/builders_estimate/bill_xlsx.py:sheet_parts`, `src/builders_estimate/bill_xlsx.py:write_exit`.
- Command line: `src/builders_estimate/bill_xlsx.py:dump`, `src/builders_estimate/bill_xlsx.py:main`.
- In the pack: `src/builders_estimate/pack.py:find_case`, `src/builders_estimate/pack.py:load_job`,
  `src/builders_estimate/pack.py:write_pack`, `src/builders_estimate/pack.py:summary`,
  `src/builders_estimate/pack.py:exit_code`.
- Tests: `tests/test_bill_xlsx.py:test_write_changes_only_the_target_cells`,
  `tests/test_bill_xlsx.py:test_full_bill_reads_shared_strings_text_qty_units_headings_and_skips`,
  `tests/test_bill_xlsx.py:test_pack_from_the_bill_workbook_equals_the_typed_request`,
  `tests/test_bill_xlsx.py:test_their_total_value_or_text_is_never_written_over`,
  `tests/test_bill_xlsx.py:test_a_formula_rate_refuses_the_whole_row`,
  `tests/test_bill_xlsx.py:test_qty_commas_only_between_groups_of_three`,
  `tests/test_bill_xlsx.py:test_prelims_into_an_item_and_overheads_and_profit_into_one_summary_cell`,
  `tests/test_bill_xlsx.py:test_their_own_value_or_formula_is_never_written_over`,
  `tests/test_bill_xlsx.py:test_not_named_keeps_the_old_behaviour`.

## Open points

P71 (a target cell inside a merged range), P66 (LibreOffice shows old totals until recalculated), P75 (prelims,
overheads and profit spread into the rates, or a percentage addition line, cannot be placed), P68 (no DRAFT mark in the copy without a note column), P69 (descriptions over several rows, bills as PDF or
.xls), P70 (a titled but wrong column is caught only by Claude's compare), P35 and Q9 (no real bill workbook seen
yet).
