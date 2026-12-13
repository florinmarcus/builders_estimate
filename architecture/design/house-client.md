# House client: our side of the house contract (W1.19)

Estimate code reads a job's measured house (from builders-takeoff) only through one port, `House`. Today an
interim adapter reads the files; when builders-takeoff releases its public house API (tag `api-v1.x`), one switch
moves us to it. Builds on the [takeoff library](takeoff-lib.md) (W1.15, ADR 0005, P18).

```mermaid
flowchart LR
    est["estimate code"] --> port["House port<br/>tools/house.py<br/>load · list_entries · storeys · rows · total"]
    port -->|"ADAPTER = 'files' (today)"| files["FilesHouse<br/>keyset.json + house.json<br/>+ extract.query (pinned c462c2c)"]
    port -.->|"ADAPTER = 'api' (when the tag lands)"| api["ApiHouse<br/>takeoff.api, tag api-v1.x<br/>(refuses now: not released)"]
    files --> chk{"check_pair<br/>hash · version · numbers ·<br/>storeys add up"}
    chk -- fail --> no["HouseError: pair refused"]
```

## The contract (builders-takeoff accepted it, 13 Dec 2026)

1. One loader for the frozen `keyset.json` + `house.json` pair, hash-checked, refusing a mismatch.
2. `list_entries()`: every listed entry with node, unit, outcome, measured_at, and the type code as printed on the
   drawings with sheet and revision.
3. `storeys()`: ids and names as used in quantities.
4. `rows(node, type_code, storey, building, kind, layer)`: all measured quantities, every number evaluated, with unit,
   building, storey, room, layer, sources and questions.
5. Per-storey values add up to the building total, checked by code; version `house-results.v1`, refused when unknown.
6. A line with no storey means the whole building (their ADR 0059).

Their answers to our follow-up (13 Dec 2026), all six accepted:
- `measured_at` on each entry in `list_entries()`, and written into `house.json` from now on.
- Type codes as printed, with `page` (their page id), `drawing_no` and `revision` from the title block; not read:
  `null` ("not read"), never the page id in their place.
- `storeys()` gives ids and names (`null` where not read).
- Whole building is `storey=None` in the API; the loader maps the files' `"all"`.
- A building total is stored in `house.json`; the API checks that storeys add up and raises on a mismatch.
- Values that are not numbers raise an error naming the entry, never a silent drop.
- `kind` is the row's outcome: `measured`, `assumed` (a flagged guess), `check` or `question`. Layer has its own
  filter, `layer=`.

Ours on top: `total(key, storey=None, building=None)`. `key` is a node, else a type code. `storey=None` is the
whole building: the sum over storeys plus any whole-building lines. Listed but not measured (a question): `None`.
Not listed: `HouseError`. Rows in more than one unit under one type code: `HouseError` (ask by node).

## What the interim adapter checks (`check_pair`)

| Check | Refused when |
|---|---|
| version | house `schema` is not `house-results.v1`, or key set `schema` is not `keyset.v2` |
| key set frozen | its `hashes.output` is not the hash of its content (same sum as `output_hash` in builders-takeoff's `extract.keyset`) |
| pair | the house's `keyset.output` is not the key set's hash |
| numbers | a quantity `value` is not a number, or its unit is not the entry's |
| adds up | an entry in a building has a whole-building line beside per-storey lines; two lines on one key (counted twice); a room with no storey; `extract.query`'s storeys or buildings do not add to its total, or its total is not our rows' sum |

## Names assumed until api-v1

Where their files or `extract.query` have a name, we use it (`node`, `unit`, `outcome`, `building`, `storey`,
`room`, `layer`, `value`, `basis`). These are ours until the API fixes them:

| Our name | Means | Files today |
|---|---|---|
| `Entry.id` | the key set entry id | `entries[].id` |
| `Entry.result` | `measured` / `question` from the house | `results[].outcome` (the key set's `outcome` stays `listed`) |
| `Entry.measured_at` | room / storey / building | read from the entry when present (theirs from now on); else inferred from the rows; `None` with no rows |
| `Entry.type_codes` | codes as printed on the drawings (a tuple) | `entries[].type.codes` |
| `Entry.page` | their page id the type was read from | `type.page`, else `locator.page` (`P001`) |
| `Entry.drawing_no`, `Entry.revision` | from the title block | `type.drawing_no`, `type.revision`; `None` = not read |
| `Entry.buildings` | buildings the entry is on | `entries[].buildings` |
| `Storey.id`, `Storey.name` | a storey | id from entries and quantities; name from `house.storeys[]` when present, else `None` |
| `Row.sources` | page refs and frame refs | `quantities[].refs` |
| `Row.questions` | question texts on the row's entry | key set `questions[]` + house `questions[]` by `entry` |
| `Row.type_codes` | the entry's type codes | from the entry |
| `Row.kind`, `rows(kind=...)` | the row's outcome: measured / assumed / check / question (their answer) | `quantities[].kind`, else `.outcome`, else `measured` |
| `rows(layer=...)` | the layer (`whole`, `board`, `tile`, `screed`) | `quantities[].layer` |
| storey `None` | the whole building | files say `"all"`; both read as `None` |

## How to switch when the tag lands

1. builders-takeoff tells us the tag (`api-v1.x`). Move `PIN` in `tools/takeoff_lib.py` to it; add `takeoff.api` to
   `ALLOWED` if needed (P18).
2. Fill `ApiHouse` in `tools/house.py`: each method calls `takeoff.api`, mapping its names to ours (table above).
3. Set `ADAPTER = "api"`. Run `python3 -m pytest -q tests/test_house_contract.py`: the same suite now runs on it
   (no longer skipped). Delete `test_released_adapter_says_not_released_yet`.
4. Drop `FilesHouse` and the `extract.query` use once the API passes the suite; update this page and the names table.

## Where in the code

`tools/house.py:open_house`, `tools/house.py:check_pair`, `tools/house.py:keyset_hash`,
`tools/house.py:FilesHouse`, `tools/house.py:ApiHouse`. Tests: `tests/test_house_contract.py`.
