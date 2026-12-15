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
    s3 -->|"storey ids: storeys.py<br/>firm words -> takeoff ids"| judge["judge<br/>(no readers)"]
    house["house.v2 (later)"] -.->|"code-made mapping<br/>type code -> house ids"| judge
```

- **Raw facts.** One line per quote row: the job's own type code and description, unit, qty, rate, amount, storey,
  and where it sits (file, sheet, row). No re-coding into our vocabulary. A mapping to the house model is made by
  code later and kept apart, so the key never changes when the model does.
- **Storey ids** (P20, Florin yes 13 Dec 2026). `storey` keeps the firm's own words ("Ground floor", "L1",
  "Basement"). An optional `storey_id` per line is made by code from them (`golden/storeys.py:map_key`): one of
  builders-takeoff's storey ids `lg gf ff sf tf 4f roof all` (`all` = not split by storey), or null.
  `golden/key.py:check` refuses any other value, and an id on a line with no storey words.
  - **The table** (`golden/storeys.py:storey_id`): builders-takeoff's own word table (`STOREY_WORDS` in their
    `extract/keyed.py`, copied exactly; a test pins it to the pinned snapshot), then our additions for firm wording
    their table lacks ("ground floor", "00", "level 0", "L1", "1st", "4th floor", "roof", "all floors"), each marked
    in the code. Case, spaces and punctuation are ignored. Their meaning is kept, even where it is doubtful for
    fit-out (basement and "b" are `lg`; loft and attic are `sf`).
  - **No guess.** Where their `storey_word` says `all` for a word it does not know, ours gives null and `map_key`
    lists the word: mezzanine, B1, 5th floor and up, a minus level ("Level -1"), anything else unknown.
  - **Overrides.** `map_key(key, overrides)` takes `{raw words: id or null}` for a job's odd names; it wins over
    the table. Null means no id.
  - **Enum gap** (P28): takeoff's storey enum has no mezzanine, 5th floor and up or second basement, which real
    fit-out jobs have. Such key lines keep no id and are compared as text, so our drafts cannot match them yet.
  - Keys are write-once: ids go into a key as a new version (the manager's call).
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
    chk --> m["match<br/>unit family; type code + storey,<br/>else description words + storey<br/>(key storey_id when given)"]
    m -->|"draft line, no storey,<br/>best key line has one"| wb["whole_building<br/>every storeyed key line<br/>with the same fit"]
    m --> u["scored units<br/>fit a, drawn; no_type grouped<br/>per storey + unit"]
    wb -->|"units it touches<br/>join into one"| u
    u --> s["coverage · qty_right · qty_close"]
    m --> n["fit b/c/d matches: neutral<br/>no match: extras (reported)"]
    key & draft -.->|"--money only"| pre["money_right · prelims · totals"]
```

- **draft.v0.** `{"schema": "draft.v0", "job", "lines": [...]}`. Each line: `line_id` (unique), `section`,
  `storey` (or null), `type_code` (or null), `description`, `unit` (a key unit, or null), `qty`, `rate`, `amount`
  (numbers or number strings, or null), `kind` (measured, package, allowance, running). `golden/judge.py:check_draft`
  lists every problem.
