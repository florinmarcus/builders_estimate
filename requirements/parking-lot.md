# Parking lot

Shortcuts and gaps. New, unique IDs (`python3 tools/next_id.py p`); remove a row when it is done. IDs never reused.

Next free: P66

| ID | What | Why it waits |
|---|---|---|
| P2 | ERPNext desk UI not tested: its JS asset build needs `codeload.github.com`, blocked in the trial container | needs the host allowed, or the `frappe/erpnext` image (Docker Hub 429) |
| P3 | Official Docker images not used; the trial ran from source | Docker Hub refused anonymous pulls (429) |
| P4 | OCA budget modules for Odoo Community not tested | outside the W1.1 time box |
| P5 | Odoo DRC sales tax is scoped to goods in the UK template; screen behaviour on service lines not checked | outside the W1.1 time box |
| P6 | Trial scenario is not idempotent; it needs a fresh database per run | one-off trial |
| P7 | Odoo Enterprise (CIS return, MTD, budgets) not tested | Enterprise needs a licence |
| P8 | builders-takeoff measures to NRM 1 (cost plans). The firm prices main contractors' NRM 2 bills and its own systems. The bridge (W2.14) maps NRM 1 lines to systems by Claude's judgement, no NRM 2 take-off or rule conversion | ask the firm first (Q5, Q6 in [questions](questions-for-firm.md)); a real take-off next to the firm's own measure |
| P9 | Shared AWS trial server (ERPNext, OpenConstructionERP, Bidwright) costs about £55-70 a month while it runs; Bidwright's local AI model is a trial-only exception to rule 6 | tear down with `trial/erpnext_aws.py teardown` when the trial ends (Florin's call) |
| P10 | No shell on the ERPNext trial server: the AWS user cannot make an IAM role for Session Manager, and SSH is closed | needs an IAM role from an account admin, if a shell is ever needed |
| P13 | Waste % and rounding to packs live in our model (`trial/estimate_model.py`), not in ERPNext: BOM lines carry gross qty only | decided in [ADR 0008](../decisions/0008-rate-build-up-engine-in-our-own-code.md) (our own code, proposed); remove this row when Florin accepts it |
| P14 | Bidwright on the trial server: roles are mostly labels (a Viewer can change costs; any user can add users); open sign-up has no off switch, so Caddy refuses `/api/auth/signup` | trial only, mock data only; a real firm would need its own access rules or another tool |
| P15 | ERPNext roles for the trial: commercial manager and QS have Accounts Manager just to read the job Budget (too broad for a real firm); buyer cannot see the job budget when ordering | a real firm needs a custom read-only Budget permission; decide with the firm |
| P16 | All eval scores so far are on mock jobs; they test the harness, not the options | no real past job received yet (Q7) |
| P17 | Estimator time saved rests on the firm's own estimate of usual hours and a few timed check sessions | needs Q11 and the estimators' time |
| P18 | Few jobs: below 6 held-out jobs per case we compare job by job; no statistics | more past jobs from the firm |
| P19 | Case A measurement rules are guesses (by the firm's systems; opening deductions unknown) | Q10 |
| P20 | Line matching for cases A and C: Claude proposes, one person confirms; no second checker | a second checker once real jobs come |
| P21 | Whose Claude plan reads real jobs during evals is not agreed (rule 6 says the firm's plan) | Q15 |
| P22 | Private store for real jobs (outside git) not set up: place, access, deletion | Q15, Florin |
| P23 | xlsx layout and quote wording are our guess until we see the firm's own estimate sheet and quote | Q9, first real job |
| P25 | Past jobs priced with past rates; if the firm has no dated rates, price deltas mix in price drift | Q16 |
| P26 | Changes an estimator makes in the draft xlsx are not captured, so we cannot learn from their fixes | after the first option is in use |
| P27 | Drawing diagrams needs Node and npx and fetches @mermaid-js/mermaid-cli 11.4.2 on first use; not in a lockfile. CI only checks hashes, never draws | fine while one machine draws; add a package.json lock if drawing moves to CI |
| P28 | `architecture/workspace.dsl` is not validated or drawn (no Structurizr CLI) | add a check or render when the containers are real |
| P29 | The index check sees only tracked or staged files: stage new files before `tools/index.py` | on purpose, so another session's unstaged work does not change the map; revisit if it confuses workers |
| P30 | Advisory doc check (`tools/doccheck.py`) runs a model on the developer's own plan at each push; not judged yet | judge from its local log after a week of pushes; drop it if noise |
| P31 | CI actions pinned by tag, not by SHA (CI runs green on GitHub since W2.1) | pin SHAs if wanted |
| P33 | The coded score sheet has no set-up hours, check hours, time saved or run cost columns; they are logged by hand | add when the first timed run exists (Q11) |
| P35 | Mock jobs have no documents: the hashes in `evals/mock.v1.json` are of the text `mock file: <name>`, so no run can read a drawing, spec or bill for them; no mock A/C candidate draft yet, only test-built ones | made-up PDFs and a bill xlsx when a direction first reads packs |
| P36 | Packs are for ordering only: unit rates price the need with waste, as the trial model does; the cost of the pack surplus (Materials sheet, whole packs) is not charged | ask the firm whether they price whole packs (Q9) |
| P37 | Prelims are lump sums per job from a prelims file, else a made-up default 20% of measured cost plus a question; no prelims build-up (weeks x rate, supervision hours) | the firm's own prelims sheet, once seen (Q9) |
| P38 | The xlsx writer is minimal (standard library): plain styles, live formulas only for line and labour totals, no column widths or print set-up; trace formulas show unrounded £ values | the firm's own estimate sheet (P23); openpyxl if more is needed (ADR 0011) |
| P39 | No unit conversion: an item whose unit differs from its system's (e.g. m of partition vs m2) is not priced, only questioned | when a real bill shows it |
| P40 | Case B priced bill is a new workbook in bill order made from the request's items; rates are not written into the main contractor's own bill file (its sheets, cells, formulas, layout) | a real bill file (P35, Q9) |
| P42 | The estimator's check of each mapping (accept, change) is not recorded, so mapping accuracy cannot be measured beyond the price score | first real case B job; ties to P26 |
| P43 | Direction 2 reader brings lines and totals only: no materials, labour or per-line build-up from the ERPNext BOMs into `estimate.json`, so the xlsx Materials and Labour sheets are empty for it | read the BOMs too, if direction 2 goes on past the mock jobs |
| P44 | Direction 2 run is Claude's REST calls written as a re-runnable script (`trial/erpnext_direction2.py`), not a free run through ERPNext's MCP server; it used the request's own mapping, so not blind (direction 3 had a blind run in W2.10) | a blind mock job, a fresh session, ERPNext MCP |
| P45 | Direction 2 BOMs are drafts, not default, one per system for all jobs (no per-job snapshot, G05); VAT is text in the quotation terms, no tax template; the quotations were not opened in the desk UI | if direction 2 is chosen for a real build |
| P46 | The W2.10 blind case B test is small and one-model: 23 items on a 9-system library, clean text bills, setter and reader both Claude (same model); 23 of 23 mapped as the key, so it may be too easy; the bills are now in git, so not blind for a later run in this repo | new bills (mock.v3) by someone else, a real bill file, a bigger library; the estimator's checks on a real job (P42) |
| P47 | Intake guesses the case only from file kinds (a spreadsheet: B, else A; C never) and the kind only from the extension; a zip in a pack is hashed as one "other" file, not opened | a person gives the case anyway; revisit with the first real packs (W2.5) |
| P48 | Intake split depends on intake order across separate runs: a newest job already tuning leaves held-out short, and a held-out job pushed out by newer jobs moves to tuning; months only in git, so the split is re-checked only with the store | take the first past jobs in one batch (`add --queue`, then `write`); revisit if it bites (ADR 0014) |
| P49 | Intake's private side file (`intake-private.json`) is the only ID-to-folder map: no backup, no lock for two people at once; file counts, kinds and sizes are in git | store place, access, backup and deletion (P22, Q15) |
| P50 | The score sheet shows % to one place (ADR 0010), so small gaps vanish: d2's 1-3p BOM rounding (J-002 +0.05%, rate delta 0.03%) shows as 0.0%. `run.json` holds two places | Florin's call whether the sheet should show two places (an ADR 0010 change) |
| P51 | The eval runner reads mock jobs only; real jobs (`evals/jobs.vN.json`, packs in the private store) are not wired in | the private store (P22) and the first real job (Q7) |
| P52 | The runner uses the highest version of rates, prelims and recorded files for every job (no per-job pin, no rate as at the return date, P25); d2 scores come from the W2.8 recording, not a fresh ERPNext run, and J-005 to J-007 have none | a d2 run on the mock.v2 jobs (P44); dated rates (Q16) |
| P53 | Case C schedules come in as `schedule.v1` (clauses typed as text); no reader for the PDF, Word or email itself, so a person or Claude copies the clauses as they are | the first real case C pack (Q14) |
| P55 | The W2.13 blind case C test is small and one-model: 20 items in 2 schedules on a 9-system library, setter and reader both Claude (same model); 20 of 20 as the key, so it may be too easy; the reader's first check failed on field rules (fixed by it); the schedules are now in git, so not blind for a later run | new schedules (mock.v4) by someone else; a real schedule (Q14); the estimator's checks (P42) |
| P56 | Take-off bridge tested only on made-up take-offs written in this repo: the case C one (mock J-008) was written after seeing J-008's sent estimate, so not blind; no mapping by a fresh reader following `map_takeoff.v1`; no real builders-takeoff run on a fit-out drawing | a builders-takeoff run on a public or mock fit-out drawing, mapped blind; then a real job (Q7) |
| P57 | Case C fill: a system used by two scope items (or a priced and a to-measure item) is not split between them; the to-measure item stays a question. The take-off does not say which scope item a line belongs to | a mapping that names the scope item (mapping v2), if real jobs need it |
| P58 | Take-off bridge is not in the eval runner (no mock take-off eval file); it reads `review.v0` only and pins no builders-takeoff version (checked at sibling commit c4d57f7); the sibling's review.xlsx layout is read by column name, so a new column is fine but a renamed one fails | a mock take-off eval file (mock.v4) and runner wiring; the sibling's public API (`takeoff.api`) if the format moves |
| P59 | Draft pack inputs: the bill (case B) and the schedule (case C) are typed into `request.json` and `schedule.json` by Claude with no versioned prompt; only shape checks (`check_request`, `check_schedule`) catch a mistyped item, qty or clause | a prompt (`read_bill.v1`, `read_schedule_text.v1`) and a check against the source file, once a real bill or schedule file is seen (Q9, Q14) |
| P60 | Draft pack refuses an out folder in this repo's `evals/` or `src/` only; elsewhere in the repo (e.g. `runs/`, `docs/`) it writes, and a pack outside `runs/` would show as untracked in git | a check that the out folder is outside any git work tree, once real jobs run (P22) |
| P61 | Draft pack layout (fixed file names, `job.json` for case A, `questions.txt` as plain text, one pack per folder) is our guess; no estimator has used it | the estimator's first run on a real job (Q7); the firm's own sheet and quote layout (P23) |
| P62 | The push gate runs its checks on the working tree, not on the refs being pushed (`git push origin other-branch`, or a push of a commit that is not HEAD, is checked against the tree) | a check of the pushed refs in a temporary worktree, if a session ever pushes something other than HEAD |
| P63 | The hook does not see a push made by a git alias (`git -c alias.p=push p`) or by a script file; unquoted text such as `echo git push` or a single-quoted `'$(git push)'` counts as a push (fails closed: the checks run) | a git `pre-push` hook in every clone (`tools/gates.py install`) covers aliases and scripts; false alarms only if they slow work |
| P64 | Case C qty check: the label words (`LABELS` in schedule.py: Level 2, Room 4, Rev 3) before a number with no unit are our guess; a real schedule may need more or fewer | the first real schedule of works (Q14) |
| P65 | The advisory doc check (`tools/doccheck.py:push_range`) still falls back to the last commit when there is no upstream, unlike the gate (`tools/gates.py:push_range`) | advisory only, never blocks; align it when doccheck is next changed |
