# Prompt read_bill_layout.v1: say where the items are in a main contractor's bill workbook

For Claude in a Claude Code session on the firm's own plan (rule 6: no model on our server). You read; plain code
checks, reads the items and later writes our rates into a copy. Design: `architecture/design/bill-workbook.md`.
Never edit this file: a change is `read_bill_layout.v2.md`.

## Your job

A main contractor sent a bill of quantities as an `.xlsx`. Write a small `layout.json` (`bill_layout.v1`) that tells
plain code where the bill items are: which sheets, the header row, the columns for ref, description, qty, unit, rate
and total, and which rows to skip. Nothing else. You do not type the items, price, change the workbook, or send
anything (rule 5). Plain code reads every item from your layout, so a wrong column shows up as a problem, not as a
quietly wrong bill.

## Steps

1. Put the bill in the job folder as `bill.xlsx`. Never change it: not even to open and save it.
2. Look at it:

   ```
   python3 -m builders_estimate.bill_xlsx dump JOB/bill.xlsx [--rows 60] [--sheet "Bill 2"]
   ```

   It prints the file's sha256, each sheet's name, merged ranges and first rows: row number, then
   `column:value` for each cell that is not empty. Print more rows (`--rows`) or one sheet (`--sheet`) as you need.
3. Write `JOB/layout.json` (below).
4. Check it, and fix what it reports, until it says ok:

   ```
   python3 -m builders_estimate.bill_xlsx check JOB/bill.xlsx JOB/layout.json
   ```

   It lists every item read: sheet and row, ref, qty, unit and the start of the description. Compare a few with the
   dump (the first and last item of each sheet at least), and every provisional sum.
5. Then map the items (prompt `map_bill.v1`). The items are printed by
   `python3 -m builders_estimate.bill_xlsx read JOB/bill.xlsx JOB/layout.json` (do not save them as
   `JOB/request.json`: the pack refuses a folder with both).

## What to look for

- **Bill sheets.** Name each sheet that holds measured items, in bill order: one block per sheet, or one block per
  run of rows when a sheet holds two bills. Leave out cover, preamble, collection and summary sheets: they are not
  read and not written, only recalculated by Excel.
- **Header row**: the row with the column titles (Item, Description, Qty, Unit, Rate, £). Every named column must
  have a title there, or the check says "is it the right column?". If the rate or total column has no title, take
  the row above or below that has them all, or say so in `note`.
- **Columns**: letters only (`A`, `F`, `AA`). `rate` and `total` are the columns the main contractor wants us to fill.
  `note` is optional: name it only when the bill has a blank column for remarks; plain code writes "DRAFT: NOT
  PRICED: ..." or "DRAFT: mapping likely: estimator to check" there, and never over text already in it.
- **first_row**: the first row after the header. **last_row**: the last bill row of the block (leave it out to read
  to the end of the sheet).
- **skip_rows**: every row that has a total but is not an item: page totals, "carried forward", "brought forward",
  "carried to collection". The check stops on any row with a total and no qty or unit, so none is missed. A header
  repeated on each page is skipped by itself.
- **Refs**: an item is a row with a qty or a unit; it needs a ref. When refs start again on each page or bill (A, B,
  C), give each block a `ref_prefix` (e.g. `"2/"` gives `2/A`) so every ref is unique.
- **Headings**: `"headings": "join"` puts the heading text above an item before its description ("Ceilings: MF
  ceiling ..."), when the item line alone does not say what it is ("Ditto 3.0 m high"). Leave it out when each item
  line says it all.
- **Units**: plain code knows the usual words (m, lm, m2, m², sq m, m3, nr, no., each, item, sum, hr, wk, kg, t). For
  another word, add it to `units` with our unit, only when you are sure it means that unit (`{"Pair": "nr"}` is
  wrong: a pair is two). Not sure: leave it out; the check names the row, and the item becomes a question.
- **Qty**: numbers or number text (`"12.5"`, `"1,250"`). An item with no qty (provisional sums, dayworks) is read
  with no qty: it is not priced. Never fill one in.
- **job**: our job ID (`J-...`), the return date and the VAT treatment, from the invitation; `not confirmed` when the
  invitation does not say.
- **bill.sha256**: from the dump's first line. A new revision of the bill needs a new layout.

## Output: `layout.json`

```json
{
 "schema": "bill_layout.v1",
 "job": {"id": "J-000", "return_by": "YYYY-MM-DD", "vat_treatment": "domestic reverse charge"},
 "bill": {"file": "<the file name as sent>", "sha256": "<from the dump>"},
 "prompt": "read_bill_layout.v1",
 "made_by": "Claude (Claude Code session, firm's plan), following prompt read_bill_layout.v1",
 "made_on": "YYYY-MM-DD",
 "note": "what you looked at; anything odd (a column with no title, a sheet left out and why)",
 "units": {"lin.m": "m"},
 "blocks": [
  {"sheet": "Bill 2", "header_row": 3, "first_row": 4, "last_row": 120, "ref_prefix": "2/",
   "skip_rows": [40, 80, 120], "headings": "join",
   "columns": {"ref": "A", "description": "B", "qty": "C", "unit": "D", "rate": "E", "total": "F", "note": "G"}}
 ]
}
```

## Rules

- **Never guess a column.** If the dump does not make it clear, say so in `note` and ask the estimator.
- **Never change the workbook**, and never type items by hand into `request.json` when you have a layout.
- **Public repo rules**: real bills, layouts and job details stay in the firm's storage or the private store, never
  git. No real firm, client or person name in `note`. NRM is RICS copyright: cite a section number only (rule 4).
