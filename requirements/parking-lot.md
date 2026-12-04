# Parking lot

Shortcuts and gaps. New, unique IDs (`python3 tools/next_id.py p`); remove a row when it is done. IDs never reused.

Next free: P8

| ID | What | Why it waits |
|---|---|---|
| P1 | Research reports name a real prospect, so they are kept outside this public repo | repo is public; Florin to decide private or not |
| P2 | ERPNext desk UI not tested: its JS asset build needs `codeload.github.com`, blocked in the trial container | needs the host allowed, or the `frappe/erpnext` image (Docker Hub 429) |
| P3 | Official Docker images not used; the trial ran from source | Docker Hub refused anonymous pulls (429) |
| P4 | OCA budget modules for Odoo Community not tested | outside the W1.1 time box |
| P5 | Odoo DRC sales tax is scoped to goods in the UK template; screen behaviour on service lines not checked | outside the W1.1 time box |
| P6 | Trial scenario is not idempotent; it needs a fresh database per run | one-off trial |
| P7 | Odoo Enterprise (CIS return, MTD, budgets) not tested | Enterprise needs a licence |
