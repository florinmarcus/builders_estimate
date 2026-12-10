# Direction 3, case C: the schedule of works

A main contractor sends its own schedule of works, a scope email or a tender letter: work in prose, some with a
qty, many without, some lump sums, some things that are not ours. Claude reads it into a `scope.json`. Plain code
checks it against the schedule, prices what has a stated qty with the [engine](engine.md), and lists what is to
measure, what is excluded and what to ask. An estimator checks it all. Built in W2.13 on mock data
([ADR 0016](../../decisions/0016-case-c-scope-file-by-a-versioned-prompt.md); order B, C, A:
[ADR 0006](../../decisions/0006-input-cases-and-priced-bill-first.md)).

```mermaid
flowchart LR
    subgraph c["Claude, on the firm's plan (rule 6)"]
        p["prompt read_schedule.v1"] --> rd["reads each clause<br/>and the system library"]
    end
    subgraph code["plain code, no model"]
        chk{"check_scope<br/>every clause used, systems exist,<br/>units agree, qty in the clause"}
        req["to_request<br/>-> request.json"]
        eng["engine.price<br/>items with a stated qty"]
        sc["score vs sent"]
    end
    srcf[("source file<br/>PDF · Word · email<br/>(input, never edited)")] -- "Claude copies by<br/>transcribe_schedule.v1;<br/>transcribe check vs its text" --> sch
    sch[("schedule.json<br/>clauses word for word")] --> rd
    lib[("system library<br/>rates.v1")] --> rd
    rd --> scope[("scope.json<br/>priced: qty + words ·<br/>to measure · unmapped ·<br/>excluded · provisional<br/>+ notes")]
    scope --> chk
    chk -- "problems" --> rd
    chk -- "ok" --> req --> eng --> est[("draft estimate.json<br/>+ questions, exclusions,<br/>assumptions")]
    scope -- "to measure" --> tko["take-off bridge<br/>fills from a builders-takeoff<br/>draft (takeoff.py)"]
    est --> sc
    est --> e(["estimator checks<br/>items, qtys, exclusions,<br/>questions; measures"])
    tko --> e
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class e human
```

- Claude reads; plain code checks, prices and writes; the estimator decides. Nothing is sent (rule 5).
- A draft only prices what the schedule states a qty for. Everything else waits for the estimator, as a question.

## Steps

