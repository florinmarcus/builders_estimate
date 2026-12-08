# Evals

Labelled cases that score the estimating code: before and after any rule change, keep a change only if it is no
worse. Mock jobs only so far: `mock.v1.json` (W2.4), one per case A, B, C, all made up; `mock.v2.json` (W2.10),
three more case B bills for a blind mapping test; `mock.v3.json` (W2.13), two case C schedules for a blind reading
test. The harness that checks and scores them is built (W2.3):
`python3 -m builders_estimate.schema FILE.json` and `python3 -m builders_estimate.score OURS.json SENT.json`
([evals design](../architecture/design/evals.md#harness)).

```mermaid
flowchart LR
    case["made-up or public case<br/>(drawing quantities, rates)"] --> lab["labels.vN.json<br/>(tune on these)"]
    case --> hold["holdout.vN.json<br/>(never tune on these)"]
    lab --> man["MANIFEST.json<br/>sha256 of each file"]
    hold --> man
    man --> run["eval run: score before and after a change"]
```

## Rules

- **Mock or public data only.** This is a public repo (AGENTS.md rules 1 and 2). Real firm jobs, prices, drawings
  and tender documents stay outside git, on the firm's own plan. A public case names its source and the date seen.
- **Versioned files.** One file per set and version: `name.vN.json` (for example `labels.v1.json`,
  `holdout.v1.json`). Never edit a file once added: a change is a new version file.
- **MANIFEST.json** lists every eval file with its sha256. Add the line in the same commit as the file.
  `tests/test_evals_manifest.py` fails when a file is missing, changed or not listed.
- **Holdout is never tuned on.** Look at holdout scores only to decide whether to keep a change, never to make one.
- **Runs** of `python3 -m builders_estimate.run` go to `runs/` at the repo root, git-ignored: their estimates hold
  £ ([runner](../architecture/design/evals.md#runner), W2.12).
- **Results** go to `results/`. `results/doccheck.jsonl` is the advisory doc check's local log (tools/doccheck.py);
  it is git-ignored.

| File | What | Source |
|---|---|---|
| `rates.mock.v1.json` | made-up rate library: resources and systems (build-ups) for the mock jobs, incl. EST-PAR92D, EST-BLKHD, EST-CEIGR, EST-MKGD; input to `python3 -m builders_estimate.engine` ([engine](../architecture/design/engine.md)) | made up (W2.6); the first five systems copy `trial/estimate_model.py` |
| `mappings/J-002.mock.v1.json` | `mapping.v1` for mock J-002 (case B): each bill item to a system of `rates.mock.v1.json`, or unmapped with a question; input to `python3 -m builders_estimate.bill` ([priced bill](../architecture/design/priced-bill.md)) | written by Claude following `src/builders_estimate/prompts/map_bill.v1.md` (W2.7), on mock data; not blind (P41) |
| `mappings/J-005.blind.v1.json`, `J-006.blind.v1.json`, `J-007.blind.v1.json` | `mapping.v1` for the mock.v2 bills, made blind | written by a fresh headless Claude Code session following `map_bill.v1`, that read only the prompt, the library and the bills with no answer in them (W2.10, [blind test](../architecture/design/priced-bill.md#blind-test)) |
| `answers/case-b-key.v1.json` | the setter's answer key for mock.v2: each bill item's intended system or "unmapped", other answers taken as right, why it is a trap; scored by `src/builders_estimate/evals.py:compare_to_key` | made up by the setter before the blind run (W2.10); never shown to the reader |
| `mock.v3.json` | 2 new made-up case C jobs only, J-008 and J-009: each holds the schedule as the main contractor sent it (`schedule.v1`: numbered clauses of prose; no items, no mapping), plus a made-up "sent" estimate with lines by clause ref | made up (W2.13); the sent estimator measured the "to measure" items and priced the provisional sum and dayworks by hand |
| `prelims.mock.v3.json` | `prelims.mock.v2.json` jobs unchanged, plus J-008 and J-009 | made up (W2.13) |
| `answers/case-c-key.v1.json` | the setter's answer key for mock.v3: each item's status, system, qty and unit, other answers taken as right, why it is a trap; scored by `src/builders_estimate/schedule.py:compare_to_key` | made up by the setter before the blind run (W2.13); never shown to the reader |
| `scopes/J-008.blind.v1.json`, `J-009.blind.v1.json` | `scope.v1` for the mock.v3 schedules, made blind; input to `python3 -m builders_estimate.schedule` and the runner ([schedule](../architecture/design/schedule.md)) | written by a fresh headless Claude Code session following `src/builders_estimate/prompts/read_schedule.v1.md`, that read only the prompt, the library and the schedules (W2.13, [blind test](../architecture/design/schedule.md#blind-test)) |
| `prelims.mock.v1.json` | made-up prelims lump sums per mock job | made up (W2.6); J-002 copies the trial model |
| `prelims.mock.v2.json` | `prelims.mock.v1.json` jobs unchanged, plus J-005 to J-007 | made up (W2.10) |
| `mock.v2.json` | 3 new made-up case B jobs only, J-005 to J-007: each request is the bill as sent (empty mapping and unpriced), plus a made-up "sent" estimate. Only new jobs, because v1 stays the record of J-002 to J-004, and a v2 bill must hold no answer | made up (W2.10); some sent lines priced by hand (no system), as an estimator would |
| `jobs.vN.json` | none yet. The manifest of real past jobs, written only by `python3 -m builders_estimate.intake` (W2.11, [intake](../architecture/design/intake.md)): made-up IDs J-101 up, case, months, split, burnt, sha256 + kind + bytes per file; no names, no file names, no money. The packs stay in the private store | real jobs, once they come (W2.5) |
| `mock.v1.json` | 3 made-up jobs in full: J-002 (case B), J-003 (A), J-004 (C); request, made-up "sent" estimate, matching table; check with `python3 -m builders_estimate.evals` | made up (W2.4); rates, systems and totals are invented, not any firm's prices |
| `recorded/erpnext.mock.v1.json` | the W2.8 direction 2 output: the three draft ERPNext quotations for J-002 to J-004 as read back by REST, trimmed to the fields `erpnext_read.py` uses, plus the reader settings (prefix `W28-`, prelims item); input to `python3 -m builders_estimate.run` for option d2 | copied from the live run's `trial/out/w28/` (W2.12); mock company, mock customer, `example.com` user, mock rates only |
| `recorded/erpnext.mock.v2.json` | v1's three read-backs unchanged, plus the five W2.22 blind draft quotations for J-005 to J-009 (`"blind"` list): a fresh reader chose the ERPNext items and quantities through `trial/erpnext_tool.py`; items it did not quote are `Not priced:` paragraphs in each quotation's terms. Same reader settings; the runner reads the highest version | written by `python3 trial/erpnext_tool.py record` from the live trial site (W2.22, [blind run](../architecture/design/direction2.md#blind-run)); mock company, mock customer, `example.com` user, mock rates only |
