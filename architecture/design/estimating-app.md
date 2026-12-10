# Estimating app inside ERPNext (W2.34)

Our own small Frappe app, `be_estimating`, for ERPNext v16
([ADR 0024](../../decisions/0024-build-our-own-small-estimating-app-inside-erpnext.md)). Step 1 of 5: the four
doctypes and a made-up mock job. No pricing logic yet: W2.35 adds the `validate` hook that sets every rate and
amount in plain code. No model, no outbound calls, never sends anything (rules 5, 6).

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
        Float pack_size "from the item"
    }
    ESTIMATE {
        Data job_ref
        Int revision "name is job_ref-Rrevision"
        Select status "Draft Approved Issued"
        Percent overheads_pct
        Percent profit_pct
        Currency grand_total "read-only"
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
| Build-up Item | child of Build-up | - | rate library item, kind and unit (fetched), qty per unit, waste %, pack size (fetched if empty), note (e.g. "2 people x day rate") |
| Estimate | normal | `{job_ref}-R{revision}` | job ref and title, revision, status (Draft, Approved, Issued), date, customer, currency, overheads %, profit %, markups shown (in rates, apart), lines, totals (read-only) |
| Estimate Line | child of Estimate | - | section, ref, description, qty, unit, Build-up, line status, provisional sum flag and amount, source ref, confidence, note; cost rate, rate, amount (read-only) |

Terms mirror `src/builders_estimate/engine.py`: kinds (`KINDS`), units (`UNITS`), markups shown (`SHOW`), confidence
(sure, likely, guess), qty per unit, waste %, pack.

**Line status** (from the W2.31 gaps, [pricing test](../../research/erpnext-pricing-test.md) section 5): `priced`
(qty x rate counts in the total), `rate only` (a rate, no qty, never added), `excluded`, `TBC`, `included` (listed,
never added). A provisional sum is a flag plus its own amount, since the rate is read-only.

**Precision.** Rates are 3 decimal places (`precision: 3`): W2.31 showed ERPNext's default of 2 cuts the firm's rates
and drifts the total. Amounts and totals are to the penny (2), as `engine.py` `money`. Qty, qty per unit and pack
size are 3, as `qround`. Set on each field, so no site-wide currency setting is needed for the rates.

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

- W2.35: `validate` recomputes rates and amounts from the Build-up (waste, whole packs, Decimal money, 3-decimal
  rates), with shared test cases run on `engine.py` too (P88). A provisional sum with no amount is caught there:
  Frappe's `mandatory_depends_on` does not stop a 0 on a number field server-side.
- W2.36: approved Estimate to a draft Quotation; issued revisions frozen; estimator role only.
- W2.37: Claude fills Draft lines through the built-in MCP server.

## Where in the code

- App: `erpnext_app/pyproject.toml`, `erpnext_app/be_estimating/hooks.py` (no `fixtures` hook, no scheduler),
  `erpnext_app/be_estimating/modules.txt` (module BE Estimating).
- Doctypes, one folder each under `erpnext_app/be_estimating/be_estimating/doctype/`, a JSON definition and an
  empty controller: `erpnext_app/be_estimating/be_estimating/doctype/rate_library_item/rate_library_item.py:RateLibraryItem`,
  `erpnext_app/be_estimating/be_estimating/doctype/build_up/build_up.py:Buildup`,
  `erpnext_app/be_estimating/be_estimating/doctype/build_up_item/build_up_item.py:BuildupItem`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py:Estimate`,
  `erpnext_app/be_estimating/be_estimating/doctype/estimate_line/estimate_line.py:EstimateLine`.
  Frappe names a controller class from the doctype with spaces and hyphens taken out, so Build-up is `Buildup`.
- Mock job: `erpnext_app/be_estimating/mock/mock_job.json`.
- Tests (no Frappe needed): `tests/test_estimating_app.py` checks each doctype's JSON (fields, types, precision,
  options, links and child tables resolve, controllers' class names) and the mock job.
