# ERP trial results (W1.1)

4 Dec 2026. Same mock job run by script through ERPNext v15 and Odoo 19.0 Community, installed locally from
official source. Plan and set-up: [trial design](../architecture/design/trial.md). Mock data only; rates are made up.

Key: **Yes** built in. **Workaround** done, but with set-up or a trick a user must know. **No** missing.

## Results

| # | Step | ERPNext v15 | Odoo 19 Community |
|---|---|---|---|
| 0 | UK set-up (chart, VAT) | Workaround: no UK chart ("Standard" only), one 20% VAT template | Yes: `l10n_uk` chart and UK taxes, incl. domestic reverse charge |
| 1 | Items in m and m2 | Yes ("Meter", "Square Meter") | Yes ("m", "m²") |
| 2 | Rate build-up (labour + materials per m) | Yes: BOM gives £46.64/m; not linked to the quote rate | Workaround: BoM on a twin goods item (services are skipped); BoM unit must be set by hand |
| 3 | Quote -> sales order -> project | Yes; project set by hand on the order | Yes; project made on order confirm |
| 4 | Project budget | Yes: Budget against project, warn on PO and actuals | No: budgets are Enterprise; hours only |
| 5 | Variation linked to the job | Workaround: second sales order on the project | Workaround: second sales order on the project |
| 6 | Purchase order for materials to the job | Yes (materials as non-stock items) | Yes (analytic line to the job) |
| 7 | Labour-only sub invoice, DRC + CIS 20% | Workaround: DRC as two tax rows; CIS via Tax Withholding Category | Workaround: DRC tax built in; CIS as a home-made -20% tax |
| 8 | Timesheet hours on the job | Yes | Yes |
| 9 | Application for payment, 5% retention | Workaround: invoice on 40% qty, retention as a -5% tax row | Workaround: invoice on measured qty, retention as a negative line |
| 10 | Sales invoice, VAT domestic reverse charge | Workaround: no VAT row, note typed by hand | Yes: "Reverse Charge: S55A VATA 94 applies" tax |
| 11 | CIS suffered on payment received | Workaround: payment "deductions" row | Workaround: payment write-off to a CIS account |
| 12 | Actual vs budget | Yes: Budget Variance Report (£19,788 budget, £7,143 actual) | Workaround: profitability panel shows cost £8,343, no budget column |

**Headline.** Both run the job's money flow. Neither has a fit-out subcontractor's commercial cycle:
**variations, applications for payment, payment and pay less notices, retention and CIS are all workarounds or
missing** in both. ERPNext is stronger on budgets; Odoo Community is stronger on UK VAT set-up.

Screens: `architecture/img/trial/odoo-*.png` (real screens) and `erpnext-*.png` (print views; see blocks).

## Notes

- **Same numbers both sides.** Quote £32,910 net; variation £1,224; PO £2,663; sub labour £4,480 net, £3,584 to pay
  after CIS; timesheet £1,200; application no. 1 £13,164 less £658.20 retention. Total job cost £8,343 in both.
- **ERPNext budget misses labour.** The Budget Variance Report reads the ledger. Timesheet cost (£1,200) does not post
  to the ledger, so actual shows £7,143, not £8,343. The project form shows both parts.
- **ERPNext stock trap.** Materials bought as stock items without a goods receipt sat in "Stock Received But Not
  Billed" and never reached the project cost. Fix used: materials as non-stock items (delivered to site).
- **ERPNext CIS.** The Tax Withholding Category (built for Indian TDS) did nothing with a zero threshold; it worked
  with a £1 threshold. It deducts 20% of the whole line, so a mixed labour and materials invoice needs splitting.
- **Odoo DRC tax scope.** The UK template marks the sales "Reverse Charge (Domestic)" tax for goods (`consu`).
  It applied to service lines by API; whether the screen offers it on service lines was not checked.
