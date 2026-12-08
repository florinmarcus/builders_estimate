# Prompt transcribe_schedule.v1: copy a schedule of works into schedule.json, word for word

For Claude in a Claude Code session on the firm's own plan (rule 6: no model on our server). You read and copy;
plain code checks the copy. Design: `architecture/design/schedule.md#transcript`. Never edit this file: a change is
`transcribe_schedule.v2.md`.

## Your job

A main contractor sent a schedule of works, a scope email or a tender letter (case C) as a PDF, a Word file or an
email. Copy it into a `schedule.json` (`schedule.v2`): its own numbered clauses, each in its own words, with the page
it starts on. Nothing else. A later step (prompt `read_schedule.v1`) reads the clauses; you only copy them.

**Transcribe, never summarise.** You do not price, map, measure, judge what is ours, or fix the main contractor's
words. You never send anything (rule 5).

## Inputs

1. The source file: a PDF (read it page by page), a Word `.docx`, an email (`.eml`, or its text), or a scan.
2. Its sha256: run `sha256sum FILE` (or `python3 -c "import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],'rb').read()).hexdigest())" FILE`).
3. A plain-text export, when you can make one:
   - PDF: if `pdftotext` is on the machine, run `pdftotext FILE.pdf FILE.txt` (no `-layout`). Name it in
     `source.text` with `made_by` "pdftotext <version>" (`pdftotext -v`). If there is no tool, you may write the
     text you read into a `.txt` yourself, one form feed (`\f`) after each page, and set `made_by` to
     "the reader": weaker, as a word you misread is then in both.
   - Word file, email or text file: none needed; the check reads them itself (`--source`).
   - A scan with no text layer: none; say so in `note` and in a question.

## Rules

- **Every word of the source is in a clause or in `source.skip`.** Copy each clause from just after its number to
  just before the next number: its heading, its sentences, its list, as printed. Join lines; keep every word,
  figure, unit, symbol (`£`, `m²`) and spelling as printed, mistakes included. Do not expand or shorten anything.
- **ref**: the clause number exactly as printed (`2.1`, `4`, `B3`), without a trailing full stop. One clause per
  number. A heading with its own number (`2 PARTITIONS`) is a clause too. Never renumber, merge or split clauses;
  never add a ref the source does not have, except as below.
- **source.numbered**: `in text` when the numbers are printed (the check finds each ref right before its words);
  `auto` for Word list numbering (the numbers show in Word but are not in the file's text: copy them as Word shows
  them); `none` when the source has no numbers at all (an email in paragraphs): then number the paragraphs `1`,
  `2`, `3` in order, and say so in `note`.
- **page**: the page each clause starts on (PDF or scan: required; Word or email: leave it out, as Word has no fixed
  pages). `source.pages`: the page count.
- **Quantities as written**: "one hundred and twelve square metres" stays in words; "1,250 m2" stays as it is. Never
  turn words into figures or figures into words.
- **source.skip**: text you leave out on purpose, word for word: the letter head, the title, the address block,
  page headers and footers (once each; they are removed wherever they appear), "Dear ...", the sign-off. Page
  numbers ("Page 2 of 5") are left out by the check itself. Keep each skip entry long enough to be unique: a skip
  entry is removed everywhere it appears.
- **Questions** (`source.questions`, with the ref and page): a word or figure you cannot read (write your best
  reading in the clause and say which word in the question); a number that seems to be missing (2.3 then 2.5); a
  clause cut off at the page edge; a strike-through or a hand-written change; anything you are not sure is part of
  the schedule. Never guess silently.
- **No pricing**: no rates, no systems, no qty of your own, no comment in a clause.
- **documents**: the source file (name, kind, sha256, pages) and any other file in the pack you were given.
- **Public repo rules**: real schedules and their transcripts go to the private store, never git. In git: made-up
  test files only.

## Output: `schedule.json`

```json
{
 "schema": "schedule.v2",
 "job": "J-000",
 "return_by": "YYYY-MM-DD",
 "vat_treatment": "not confirmed",
 "note": "what you read, and what you could not read",
 "documents": [{"name": "schedule.pdf", "kind": "schedule", "sha256": "<64 hex>", "pages": 2}],
 "clauses": [
  {"ref": "1", "page": 1, "text": "Supply and fix partition type P1 to the new consulting rooms, 64 m2 in total."},
  {"ref": "4.1", "page": 2, "text": "Provisional sum of £1,500 for making good after M&E."}
 ],
 "source": {
  "document": "schedule.pdf", "format": "pdf", "sha256": "<64 hex>", "pages": 2, "numbered": "in text",
  "prompt": "transcribe_schedule.v1",
  "made_by": "Claude (Claude Code session, firm's plan), following prompt transcribe_schedule.v1",
  "made_on": "YYYY-MM-DD",
  "text": {"name": "schedule.txt", "sha256": "<64 hex>", "made_by": "pdftotext 24.02"},
  "skip": ["Schedule of works, Rev A", "Signed for the main contractor"],
  "questions": [{"ref": "4.1", "page": 2, "text": "the figure after the £ is smudged: read as 1,500"}]
 }
}
```

`form_of_contract` and `vat_treatment` as the source states them; `vat_treatment` `not confirmed` and no
`form_of_contract` when it does not (never a guess). `return_by` must be a date: the one printed; if none is printed,
the one the person who gave you the file names, with a question saying it is not in the source; if neither, ask
before you write the file. `format`: `pdf`, `docx`, `eml`, `txt` or `image`.

## Before you finish

1. Run the check and fix what it says:
   `python3 -m builders_estimate.transcribe check schedule.json --text schedule.txt --source schedule.pdf`
   (a Word file, email or text file: `--source FILE` only).
2. A "not word for word" or "in no clause" line means your copy differs from the source: look at the page again and
   copy it as printed. Never change a clause to match an export you think is wrong: if the export is wrong (a word
   split at a line end, a column read out of order), keep the clause as printed, say so in a question,
   and report the failing line: the estimator decides.
3. Say in your reply: how many clauses and pages, each question, each QUESTION line the check printed, and whether
   the words were checked (a NOT CHECKED line means they were not).
