# Parking lot

Shortcuts and gaps. New, unique IDs (`python3 tools/next_id.py p`); remove a row when it is done. IDs never reused.

Next free: P19

| ID | What | Why it waits |
|---|---|---|
| P2 | ERPNext desk UI not tested: its JS asset build needs `codeload.github.com`, blocked in the trial container | needs the host allowed, or the `frappe/erpnext` image (Docker Hub 429) |
| P3 | Official Docker images not used; the trial ran from source | Docker Hub refused anonymous pulls (429) |
| P4 | OCA budget modules for Odoo Community not tested | outside the W1.1 time box |
| P5 | Odoo DRC sales tax is scoped to goods in the UK template; screen behaviour on service lines not checked | outside the W1.1 time box |
| P6 | Trial scenario is not idempotent; it needs a fresh database per run | one-off trial |
| P7 | Odoo Enterprise (CIS return, MTD, budgets) not tested | Enterprise needs a licence |
| P8 | Our take-off measures to NRM 1 (cost plans). The firm prices main contractors' NRM 2 bills. No NRM 2 take-off or bill reading yet | ask the firm first (Q5, Q6 in [questions](questions-for-firm.md)); builders-takeoff repo not checked |
| P9 | Shared AWS trial server (ERPNext, OpenConstructionERP, Bidwright) costs about £55-70 a month while it runs; Bidwright's local AI model is a trial-only exception to rule 6 | tear down with `trial/erpnext_aws.py teardown` when the trial ends (Florin's call) |
| P10 | No shell on the ERPNext trial server: the AWS user cannot make an IAM role for Session Manager, and SSH is closed | needs an IAM role from an account admin, if a shell is ever needed |
| P13 | Waste % and rounding to packs live in our model (`trial/estimate_model.py`), not in ERPNext: BOM lines carry gross qty only | decide where the rate build-up engine lives (ERPNext custom fields, BuildSuite Core, or our own code) |
| P14 | Bidwright on the trial server: roles are mostly labels (a Viewer can change costs; any user can add users); open sign-up has no off switch, so Caddy refuses `/api/auth/signup` | trial only, mock data only; a real firm would need its own access rules or another tool |
| P15 | ERPNext roles for the trial: commercial manager and QS have Accounts Manager just to read the job Budget (too broad for a real firm); buyer cannot see the job budget when ordering | a real firm needs a custom read-only Budget permission; decide with the firm |
| P16 | Take-off vs estimate boundary (proposal, 12 Dec 2026): take-off owns the measured line (code, description with spec, qty, unit, source, questions); estimate owns materials break-down, labour, rates, prelims, OH&P, VAT, quote. Also: a fit-out golden set needs NRM 2 scoring; builders-takeoff not yet scored against open-source take-off (Bidwright, OCE). Advisory sent to the builders-takeoff manager for an impact analysis only, no changes | revisit when builders-takeoff reaches its 60% quantity-right target (Florin, 12 Dec); then decide the shared line format (ADR) and the open-source comparison |
| P17 | Our IAM user (builders-claude) has no s3:DeleteObject. Four old summary files in `jobs/*/review/` were replaced by a one-line "moved to context.md" note instead of deleted | grant delete on `jobs/*/review/*` only, then delete the four notes |
| P18 | builders-takeoff pinned at main `fc561eb`; the room finder and money weighting are on its unmerged night branch | when Florin merges that branch and builders-takeoff CI cuts v0.2.0, move `PIN` in `tools/takeoff_lib.py` to the tag and rerun tests |
| P19 | Eval input leaks answers: some tender-pack PDFs in a job's `input/` carry the firm's own measurement mark-ups (storey heights, areas), some dated after the drawing state the quote fits | before the first scored run: give the tool under test clean copies (mark-ups stripped) of the input view |
| P20 | Judge matching guesses: 30% description word overlap, storeys compared as plain text ("GF" vs "Ground floor" do not match), no unit treated as a lump sum | tune on the first real drafts; add a storey word map if drafts and keys differ |
