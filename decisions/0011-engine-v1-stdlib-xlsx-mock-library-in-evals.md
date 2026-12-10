# 0011: Engine v1: xlsx by the standard library; mock library and prelims as eval files; markups in rates

Status: Proposed (decided by Claude in W2.6, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0008](0008-rate-build-up-engine-in-our-own-code.md) (engine in our code) and
[0009](0009-draft-estimate-as-xlsx-with-a-json-twin.md) (xlsx with a JSON twin; "a library choice for W2.6").
Design: [engine](../architecture/design/engine.md).

## Context

- The project has no runtime dependencies. A plain xlsx needs a zip of a few XML files; we only write, never read.
- The mock jobs (`evals/mock.v1.json`) name systems with no build-up anywhere (P34). The engine needs a library to
  price them, and each score must name the library version it used.
- Prelims are set per job by the estimator; the request has none.
- All mock sent estimates put overheads and profit in the rates. The trial model does the same.
- The trial model rounds to packs for ordering only; its rates price the need with waste.

## Decision

```mermaid
flowchart LR
    lib[("evals/rates.mock.v1.json<br/>evals/prelims.mock.v1.json<br/>hashed in MANIFEST")] --> eng["engine.py"]
    eng --> j[("estimate.json")] --> w["xlsx.py<br/>zipfile + XML text"] --> x["draft .xlsx"]
```

- **xlsx writer: standard library** (`zipfile` and XML text), no openpyxl. Inline strings, one small style sheet
  (money format, bold), live formulas only for line and labour totals, fixed zip times so the same estimate gives
  the same bytes.
- **Mock library and mock prelims are versioned eval files** in `evals/` (`rates.mock.v1.json`,
  `prelims.mock.v1.json`), hashed in `MANIFEST.json`, never edited. They are inputs to scored runs, like the mock
  jobs, so they follow the eval-file rules. Not in the package: a real library is the firm's and stays outside git.
- **Markups `in rates` by default** (library setting); `apart` is supported for a firm that shows them apart.
- **Packs for ordering only** (as the trial model): rates price the need with waste; the Materials sheet shows the
  cost of whole packs. Whether to charge pack surplus waits for the firm (P36).
- **Prelims**: lump sums per job from a prelims file; with none, a library default % of measured cost plus a
  question to the estimator (P37).

## Options considered

- **openpyxl.** Full xlsx, styles and charts; a runtime dependency (pure Python) for a write-only need. Could replace
  the writer later without changing `estimate.json`.
- **Library inside the package (`src/builders_estimate/data/`).** Ships with the code, but mock rates would look
  like defaults, and the eval-file hash rule would not cover them.
- **Library inside the mock jobs file.** `mock.v1.json` is never edited; a v2 only for this mixes two concerns.
- **Packs priced into the rate.** Matches some firms (guess), but would not reproduce the trial model or the mock
  sent rates.

## Consequences

- No new dependency; `pyproject.toml` and `uv.lock` unchanged.
- A change to a mock rate is `rates.mock.v2.json` plus a manifest line; old scores stay reproducible.
- The writer has few formulas and plain styles (P38); layout waits for the firm's own sheet (P23).
- P34 is closed: the mock systems have build-ups.
