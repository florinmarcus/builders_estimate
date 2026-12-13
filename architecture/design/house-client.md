# House client: our side of the house contract (W1.19)

Estimate code reads a job's measured house (from builders-takeoff) only through one port, `House`. The port
calls builders-takeoff's public house API, `takeoff.quantities`, released as tag `takeoff-house-api-v1.0.0`
(commit `4f1f2e7`, 13 Dec 2026; their ADR 0062). Builds on the [takeoff library](takeoff-lib.md) (W1.15, ADR 0005).

```mermaid
flowchart LR
    est["estimate code"] --> port["House port<br/>tools/house.py<br/>load · list_entries · storeys · rows · total"]
    port --> api["ApiHouse<br/>maps their names to ours"]
    api --> tq["takeoff.quantities<br/>tag takeoff-house-api-v1.0.0 (pinned)<br/>load · list_entries · storeys · rows"]
    tq --> chk{"their checks: schema · pair hash ·<br/>key set unedited · numbers ·<br/>storeys add up · whole building alone"}
    chk -- fail --> no["their HouseError → our HouseError<br/>same problems"]
    port --> tot["total(): ours, over the rows"]
```

Tag names: `takeoff-house-api-vX.Y.Z` (Florin, 13 Dec 2026). Their ADR 0062 still names the older form
`api-vX.Y.Z`; the old tag `api-v1.0.0` names the same commit. We pin and test the new name only.

## The contract (builders-takeoff accepted it, 13 Dec 2026)

1. One loader for the frozen `keyset.json` + `house.json` pair, hash-checked, refusing a mismatch.
2. `list_entries()`: every listed entry with node, unit, outcome, measured_at, and the type code as printed on the
   drawings with sheet and revision.
3. `storeys()`: ids and names as used in quantities.
4. `rows(node, type_code, storey, building, kind, layer)`: all measured quantities, every number evaluated, with unit,
   building, storey, room, layer, sources and questions.
5. Per-storey values add up to the building total, checked by code; version `house-results.v1`, refused when unknown.
6. A line with no storey means the whole building (their ADR 0059).

Their answers to our follow-up (13 Dec 2026), all six in `takeoff-house-api-v1.0.0`: `measured_at` per entry;
type codes with `page`, `drawing_no` and `revision` (`None` = not read, never the page id); storey names (`None` where not read);
whole building is `storey None`; storeys checked against a building total; a value that is not a number raises
naming the entry. `kind` is the row's outcome: `measured`, `assumed`, `check` or `question`; `layer=` filters.

Ours on top: `total(key, storey=None, building=None)`. `key` is a node, else a type code. `storey=None` is the
whole building: the sum over storeys plus any whole-building lines. Listed but not measured (a question): `None`.
Not listed: `HouseError`. Rows in more than one unit under one type code: `HouseError` (ask by node).

## How their API fills a field (takeoff-house-api-v1.0.0)

| Field | From |
|---|---|
| `measured_at` | the dictionary node (when `dictionary=` is given, or their repo's dictionary matches the key set's hash), else the house result, else read off the quantities (room / storey / building) |
| `drawing_no`, `revision` | the page's title block, only when `transcripts=` (the job's transcripts folder) is given; else `None` |
| a value | the quantity's `value`, else a plain sum in its `expr` (`+ - * /`, brackets); else refused |
| `kind` | `assumed` when the quantity cites one of the house's `assumptions`; else `check` when a code question (`by: code`) stands on its entry; else `measured`. An asked entry with no quantity gives one `question` row (value `None`) |
| question texts | beside the rows: the key set's and the house's `questions` on the rows' entries (house v8 copies a result's question there) |

`open_house(keyset, house, dictionary=None, transcripts=None)` passes the two optional inputs through.

## Names: theirs to ours

| Theirs (`takeoff.quantities`) | Ours |
|---|---|
| `HouseError(problems)` | `HouseError`, `problems` the same list (each prefixed with the house file) |
| `list_entries()[].id`, `node`, `unit`, `outcome`, `measured_at`, `buildings` | `Entry.id`, `node`, `unit`, `outcome`, `measured_at`, `buildings` (tuple) |
| `list_entries()[].result` (`measured`, `question`, `no_result`; `None` off the list) | `Entry.result`; `no_result` → `None` |
| `list_entries()[].type.codes`, `.page`, `.drawing_no`, `.revision` | `Entry.type_codes` (tuple), `page`, `drawing_no`, `revision` |
| `storeys()[].id`, `.name` | `Storey.id`, `Storey.name` (their `buildings` not kept) |
| `rows()["rows"][]`: `id`, `entry`, `node`, `type_codes`, `unit`, `value`, `building`, `room`, `layer`, `kind`, `basis` | `Row` fields of the same names; `value` a float, `None` on a question row |
| row `storey`: `None` = the whole building | `Row.storey`, the same |
| row `sources[].ref` | `Row.sources` (tuple of refs) |
| `rows()["questions"][].text` on the row's entry | `Row.questions` (tuple of texts) |
| `rows(kind=...)` unknown kind | `ValueError` (theirs, passed on) |
| `API_VERSION` | checked: `1.0.0`, else `HouseError` |

Not used: their `query()` (we sum rows in `total`), row `group`, `element`, `expr`, `assumptions`, `checks`, entry
`building_total`, `measured_at_from`, `title_block`.

## Where it differs from our first suite

- Words: refusals say "mismatched pair" and "schema", not "key set hash" and "version". Tests match their words.
- `value None` with a plain sum in `expr` is not refused: their rule works the sum out (agreed: "a value that is not
  a number raises"; a plain sum is a number). The test now sets an `expr` that is not a sum.
- A whole-building line beside storey lines is refused as "counted twice" or "do not agree", not "add up".
- Question rows: an asked entry gives a row with value `None`. `Row.value` may be `None` on kind `question`.
- Two quantities on one key (entry, building, storey, room, layer) are not refused. That was our interim check
  only, not in the agreed contract. Two quantities on one key are two measured pieces, on purpose (builders-takeoff, 13 Dec 2026): each has its own id `eN.qM`, stable for a given house file (the loader's hash pins it), not across rebuilds; sums add them; draft lines cite row ids (`rows`). `test_two_quantities_on_one_key_are_two_measured_pieces`. Their ADR 0062 is accepted with tags `takeoff-house-api-vX.Y.Z`.

## Where in the code

`tools/house.py:open_house`, `tools/house.py:ApiHouse`, `tools/house.py:HouseError`, `tools/house.py:_total`.
Tests: `tests/test_house_contract.py`.
