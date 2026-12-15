# Work plan

Item IDs go in every commit message. The manager edits this file.

| ID | What | Who | State |
|---|---|---|---|
| W1.0 | Repo set-up: AGENTS.md, architecture, flow map, hooks, tools | director | done |
| W1.1 | Trial: install ERPNext and Odoo Community, run a mock fit-out job through each (quote in m and m2, variation, purchase order, subcontract invoice, timesheets, budget vs actual, application with retention, reverse-charge VAT, CIS); record works / workaround / missing ([trial](../architecture/design/trial.md)) | trial worker | done (results: [trial results](trial-results.md)) |
| W1.2 | Research: ERPNext vs Odoo for a ~150-person interior fit-out subcontractor; estimating and bid tools after take-off (`research/`) | research workers | done |
| W1.3 | Research: systematic scan of tools that turn m and m2 into materials and labour; AI estimating; ERPNext/Odoo AI and any Anthropic link ([landscape](../research/interiors-tools-landscape.md)) | research worker | done |
| W1.4 | Research: trial access and 1-month cost for every known product; open source list; full check of Anthropic's own lists ([trials](../research/trials-and-anthropic-lists.md)) | research worker | done |
| W1.6 | Research: static code study of open-source ERPNext pieces (Frappe MCP, Flow, EPCForge, BuildSuite Core, Frappe Assistant Core) ([study](../research/oss-study-erpnext.md)) | research worker | done |
| W1.5 | Research: static code study of open-source estimating tools Bidwright and OpenConstructionERP ([study](../research/oss-study-estimating.md)) | research worker | done |
| W1.7 | ERPNext v16 trial server on AWS: one EC2, Docker, HTTPS, mock data; script to launch, check, rotate password, tear down ([trial](../architecture/design/trial.md)) | manager | done |
| W1.8 | Learning agent: learn ERPNext v16 estimating modules on the AWS trial site, build a complete sample estimate, check MCP and add-on apps, store learnings in a structured form ([knowledge](../knowledge/erpnext/README.md)) | learning worker | done |
| W1.9 | Shared trial server: add OpenConstructionERP and Bidwright to the ERPNext EC2; fix ERPNext MCP login links (P12); connect Claude to ERPNext ([trial](../architecture/design/trial.md)) | manager | in progress |
| W1.10 | ERPNext role guide: click paths per commercial role, checked on the live trial site, so Claude can walk Florin through it ([guide](../knowledge/erpnext/guide.md)) | guide worker | done |
| W1.11 | OpenConstructionERP: one mock user per commercial role, and a role guide checked on the live trial site ([guide](../knowledge/oce/guide.md)) | guide worker | done |
| W1.12 | Bidwright: one mock user per commercial role, and a role guide checked on the live trial site ([guide](../knowledge/bidwright/guide.md)) | guide worker | done |
| W1.13 | Construction glossary for a non-expert: estimating and fit-out terms in plain English, linked from the guides ([glossary](../knowledge/glossary.md)) | research worker | done |
| W1.14 | Job context sync: per-job context in S3 `jobs/JOB/review/`, pulled at session start, pushed on edit ([job context](../architecture/design/job-context.md), ADR 0003) | manager | done |
| W1.15 | builders-takeoff as a read-only library pinned at main `fc561eb` (no changes to that repo) ([takeoff library](../architecture/design/takeoff-lib.md), ADR 0005) | manager | done |
| W1.16 | Drawing revision timeline and sweet spot per job (which drawing state the firm's quote fits); job 4 done, type-level only (no quantities in its quote) | research worker | in progress |
| W1.17 | Adversarial audit of each job's harvest (input and output complete? claims right?); ask-the-firm list per job, Q9-Q14 | research workers | done |
| W1.18 | Answer key v0: raw quote facts with labels a/b/c/d, add-up check, write-once publish to S3 `golden/` ([answer key](../architecture/design/golden.md)); then job 2's key, job 3's, the judge | manager + workers | in progress |
| W1.19 | House client against the contract builders-takeoff accepted 13 Dec: `House` port on their public house API `takeoff.quantities`, tag `takeoff-house-api-v1.0.0`; interim files adapter dropped; one contract suite ([house client](../architecture/design/house-client.md)) | worker | done |
| W1.20 | Draft writer: house (through the House port) to draft.v0, one line per entry, storey and layer, sums checked against house totals, money off; judged end to end on a mock key ([draft writer](../architecture/design/draft-writer.md), P26) | worker | in progress |
| W1.21 | Test A pilot: Bidwright and OpenConstructionERP take-off on F-012 (first firm), one run each, scored by the take-off judge; cost per run through the meter and the Console ([ADR 0007](../decisions/0007-test-a-model-key-on-trial-server.md)) | manager | in progress |
