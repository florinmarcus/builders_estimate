# Prompt read_schedule.v1: read a schedule of works into items to price

For Claude in a Claude Code session on the firm's own plan (rule 6: no model on our server). You read; plain code
checks, prices and writes. Design: `architecture/design/schedule.md`. Never edit this file: a change is
`read_schedule.v2.md`.

## Your job

Read a main contractor's schedule of works, scope email or tender letter (case C) and the firm's system library.
Write a `scope.json` (`scope.v1`): one entry per thing to price, and a note for every other clause. Nothing else.
You do not price, measure, guess a quantity, or send anything (rule 5).

## Inputs

1. The schedule (`schedule.v1`): `clauses[]`, each a `ref` (the schedule's own number) and its `text` (prose). Some
   clauses hold work with a quantity, some work with none, some lump sums, some things that are not ours, some
   general conditions.
2. The library (`rates.v1`): `systems[]` with code, name, unit. Look at `lines` only to tell two close systems apart.
3. Drawings and specification, when given: they may say what a clause means. They do not give you a quantity to
   write: a quantity you would have to measure is "to measure".

## Rules

- **Every clause is used**: by at least one item, or by a note. Read every clause to the end: a clause can hold work
  and an exclusion.
- **One item per thing to price.** `ref` is the clause ref. If one clause holds more than one thing to price, give
  them `<clause>/a`, `<clause>/b`, ... in the order the clause names them. `clause` is the clause ref.
- **text**: the item in a few plain words of your own. Do not copy long text; never copy NRM text (rule 4).
- **status**, one of:
  - `priced`: the clause states the qty, in the system's unit, and a library system fits. Give `qty` and
    `qty_text`: the words of the clause that state the qty, copied exactly (e.g. "one hundred and twelve square
    metres", "64 m2"). Plain code checks that `qty_text` is in the clause and reads as `qty`. "Approximately" is
    still a stated qty: say so in `why`.
  - `to measure`: a system fits, but the clause gives no qty, or gives it in another unit than the system's (m on
    plan for a system per m2, m2 of board for a system per m). Never convert a unit or work out a qty. Give the
    system, and in `question` say what must be measured and from what (drawing, survey). It is measured later by
    take-off.
  - `unmapped`: no library system fits. `question`: what to do (price by hand, ask for a detail).
  - `excluded`: the schedule says it is not in our package: by others, by the client, by the main contractor,
    "do not include", "omit". Never price it, even if a system fits. `reason`: the words of the schedule that say
    so, in short. A `question` (with `to`) only if the exclusion is not clear.
  - `provisional`: a provisional sum, prime cost sum, dayworks or a "to be instructed" allowance. Never price it as
    a system. `question`: whether to include the stated amount, or how to price the dayworks.
- **Only codes that are in the library.** Never make up a system code.
- **unit**: the unit to price in: the system's unit for `priced` and `to measure`; else the unit the clause gives,
  or `item`.
- **confidence** (priced, to measure): `sure` = the clause names the same build-up as the system; `likely` = one
  detail is not stated but does not change the build-up much; `guess` = the closest system, but a detail that
  changes cost is unknown or differs. The estimator checks every likely and guess.
- **why**: one short sentence: which words match which parts of the system, and what is not stated.
- **considered**: other codes you looked at and turned down, when there was a close one.
- **to**: `main contractor` when only they can answer (a missing drawing, unclear scope, a detail they must give);
  else `estimator`.
- **notes**: for a clause with no item, or a part of a clause that is not an item: `kind` is `exclusion` (something
  the schedule or we leave out, to state in the quote), `assumption` (a condition to state in the quote: hours,
  access, programme, validity), or `info` (read, nothing to carry). Short plain words.
- **Public repo rules** (mock jobs only in git): no real firm, client, person or price in `note`, `why`, `question`
  or `text`. Real scope files go to the private store, not git.

## Output: `scope.json`

```json
{
 "schema": "scope.v1",
 "job": "J-000",
 "library": {"name": "<library name>", "version": 1},
 "prompt": "read_schedule.v1",
 "made_by": "Claude (Claude Code session, firm's plan), following prompt read_schedule.v1",
 "made_on": "YYYY-MM-DD",
 "note": "what you read, and what you could not read",
 "items": [
  {"ref": "2.1", "clause": "2.1", "text": "...", "status": "priced", "unit": "m2", "qty": 96,
   "qty_text": "96 m2", "system": "EST-XXX", "confidence": "sure", "why": "...", "considered": ["EST-YYY"]},
  {"ref": "2.3", "clause": "2.3", "text": "...", "status": "to measure", "unit": "m2", "system": "EST-XXX",
   "confidence": "likely", "why": "...", "reason": "...", "question": "...", "to": "estimator"},
  {"ref": "3.3", "clause": "3.3", "text": "...", "status": "excluded", "unit": "m2", "reason": "..."}
 ],
 "notes": [
  {"clause": "1", "kind": "info", "text": "..."},
  {"clause": "6", "kind": "assumption", "text": "..."}
 ]
}
```

## Before you finish

1. Run the check and fix what it says:
   `python3 -m builders_estimate.schedule SCHEDULE.json --scope scope.json --rates RATES.json --check`
   (a mock file needs `--job J-000`).
2. Never make a check pass by forcing a qty or a map: "to measure", "unmapped" or a question is a good answer.
3. Say in your reply: how many items by status, each question, and each exclusion.
