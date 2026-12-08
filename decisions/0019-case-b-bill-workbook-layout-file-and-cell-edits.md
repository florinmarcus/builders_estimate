# 0019: Case B bill workbook: Claude writes a layout file; plain code reads the items and writes our rates into a copy of their workbook, cell by cell

Status: Proposed (decided by Claude in W2.17, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0012](0012-case-b-mapping-file-by-a-versioned-prompt.md) (case B mapping file; its "write the rates
into the main contractor's own xlsx" option, parked as P40, is taken up here) and
[0018](0018-draft-pack-job-folder-and-one-command.md) (job folder, one command). Design:
[bill workbook](../architecture/design/bill-workbook.md).

## Context

- The estimator returns the bill in the main contractor's own layout: their sheets, cells, formulas, styles. Our
  priced copy (W2.7) is a new workbook in our layout; the rates had to be copied across by hand.
- The bill items were typed into `request.json` by Claude with no prompt and no check against the file (P59).
- Rule 6: no model on our server. Claude reads; plain code must check what it wrote. Rule 5: the bill we were sent is
  never changed.
- Each main contractor lays out a bill their own way, but a bill sheet is a table: columns for item, description,
  qty, unit, rate, total, with headings, page totals and collection pages between.

## Decision

- **Claude writes a small layout file, not the items.** `layout.json` (`bill_layout.v1`) by the versioned prompt
  `read_bill_layout.v1`: our job details, the bill's sha256, and per block of rows the sheet, header row, first and
  last row, ref prefix, rows to skip, and the column letters for ref, description, qty, unit, rate, total (note
  optional). Plain code reads every item from it, so a wrong column or a missed page total is a problem, not a
  silently wrong item.
- **Plain code checks hard**: the sha256 ties the layout to one file; each named column needs a title in the header
  row; units must be ours or named in the layout; qty must be a number; refs unique; any row with a total but no qty
  or unit must be in skip_rows. Any problem: nothing is read.
- **The copy is their workbook, edited cell by cell as text.** Only the rate and total cells of priced items change
  (a formula in a total cell is kept, its cached value set), plus an optional note cell; a given rate is never
  written over. Every other zip entry is copied byte for byte. Standard library only (zipfile, regular expressions on
  the sheet XML), as ADR 0011.
- **Excel recalculates on open**: `fullCalcOnLoad="1"` in `workbook.xml`, and `calcChain.xml` dropped (a cache Excel
  rebuilds; a stale one makes Excel offer to repair the file).
- **The pack takes `bill.xlsx` + `layout.json` + `mapping.json`** in place of `request.json`; both in one folder is
  refused. The typed `request.json` path and our own priced-bill layout stay for bills that are not workbooks.

## Options considered

- **Claude types the items into `request.json` (as W2.15).** No new file kind, but no check against the source,
  and no way back to the bill's cells for writing.
- **openpyxl (load, set cells, save).** Simpler code, but it rewrites every part: it drops what it does not know
  (some drawings, data validation extensions, comments' layout, VBA without keep_vba), renumbers styles and shared
  strings. "Every other byte kept" could not be tested. A new dependency too.
- **A plain-code guess of the layout (find a row with "Qty" and "Unit").** No Claude step, but bills vary by QS:
  merged titles, two-row headers, no title over the rate column. It could still be a second checker later (P20).
- **Rewrite the sheet XML with ElementTree.** Safer parsing, but it changes namespace prefixes, attribute order and
  whitespace in every edited sheet, so the bytes outside the target cells would not be kept.

## Consequences

- One more schema (`bill_layout.v1`), one more prompt, one more job-folder form for case B.
- The copy holds measured-item rates only; our prelims, overheads and profit are added by the estimator (P67). It
  has no DRAFT line (P68). LibreOffice shows old totals until recalculated (P66).
- Text edits of XML rely on cells and rows having their `r` numbers (Excel and LibreOffice always write them); a
  file without them is refused with a message, not guessed.
- Tested on made-up workbooks only; the first real bill (Q9) will show what the layout cannot say (P69, P70).
