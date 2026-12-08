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
    sch[("schedule<br/>clauses of prose<br/>(input, never edited)")] --> rd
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

1. The schedule comes in as `schedule.v1`: the main contractor's own numbered clauses, each with its own words. For
   a real job a person or Claude copies the clauses from the PDF, email or letter as they are (no file reader yet,
   P53).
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
| J-008 dental practice | 10 | 10 | 0 | 0 / 0 | 8 of 8 | £18,344.62 | -45.1% | 4 / 4 / 0 | 51.9% |
| J-009 office level 4 | 10 | 10 | 0 | 0 / 0 | 8 of 8 | £10,891.18 | -25.3% | 6 / 2 / 0 | 32.1% |

Rate and qty delta (median) 0.0% on each job: every priced qty is the schedule's own. Made-up data on both sides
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
  clauses already split and typed as text (P53); the check failed first time on field rules, so the prompt's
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
```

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
- Request and pricing: `src/builders_estimate/schedule.py:to_request`,
  `src/builders_estimate/schedule.py:price_with_scope`, `src/builders_estimate/engine.py:price`.
- Lists and run: `src/builders_estimate/schedule.py:summary`, `src/builders_estimate/schedule.py:main`.
- Blind test: `src/builders_estimate/schedule.py:compare_to_key` (a scope file against the answer key),
  `src/builders_estimate/evals.py:check_schedule_job` (a mock job holding a schedule).
- Runner: `src/builders_estimate/run.py:run_d3` (a schedule job prices through its scope file in `evals/scopes/`).
- Tests: `tests/test_schedule.py`.

## Open points

P53 (no file reader: clauses are copied by hand), P56 and P57 (to measure items filled from a take-off:
[take-off bridge](takeoff-bridge.md)), P55 (blind test
small and one-model), P39 (unit conversion), P20 (no second checker), P42 (estimator's checks not recorded).
