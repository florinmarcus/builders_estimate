# Parking lot

Shortcuts and gaps. New, unique IDs (`python3 tools/next_id.py p`); remove a row when it is done. IDs never reused.

Next free: P32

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
| P19 | Eval input leaks answers: some tender-pack PDFs in a job's `input/` carry the firm's own measurement mark-ups (storey heights, areas), some dated after the drawing state the quote fits | before the first scored run: give the tool under test clean copies (mark-ups stripped) of the input view |
| P20 | Judge matching guesses: 30% description word overlap (containment), no unit treated as a lump sum. Storeys done (13 Dec 2026): keys gain a code-made `storey_id` (golden/storeys.py); the two real v2 keys carry none yet | tune on the first real drafts; a key v3 with storey ids is the manager's call |
| P22 | Judge: synonyms and trade abbreviations ("Drylined stud wall" vs "Partition, metal stud"; "MF clg" vs "metal furring ceiling") need a word list. Containment and number words are in (Florin yes, 13 Dec 2026). Cases xfail P22 | build a small word list from the first real draft (with P20) |
| P25 | Judge proposal: a fit a credit line (negative amount) as a coverage weight. Key 1000 + credit -500: a draft finding only the 1000 line scores coverage 2.0. Options: (a) weight by the absolute amount (1000/1500); (b) key check refuses negative amounts on drawn fit a lines (a credit is running or below the line). Recommend (b), it keeps the score meaning simple. Case xfail P25 | Florin's call on the scoring rule |
| P26 | Draft writer (W1.20) does not mirror all of builders-takeoff's stage 4: no total row (the judge would count it twice), no item lines for `other` / provisional / option entries (the port does not give those flags), no lost-group refusal, split fixed at storey instead of the node's `line_at`, no words or joins by Claude | ask builders-takeoff to add entry flags and `line_at` to `list_entries()` in api-v1; then add item lines and the lost-group check |
| P28 | Storey enum gap: builders-takeoff's storey ids (lg gf ff sf tf 4f roof all) have no mezzanine, 5th floor and up, or second basement (B1/B2), which real fit-out jobs have; such key lines get no `storey_id` and our drafts cannot match them (case xfail P28). Also their word table puts basement and "b" on lg and loft and attic on sf, which may be wrong for fit-out (a basement below a lower ground floor) | ask builders-takeoff for enum ids (and their view of basement -> lg); then add them to golden/storeys.py |
| P30 | Test A: OpenConstructionERP calls Claude at a fixed address, so its cost is read from the Console workspace spend, not our meter | needs one tool at a time; fine for the pilot |
| P31 | Test A: real drawings and a model key on the trial server, whose logins are weak (P14) | Florin accepted for the trial (15 Dec 2026); remove drawings and delete the key at teardown (ADR 0007) |
