# Parking lot

Shortcuts and gaps. New, unique IDs (`python3 tools/next_id.py p`); remove a row when it is done. IDs never reused.

Next free: P14

| ID | What | Why it waits |
|---|---|---|
| P2 | ERPNext desk UI not tested: its JS asset build needs `codeload.github.com`, blocked in the trial container | needs the host allowed, or the `frappe/erpnext` image (Docker Hub 429) |
| P3 | Official Docker images not used; the trial ran from source | Docker Hub refused anonymous pulls (429) |
| P4 | OCA budget modules for Odoo Community not tested | outside the W1.1 time box |
| P5 | Odoo DRC sales tax is scoped to goods in the UK template; screen behaviour on service lines not checked | outside the W1.1 time box |
| P6 | Trial scenario is not idempotent; it needs a fresh database per run | one-off trial |
| P7 | Odoo Enterprise (CIS return, MTD, budgets) not tested | Enterprise needs a licence |
| P8 | Our take-off measures to NRM 1 (cost plans). The firm prices main contractors' NRM 2 bills. No NRM 2 take-off or bill reading yet | ask the firm first (Q5, Q6 in [questions](questions-for-firm.md)); builders-takeoff repo not checked |
| P9 | ERPNext AWS trial server costs about £55-70 a month while it runs | tear down with `trial/erpnext_aws.py teardown` when the trial ends (Florin's call) |
| P10 | No shell on the ERPNext trial server: the AWS user cannot make an IAM role for Session Manager, and SSH is closed | needs an IAM role from an account admin, if a shell is ever needed |
| P11 | Sample estimate (W1.8) only part built on the ERPNext v16 site: units, accounts, VAT, items and BOMs done; it stops at Customer (403) because the learning agent lacks Sales Master Manager, Purchase Master Manager and Projects User. Quotation, order, project, budgets and buying untested on v16 | add those roles to the learning agent (manager's file `trial/erpnext_users.py`), then re-run `trial/erpnext_estimate.py` |
| P12 | ERPNext OAuth metadata advertises http:// URLs on the https site, so Claude cannot connect to `/api/v2/mcp` by OAuth yet | needs `host_name` in site config or X-Forwarded-Proto through the frontend nginx: a start-up script change and relaunch (Florin's call) |
| P13 | Waste % and rounding to packs live in our model (`trial/estimate_model.py`), not in ERPNext: BOM lines carry gross qty only | decide where the rate build-up engine lives (ERPNext custom fields, BuildSuite Core, or our own code) |