- **Matching.** Each drawn draft line (kind not running) goes to its best key line, or to none. Units must be in
  the same family (item, sum and no unit are one family: a lump sum). Storeys must agree when both are given: a
  key line with a `storey_id` is compared on its id, else on its words as before (`golden/storeys.py:key_storey`);
  the draft's storey is compared as written, case and spaces ignored, and `all` means no storey
  (`golden/storeys.py:draft_storey`). So a key line "Ground floor" with id `gf` meets our draft's `gf`. When
  both lines have a type code, the codes must agree (case, dashes, dots, spaces and leading zeros ignored:
  `golden/judge.py:code`). Otherwise the descriptions must share at least 30% of the
  shorter description's words (containment, so long spec text does not dilute it; "two" reads as 2; a guess, to
  tune). Among lines that pass, the one closest overall (Jaccard) wins, so "Paint ceiling" prefers its own line
  to a longer line that merely contains both words. Several draft lines may go to one key line: they are summed. Running key lines
  are not matched. When several key lines fit, the closer description wins (numbers kept, so "type 01" beats
  "type 05" and "2 face" beats "3 face"), then exact unit, same section, nearer qty. Description comes before qty
  on purpose: qty is what we score, so it must not pick the pair (calibration found this, below).
  Draft lines are taken in a fixed order by what they say, not where they sit in the file, so shuffling a draft
  never changes a score (step 3c found two twin key lines swapping with the draft's order).
- **No storey = whole building** (P21, Florin yes 13 Dec 2026; builders-takeoff's ADR 0059 says the same). When a
  draft line has no storey and its best key line has one, it covers every key line with a storey that fits it as
  well (`golden/judge.py:whole_building`): with type codes, the same code (and unit family); with no codes, the same
  description score (containment, then closeness with numbers kept, so "2 face" never takes in "3 face"). Qty
  plays no part. All those key lines count as covered, and their scored units join into one unit: the draft
  lines' summed qty against the summed key qty, one qty check (like a `no_type` group). A storey that has none of
  that work in the key is simply not in the group. The judge's output lists these lines under `groups`; `pairs`
  keeps the best line. Draft lines that give a storey keep the per-storey rule; key lines with no storey keep
  theirs (a draft line on any storey may match them).
- **Mixed case.** A draft with a storey line and a whole-building line for the same group: the storey line's key
  line is in the group, so the units join and every draft line on them is summed. Ground 120 + whole 200 against
  Ground 120 + First 80 is 320 vs 200 (wrong: the Ground qty is counted twice); Ground 120 + whole 80 is right.
  The judge scores what the draft prices, like any lines summed on one key line.
- **Neutral** with a group: the draft line is neutral only when no key line it covers is fit a.
- **Scored units.** One per drawn fit a key line; `no_type` lines are grouped per storey and unit into one unit
  (their type codes are ignored when matching). Fit b, c, d are not scored: draft lines matching them are counted
  as neutral.
- **coverage**: share of scored key money (`in_total` amounts) with at least one matched draft line; also by key
  line count.
- **qty_right**: of matched units, share whose summed draft qty is within 10% of the key qty (`qty_tol`), by money
  and by count of units. `no_qty` units and units with no key qty are skipped (counted).
- **qty_close**: graded qty. Per unit, credit 1 when within `qty_tol`, falling in a straight line to 0 at 50%
  error, 0 beyond (a draft qty of 0 or double is 0). By money and by count, over the same units as qty_right. So
  "found it, qty 30% off" gets half credit; "found it, qty way off" gets coverage credit only.
- **Money is off by default.** money_right, prelims and totals compare our prices with the firm's; consent for
  that is not confirmed ([system map](system-map.md) D3). `money=True` (`--money`) turns them on. Coverage and
  qty scores only use the key's money as weights.
- **money_right** (`--money`): 1 - sum |draft amount - key amount| / sum key amount over matched units with money.
  The draft and key totals are shown side by side, not scored.
- **prelims** (`--money`): 1 - |draft running total - key running total (fit a, in_total)| / key running total.
- **extras**: drawn draft lines matching no key line: count and share of drawn draft money. Reported, not scored.

Scores are not rounded (the report rounds), so calibration can check them exactly.

`python3 golden/judge.py KEY.json DRAFT.json [--json] [--money]` prints a short report, or the scores as JSON.

Why our own matcher, not builders-takeoff's `evals.match`: that one pairs lines one to one (we need many draft lines
to one key line), needs sections to agree (a draft's sections need not be the firm's), ignores type codes and
storeys, and pulls in `takeoff.review` and a clone of builders-takeoff, so tests would need the network.

## Calibration: judge the judge (W1.18 step 3b)

Before we trust a score on our drafts, we prove the scores move exactly as they should. Take a perfect draft (the
key's own fit a lines), damage it by a known amount, and check the judge's scores against the scores worked out
from what the damage did.

```mermaid
flowchart LR
    key[("answer key")] --> perfect["perfect draft<br/>key's own fit a lines"]
    perfect --> dmg["damage recipe + level<br/>(fixed seed)"]
    dmg --> draft[("damaged draft")]
    dmg --> hits["record: which key line<br/>each draft line should hit"]
    draft --> judge["judge"]
    hits --> exp["expected scores<br/>(plain sums, golden.md rules)"]
    judge --> cmp{"equal to 1e-9?<br/>within 5 points of target?"}
    exp --> cmp
```

| Case | Target |
|---|---|
| perfect | coverage, qty_right, qty_close 100 |
| drop lines (by money share, greedy, largest first) | coverage 100 / 75 / 50 / 25 / 0 |
| qty +50% on a share of units | qty_right and qty_close 100 / 75 / 50 / 25 / 0 |
| qty off on all lines: +5%, +20%, +30%, -30%, +50%, +100%, to 0 | qty_right 100, 0, 0, 0, 0, 0, 0; qty_close 100, 75, 50, 50, 0, 0, 0 |
| wrong storey on 50% / 100% of the lines it can hit | none (expected only) |
| wrong type code on 50% / 100% of the lines it can hit | none |
| unit m2 -> m on 50% / 100% of the lines it can hit | none |
| 5 extras added | all 100 (extras must not lower a score) |
| copies of the key's b/c/d lines added | all 100 (neutral) |
| every quantity wrong | qty_right and qty_close 0, coverage 100 |
| draft lines shuffled | all 100 |
| every line split in two / in ten (pieces add up) | all 100 |
| words reordered, upper case | all 100 |
| storey left out where only its own key line fits | all 100 |
| storeys merged into one whole-building line per type (same code and unit family, 2+ storeys, qty summed) | all 100 |

- **Expected** comes from the recipe's record, not the level asked for: a level a key cannot reach exactly (few
  big lines) still gets exact expected scores; the target check (5 points) shows how near the recipe got.
- **Lines it can hit**: storey, type code and unit damage is only put on lines that then match no key line at
  all (by the rule in Matching). A line whose key has no storey, a `no_type` line, or an m2 line next to an m line
  with the same type code is left alone, so the expected result stays exact. The merge recipe only joins a type
  when every key line with that code and unit family is a fit a line with a storey, on 2+ storeys.
- **Exact checks.** The judge is plain code and the seeds are fixed, so the same key gives the same table every
  time. Only the drafts our tool makes are not deterministic; the judge is not.
- **Found on the first run (job 2's key):** the matcher ranked nearer qty before description, so a draft line with
  a 20% qty error moved to a neighbouring key line (same type code and storey, or the same words but "2 face" vs
  "3 face"), and coverage fell when only qty was wrong. Fixed: description (numbers kept) now ranks before qty.
- Real keys' tables are private: `private/jobs/JOB/calibration.md` (synced to S3).

## Adversarial cases (W1.18 step 3c)

Our drafts will not copy the firm's wording or line split. `tests/test_golden_adversarial.py` tries to break the
judge with made-up keys and drafts; every expected score is worked out by hand. A case that waits on a matching or
scoring rule is xfail with its parking-lot proposal.

| Family | Status |
|---|---|
| Split one key line (halves, by room in other words, by storey under a no-storey key, ten pieces) | pass |
| Merge two storeys into one no-storey draft line; no-storey lines all landed on one storeyed key line | fixed (no storey = whole building; P21 accepted 13 Dec 2026): merge, two halves, 30% off, one-storey work, look-alikes kept out (other code, other unit, "3 face"), storey + whole line summed, shuffle |
| Word order, case, plurals; "2 face" vs "3 face" with digits | pass |
| Other words: long spec text; "two face" vs "2 face" | fixed (containment, number words; P22 accepted 13 Dec 2026) |
| Other words: synonyms, trade abbreviations ("drylined stud wall", "MF clg") | P22, word list deferred to the first real draft |
| Storey case and spaces; draft or key storey left out | pass |
| Storey written another way: GF, Ground floor, 00, Level 0 | fixed where the key carries storey ids (P20, 13 Dec 2026); a key with no ids keeps the text compare |
| Storey with no takeoff id: mezzanine, B1, 5th floor | P28 (enum gap), xfail |
| Units not in the key list (m², M2, No, lm, Item): refused plainly | pass, by design (P24, Florin 13 Dec 2026: strict at both ends; the draft writer maps house units to these with a fixed table and refuses an unknown one) |
| Lump-sum family (item, sum, none); same code in m2 and m | pass |
| Type code written another way (WT01, wt_01, WT-1, WT 01) | fixed (codes compared without case, punctuation, spaces, leading zeros; P23, 13 Dec 2026) |
| Type code in our own scheme (P1), or another code with the same words | stays strict: no match (by design) |
| Bad numbers: "1,234.5", "", text refused; NaN and Infinity crashed the judge | bug fixed (`golden/key.py:money`) |
| Very large amount (1e30) crashed the report rounding | bug fixed (`golden/judge.py:_num`) |
| A non-object in `lines` crashed check_draft | bug fixed (`golden/judge.py:check_draft`) |
| Qty forms: 0, negative, null, int, float, "1.2e2", 30% under | pass |
| Empty draft; only extras and prelims; draft amounts all null | pass |
| Twin key lines: score changed when the draft was shuffled | bug fixed (`golden/judge.py:_content`, content order) |
| Credit line (negative amount): coverage 2.0 | proposal P25 |
| Credit line (negative qty): calibration expected qty wrong | recipe bug fixed (`golden/calibrate.py:expected`, abs) |
| Combo: drop 25% + qty +30% on 25% + 3 extras, unequal money | pass |
| Properties on 60 seeded messy drafts: 0..1, shuffle, extras, close >= right; perfect in any order | pass |

`python3 golden/calibrate.py KEY.json [--out FILE] [--seed N]` runs the ladder and prints the table (case,
target, expected, got, pass); exit 1 if a case fails.

## Where in the code

`golden/key.py:check`, `golden/key.py:reconcile`, `golden/key.py:publish`, `golden/quote_rows.py:rows`,
`golden/quote_rows.py:header`, `golden/judge.py:check_draft`, `golden/judge.py:match`, `golden/judge.py:judge`,
`golden/judge.py:close_credit`, `golden/judge.py:report`, `golden/judge.py:_content`,
`golden/judge.py:whole_building`, `golden/judge.py:_join`, `golden/storeys.py:storey_id`,
`golden/storeys.py:map_key`, `golden/storeys.py:key_storey`, `golden/storeys.py:draft_storey`,
`golden/calibrate.py:perfect`, `golden/calibrate.py:as_draft`,
`golden/calibrate.py:damage`, `golden/calibrate.py:could_match`, `golden/calibrate.py:units`,
`golden/calibrate.py:expected`, `golden/calibrate.py:_merged`, `golden/calibrate.py:run_case`, `golden/calibrate.py:ladder`,
`golden/calibrate.py:table`, `tools/jobsync.py:hook` (the `EVAL_RUN` guard). Tests: `tests/test_golden_key.py`,
`tests/test_golden_judge.py`, `tests/test_golden_calibrate.py`, `tests/test_golden_adversarial.py`, `tests/test_golden_quote_rows.py`,
`tests/test_golden_storeys.py`,
`tests/test_jobsync.py`.
