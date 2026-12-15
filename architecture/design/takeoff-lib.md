# builders-takeoff as a read-only library (W1.15)

We reuse a few plain-code parts of the sibling repo builders-takeoff instead of writing them again. Decision:
[ADR 0005](../../decisions/0005-takeoff-pinned-read-only.md).

```mermaid
flowchart LR
    tk[("builders-takeoff<br/>tag takeoff-house-api-v1.0.0<br/>= PIN")] -->|"git archive PIN<br/>extract/ evals/ takeoff/"| snap[".deps/builders-takeoff-PIN/<br/>read-only snapshot, git-ignored"]
    snap -->|"use('extract.vectors') ...<br/>allowed modules only"| ours["our code (tools/, research scripts)"]
```

- Pinned at one commit (`PIN` in `tools/takeoff_lib.py`): `4f1f2e7`, the commit builders-takeoff's tag
  `takeoff-house-api-v1.0.0` names (13 Dec 2026; their ADR 0062). `TAG` names it; `tests/test_takeoff_lib.py`
  checks the tag still names `PIN` (read-only: the local clone's tag, else `git ls-remote`). Was main `c462c2c`
  (and `fc561eb` before it). Nothing is written to that repo.
- The snapshot is made from a local clone (`../builders-takeoff` or `../builders_takeoff`), else cloned. A session
  without access to the repo gets a plain error: attach builders-takeoff, then run again.
- Only these modules may be used (`ALLOWED`); each is plain code, no model:

| Module | Use here |
|---|---|
| `extract.vectors` | measure a PDF's own CAD lines by layer, to scale |
| `extract.outline` | a storey's outer wall girth and footprint from the plan's wall lines |
| `evals.pdftext` | text of a PDF page, standard library only (title blocks: number, revision, date) |
| `evals.match` | pair lines by unit, section and description keys |
| `takeoff.quantities` | builders-takeoff's public house API (tag `takeoff-house-api-v1.0.0`): the checked key set + house pair, entries, storeys, rows. Used only by the [house client](house-client.md) |

- In the snapshot but not used yet: the room finder (`extract/rooms.py`) and money weighting
  (`evals/money_right.py`).
- `takeoff.quantities` is public (pinned by their `tests/test_public_api.py`); the other four are internal to
  builders-takeoff and can change, so moving the pin means running our tests again. `extract.query` (internal) is
  no longer allowed: the house API holds the same `query`.
- `takeoff.quantities` needs nothing outside `takeoff/` at import. Its default dictionary
  (`plugin/.../dictionary.v2.json`, for `measured_at`) is optional and not in the snapshot (`FOLDERS`); without it
  `measured_at` comes from the house result or the quantities.

## Where in the code

`tools/takeoff_lib.py:ensure`, `tools/takeoff_lib.py:use`. Tests: `tests/test_takeoff_lib.py`.

## Since ADR 0006: the house API comes from uv

`takeoff.quantities` (the public house API) is installed by uv from tag `takeoff-house-api-v1.0.0`
(`pyproject.toml`, commit pinned in `uv.lock`), not from this snapshot. The snapshot keeps only `extract/` and
`evals/` for research tools and pin tests, at the same commit; `tests/test_takeoff_lib.py` checks the two agree.

