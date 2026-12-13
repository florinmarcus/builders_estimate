# Draft writer: house to draft estimate (W1.20)

Plain code turns a job's measured house into a draft estimate (`draft.v0`) for an estimator to check. The judge
scores it against the answer key. No model, no prices yet.

```mermaid
flowchart LR
    files[("keyset.json +<br/>house.json")] --> port["House port<br/>tools/house.py"]
    port --> w["draft writer<br/>estimate/draft.py<br/>write_draft"]
    w --> chk{"check_sums<br/>lines = house totals?"}
    chk -- no --> no["DraftError: refused"]
    chk -- yes --> draft[("draft.v0<br/>lines + questions")]
    draft --> judge["judge<br/>golden/judge.py"]
    key[("answer_key.v0")] --> judge
    judge --> s["coverage · qty_right"]
    model["trial/estimate_model.py<br/>build-ups (later)"] -.->|"rate, amount"| w
```

`python3 -m estimate.draft KEYSET HOUSE --job ID [--out FILE]` writes the draft as JSON (stdout without
`--out`). A refused house exits 1 with the reason.

## A line

| Field | From |
|---|---|
| `line_id` | `entry/building/storey/layer` (`all` for the whole building), like takeoff's `k:` ids |
| `section` | the node's group in words (`wall_finish` -> "Wall finish") |
| `storey` | the house storey id (takeoff's enum: lg, gf, ff, ...); `null` = the whole building. The judge meets it with the key's code-made `storey_id` (P20, [golden](golden.md)) |
| `type_code` | the entry's first code as printed; `null` when none. Several codes: the first here, all of them in `type_codes` and in the description ("type A/B") |
| `description` | node words, the layer when the entry has several (and the node does not say it), "type CODE", the storey (upper case); the building only when the job has more than one |
| `unit` | fixed table (below) |
| `qty` | sum of the line's rows, rounded to 2 places once, at the end; a string ("52.50") |
| `rate`, `amount` | `null`: money is off (pricing later, below) |
| `kind` | `measured` (prelims do not come from the house) |
| ours, the judge ignores them | `entry`, `node`, `building`, `layer`, `type_codes`, `rows` (house row ids), `flags` (`assumed`, `check`), `questions` (the row questions on its entry) |

Rows with kind `assumed` give a line flagged `assumed` in `flags`, not in the description: the flag must not change
how the judge matches words. `check` rows are flagged `check` the same way. The draft also holds `questions`: each
entry the house did not measure, and each question row, with their row ids. They give no line. An asked entry
with no quantity comes from the house API as one question row (value `None`) with its question texts.

**Units** (P24, strict at both ends): `m2`, `m`, `nr`, `item`, `sum`, `week`, `hr`, each to itself. Any other
house unit (`m3`, `kg`, `m²`) raises naming the entry. A new spelling gets a row here and a test, never a guess.

## Rules, mirrored from builders-takeoff stage 4

Their draft stage, `architecture/design/dictionary/stages/4-draft.md` in builders-takeoff (pinned `c462c2c`),
and `extract/keyed.py` there (`v13_lines`, `check_v13`). Rules mirrored, code not imported.

| Their rule | Ours | Test (`tests/test_estimate_draft.py`) |
|---|---|---|
| one line per measured entry and split, full key | one line per entry, building, storey, layer | `test_one_line_per_entry_per_storey`, `test_layers_split_into_lines` |
| split at the node's `line_at` | fixed at storey: rooms summed into their storey (we have no dictionary) | `test_rooms_summed_into_their_storey` |
| a whole-building line is never mixed with storey lines (their ADR 0059) | stays storey `null`; mixed: refused | `test_whole_building_row_stays_storey_none`, `test_whole_building_row_beside_storey_rows_refused` |
| line qty = sum of its house quantities; per node draft total = house total | `check_sums` per node, building and storey against `house.total`, before rounding | `test_sums_equal_house_totals`, `test_a_sum_that_disagrees_is_refused`, `test_rounded_only_at_the_end` |
| every measured quantity in exactly one line; never an entry twice | a row in two lines, or in none and not a question: refused | `test_a_row_in_two_lines_or_in_none_is_refused` |
| never let Claude write a number | no model at all: every number is code's | all |
| rule 4: a guess is marked as a guess | `assumed` rows: flag `assumed` | `test_assumed_rows_give_a_flagged_line` |
| unmeasured entry: a line with no quantity and its question | no line; listed under `questions` (a line with no qty would still count as found by the judge) | `test_questions_give_no_line` |
| type questions ride on the line | row questions in the line's `questions` | `test_row_questions_ride_on_the_line` |
| never put a line off a node | every line carries its entry's node | by construction |
| (ours) unknown unit refused (P24) | fixed table | `test_unknown_unit_refused_naming_the_entry` |
| (ours) row kind not measured / assumed / check / question | refused | `test_unknown_row_kind_refused` |
| (ours) same input, same bytes | sorted lines, `to_json` sorted keys | `test_deterministic`, `test_cli_writes_the_same_bytes` |
| (ours) passes the judge | `check_draft` empty; a key made from the same house scores 1.0 | `test_passes_check_draft`, `test_end_to_end_judge_scores_one`, `test_whole_building_row_against_storey_key_lines_p21` |

Not mirrored (P26): the total row `t:` on a split entry (the judge would add it to its parts and count twice);
`other` / provisional / option item lines (the port does not give those flags); the lost-group refusal
(`groups_missing`); the node's `line_at` from their dictionary; Claude's words and joins (`v13_words`,
`v13_join`); assumptions read from refs and basis text (we take the row's `kind`, their 13 Dec answer).

## Reuse

- **builders-takeoff** `extract/keyed.py`: rules mirrored, code not imported (it is internal, not in their public
  API, and needs their dictionary). We read the house only through the port.
- **House port** (`tools/house.py`): all input. `total` is the yardstick for `check_sums`.
- **Judge** (`golden/judge.py:check_draft`): the format check, used in tests.
- **`trial/estimate_model.py`**: not used yet. Pricing plugs in later: a map from type code (else node) to a
  `MeasuredItem` with the firm's build-up components; `build_up(item)["sell_rate"]` gives `rate`, and
  `amount = qty x rate` rounded to pence. Lines with no build-up keep `rate` null and get a question. The judge
  scores money only with `--money` (consent not confirmed).

## Where in the code

`estimate/draft.py:write_draft`, `estimate/draft.py:check_sums`, `estimate/draft.py:draft_unit`,
`estimate/draft.py:describe`, `estimate/draft.py:to_json`, `estimate/draft.py:main`. Tests:
`tests/test_estimate_draft.py`.
