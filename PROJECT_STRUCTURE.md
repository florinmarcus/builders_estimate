# Project structure

One line per folder and main module. How they fit together: [architecture](architecture/ARCHITECTURE.md).
Where a topic lives: `python3 tools/where.py <topic>`.

```
AGENTS.md              purpose, rules, links (CLAUDE.md imports it)
LICENSE                closed: all rights reserved (ADR 0025)
PROJECT_STRUCTURE.md   this file
README.md              one-paragraph summary for visitors
architecture/          ARCHITECTURE.md (context, containers, layers, flow per case, options and evals, status by
                       layer, design-doc index), flows.md (flow map: which doc covers which code),
                       workspace.dsl (C4 model), design/ (one doc per flow), index.json (doc <-> code map, built),
                       img/ (phone PNGs of each doc's first Mermaid block, hashes in img/diagrams.sha256;
                       img/trial/ holds trial screenshots)
decisions/             ADRs, numbered, never rewritten once accepted
requirements/          status, work plan (item IDs), parking lot (shortcuts with IDs), questions for the firm,
                       trial results
research/              tools, ERPs, estimating practice; every price and claim with a source and the date seen
knowledge/             how-to notes per trialled tool (erpnext/, oce/, bidwright/) and a glossary
erpnext_app/           be_estimating: our own small Frappe app for ERPNext v16 (ADR 0024): doctypes Rate Library
                       Item, Build-up, Estimate (lines as a child table); pricing.py prices on save (no frappe import);
                       states.py (Estimator role, frozen revisions) and quoting.py (draft Quotation and terms), no
                       frappe import; mock/mock_job.json loaded by hand only
trial/                 ERP and estimating-tool trial scripts (mock data only); out/ is local and git-ignored
deploy/                servers for real data: realdata_aws.py plans, launches, backs up and tears down the real-data
                       ERPNext server (W2.38, ADR 0027); kept apart from trial/, which is mock data only
src/builders_estimate/ the product code: eval harness (schema.py checks request.json and estimate.json against
                       schemas/*.v1.json; score.py scores ours vs sent; sheet.py the % score sheet;
                       evals.py checks the mock jobs file); engine.py prices request.json with a rate library
                       into estimate.json (build-ups, waste, packs, trace); xlsx.py writes the draft xlsx and quote;
                       bill.py checks Claude's case B mapping.json, prices it and writes a priced bill;
                       bill_xlsx.py reads a main contractor's bill .xlsx by Claude's layout.json into request items
                       and writes our rates into a copy of their workbook (only the rate and total cells change);
                       schedule.py checks Claude's scope.json for a case C schedule of works and prices it;
                       transcribe.py checks Claude's word-for-word copy of a schedule (PDF, Word, email) or a PDF
                       bill (schedule.v2, request.v2) against a text export of the source;
                       takeoff.py reads a builders-takeoff draft (review.vN.json, review.xlsx) into case A items
                       or case C "to measure" fills; pack.py takes a job folder (any case) and writes the
                       estimator's draft pack (estimate xlsx and JSON, priced bill, questions, quote text);
                       app_client.py is what Claude calls on the estimator's machine to fill Draft Estimate lines
                       in the be_estimating app (REST or the built-in MCP server; never a rate or amount);
                       prompts/ the versioned prompts Claude follows (map_bill, read_bill_layout, read_schedule,
                       map_takeoff, transcribe_schedule, transcribe_bill);
                       intake.py takes a real job pack from the private store into evals/jobs.vN.json (IDs, hashes);
                       erpnext_read.py reads a draft ERPNext quotation back into estimate.json (direction 2);
                       run.py runs each option over every mock job and writes one % score sheet
tests/                 pytest: the product (src/), the repo tools, the trial scripts; fixtures/ holds a trimmed
                       ERPNext read-back
evals/                 labelled cases (mock or public only), versioned name.vN.json (mock.v1.json: 3 made-up jobs;
                       mock.v2.json, mock.v3.json: blind case B bills, case C schedules; rates.mock.v1.json,
                       prelims.mock.vN.json: made-up library and prelims; mappings/, scopes/: Claude's
                       case B and C outputs; answers/: blind-test keys), MANIFEST.json
                       with hashes; recorded/: recorded option outputs (ERPNext read-backs, mock);
                       results/doccheck.jsonl is local and git-ignored
process/               one JSON line per push attempt, a file per session (tools/gates.py); .spool/ is local
sessions/              schema.v1.json for each session's open threads (sessions/<role>.json, tools/threads.py)
.github/workflows/     ci.yml: on each push, pytest, the diagram and index checks, the doc drift warning, shellcheck
.claude/settings.json  repo hooks for every Claude Code session: tools/gates.py on git commit and git push;
                       tools/threads.py around compaction
runs/                  eval runner output (python3 -m builders_estimate.run): estimates in £, local and git-ignored
pyproject.toml         the one list of Python dependencies; uv.lock pins versions and hashes; .python-version
tools/                 gates.py: the hard gates (commit message, push checks, CI doc drift warning),
                       one process line per push attempt in process/<session>.jsonl;
                       index.py builds architecture/index.json and checks it; where.py asks it; next_id.py;
                       render_diagrams.py: phone PNGs from each doc's first Mermaid block (mermaid/config.json);
                       threads.py: a session's open threads, shown by the compaction hooks;
                       doccheck.py: the advisory model check on push, prompt doccheck_prompt.v1.md;
                       process_stats.py: the push-attempt summary across sessions;
                       nav_stats.py: counts from local Claude Code transcripts, no text
```

## `trial/`

| Module | One line |
|---|---|
| `erpnext_aws.py` | Shared AWS trial server: ERPNext, OpenConstructionERP, Bidwright (launch, teardown) |
| `erpnext_users.py`, `erpnext_estimate.py`, `erpnext_scenario.py` | ERPNext mock company, users, the sample estimate and the won-bid path |
| `erpnext_direction2.py` | Direction 2: the ERPNext agent's REST calls on the mock jobs, re-runnable (W2.8) |
| `erpnext_tool.py` | Direction 2 blind: the small tool a fresh reader calls to list ERPNext items and make draft quotations; records the read-backs (W2.22) |
| `estimate_model.py` | The sample fit-out estimate as plain data and plain sums (made-up rates) |
| `odoo_rpc.py`, `odoo_company.py`, `odoo_scenario.py`, `odoo_setup.sh` | Odoo Community trial: RPC helper, mock company, scenario, set-up |
| `oce_users.py` | OpenConstructionERP mock users and mock job |
| `bidwright_users.py`, `bidwright_bid.py` | Bidwright mock users, rate library and bid |
| `screenshots.py` | Screenshots of the mock trial records into `architecture/img/trial/` |
