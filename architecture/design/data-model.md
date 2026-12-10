# Data model

The core things an estimate is made of. They are the fields of `request.json` and `estimate.json`
([inputs and outputs](inputs-outputs.md)), fixed for the first time in the v1 schemas (W2.3, below), and later of
the system library (`rates.v1`, [engine](engine.md)). Mock examples only; the mock
job J-002 is in `trial/estimate_model.py`, and as a case B request in `evals/mock.v1.json`.

```mermaid
erDiagram
    PRICE_REQUEST ||--o{ DOCUMENT : "comes with"
    PRICE_REQUEST ||--o{ MEASURED_ITEM : "has"
    DOCUMENT ||--o{ MEASURED_ITEM : "source of"
    MEASURED_ITEM }o--o| SYSTEM : "mapped to"
    SYSTEM ||--o{ BUILD_UP_LINE : "made of"
    BUILD_UP_LINE }o--|| RESOURCE : "uses"
    RATE_LIBRARY ||--o{ RESOURCE : "prices"
    PRICE_REQUEST ||--o{ ESTIMATE : "priced as"
    ESTIMATE ||--o{ ESTIMATE_LINE : "has"
    ESTIMATE_LINE }o--|| MEASURED_ITEM : "prices"
    ESTIMATE ||--o{ ASSUMPTION : "states"
    MEASURED_ITEM ||--o{ ASSUMPTION : "about"
    ESTIMATE ||--o| QUOTE : "becomes"
    PRICE_REQUEST { text id PK text case_ABC date return_by text vat_treatment }
    DOCUMENT { text name text kind text sha256 int pages }
    MEASURED_ITEM { text ref text source text description decimal qty text unit text location }
    SYSTEM { text code PK text name text unit text trade int version }
    BUILD_UP_LINE { decimal qty_per_unit decimal waste_pct text note }
    RESOURCE { text code PK text kind text unit decimal pack text pack_name }
    RATE_LIBRARY { text name date priced_on text source int version }
    ESTIMATE { int version decimal prelims decimal overheads_pct decimal profit_pct text made_by }
    ESTIMATE_LINE { decimal qty decimal mat_per_unit decimal lab_hours_per_unit decimal unit_rate decimal total text confidence }
    ASSUMPTION { text kind text text text status }
    QUOTE { decimal net_total text exclusions date valid_until text status }
```

## Entities

| Entity | What it is | Mock example |
|---|---|---|
| Price request | one tender the firm is asked to price; case A, B or C | J-002, case B, reverse charge |
| Document | one file in the pack, by hash | `bill.xlsx`, kind bill, 3 pages |
| Measured item | one thing to price: a bill line, our own take-off item, or a schedule line | bill item 2/B/4 (made up): "Partition type P1, to 3.0 m", 240 m2 |
| System | the firm's own build-up type (by-system measurement) | `EST-PAR70` stud partition 70 mm, one layer of board each side, per m2 (mock) |
| Build-up line | one resource per unit of a system, with waste | 2.0 m2 board per m2 of partition, 10% waste |
| Resource | a material or a labour grade; buying pack | board in 2.88 m2 sheets; drylining labour per hour |
| Rate library | the firm's prices for resources at a date | "mock rates, 1 Dec 2026" |
| Estimate | one priced version of a request, by one direction | J-002 v1, direction 3 |
| Estimate line | measured item x system x rates | 240 m2 x £32.07 sell rate (mock, from the trial model) |
| Assumption / question | what we guessed or must ask; open, answered, dropped | "head track deflection not shown: assumed standard" |
| Quote | the draft sent back by the estimator, not by us (rule 5) | net total, exclusions, valid 30 days |

## Rules

- Money in Decimal. Pence rounding once, at the unit rate (the trial's model rounds there too).
- Materials for ordering are summed over the job, then rounded up to packs (not per line), as in the trial model.
- A system and a rate library carry a version and a date. An estimate names the versions it used, so it can be
  re-run (evals need this: prices move with time).
- Every estimate line has a confidence and links to its source item and document page.
- A firm's real library and prices stay outside git. In git: made-up systems only, marked as such.

## Fields in the v1 files

`src/builders_estimate/schemas/request.v1.json` and `estimate.v1.json` (checked by plain code,
[evals](evals.md#harness)). Where they differ from the diagram above:

| Diagram | v1 file |
|---|---|
| PRICE_REQUEST `case_ABC`, `return_by`, `vat_treatment` | `request.case` (A, B, C), `request.return_by` (date), `request.vat_treatment` (standard, domestic reverse charge, zero rated, not confirmed) |
| MEASURED_ITEM `source` | `items[].source`: bill, take-off, schedule; `qty` may be null only for an item listed in `unpriced` |
| MEASURED_ITEM to SYSTEM | `mapping[]`: item, system, confidence (sure, likely, guess), why; case B: from Claude's `mapping.v1` file ([priced bill](priced-bill.md)) |
| ESTIMATE `overheads_pct`, `profit_pct` | `totals.overheads`, `totals.profit` as amounts; the % behind them goes in `trace` |
| ESTIMATE `made_by`, `version` | `estimate.made_by`, `estimate.version`, plus `estimate.option` ("sent" for the firm's own) and `estimate.case` |
| ESTIMATE_LINE `mat_per_unit`, `lab_hours_per_unit` | `lines[].materials_per_unit`, `labour_hours_per_unit`, `labour_per_unit`; `ref` = the item it prices |
| ASSUMPTION `status` | not in v1 (assumptions: item, kind, text; questions: item, to, text) |
| RATE_LIBRARY `priced_on` | `estimate.rates_as_at` |

Units in v1: m, m2, m3, nr, item, hour, week, kg, t.

## Where in the code

The v1 files are checked by `src/builders_estimate/schema.py:check_request` and
`src/builders_estimate/schema.py:check_estimate`. The engine (W2.6, [engine](engine.md)) prices with them:
`src/builders_estimate/engine.py:price`, `src/builders_estimate/engine.py:build_up`,
`src/builders_estimate/engine.py:check_library`; the mock library is `evals/rates.mock.v1.json`. The trial model has
the same shapes:
`trial/estimate_model.py:Resource`, `trial/estimate_model.py:Component`, `trial/estimate_model.py:MeasuredItem`,
`trial/estimate_model.py:build_up`, `trial/estimate_model.py:material_orders`, `trial/estimate_model.py:estimate`.

## Decisions

[0007](../../decisions/0007-one-internal-form-for-all-input-cases.md),
[0008](../../decisions/0008-rate-build-up-engine-in-our-own-code.md).
