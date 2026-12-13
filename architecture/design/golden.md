# Answer key (golden set) v0 (W1.18)

The answer key is the yardstick: what the firm actually quoted on a real job, as raw facts, checked so it adds up.
Judges compare our draft with it. Judges read no drawings and use no readers ([system map](system-map.md)).

```mermaid
flowchart LR
    quote[("firm's quote<br/>S3 jobs/JOB/quote/")] --> rows["quote_rows.py<br/>header + rows, value and formula"]
    rows --> build["golden builder<br/>(offline, per job)"]
    revs[("drawing states<br/>S3 jobs/JOB/input/")] -->|sweet spot| build
    build --> key["answer_key.v0<br/>raw quote lines + label a/b/c/d"]
    key -->|"golden/key.py check<br/>fields, labels, qty x rate, total"| ok{valid?}
    ok -->|yes| s3[("S3 golden/JOB/vN/key.json<br/>write-once")]
    s3 -->|sha256 only| idx["golden/index.json<br/>(git, no job name)"]
    s3 --> judge["judge<br/>(no readers)"]
    house["house.v2 (later)"] -.->|"code-made mapping<br/>type code -> house ids"| judge
```

- **Raw facts.** One line per quote row: the job's own type code and description, unit, qty, rate, amount, storey,
  and where it sits (file, sheet, row). No re-coding into our vocabulary. A mapping to the house model is made by
  code later and kept apart, so the key never changes when the model does.
- **Labels** (sweet spot, W1.16): `a` fits the drawing state; `b` only explained by later drawings (not scored);
  `c` in no drawing (outside information or a firm error); `d` drawn but not quoted (neutral).
- **Score** (optional, fit a only): `full` (default); `no_type` scores the count per storey, not the type split
  (doors drawn on the plans but typed in a schedule we lack); `no_qty` for a placeholder quantity (rate-only items).
- **Prelims** (`kind` running) are labelled a by convention but are not drawn: the judge scores them apart from
  drawn work. A summary row that repeats a breakdown total keeps no rate, so nothing counts twice.
- **Kind**: measured, package, allowance, running. **Position**: in_total, below_line, excluded, by_others,
  rate_only (a rate with no amount).
- **Adds up.** Each line: qty x rate = amount within 1.00. All `in_total` amounts = the quote's total. A key that
  fails is not published.
- **Write-once.** `golden/JOB/vN/key.json` in S3 is never overwritten. A fix is version N+1. Git holds only each
  key's sha256, version and line count (the repo is public; job names are real places, so they stay out).
- **Reading the quote.** `golden/quote_rows.py` finds each sheet's header row (Description, Quantity, Unit, Rate,
  Total and their usual synonyms) and gives every row below it with the cached value and the formula side by side.
  It labels nothing: each job's builder script (kept outside git) decides which rows are lines, and their labels.
- **Eval runs see nothing private.** With `EVAL_RUN=1` the job-notes sync does nothing, so a tool under test cannot
  read answers from `private/jobs/`.

## Judge (W1.18 step 3)

The judge scores a draft estimate against a published key. Two JSON files in, scores out. No readers, no model.

```mermaid
flowchart LR
    key[("answer_key.v0")] --> chk{"check + check_draft"}
    draft[("draft.v0")] --> chk
    chk --> m["match<br/>unit family; type code + storey,<br/>else description words + storey"]
    m --> u["scored units<br/>fit a, drawn; no_type grouped<br/>per storey + unit"]
    u --> s["coverage · qty_right · money_right"]
    m --> n["fit b/c/d matches: neutral<br/>no match: extras (reported)"]
    key & draft --> pre["prelims: running totals,<br/>scored apart"]
```

- **draft.v0.** `{"schema": "draft.v0", "job", "lines": [...]}`. Each line: `line_id` (unique), `section`,
  `storey` (or null), `type_code` (or null), `description`, `unit` (a key unit, or null), `qty`, `rate`, `amount`
  (numbers or number strings, or null), `kind` (measured, package, allowance, running). `golden/judge.py:check_draft`
  lists every problem.
- **Matching.** Each drawn draft line (kind not running) goes to its best key line, or to none. Units must be in
  the same family (item, sum and no unit are one family: a lump sum). Storeys must agree when both are given. When
  both lines have a type code, the codes must agree. Otherwise the descriptions must share at least 30% of their
  words (Jaccard; a guess, to tune). Several draft lines may go to one key line: they are summed. Running key lines
  are not matched.
- **Scored units.** One per drawn fit a key line; `no_type` lines are grouped per storey and unit into one unit
  (their type codes are ignored when matching). Fit b, c, d are not scored: draft lines matching them are counted
  as neutral.
- **coverage**: share of scored key money (`in_total` amounts) with at least one matched draft line; also by key
  line count.
- **qty_right**: of matched units, share whose summed draft qty is within 10% of the key qty (`qty_tol`), by money
  and by count of units. `no_qty` units and units with no key qty are skipped (counted).
- **money_right**: 1 - sum |draft amount - key amount| / sum key amount over matched units with money. The draft
  and key totals are shown side by side, not scored.
- **prelims**: 1 - |draft running total - key running total (fit a, in_total)| / key running total.
- **extras**: drawn draft lines matching no key line: count and share of drawn draft money. Reported, not scored.

`python3 golden/judge.py KEY.json DRAFT.json [--json]` prints a short report, or the scores as JSON.

Why our own matcher, not builders-takeoff's `evals.match`: that one pairs lines one to one (we need many draft lines
to one key line), needs sections to agree (a draft's sections need not be the firm's), ignores type codes and
storeys, and pulls in `takeoff.review` and a clone of builders-takeoff, so tests would need the network.

## Where in the code

`golden/key.py:check`, `golden/key.py:reconcile`, `golden/key.py:publish`, `golden/quote_rows.py:rows`,
`golden/quote_rows.py:header`, `golden/judge.py:check_draft`, `golden/judge.py:match`, `golden/judge.py:judge`,
`golden/judge.py:report`, `tools/jobsync.py:hook` (the `EVAL_RUN` guard). Tests: `tests/test_golden_key.py`,
`tests/test_golden_judge.py`, `tests/test_golden_quote_rows.py`, `tests/test_jobsync.py`.