- **Odoo revenue label.** Measured-quantity billing shows in the profitability panel as "Timesheets (Billed
  Manually)". Odd wording for a fit-out user.
- **Odoo multi-company.** A second company (GB) was made in Community without trouble. It got no warehouse when
  made by API; one was added by script.
- **Odoo BoM unit.** The BoM header unit defaulted to "Units" for an item sold in m, and the cost came out 1000
  times too high until set to m.
- **Measured billing fits.** Both bill on quantity measured to date (40% here), which is how a valuation starts. Neither
  keeps a cumulative valuation ("gross to date, less previous, less retention").

## Blocks met

| Block | Effect | Need |
|---|---|---|
| Docker Hub 429 Too Many Requests (anonymous pulls) | Official images not used; both ran from source | A Docker Hub login, or a retry later |
| `codeload.github.com` 403 from the network policy | ERPNext JS assets not built; desk UI does not load; REST API fine | Allow `codeload.github.com` in the environment, or run the `frappe/erpnext` image |
| `bench` refuses to run as root | Ran as a local `frappe` user | none |

## What it would take to fill each gap

| Gap | ERPNext | Odoo Community |
|---|---|---|
| Variations (status, instruction link, priced from the same rates) | Custom doctype linked to project and sales order; or a paid app [1] | Custom model; or a paid contract app [2] |
| Applications for payment, cumulative valuation | Custom doctype: gross to date, previous, retention, net; makes the invoice | Custom model; AIA-style apps exist, not UK [3] |
| Payment and pay less notice dates | Custom fields and reminders (plain date rules) | Same |
| Retention, both sides, with release dates | Custom, or paid build-to-order app [1] | Paid apps [4] or custom |
| CIS: verification, CIS300 return, labour/materials split | Custom app; no open, maintained app found [1] | Paid app works out deductions only [5]; return is Enterprise [6] |
| MTD VAT return | Free iMORPHr app for v15/v16 [7] | No maintained Community option [6] |
| Project budget | Built in | OCA `account_budget_oca` / `project_budget` [8] (not tested), or Enterprise |
| Rate build-up linked to the quote line | Custom: keep BOM per quote line | Custom: BoM on services, or a BoQ app [9] |

Sizing these is not done here. A first guess, to check: variations, applications and notices are a small custom
app in either product; CIS returns and MTD are the larger risk (HMRC rules and upkeep).

Open gaps from this trial are in the [parking lot](parking-lot.md) (P2 to P7).

## Sources

Seen 4 Dec 2026. Feature claims for add-ons are the vendors' own.

1. ECOSIRE ERPNext apps (milestones and retention; UK MTD with CIS): https://ecosire.com/apps/erpnext/erpnext-contract-payment-milestones ; https://ecosire.com/apps/erpnext/erpnext-uk-mtd-hmrc-vat
2. Odoo Construction Contract Management app: https://apps.odoo.com/apps/modules/18.0/construction_contract_mgmt
3. Odoo Progress Billing (AIA style): https://apps.odoo.com/apps/modules/18.0/construction_progress_billing_aia
4. Odoo retention apps: https://apps.odoo.com/apps/modules/18.0/retention_construction_contracting_projects ; https://apps.odoo.com/apps/modules/18.0/retention_integration_ipc_sale
5. Odoo UK CIS Subcontractor Verification app: https://apps.odoo.com/apps/modules/19.0/gb_uk_cis_subcontractor_verification_stateme
6. Odoo UK localisation docs: https://www.odoo.com/documentation/latest/applications/finance/fiscal_localizations/united_kingdom.html
7. Making Tax Digital app for ERPNext: https://cloud.frappe.io/marketplace/apps/making_tax_digital
8. OCA budget modules: https://apps.odoo.com/apps/modules/18.0/account_budget_oca ; https://apps.odoo.com/apps/modules/18.0/project_budget
9. Odoo BoQ apps, e.g. https://apps.odoo.com/apps/modules/18.0/boq_erisp
