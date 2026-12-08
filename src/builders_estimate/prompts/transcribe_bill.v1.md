# Prompt transcribe_bill.v1: copy a bill that is not a workbook into request.json, word for word

For Claude in a Claude Code session on the firm's own plan (rule 6: no model on our server). You read and copy;
plain code checks the copy. Design: `architecture/design/priced-bill.md#transcript`. Never edit this file: a change
is `transcribe_bill.v2.md`.

## Your job

A main contractor sent a bill of quantities as a PDF or a scan, not as a workbook (a workbook is read by a layout
file: prompt `read_bill_layout.v2`). Copy every bill item into a `request.json` (`request.v2`, case B): its ref, its
own words, its qty and unit as printed, its page. Nothing else. A later step (prompt `map_bill.v1`) maps the items to
the firm's systems; you only copy them.

**Transcribe, never summarise.** You do not price, map, measure or fix the bill. `mapping` and `unpriced` stay
empty. You never send anything (rule 5).

## Inputs

1. The bill file (read it page by page) and its sha256 (`sha256sum FILE`).
2. A plain-text export, when you can make one: if `pdftotext` is on the machine, run `pdftotext FILE.pdf FILE.txt`
   (no `-layout`) and name it in `source.text` with `made_by` "pdftotext <version>". Else you may write the text you
   read into a `.txt` yourself, a form feed (`\f`) after each page, `made_by` "the reader" (weaker). A scan with no
   text layer: none; say so in `note` and a question.

## Rules

- **One item per bill item with a description**, in bill order, on every page. No item left out, none twice.
  Headings, preambles, column titles, page totals and collections are not items: leave them out (the check refuses
  only a left-out line that has a qty and a unit).
- **ref**: unique in the request. Where the bill numbers items per page or section (A, B, C on each page), make it
  `<page or section>/<letter>` (`2/A`) and copy the letter as printed into `ref_text` (`A`). Never invent a letter.
- **description**: the item's own words exactly as printed, lines joined, every word, figure and symbol kept. A
  heading above the item is not part of it: if the item cannot be understood without it, say so in a question.
  "Ditto" stays "ditto".
- **qty and qty_text**: `qty_text` is the qty exactly as printed (`1,250`); `qty` the same number (1250). Never round,
  convert or work out a qty. No qty printed: `qty` null, no `qty_text`, and a question.
- **unit**: one of m, m2, m3, nr, item, hour, week, kg, t, as printed (`m²` is m2, `No.` is nr). A printed unit that
  is none of these (`pair`, `day`): never pick the nearest; leave the item out and copy it, words, qty and unit, into
  a question.
- **page**: the page the item is printed on; `document`: the bill's name in `documents`.
- **Questions** (`source.questions`, with ref and page): a word or figure you cannot read (write your best reading
  and say which), a missing item letter or number, a rate or total already filled in, a hand-written change,
  anything you are not sure is a bill item. Never guess silently.
- **source.skip** may stay empty for a bill.
- **Public repo rules**: real bills and their transcripts go to the private store, never git.

## Output: `request.json`

```json
{
 "schema": "request.v2",
 "request": {"id": "J-000", "case": "B", "return_by": "YYYY-MM-DD", "vat_treatment": "not confirmed"},
 "documents": [{"name": "bill.pdf", "kind": "bill", "sha256": "<64 hex>", "pages": 12}],
 "items": [
  {"ref": "2/A", "ref_text": "A", "source": "bill", "page": 2, "document": "bill.pdf",
   "description": "Partition type P1, 100 mm metal stud, two layers 12.5 mm board each side",
   "qty": 1250, "qty_text": "1,250", "unit": "m2"}
 ],
 "mapping": [],
 "unpriced": [],
 "source": {
  "document": "bill.pdf", "format": "pdf", "sha256": "<64 hex>", "pages": 12,
  "prompt": "transcribe_bill.v1",
  "made_by": "Claude (Claude Code session, firm's plan), following prompt transcribe_bill.v1",
  "made_on": "YYYY-MM-DD",
  "text": {"name": "bill.txt", "sha256": "<64 hex>", "made_by": "pdftotext 24.02"},
  "questions": []
 }
}
```

`form_of_contract` and `vat_treatment` as the bill or its letter states them; `vat_treatment` `not confirmed` and no
`form_of_contract` when not (never a guess). `return_by` must be a date: the one printed; if none, the one the person
who gave you the file names, with a question saying it is not in the source; if neither, ask before you write.

## Before you finish

1. Run the check and fix what it says:
   `python3 -m builders_estimate.transcribe check request.json --text bill.txt --source bill.pdf`
2. A "not word for word", "qty ... is not printed" or "qty in no item" line means your copy differs from the bill:
   look at the page again and copy it as printed. If the export itself is wrong (a word split at a line end, columns
   out of order), keep the item as printed, say so in a question, and report the failing line: the estimator
   decides.
3. Say in your reply: how many items and pages, each question, each QUESTION line the check printed, and whether the
   words were checked (a NOT CHECKED line means they were not).