1. The schedule comes in as `schedule.v1` or `schedule.v2`: the main contractor's own numbered clauses, each with
   its own words. For a real job Claude copies the clauses from the PDF, Word file or email by the prompt
   `transcribe_schedule.v1`, and plain code checks the copy against the source's text
   ([transcript](#transcript-the-source-file-into-schedulejson), W2.24).
2. In a Claude Code session on the firm's plan, Claude follows
   [`src/builders_estimate/prompts/read_schedule.v1.md`](../../src/builders_estimate/prompts/read_schedule.v1.md):
   one item per thing to price, a note for every other clause.
3. Claude runs the check (`--check`) and fixes what it reports. It never forces a qty or a map to pass a check.
4. Plain code makes a `request.v1` (case C) from the scope file: excluded items left out, priced items mapped, the
   rest unpriced. The engine prices it. Each item's own question, the exclusions and the assumptions go into the
   estimate, so the draft xlsx (Questions, Assumptions) and the draft quote (exclusions, qualifications) carry them.
5. The estimator checks every item, measures the "to measure" items (or fills them from a builders-takeoff draft:
   [take-off bridge](takeoff-bridge.md)), decides on provisional sums
   and dayworks, and sends the quote themselves.

## Transcript: the source file into schedule.json

W2.24 ([ADR 0023](../../decisions/0023-source-documents-transcribed-by-a-versioned-prompt-checked-against-a-text-export.md)).
The main contractor's file is a PDF, a Word file or an email. Claude copies it, word for word, into a
`schedule.json` (`schedule.v2`): the clauses as before, a page per clause, and a `source` block. Plain code checks
the copy. The same check serves a bill that is not a workbook ([priced bill](priced-bill.md#transcript)).

```mermaid
flowchart LR
    src[("source file<br/>PDF · Word · email<br/>(input, never edited)")]
    subgraph c["Claude, on the firm's plan (rule 6)"]
        p["prompt transcribe_schedule.v1<br/>copy, never summarise"]
    end
    tx[("text export<br/>pdftotext output;<br/>Word and email: read by<br/>plain code itself")]
    src --> p
    src -- "pdftotext<br/>(firm's machine)" --> tx
    p --> sj[("schedule.json v2<br/>clauses: ref, page, exact words<br/>+ source: sha256, pages, prompt,<br/>text export, skip, questions")]
    subgraph code["plain code, no model"]
        chk{"transcribe check<br/>sha256 · pages · refs ·<br/>every clause word for word, in order,<br/>on its page · no word left over"}
    end
    sj --> chk
    tx --> chk
    src -. "sha256" .-> chk
    chk -- "problems" --> p
    chk -- "ok + QUESTION lines" --> next["read_schedule.v1<br/>-> scope.json (above)"]
    chk -- "questions" --> e(["estimator"])
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class e human
```

### What plain code can and cannot check

No model runs on our server (rule 6), and the standard library cannot read a PDF's words reliably (fonts, encodings,
compressed streams). So the words are checked against a **plain-text export**:

| Source | Text the check reads | Who makes it |
|---|---|---|
| PDF | `--text`: `pdftotext FILE.pdf FILE.txt` (no `-layout`; a form feed after each page) | Claude runs it on the firm's machine; `source.text.made_by` names the tool and version |
| Word `.docx` | the file itself (`--source`): paragraphs from `word/document.xml` (zipfile) | plain code |
| email `.eml` | the file itself (`--source`): its plain text part (stdlib `email`) | plain code |
| text file | the file itself | plain code |
| scan, or a PDF with no text layer | none: the words are **NOT CHECKED** (the output says so) | - |

With a text export, plain code checks (`src/builders_estimate/transcribe.py:check_words`):

- every clause's words are in the text **word for word and in order** (case, spaces and punctuation aside:
  `src/builders_estimate/schedule.py:tokens`), so a changed number ("48" where the text has "84"), a number turned
  into words or back, a summary, or two clauses swapped are each refused, with the words that differ;
- **no word is left over**: every word of the text is in a clause or in `source.skip` (letter head, page header,
  sign-off; "Page 2 of 5" is dropped by the check). A dropped clause is refused;
- each ref is printed right before its words (`source.numbered`: `in text`; not for Word list numbering, `auto`,
  or a source with no numbers, `none`, where Claude numbers the paragraphs);
- each clause is on the page it says (the page of its number); the text has `source.pages` pages.

Without an export, and in every case (`src/builders_estimate/transcribe.py:check_source`): the shape
(`schedule.v2`), the source's sha256 against `documents` and, with `--source`, against the file itself; a page for
every clause of a PDF or scan, within the page count, never going back; refs unique. **Numbering gaps (2.3 then
2.5) are QUESTION lines, not problems** (`src/builders_estimate/transcribe.py:numbering_gaps`): a source can skip a
number. So can the reader's own questions (`source.questions`).

What it cannot check: a word the PDF's text layer itself has wrong, or a scan's words; a word split at a line end
("plaster-" "board") reads as two words, so the reader's "plasterboard" differs (the prompt says: keep it as
printed, ask); an export the reader wrote itself (`made_by` "the reader") only shows the two copies agree (a NOT
CHECKED line says so). `source.skip` text is removed wherever it appears, so a skip entry that is also clause text
would hide it: keep skip entries long.

`schedule.v2` is read wherever `schedule.v1` is (`src/builders_estimate/schema.py:check_schedule`, so the
[draft pack](draft-pack.md) and `schedule.py` take it); the word check runs only in the transcribe command.

### Blind check (W2.24, 8 Dec 2026)

One made-up schedule as a 2-page PDF (made with reportlab, which was on the machine: not a dependency): 15 clauses,
headings numbered, a page header on both pages, clause 2.3 missing from the source's numbering, clause 3.1's number
at the foot of page 1 and its words at the top of page 2, "84 m²", "1,140 m2", "sixty-two square metres",
"£2,500". The setter wrote a key (refs, pages, traps) first. A fresh headless `claude -p` (claude-opus-5-5) in a
scratch folder outside the repo had only the prompt and the PDF; tools: Read, Write, Edit, `pdftotext`, `sha256sum`
and the check command.

- **15 of 15 clauses, refs and pages as the key; the check passed first run** (11 turns). Every figure, unit
  symbol and number word kept as printed; the header in `skip`; 2.3 asked as a question (it did not invent one);
  3.1 asked about (cut at the page edge).
- Then the setter changed the reader's file and re-ran the check: 84 to 48, 1,140 to 1,410, "sixty-two square
  metres" to "62 m2", £2,500 to £25,00, 3.2 dropped, 4.1 and 4.2 swapped, 3.1 shortened, 3.2's page: **each
  refused** with the words that differ.
- The run found two faults, fixed before commit: a question with an empty ref printed "QUESTION: :"; and the prompt
  said "not confirmed" for a return date the schema needs as a date (now: the date the person names, with a
  question; else ask).
- **What this does not show**: one short PDF made by a program (clean text layer, no columns, no hyphenation, no
  scan), one reader of the same model as the setter; no Word file, email or bill was run blind (P85).

## scope.json (`scope.v1`)

Schema: `src/builders_estimate/schemas/scope.v1.json`, checked by `schema.py`'s own checker (same keywords).

| Field | Holds |
|---|---|
| schema, job | `scope.v1`; the job ID (`J-008`) |
| library, prompt | name and version of the library read; the prompt followed (`read_schedule.v1`) |
| made_by, made_on, note | who made it, the date, what was read |
| items[] | ref (clause ref, or `6/a`, `6/b` when one clause holds two items), clause, text (short, own words), status, unit |
| priced | system, confidence, why; `qty` and `qty_text`: the clause's own words that state the qty |
| to measure | system, confidence, why; reason, question, to. No qty |
| unmapped, provisional | reason, question, to |
| excluded | reason; a question only if the exclusion is not clear |
| notes[] | clause, kind (`exclusion`, `assumption`, `info`), text |

| Status | When | In the draft |
|---|---|---|
| priced | the clause states the qty in the system's unit | a priced line |
| to measure | a system fits, no qty or a qty in another unit (no conversion, P39) | not priced; question: measure it, then price as the system |
| unmapped | no system fits | not priced; question |
| excluded | by others, by the client, "not in your package" | no line; an exclusion in the quote |
| provisional | provisional sum, dayworks, "to be instructed" | not priced; question: include the stated sum, how to price |

## Checks (`check_scope`)

- Shape (schema), then: right job; library name and version agree; refs unique; each item's clause is in the
  schedule and its ref is that clause (or clause/a); **every clause has an item or a note**.
- Fields per status (above); systems and `considered` codes are in the library; the item's unit is the system's.
- **The qty is in the clause**: `qty_text` is found in the clause as whole words, word for word (case, spaces and
  punctuation aside: `src/builders_estimate/schedule.py:tokens`), so "12" is not found in "120 m2". A comma is
  part of a number only before a group of three digits ("1,250"); "12," is 12 and a comma (W2.19). A clause number
  ("1.5.2") and a letter code joined by a hyphen ("A-10") are one word, so "1.5" and "10" are not found in them.
  The number it holds is a whole number of the clause, not part of a bigger one ("twenty" in "one hundred and
  twenty", "250" right after "1 " in "1 250"), and not one side of a product or a size ("2" or "30 m2" in
  "2 x 30 m2"); plain
  code reads it there (digits, or number words such as "one hundred and twelve") and it must equal `qty`. The unit
  the clause names right after that number must be the item's unit, whether or not `qty_text` copies it ("120" in
  "120 m2" for an item per m is refused). A number with no unit after it that follows a label word ("Level 2",
  "Room 4", "Rev 3": `LABELS`) names a place or a document, not a qty, and is refused
  (`src/builders_estimate/schedule.py:_check_qty`, `src/builders_estimate/schedule.py:_qty_at`,
  `src/builders_estimate/schedule.py:read_qty`; W2.16). When `qty_text` is in the clause more than once, one place
  that passes every rule is enough ("3" in "Room 3: supply 3 chairs", W2.19). Still accepted as stated: P73.
