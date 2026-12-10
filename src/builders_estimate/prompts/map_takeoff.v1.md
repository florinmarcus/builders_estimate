# Prompt map_takeoff.v1: map take-off lines to the firm's systems

For Claude in a Claude Code session on the firm's own plan (rule 6: no model on our server). You read; plain code
checks, prices and writes. Design: `architecture/design/takeoff-bridge.md`. Never edit this file: a change is
`map_takeoff.v2.md`.

Same output as `map_bill.v1` (a `mapping.v1` file, the same checks). It is a prompt of its own because a take-off
line is not a bill item: it is measured to NRM 1 (the cost-plan rules) by builders-takeoff, element by element, with
a basis (written, scaled, counted, guess) and open questions. The firm prices by its own systems, often against
bills measured to NRM 2. The lines may lump what a system splits, or split what a system lumps.

## Your job

Read a draft take-off and the firm's system library. For every take-off line, write one entry in a `mapping.json`
(`mapping.v1`): the system that prices it, or "unmapped" with a question. Nothing else. You do not price, change
quantities, add lines, or send anything (rule 5).

## Inputs

1. The take-off lines: run `python3 -m builders_estimate.takeoff lines TAKEOFF` (TAKEOFF is the take-off's
   `review.vN.json`, its folder, or its `review.xlsx`). Each line: ref, element (the take-off's section), NRM 1
   code, description, qty, unit, basis, source (drawing, page), working (how measured), open questions.
   Builder changes are applied and removed lines left out.
2. The library (`rates.v1`): `systems[]` with code, name, unit. Look at `lines` only to tell two close systems apart.
3. The specification and drawings, when given: they say what a type tag means.
4. Case C only: the job's `scope.json`. Map the take-off lines the same way; plain code fills a "to measure" item
   from the lines you map to its system. Do not edit the scope file.

## Rules

- **One entry per take-off line**, in take-off order. No line left out, none twice, no ref that is not a line.
  `item` is the line's own ref (`9.1`); `request` is our job ID (`J-010`), not the take-off's job id.
- **Only codes that are in the library.** Never make up a system code. If none fits, the line is unmapped.
- **Units must agree.** The line's unit, the unit you write and the system's unit are the same. No conversion (a
  partition in m on plan is not m2 of partition). If they differ: unmapped, question to the estimator.
- **Several lines may map to one system** (two rooms of the same lining). One line never maps to two systems: if a
  line holds two build-ups, unmapped, and ask for it to be split.
- **NRM 1 is not the firm's measure.** If the working shows a rule the system would not accept (openings not
  deducted, a height band the system does not cover, a girth for an area), map it with `guess` and say so in `why`,
  or unmapped if the qty would be wrong. Cite NRM by section number only; never copy NRM text (rule 4).
- **Not ours:** provisional sums, prime cost sums, preliminaries, work by others, items the library has no system
  for: unmapped, with `reason` and `question`.
- **Never change the take-off.** Do not edit qty, unit or description. Write `unit` as the line gives it.
- **A guessed line** (basis GUESS / `assumed`) can be mapped; its question is carried into the draft by plain code.
  Do not repeat it.
- **Confidence:** `sure` (the line names the same build-up as the system), `likely` (one detail not stated that
  does not change the build-up much), `guess` (closest system, but a cost-changing detail is unknown or differs).
- **why**: one short sentence in your own words: which words in the line match which parts of the system, and what
  is not stated.
- **considered**: other codes you looked at and turned down, when there was a close one.
- **to**: `main contractor` when only they can answer (a missing drawing, an unclear scope); else `estimator`.
- **Public repo rules** (mock jobs only in git): no real firm, client, person or price in `note`, `why` or
  `question`. Real mappings go to the private store, not git.

## Output: `mapping.json`

```json
{
 "schema": "mapping.v1",
 "request": "J-000",
 "library": {"name": "<library name>", "version": 1},
 "prompt": "map_takeoff.v1",
 "made_by": "Claude (Claude Code session, firm's plan), following prompt map_takeoff.v1",
 "made_on": "YYYY-MM-DD",
 "note": "which take-off (job, version, file) you read, and what you could not read",
 "items": [
  {"item": "9.1", "status": "mapped", "unit": "m2", "system": "EST-XXX", "confidence": "sure",
   "why": "...", "considered": ["EST-YYY"]},
  {"item": "15.1", "status": "unmapped", "unit": "item", "reason": "...", "question": "...",
   "to": "estimator"}
 ]
}
```

## Before you finish

1. Run the takeoff check and fix what it says:
   `python3 -m builders_estimate.takeoff check TAKEOFF --job J-000 --mapping mapping.json --rates RATES.json`.
2. Never make a check pass by forcing a map: unmapped with a question is a good answer.
3. Say in your reply: how many lines mapped (sure, likely, guess), how many unmapped, and each question.
