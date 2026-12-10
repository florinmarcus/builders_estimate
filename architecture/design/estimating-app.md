# Estimating app inside ERPNext (W2.34, W2.35)

Our own small Frappe app, `be_estimating`, for ERPNext v16
([ADR 0024](../../decisions/0024-build-our-own-small-estimating-app-inside-erpnext.md)). Step 1 of 5: the four
doctypes and a made-up mock job (W2.34). Step 2: a `validate` hook that sets every rate and amount in plain code on
each save (W2.35, [pricing on save](#pricing-on-save-w235)). No model, no outbound calls, never sends anything
(rules 5, 6).

```mermaid
erDiagram
    RATE_LIBRARY_ITEM ||--o{ BUILD_UP_ITEM : "used in"
    BUILD_UP ||--|{ BUILD_UP_ITEM : "rows (child table)"
    BUILD_UP ||--o{ ESTIMATE_LINE : "prices"
    ESTIMATE ||--o{ ESTIMATE_LINE : "lines (child table)"
    RATE_LIBRARY_ITEM }o--o| ITEM : "optional link, ERPNext"
    ESTIMATE }o--o| CUSTOMER : "optional link, ERPNext"
    RATE_LIBRARY_ITEM {
        Data code "name"
        Select kind "material labour plant subcontract"
        Select unit
        Currency rate "3 decimals"
        Float pack_size "3 decimals"
    }
    BUILD_UP {
        Data code "name"
        Select unit "output unit"
        Int version
    }
    BUILD_UP_ITEM {
        Link rate_library_item
        Float qty_per_unit "3 decimals"
        Percent waste_pct
        Select kind "from the item, on save"
        Select unit "from the item, on save"
        Float pack_size "from the item, on save"
    }
    ESTIMATE {
        Data job_ref
        Int revision "name is job_ref-Rrevision"
        Select status "Draft Approved Issued"
        Percent overheads_pct
        Percent profit_pct
        Link currency "always GBP"
        Currency grand_total "read-only"
        SmallText materials_to_order "read-only"
    }
    ESTIMATE_LINE {
        Data section
        Float qty
        Link build_up
        Data source_ref
        Select line_status "priced rate-only excluded TBC included"
        Check provisional_sum
        Currency rate "read-only, 3 decimals"
        Currency amount "read-only"
    }
```

## The doctypes

| Doctype | Kind | Named by | Holds |
|---|---|---|---|
| Rate Library Item | normal | `code` | one resource: kind, unit, rate (3 decimals), pack size and name, optional ERPNext Item, source, effective date, disabled (old rates kept) |
| Build-up | normal | `code` | output unit, version, rows of Build-up Item, note |
| Build-up Item | child of Build-up | - | rate library item, kind, unit and pack size (read-only, set from the item on save), qty per unit, waste %, note (e.g. "2 people x day rate") |
| Estimate | normal | `{job_ref}-R{revision}` | job ref and title, revision, status (Draft, Approved, Issued), date, customer, currency (always GBP), overheads %, profit %, markups shown (in rates, apart), lines, totals and materials to order (read-only) |
| Estimate Line | child of Estimate | - | section, ref, description, qty, unit, Build-up, line status, provisional sum flag and amount, source ref, confidence, note; cost rate, rate, amount (read-only) |

Terms mirror `src/builders_estimate/engine.py`: kinds (`KINDS`), units (`UNITS`), markups shown (`SHOW`), confidence
(sure, likely, guess), qty per unit, waste %, pack.

**Line status** (from the W2.31 gaps, [pricing test](../../research/erpnext-pricing-test.md) section 5): `priced`
(qty x rate counts in the total), `rate only` (a rate, no qty, never added), `excluded`, `TBC`, `included` (listed,
never added). A provisional sum is a flag plus its own amount, since the rate is read-only.

**Precision.** Rates are 3 decimal places (`precision: 3`): W2.31 showed ERPNext's default of 2 cuts the firm's rates
and drifts the total. Amounts and totals are to the penny (2), as `engine.py` `money`. Qty, qty per unit and pack
size are 3, as `qround`. Set on each field, so no site-wide currency setting is needed for the rates.

## Pricing on save (W2.35)

Every save of an Estimate recomputes every line and the totals. A rate, amount or total sent by the client (a form,
the REST API, Claude in W2.37) is never kept: it is overwritten from the Build-ups and the rate library. A Build-up
save fills each row's kind, unit and pack size from its rate library item and checks the rows.

```mermaid
flowchart TD
    S[Save Estimate] --> C[currency = GBP]
    C --> L[load the lines' Build-ups and their rate library items]
    L --> K{Build-ups fine?<br/>rows, items found,<br/>waste on materials only}
    K -- no --> X[stop the save:<br/>Cannot price, every problem listed]
    K -- yes --> E[each line in order]
    E --> PS{provisional sum?}
    PS -- yes --> PA{priced, no Build-up,<br/>amount above 0?}
    PA -- no --> X
    PA -- yes --> PV[amount = the estimator's sum<br/>never marked up]
    PS -- no --> ST{line status}
    ST -- excluded, TBC, included --> Z[no rate, no amount]
    ST -- rate only, priced --> U{unit empty or<br/>the Build-up's unit?}
    U -- no --> X
    U -- yes --> R[cost = sum of qty per unit x 1 + waste % x rate<br/>rate = cost x 1 + OH % x 1 + profit %, or cost if apart<br/>rate to 3 decimals, half up]
    R --> RO{rate only?}
    RO -- yes --> Z2[a rate, no amount]
    RO -- no --> Q{qty above 0?}
    Q -- no --> X
    Q -- yes --> A[amount = qty x rate, to the penny<br/>add its materials to the job's need]
    PV & Z & Z2 & A --> T[lines total = priced amounts + provisional sums]
    T --> M{markups shown}
    M -- in rates --> T1[overheads 0, profit 0]
    M -- apart --> T2[overheads = measured x OH %<br/>profit = measured + overheads x profit %<br/>each to the penny; provisional sums not marked up]
    T1 & T2 --> G[grand total = lines total + overheads + profit]
    G --> P[materials to order: need over the whole job,<br/>then whole packs, never per line]
    P --> W[write every rate, amount, total back]
```

The rules are `engine.py`'s, in the same order and rounding: Decimal maths (floats through their text), half up,
waste on materials only, `money` to the penny, whole packs over the job. Estimate sections have no subtotal field,
so there are no section subtotals. The maths is one pure module with no `frappe` import; the controllers only read
the records, call it and write the result back.

**One shared set of test cases (closes P88).** `tests/cases/pricing_cases.json` (mock numbers only) runs on both
`engine.py` `price` and the app's `price_estimate`. With the rate at 2 decimals they agree to the penny on every
rate, amount, total, overheads, profit and pack count. Each case holds the expected numbers for both.

**Differences from `engine.py`** (said, not hidden; `engine.py` is unchanged):

- Rates: the app rounds a rate to 3 decimals, `engine.py` to the penny (P91). On the mock job the app's grand total is
  15,954.78 and `engine.py`'s 15,954.17 (e.g. `EST-PAR70` 32.215 against 32.21).
- Line status and provisional sums are app-only (W2.31 gaps); `engine.py` prices every line. A provisional sum is
  added at the estimator's amount and never marked up (P92, Florin to confirm).
- Prelims: `engine.py` adds a prelims block from `prelims.v1`; the app prices prelims as ordinary lines from a
  prelims Build-up (`PRE-SUP`).
- Currency: the app sets GBP on every save, as the rate library holds GBP rates only (P92).

Checked on 10 Dec 2026 on a local ERPNext v16.63.0 Docker site, containers removed after: the mock Estimate saved to
15,954.78; a forged rate 999 and amount 99,999 were overwritten (32.215, 3,865.80); a new Estimate sent with USD
saved as GBP; a provisional sum of 0, a unit that does not match its Build-up, and waste on a labour row were each
stopped; a Build-up row's kind, unit and pack size were filled from its item over the values sent.

## Why Estimate Line is a child table

Estimate Line is a child of Estimate (`istable`), not its own doctype:

- The lines belong to one revision. A child table is copied, frozen and deleted with its Estimate (W2.36 freezes
  an issued revision), so a line can never point at the wrong revision.
- W2.35's `validate` runs once on the Estimate and recomputes every line and the totals in one save, as
  `engine.py` `price` does for one request. No second hook on a line, no stale total.
- It is how ERPNext holds Quotation Items, so the W2.36 Estimate to Quotation step maps child row to child row.
- Cost: Claude (W2.37) writes lines by saving the Estimate with its whole lines list, not one line at a time, and
  permissions are per Estimate, not per line. Both are fine for a draft one estimator owns.

## The mock job

`erpnext_app/be_estimating/mock/mock_job.json`: 10 rate library items (7 copied from `evals/rates.mock.v1.json`,
3 made up: one with a 3-decimal rate, two prelims resources), 3 build-ups (`EST-PAR70`, `EST-CEIMF` as in the mock
library, `PRE-SUP` a prelims build-up with crew x rate notes), and one Estimate, `MOCK-J01-R0`, with 8 lines: every
line status, a rate-only line, a provisional sum, and four sections. All made up; no real firm, client or price.

It is **not** a Frappe fixture: Frappe loads every file in an app's `fixtures/` folder on install and migrate, so a
real site would get mock data. It loads only by hand, on a test site:

```
bench --site SITE install-app be_estimating
bench --site SITE import-doc apps/be_estimating/be_estimating/mock/mock_job.json
```

Checked on 10 Dec 2026 on a local ERPNext v16.63.0 Docker site (frappe_docker `pwd.yml`, local port only): the app
installed, the mock job loaded (10, 3, 1 records), the rate columns hold 0.125 exactly, and a second Estimate
revision was named `MOCK-J01-R1`. The containers were removed after. The app was put on the bench's Python path by
hand (a `.pth` file), as the container could not fetch `flit_core` for `pip install -e`.

## Not yet (later items)

- W2.36: approved Estimate to a draft Quotation; issued revisions frozen; estimator role only.
- W2.37: Claude fills Draft lines through the built-in MCP server.

## Where in the code

- App: `erpnext_app/pyproject.toml`, `erpnext_app/be_estimating/hooks.py` (no `fixtures` hook, no scheduler),
  `erpnext_app/be_estimating/modules.txt` (module BE Estimating).
- Doctypes, one folder each under `erpnext_app/be_estimating/be_estimating/doctype/`, a JSON definition and an
  controller: `erpnext_app/be_estimating/be_estimating/doctype/rate_library_item/rate_library_item.py:RateLibraryItem`,
  `erpnext_app/be_estimating/be_estimating/doctype/build_up/build_up.py:Buildup`,
  `erpnext_app/be_estimating/be_estimating/doctype/build_up_item/build_up_item.py:BuildupItem`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:Estimate`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate_line/estimate_line.py:EstimateLine`.
  Frappe names a controller class from the doctype with spaces and hyphens taken out, so Build-up is `Buildup`.
- Pricing (pure, no `frappe`): `erpnext_app/be_estimating/pricing.py:price_estimate` (lines and totals),
  `erpnext_app/be_estimating/pricing.py:cost_per_unit`, `erpnext_app/be_estimating/pricing.py:check_build_up`,
  `erpnext_app/be_estimating/pricing.py:materials_text`.
- Thin controllers: `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:Estimate` (`validate`,
  `recompute`), with `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:load_build_ups` and
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:load_items`;
  `erpnext_app/be_estimating/be_estimating/doctype/build_up/build_up.py:Buildup` (`validate` fills the rows from the
  items).
- Mock job: `erpnext_app/be_estimating/mock/mock_job.json`.
- Tests (no Frappe needed): `tests/test_estimating_app.py` checks each doctype's JSON (fields, types, precision,
  options, links and child tables resolve, controllers' class names) and the mock job;
  `tests/test_pricing_cases.py` runs `tests/cases/pricing_cases.json` on `engine.py` and `pricing.py` and checks
  the line status, provisional sum and forged-rate rules.