- One problem per line, in plain English; any problem stops the run, nothing is written.

## Blind test

W2.13 (8 Dec 2026). Same pattern as the [case B blind test](priced-bill.md#blind-test): a setter and a reader kept
apart.

```mermaid
flowchart LR
    subgraph setter["setter (Claude worker)"]
        s[("mock.v3.json<br/>J-008, J-009 schedules<br/>+ made-up sent")]
        k[("answers/case-c-key.v1.json<br/>item -> status, system, qty,<br/>traps")]
    end
    subgraph reader["blind reader (fresh headless session)"]
        r["prompt read_schedule.v1<br/>+ library + schedule copies"]
    end
    s -- "schedule only:<br/>no key, no sent" --> r
    r --> m[("scopes/J-00x.blind.v1.json")]
    m --> chk{"schedule.py --check"}
    chk --> pr["price + score.py<br/>vs sent"]
    m --> cmp["compare_to_key<br/>vs answer key"]
    k --> cmp
```

- **Setter** wrote 2 schedules in prose (J-008 dental practice: a schedule of works, 12 clauses; J-009 office
  level 4: a tender letter, 11 paragraphs), 20 items, 16 traps: qty in words (3: "one hundred and twelve square
  metres", "six", "twenty-eight square metres"), no qty (2), unit mismatch (2: m2 of board for a bulkhead per m; m run
  on plan for a partition per m2), excluded by others or the client (3, two where a system fits), provisional sum
  and dayworks (2), no system and no qty (1), one clause with two items (2), work and an exclusion in one clause (1).
  The answer key and the made-up "sent" estimates (estimator measured the "to measure" items, carried the
  provisional sum and priced the dayworks by hand) were written before the run.
- **Reader**: a fresh headless Claude Code session (`claude -p`, model claude-opus-5-5), started in a scratch folder
  outside the repo. Its prompt named only `read_schedule.v1.md`, `rates.mock.v1.json` and a copy of each schedule
  (`schedule.v1` only: no key, no sent). Tools allowed: Read, Write and Edit in that folder, and the
  `schedule.py --check` command; Glob, Grep, web, subagents and reads under the repo or the setter's folder off.
  Its log shows it read only those 4 files. **The check failed first time on both** (a provisional item with no
  `reason`; a unit `day`, not in the unit list; `question` on a priced item; an unmapped item with no `reason`); it
  fixed those fields and both passed on the second or third run. No qty or system changed between runs. The setter
  copied both scope files into git unchanged.

| Job | Items | Right | Wrong | Missing / extra | Traps caught | Net (ours) | Price delta | Matched / missed / extra | Missed value |
|---|---|---|---|---|---|---|---|---|---|
| J-008 dental practice | 10 | 10 | 0 | 0 / 0 | 8 of 8 | £18,344.48 | -45.1% | 4 / 4 / 0 | 51.9% |
| J-009 office level 4 | 10 | 10 | 0 | 0 / 0 | 8 of 8 | £10,890.71 | -25.3% | 6 / 2 / 0 | 32.1% |

Rate and qty delta (median) 0.0% on each job (J-009 rate delta 0.01% since W2.39's 3-decimal rates; nets re-run
on 10 Dec 2026): every priced qty is the schedule's own. Made-up data on both sides
(P16).

- **Reading: 20 of 20 as the key**, status, system and qty. Every trap caught: all three number-word quantities read
  and grounded; both unit mismatches "to measure" in the system's unit, with the stated figure in the question
  (no conversion); all three exclusions left out, also where a system fits; the provisional sum and the dayworks not
  priced; the acoustic panels unmapped with a question to the main contractor; clause 6 of J-009 split into 6/a and
  6/b; the open plan ceiling of J-009 clause 4 kept as an exclusion note.
- **Confidence differs on 3 items** (not scored): J-008 4.1 doors "sure" (key: likely; ironmongery content not
  stated); J-009 6/b making good "guess" (key: likely; the reader saw that EST-MKGD is for making good after M&E,
  not after removing partitions); J-009 9 lining "likely" (key: sure; board thickness not stated). Two of three on
  the cautious side.
- **Notes**: the reader carried J-008's 60-day validity, normal hours and the scaffold exclusion, and J-009's hours,
  reverse charge and "board left ready for paint" into the draft quote.
- **The price gap is the items not priced, not wrong reads.** J-008 waits on three take-offs (lining, bulkhead,
  decoration: the decoration alone is 34% of the sent lines) and the £1,500 provisional sum; J-009 on the meeting
  room partitions (to measure) and the dayworks. 32-52% of the sent lines' value waits for the estimator: the
  measure step is what case C lacked in W2.13; W2.14 adds it ([take-off bridge](takeoff-bridge.md)).
- **What this does not show** (P55): one setter and one reader of the same model; 20 items on a 9-system library;
  clauses already split and typed as text (W2.24 adds the transcript step); the check failed first time on field rules, so the prompt's
  per-status field list could be clearer. Now in git, these schedules are no longer blind for a later run.

**Prompt: no change for v1** (nothing read wrongly). Possible v2 points, not made: list the fields each status
needs as a table (the first-run check failures); say that a provisional or dayworks item is priced in `item` or
`hour`, never `day`.

## Commands

```
python3 -m builders_estimate.schedule evals/mock.v3.json --job J-008 --scope evals/scopes/J-008.blind.v1.json \
    --rates evals/rates.mock.v1.json --prelims evals/prelims.mock.v3.json -o J-008.estimate.json \
    [--xlsx J-008.xlsx] [--quote J-008.txt]
python3 -m builders_estimate.schedule SCHEDULE.json --scope S.json --rates R.json --check
python3 -m builders_estimate.transcribe check schedule.json [--text schedule.txt] [--source schedule.pdf]
```

The transcribe check: 0 passes (QUESTION and NOT CHECKED lines may follow); 1 a problem (listed); 2 the command is
wrong (ADR 0020).

With a mock file the score against the job's sent estimate is printed (percentages only), after the question list
and the exclusions. Outputs for real jobs go to the private store, not git.

Exit codes ([ADR 0020](../../decisions/0020-command-exit-codes.md), W2.20): 0 written, every item priced; 1 an input
has a problem (listed; nothing written); 2 the command is wrong or an output is an input (nothing written); 3 written,
but some items are not priced (to measure, unmapped, provisional, or mapped but not priceable): a `NOT PRICED:`
line each (`src/builders_estimate/engine.py:not_priced_exit`). Excluded items do not count: they are not ours to
price. `--check`: 0 when the scope file passes.

## Where in the code

- Checks: `src/builders_estimate/schedule.py:check_scope`, `src/builders_estimate/schedule.py:read_qty`,
  `src/builders_estimate/schema.py:check_schedule`.
- Transcript (W2.24): `src/builders_estimate/transcribe.py:check` (all checks), `src/builders_estimate/transcribe.py:check_source` (no file needed),
  `src/builders_estimate/transcribe.py:check_words` (against the text), `src/builders_estimate/transcribe.py:numbering_gaps`, `src/builders_estimate/transcribe.py:docx_text`, `src/builders_estimate/transcribe.py:eml_text`, `src/builders_estimate/transcribe.py:main`; prompt
  `src/builders_estimate/prompts/transcribe_schedule.v1.md`; schema `src/builders_estimate/schemas/schedule.v2.json`;
  tests `tests/test_transcribe.py`.
- Request and pricing: `src/builders_estimate/schedule.py:to_request`,
  `src/builders_estimate/schedule.py:price_with_scope`, `src/builders_estimate/engine.py:price`.
- Lists and run: `src/builders_estimate/schedule.py:summary`, `src/builders_estimate/schedule.py:main`.
- Blind test: `src/builders_estimate/schedule.py:compare_to_key` (a scope file against the answer key),
  `src/builders_estimate/evals.py:check_schedule_job` (a mock job holding a schedule).
- Runner: `src/builders_estimate/run.py:run_d3` (a schedule job prices through its scope file in `evals/scopes/`).
- Tests: `tests/test_schedule.py`.

## Open points

P84 (transcript: words of a scan or a PDF with no text layer not checked; an export written by the reader is weak),
P85 (transcript blind check small: one clean PDF), P56 and P57 (to measure items filled from a take-off:
[take-off bridge](takeoff-bridge.md)), P55 (blind test
small and one-model), P39 (unit conversion), P20 (no second checker), P42 (estimator's checks not recorded).
