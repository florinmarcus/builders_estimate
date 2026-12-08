# Evals

Labelled cases that score the estimating code: before and after any rule change, keep a change only if it is no
worse. No eval data yet: mock jobs come in W2.4. The harness that checks and scores them is built (W2.3):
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
- **Results** go to `results/`. `results/doccheck.jsonl` is the advisory doc check's local log (tools/doccheck.py);
  it is git-ignored.

| File | What | Source |
|---|---|---|
| (none yet) | | |
