# builders-takeoff as a read-only library (W1.15)

We reuse a few plain-code parts of the sibling repo builders-takeoff instead of writing them again. Decision:
[ADR 0005](../../decisions/0005-takeoff-pinned-read-only.md).

```mermaid
flowchart LR
    tk[("builders-takeoff<br/>main @ PIN<br/>(later: release tag)")] -->|"git archive PIN<br/>extract/ evals/ takeoff/"| snap[".deps/builders-takeoff-PIN/<br/>read-only snapshot, git-ignored"]
    snap -->|"use('extract.vectors') ...<br/>allowed modules only"| ours["our code (tools/, research scripts)"]
```

- Pinned at one commit (`PIN` in `tools/takeoff_lib.py`): builders-takeoff main `c462c2c`, 13 Dec 2026 (the
  house v8 merge; was `fc561eb`, 11 Dec). Nothing is written to that repo.
- The snapshot is made from a local clone (`../builders-takeoff` or `../builders_takeoff`), else cloned. A session
  without access to the repo gets a plain error: attach builders-takeoff, then run again.
- Only these modules may be used (`ALLOWED`); each is plain code, no model:

| Module | Use here |
|---|---|
| `extract.vectors` | measure a PDF's own CAD lines by layer, to scale |
| `extract.outline` | a storey's outer wall girth and footprint from the plan's wall lines |
| `evals.pdftext` | text of a PDF page, standard library only (title blocks: number, revision, date) |
| `evals.match` | pair lines by unit, section and description keys |
| `extract.query` | a house item's total at building, storey, room or layer, with sources and questions (house v8) |

- On main since 13 Dec but not used yet: the room finder (`extract/rooms.py`) and money weighting
  (`evals/money_right.py`). When builders-takeoff cuts a release tag, move `PIN` to it (P18).
- `extract.query` is internal. builders-takeoff accepted (13 Dec) a public house API in `takeoff/`: one loader for
  the frozen key set and house (hash-checked), `list_entries()`, `storeys()`, `rows(node, type_code, storey,
  building, kind)` with every number evaluated and its sources, storeys checked to add up to the building, version
  `house-results.v1`, and release tags `api-vX.Y.Z`. A line with no storey means the whole building (their ADR
  0059). When they give us the tag, we pin to it and drop `extract.query` (P18).
- These are builders-takeoff's internal modules, not its public API (`takeoff/api.py`), so they can change. The pin
  is what keeps us safe; moving the pin means running our tests again.

## Where in the code

`tools/takeoff_lib.py:ensure`, `tools/takeoff_lib.py:use`. Tests: `tests/test_takeoff_lib.py`.
