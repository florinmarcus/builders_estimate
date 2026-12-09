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
| W1.9 | Shared trial server: add OpenConstructionERP and Bidwright to the ERPNext EC2; fix ERPNext MCP login links (P12); connect Claude to ERPNext ([trial](../architecture/design/trial.md)) | manager | servers and P12 fix done (5 Dec, git log); live Claude connection to ERPNext not recorded |
| W1.10 | ERPNext role guide: click paths per commercial role, checked on the live trial site, so Claude can walk Florin through it ([guide](../knowledge/erpnext/guide.md)) | guide worker | done |
| W1.11 | OpenConstructionERP: one mock user per commercial role, and a role guide checked on the live trial site ([guide](../knowledge/oce/guide.md)) | guide worker | done |
| W1.12 | Bidwright: one mock user per commercial role, and a role guide checked on the live trial site ([guide](../knowledge/bidwright/guide.md)) | guide worker | done |
| W1.13 | Construction glossary for a non-expert: estimating and fit-out terms in plain English, linked from the guides ([glossary](../knowledge/glossary.md)) | research worker | done |
| W2.1 | Tooling port from planning-harvest: tools, gates, CI, `src/` and `evals/` layout | tooling worker | done |
| W2.2 | Discovery: architecture in three views, design docs (process, inputs and outputs, data model, evals, options, constraints), ADRs 0003-0009 ([architecture](../architecture/ARCHITECTURE.md)) | discovery worker | done; ADRs wait for Florin's review |
| W2.3 | Eval harness: `request.json` and `estimate.json` schemas with plain-code checks, scorer (price delta, missed and extra lines, rate and quantity delta), score sheet; mock data only ([evals](../architecture/design/evals.md), ADR 0003, 0004, 0007) | worker | done; ADR 0010 waits for Florin's review |
| W2.4 | Mock eval jobs: at least one per case A, B, C, made up, with a made-up "sent" estimate; J-002 as the first case B; `evals/mock.v1.json` ([inputs and outputs](../architecture/design/inputs-outputs.md)) | worker | done: J-002 (B), J-003 (A), J-004 (C) |
| W2.5 | Job intake: private store outside git, made-up IDs, sha256 manifest `evals/jobs.vN.json`, split by date per case (ADR 0005) | worker | proposed; code part done in W2.11; waits for the first real job (Q7) and the store (Q15, P22) |
| W2.6 | Build-up engine and xlsx writer: trial model into a tested package, Decimal, packs, trace; xlsx sheets and quote draft (ADR 0008, 0009) | worker | done ([engine](../architecture/design/engine.md); ADR 0011 waits for Florin's review) |
| W2.7 | Direction 3, case B: Claude maps bill lines to the firm's systems, engine prices, rates written into the bill copy; run through the harness on mock jobs | worker | done ([priced bill](../architecture/design/priced-bill.md); ADR 0012 waits for Florin's review) |
| W2.8 | Direction 2: ERPNext agent prices the mock jobs, read back into `estimate.json`; scored ([options](../architecture/design/options.md)) | worker | done ([direction 2](../architecture/design/direction2.md); ADR 0013 waits for Florin's review) |
| W2.9 | Direction 1: one trial window, Bluebeam (case A) plus one estimating tool, run by hand on held-out jobs, scored on the same sheet | worker + Florin | proposed; waits for held-out jobs |
| W2.10 | Blind case B mapping test: new mock bills without answers, mapped by a fresh reader following prompt v1, scored (closes P41) | worker | done |
| W2.11 | Intake tool, code part of W2.5: take a job pack from a private folder outside git, give it a made-up ID, hash its files, set case and split by date, write the manifest `evals/jobs.vN.json`; tested on made-up packs only | worker | done |
| W2.12 | Eval runner: one command runs each option over every mock job and writes one score sheet (% only), per option and case | worker | done |
| W2.13 | Direction 3, case C: Claude turns a schedule of works into request items (scope, qty given or to measure, exclusions), mapped to systems; blind test on new mock schedules; scored | worker | done |
| W2.14 | Take-off bridge: read a builders-takeoff draft (its xlsx or JSON) into our request items for case A and for case C "to measure" items; map NRM 1 elements to the firm's systems by a versioned prompt; tested on made-up take-offs | worker | done |
| W2.15 | Draft pack: one command takes a job folder (request or bill + mapping, or schedule + scope, or take-off + mapping) and writes the estimator's draft pack: estimate xlsx, JSON twin, priced bill copy (case B), question list and DRAFT quote text; plus an estimator how-to | worker | done |
| W2.16 | Fixes from a read-only code review: case C qty check, silent drop of unpriced mapped items, xlsx vs JSON rounding, flow-map catch-all rows, gate gaps, heredoc commit messages, input overwrite guards, NaN in JSON, email in read-back | worker | done |
| W2.17 | Case B bill workbook in and out: read a main contractor's bill xlsx into request.json by a small column layout file (Claude writes it by prompt, plain code checks), and write our rates and totals into a copy of their own workbook, layout kept | worker | done |
| W2.18 | Docs pass: ARCHITECTURE.md and status.md made one clear read after W2.1-W2.17; links, flow map and design-doc index checked; ADR review list for Florin | worker | done |
| W2.19 | Fixes from a second read-only review: gate parsing holes (line continuation, heredoc markers in quotes/comments, piped heredocs, empty -m, -F/-C/editor messages, crash path), bill workbook total overwrite and comma quantities, case C qty regressions; exit-code ADR | worker | done |
| W2.20 | Exit codes per ADR 0020 in bill, schedule, takeoff and run commands (P72); prelims, overheads and profit written into the main contractor's bill when its layout names a line or cell for them (P67) | worker | done |
| W2.21 | Options updated with evidence from W2.10-W2.19; provisional lean marked mock-only ([options](../architecture/design/options.md)) | worker | done |
| W2.22 | Direction 2 blind: a fresh reader prices J-005 to J-009 in ERPNext choosing the items itself; quotations read back, recorded and scored by the runner (P44) | worker | done |
| W2.23 | First real job runbook: one page from the firm's pack to scores, every command checked on mock data ([first real job](../architecture/design/first-real-job.md)) | worker | done |
| W2.24 | Source documents to JSON: versioned prompts for Claude to transcribe a schedule (PDF, Word, email) into schedule.json and a non-workbook bill (PDF) into request.json, with plain-code checks that the transcript is faithful (counts, refs, quoted text, numbers) | worker | done |
| W2.25 | Small fixes from the runbook: pack summary list (P78), score errors as plain messages (P82), one option name for pack and runner (P83), intake exit codes per ADR 0020 | worker | done |
| W2.26 | Mark "the firm has build-ups" as a guess; ask how it gets its £ per m2 (Q20) | manager | done |
| W2.27 | Live test of OpenConstructionERP's take-off on 4 past jobs: its flow, the human check, our test steps and results, lessons for our take-off ([OCE test](../research/oss-test-oce-drawings.md)) | manager | done |
| W2.28 | Live test of Bidwright's drawing AI and scale code on 4 past jobs: its flow, test steps and results, lessons for our take-off ([Bidwright test](../research/oss-test-bidwright-drawings.md)) | manager | done |
| W2.29 | Live test of the 3D input level: a past job's Revit model read without Revit, rooms, doors and walls checked against schedules and plan PDFs ([Revit model test](../research/model-test-revit.md)) | manager | done |
| W2.30 | Bidwright agent run, longer, on one past job's sheet: about $5 of AI spend (cap $50, $43.29 spent); Florin said yes 9 Dec 2026 | manager | done: 47% of quoted metres, $4.53, stopped at cap; not fit as is ([Bidwright test](../research/oss-test-bidwright-drawings.md)); AI spend now $47.82 of $50 |
| W2.31 | ERPNext pricing test: price one past job's quote lines in ERPNext from the firm's own rates, compare with the sent quote; results kept out of git except % deltas | manager | planned |
| W2.32 | ERPNext plugin scan: apps or plugins that help estimating or AI estimating; if none fit, what a small one of our own would need ([ERPNext apps](../research/erpnext-apps-estimating.md)) | research worker | done: no app fits; build our own about 6-10 items (guess) |
| W2.33 | ADR 0024 proposal: "build our own, small"; a few lines for Florin, wait for his yes before writing it | manager | done: Florin said yes 9 Dec 2026 ([ADR 0024](../decisions/0024-build-our-own-small-estimating-app-inside-erpnext.md)); he also raised the AI spend cap to $100 ($47.82 spent) |
