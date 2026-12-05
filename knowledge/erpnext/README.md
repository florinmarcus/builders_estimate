# ERPNext v16 for fit-out estimating: what we learnt (W1.8)

What a learning agent found on the ERPNext v16 trial site, 4 Dec 2026, for an interior fit-out subcontractor's
estimating team. Mock data only. The YAML files hold the facts so code or a later agent can reuse them. This page
is the overview for a person.

**Status (5 Dec 2026).** The whole sample is on the live site, made by `trial/erpnext_estimate.py` as the
learning agent: 21 items, 5 BOMs, 15 buying prices, customer, 2 suppliers, DRC VAT template, Quotation
SAL-QTN-2026-00001 (net £36,437.54, the same as the model), Sales Order SAL-ORD-2026-00001, Project PROJ-0001
with 6 tasks and 3 budgets by cost head, RFQ PUR-RFQ-2026-00001, Supplier Quotation PUR-SQTN-2026-00001 and draft
Purchase Order PUR-ORD-2026-00001. Re-runs create nothing new. Each module file has a `verified:` line and a
`live:` block: what is confirmed by live records, and what rests on schema or source only.

## Estimate to budget

```mermaid
flowchart LR
    rl["rate library<br/>Item Price, Standard Buying<br/>materials, labour"] --> bom["BOM per measured item<br/>qty x (1 + waste), hours<br/>= cost rate"]
    bom -. "rate set by code<br/>cost x (1+OH) x (1+P)" .-> q["Quotation<br/>measured lines + prelims<br/>DRC VAT template"]
    q -->|"make_sales_order"| so["Sales Order<br/>po_no, project"]
    q --> pr["Project<br/>estimated cost, cost centre"]
    pr --> so
    pr --> t["Task per line"]
    pr --> b["Budget per cost head<br/>materials, labour, prelims<br/>create_project_budget"]
    est["material schedule<br/>summed, rounded to packs"] --> rfq["RFQ<br/>no emails"] --> sq["Supplier Quotation"] --> po["Purchase Order<br/>draft, on project"]
    po -. "warns against" .-> b
```

Dotted lines are not built into ERPNext: our code does them, or ERPNext only checks.

## Files

| File | What |
|---|---|
| `site.yaml` | Versions, installed apps, set-up state, settings seen |
| `modules/*.yaml` | Per module: doctypes, key fields, API calls with example payloads, step order, v16 changes, gotchas, code |
| `gaps.yaml` | Every gap for UK interiors estimating, with severity, workaround, how to fill, evidence |
| `mcp.yaml` | Frappe's built-in MCP server on the site and what connecting Claude needs |
| `addons.yaml` | Apps worth installing and how to install them here |

Each YAML fact carries its evidence: `live-call` (seen on the site by API), `schema` (doctype read live),
`source` (read in frappe/erpnext version-16), `v15-trial` (from the [v15 trial](../../requirements/trial-results.md)).
`tests/test_erpnext_estimate.py` checks the files load and keep this shape.

## Sample estimate (mock)

Job J-002 (mock), five measured items and prelims. Made-up rates. Overheads 8%, profit 6%, compounded.

| Item | Qty | Cost rate | Sell rate | Amount |
|---|---|---|---|---|
| Metal stud partition 70 mm | 240 m2 | 28.02 | 32.07 | 7,696.80 |
| MF plasterboard ceiling | 180 m2 | 29.52 | 33.79 | 6,082.20 |
| Wall lining on dabs | 150 m2 | 15.99 | 18.31 | 2,746.50 |
| Skim and decorate | 570 m2 | 15.22 | 17.42 | 9,929.40 |
| Door set FD30 | 8 nr | 340.00 | 389.23 | 3,113.84 |
| Preliminaries | 1 nr | 6,000.00 | 6,868.80 | 6,868.80 |
| **Net** | | | | **36,437.54** |

VAT: domestic reverse charge, so no VAT on the quote; the main contractor accounts for £7,287.51. Cost
£31,829.11 (materials £8,270.11, labour £17,559.00, prelims £6,000.00) becomes the project budget by cost head.
Margin £4,608.43. Full numbers: `python3 trial/erpnext_estimate.py --plan`.

## What changed since the v15 trial

- **Budget** is one account per record, with a fiscal-year range and a distribution table. A new project
  Costing tab and API make budgets from the project (`create_project_budget`).
- **BOM** scrap items are now "secondary items"; BOM Creator (tree editor) and phantom BOMs are new.
- **Taxes** per line move to an `item_wise_tax_details` table. Still no UK chart and no DRC template.
- **UOM** has a category and UN/ECE code. Item Default has item-wise inventory accounts.
- **Set-up wizard** runs inside the web request and needs a valid user email (`.invalid` refused).
- **Roles**: Customer, Supplier and Item Price need the Master Manager roles; Task needs Projects User.
- **RFQ** by REST needs `status: Draft` sent. Count UOMs (Nos, Unit, Set, Box) refuse fractions.
- **MCP server** is built in and on (`/api/v2/mcp`, 13 tools). Frappe Flow exists but is off.

## Top gaps

High: NRM 2 bill structure (G01), BOM not linked to quote line (G04), DRC VAT and return (G08), variations
(G09), retention (G10), CIS (G11), applications for payment (G12), MCP OAuth metadata on http (G18), site set-up
incomplete at first, now fixed (G19). Medium: waste and pack rounding (G02, G03), BOM shared by jobs (G05), prelims and OH&P (G06),
labour build-up not tied to timesheets (G07), make_project puts sell value in estimated cost (G13), whole-number count UOMs (G17), quote rates written into Standard Selling (G23). Fixed: master-data roles (G22).
