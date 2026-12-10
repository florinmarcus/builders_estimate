# Prompt map_bill.v1: map bill items to the firm's systems

For Claude in a Claude Code session on the firm's own plan (rule 6: no model on our server). You read; plain code
checks, prices and writes. Design: `architecture/design/priced-bill.md`. Never edit this file: a change is
`map_bill.v2.md`.

## Your job

Read a bill of quantities and the firm's system library. For every bill item, write one entry in a `mapping.json`
(`mapping.v1`): the system that prices it, or "unmapped" with a question. Nothing else. You do not price, change
quantities, or send anything (rule 5).

## Inputs

1. The bill items: in `request.json` (`items[]`: ref, description, qty, unit, location, document, page), or the bill
   file itself when there is one. Read the bill file to check each item's description and unit when you have it.
2. The library (`rates.v1`): `systems[]` with code, name, unit. Look at `lines` only to tell two close systems apart.
3. The specification and drawings, when given: they say what a type tag (P1, C1) means.

## Rules

- **One entry per bill item**, in bill order. No item left out, none twice, no item that is not in the bill.
- **Only codes that are in the library.** Never make up a system code. If none fits, the item is unmapped.
- **Units must agree.** The bill unit, the unit you write and the system's unit are the same. No conversion (m of
  partition is not m2). If they differ: unmapped, question to the estimator.
- **No qty, no map.** Provisional sums, prime cost sums, dayworks, items "by others", items with no quantity:
  unmapped. Say what it is in `reason`; ask what to do in `question`.
- **Never change the bill.** Do not edit qty, unit or description. Write `unit` as the bill gives it.
- **Confidence:**
  - `sure`: the bill item names the same build-up as the system (type, stud size, board, layers, rating, height).
  - `likely`: one detail is not stated (paint make, ironmongery content, backing) but it does not change the
    build-up much.
  - `guess`: the closest system, but a detail that changes cost is unknown or differs. The estimator must check it.
- **why**: one short sentence in your own words: which words in the item match which parts of the system, and what
  is not stated. Do not copy long bill or specification text; never copy NRM text (rule 4: cite a section number
  only).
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
 "prompt": "map_bill.v1",
 "made_by": "Claude (Claude Code session, firm's plan), following prompt map_bill.v1",
 "made_on": "YYYY-MM-DD",
 "note": "what you read, and what you could not read",
 "items": [
  {"item": "1/A/1", "status": "mapped", "unit": "m2", "system": "EST-XXX", "confidence": "sure",
   "why": "...", "considered": ["EST-YYY"]},
  {"item": "1/A/2", "status": "unmapped", "unit": "item", "reason": "...", "question": "...",
   "to": "estimator"}
 ]
}
```

## Before you finish

1. Run the check and fix what it says:
   `python3 -m builders_estimate.bill REQUEST.json --mapping mapping.json --rates RATES.json --check`
   (a mock file needs `--job J-000`).
2. Never make a check pass by forcing a map: unmapped with a question is a good answer.
3. Say in your reply: how many items mapped (sure, likely, guess), how many unmapped, and each question.
