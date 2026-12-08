# 0023: Source documents to JSON: Claude transcribes by a versioned prompt; plain code checks the copy against a text export

Status: Proposed (decided by Claude in W2.24, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0007](0007-one-internal-form-for-all-input-cases.md) (one internal form),
[0012](0012-case-b-mapping-file-by-a-versioned-prompt.md) and [0016](0016-case-c-scope-file-by-a-versioned-prompt.md)
(Claude reads by a versioned prompt, plain code checks), [0019](0019-case-b-bill-workbook-layout-file-and-cell-edits.md)
(a bill workbook read by a layout file). Designs: [schedule](../architecture/design/schedule.md#transcript-the-source-file-into-schedulejson),
[priced bill](../architecture/design/priced-bill.md#transcript).

## Context

- A case C schedule and a bill that is not a workbook were typed into `schedule.json` and `request.json` by Claude
  with no prompt and only shape checks (P53, P59). A dropped clause or a changed figure would go straight into the
  scope and the price.
- Rule 6: no model on our server; Claude reads on the firm's plan. Plain code must check what Claude copied.
- The standard library cannot read a PDF's words reliably (fonts, encodings, compressed streams). It can read a Word
  `.docx` (zipfile + XML) and an email (`email`). `pdftotext` (poppler) is a common free tool that writes a PDF's
  text layer as plain text, a form feed after each page.

## Decision

- **Two versioned prompts**: `transcribe_schedule.v1` (PDF, Word, email into `schedule.json`) and
  `transcribe_bill.v1` (PDF or scan bill into `request.json`). Copy, never summarise; refs and numbers as printed;
  quantities as written, words or figures; a page per clause or item; unreadable or unclear text as a question; no
  pricing; run the check before finishing.
- **New schema versions, v1 kept**: `schedule.v2` and `request.v2` are v1 plus a required `source` block (document,
  format, sha256, pages, numbering, prompt, made by and on, the text export with its sha256 and maker, text skipped
  on purpose, questions), a `page` per clause, and per bill item `ref_text` and `qty_text`. Every place that reads
  v1 reads v2 (`schema.py` picks the schema by the file's own `schema` field). v1 files stay valid.
- **The words are checked against a plain-text export, not the PDF.** `python3 -m builders_estimate.transcribe
  check FILE --text EXPORT [--source FILE]`: every clause or item word for word, in order, on its page, its ref
  printed with it; for a schedule no word of the text left over (except `source.skip`); for a bill no left-out line
  with a qty and a unit; a bill's qty as printed reads as its qty. Numbering gaps are questions, not problems.
  Without an export, the shape, sha256, page and ref checks run and the output says NOT CHECKED.
- **pdftotext runs on the firm's machine, by Claude, as a tool**, not in our package and not on a server: the
  export is independent of Claude's reading. Word and email are read by our plain code itself. An export Claude
  writes itself is accepted but marked weak ("the reader").
- Exit codes as [ADR 0020](0020-command-exit-codes.md): 0 passes (with QUESTION and NOT CHECKED lines), 1 a
  problem, 2 a wrong command.

## Options considered

- **Keep typing with only shape checks** (before): no check that the copy is the source.
- **A PDF text reader in our code (pypdf or our own stdlib parser)**: pypdf is a new dependency; a stdlib parser
  would miss compressed and font-encoded text and fail silently. pdftotext is mature and outside our code.
- **A `source` sidecar file next to v1 files**: no new schema version, but two files to keep in step and the pack
  would not see the source block. A v2 schema keeps one file and adds a field the versioned way.
- **Check only counts, refs and number format**: catches a dropped clause only through a numbering gap, never a
  changed figure or a summary.
- **Require every word of a bill to be used**: bills carry headings, preambles, column titles and page totals;
  the reader would list pages of skip text. A bill refuses only a left-out line with a qty and a unit (P86).

## Consequences

- Two more schemas and prompts; the job folder files keep their names (`schedule.json`, `request.json`).
- A scan or a PDF with no text layer cannot be checked word for word (P84); a word split at a line end or a table
  read out of order by pdftotext fails the check though the copy is right: the reader asks, the estimator decides.
- The pack checks shape and source block, not the words (P87): the prompt has Claude run the word check first.
- Tried blind on one made-up schedule PDF only (P85).
