# Open-source ERPNext pieces: how they work (W1.6)

Static study, 4 Dec 2026. Code was cloned and read. Nothing was run, built, installed or imported. Runtime
scanning is a later step. Commit hashes are in [Sources](#sources). "From reading" means: seen in code, not tested.
No firm or person is named (ADR 0001); vendors that publish the code are named as publishers.

## 1. Summary

```mermaid
flowchart LR
  RM[Rate library<br/>BuildSuite Rate Master] --> AS[Assembly<br/>resource x coefficient]
  AS --> BI[BoQ item<br/>qty x rate]
  BI --> BQ[BoQ totals<br/>+ margin + tax]
  BQ --> BID[Quotation / Tender]
  BID --> PRJ[Project + work packages<br/>budget by cost code]
  PRJ --> VAR[Planned vs committed vs actual]
  CL[Claude / any MCP client] -- OAuth, user's own permissions --> MCP[Frappe MCP or FAC]
  MCP --> BQ
  FLOW[Frappe Flow agent<br/>inside the site] -- tool callbacks --> BQ
```

- **BuildSuite Core is the one to learn from for estimating.** It has a real rate build-up: a rate library with
  history, assemblies (resource x coefficient), "explode" into snapshot sub-items, BoQ revisions, approval with
  frozen cost codes, BoQ to bid, and won bid to project with a budget per work package. MIT. India-first (GST, TDS).
  No waste factor, no rounding to sheet or length. Large and busy (1,560 commits in 6 months, 970 tests).
- **EPCForge is thin.** BoQ rate is typed in or taken from the "Standard Buying" price list. No rate analysis.
  BoQ to budget makes a budget header only, and from reading, its total is reset to 0 on save. 2,000 lines,
  no real tests. MIT. Useful only for its milestone billing and retention fields.
- **Frappe's built-in MCP server is small and clean** (about 950 lines, MIT). 13 tools that reuse the REST v2
  handlers, so the user's own permissions apply. This is the simplest way to let Claude work in ERPNext.
- **Frappe Flow is a full agent harness** (about 29,500 lines, MIT). Any model via LiteLLM, your own key. Write
  tools pause for approval; by default a small model may approve them first ("Auto"); trigger runs auto-approve
  everything. Good ideas to copy: approval as a durable event, tool confirm prompts, "never guess a name" prompt.
- **Frappe Assistant Core (FAC) is the most complete MCP server** (about 105,000 lines, 5,282 tests) but
  **AGPL-3.0**. Signed one-time consent tokens for destructive calls, audit log of every call, Python and SQL
  tools for System Managers. FAC Chat sends chats to a paid cloud service. Learn from it; do not copy code.
- **Odoo Community (OCA):** `OCA/vertical-construction` holds only a BC3 (Spanish FIEBDC price-file) quotation
  importer, AGPL-3, beta, on 16.0 to 18.0; 19.0 and 20.0 have no modules [O1][O2]. Not worth studying for UK
  estimating; the budget apps (`account_budget_oca`) were already noted in the trial.

## 2. Side by side

| | Frappe MCP | Frappe Flow | EPCForge | BuildSuite Core | FAC |
|---|---|---|---|---|---|
| Made by | Frappe Technologies | Frappe Technologies | Invento Software (BD) | Infraholic Innovations (IN), Frappe Incubator | Independent author; services by Promantia |
| Licence | MIT | MIT | MIT | MIT | **AGPL-3.0** |
| First / last commit | in Frappe v16 | in Frappe v16.60 (18 Nov 2026) | 21 Jul / 11 Nov 2026 | 28 May / 4 Dec 2026 | 26 Jun 2025 / 29 Nov 2026 |
| Commits / authors | not measured | not measured | 28 / 2 | 1,560 / 9 (one author ~89%) | 1,633 / 13 (one author ~68%) |
| Stars / forks | frappe repo 11,206 / 5,593 | same | 8 / 6 | 32 / 34 | 341 / 209 |
| Python lines (no tests) | ~950 | ~10,800 site + ~18,700 harness | ~2,000 | ~43,300 (+ ~95,000 Vue) | ~105,000 |
| Test functions | 931 for Flow + MCP together | (same) | 0 (2 empty stubs) | 970 | 5,282 |
| Status | stable part of v16 | alpha/beta | beta | beta | v3.4.1 |
| Rate build-up | n/a | n/a | No | **Yes**: rate master, assemblies, explode | n/a |
| BoQ to budget | n/a | n/a | Header only (bug, see 5.3) | **Yes**: per work package and cost code | n/a |
| AI / MCP | MCP server, 13 tools | In-site agent, any model | None | None | MCP server, 24 tools; paid chat |
| UK fit | Neutral | Neutral | Weak (no VAT, CIS, NRM) | India-first; patterns reusable | Neutral |

## 3. Frappe built-in MCP server

**What.** `frappe/mcp/` in the frappe repo, branch `version-16`. Endpoint `/api/v2/mcp`. JSON-RPC over plain HTTP
POST, no session store. Supports MCP revisions `2025-11-25` and `2026-07-28` (`protocol.py`).

**How it works.**
1. `transport.py` → `handle_request`: POST only; checks `Origin` against `allow_cors`; refuses Guest (401);
   refuses users without the "System User" role or an extra role from System Settings (`access.py` → `allows`).
2. `server.py` → `dispatch`: `initialize`, `ping`, `server/discover`, `tools/list`, `tools/call`.
3. `tools/__init__.py` → `call`: finds the tool, validates arguments with a strict Pydantic model
   (`extra="forbid"`, no type coercion), then runs the handler.
4. Handlers call the **same REST v2 functions** the web API uses (`frappe.api.v2.read_doc`, `create_doc`,
   `update_doc`, `delete_doc`, `document_list`, `handle_rpc_call`, `execute_doc_method`). So permissions,
   validation and document hooks are exactly those of the REST API. No `ignore_permissions` anywhere.
5. A failed tool returns a tool result with `isError: true` so the model can read the error and recover
   (`transport.py` → `error_response`). Protocol errors stay JSON-RPC errors.

**Tools (13).** Discover: `search_doctypes`, `get_doctype_schema` (fields plus the user's own permissions),
`search_methods`, `get_method_schema`, `list_document_methods`. Read: `list_documents`, `get_document`,
`count_documents`. Write: `create_document`, `update_document`, `delete_document`. Methods: `call_method`,
`call_document_method` (e.g. submit, cancel). Users without "System User" (portal users with an extra MCP role)
do not get the five method tools (`tools/__init__.py` → `registry`).

**Neat details.** A method whitelisted for GET only is run as a GET and then rolled back, so a tool call never
gets more than the same HTTP call (`methods.py` → `request_method`). Images returned by a method are passed to
the model, capped at 5 MB, "Claude's strictest per-image limit" (`methods.py`). Tool schemas are trimmed to save
model context (`CompactJsonSchema`). Server instructions list the site, the user and installed apps, plus an
admin-set `agent_instructions` text (`protocol.py` → `server_instructions`).

**Auth.** Standard Frappe auth (OAuth bearer, API key, session). `app.py` advertises OAuth metadata with scope
`mcp` for this endpoint. **No model is called.** The client (Claude Desktop, Claude Code) brings the model; what
leaves the site is whatever the client reads.

**Watch.** Every desk ("System User") user can use MCP by default; `call_method` reaches any whitelisted method
that user can call over REST. Safe if site permissions are right; exactly as unsafe as REST if not.

**Checked live (W2.37, 10 Dec 2026, source F5).** The same `frappe/mcp/` code ships in the frappe 16.65.0 that
the `frappe/erpnext:v16.63.0` Docker image holds. It is on by default: System Settings `enable_mcp` is a Check with
default 1 (`frappe/mcp/__init__.py` → `handle` returns Not Found when it is off; the site config key
`disable_mcp_server` also turns it off). On a local test site, `list_documents`, `get_document`,
`create_document` and `update_document` worked with an API key header (`Authorization: token key:secret`) as a desk
user. No login gave HTTP 401. A refused save came back as `isError: true` with the server's message. OAuth was
not tried. Run and results: [estimating app, Claude fills Draft lines](../architecture/design/estimating-app.md#claude-fills-draft-lines-w237).

**Checked live (W2.40, 10 Dec 2026, source F5 and the frappe 16.65.0 image).** There is no setting to choose
which tools a user may call, or to turn off `delete_document` or `call_method` alone. `frappe/mcp/access.py` →
`allows` lets a user in if they hold "Desk User" (the role behind "System User" in v16) or a role listed in System
Settings "Additional Allowed MCP Roles" (`additional_mcp_roles`, child doctype MCP Access Role). Such a user
without "Desk User" sees 8 tools, not 13. On a test site, a role with no desk access, added to that list, saw 8
tools; role permissions refused `delete_document` and other doctypes. Run and results:
[estimating app, who can do what](../architecture/design/estimating-app.md#who-can-do-what-w240).

## 4. Frappe Flow

**What.** In-site AI assistant and agent framework. Two parts: site code in `frappe/flow/` (doctypes, tools,
permissions) and the **flow agent harness** in `flow/harness/` (PyPI `frappe-flow` 0.1.28), a daemon shared by
all sites on a bench, bound to 127.0.0.1. Frontend in `flow/frontend/` (Vue). MIT.

**How a turn runs.**
1. A user opens `/flow`. The site builds a session config (`flow_session.py` → session config): model and key,
   tool list, approval mode, `callback_url`, `callback_token` = site secret `flow_server_secret`, `user_context`.
2. The harness runs the loop (`flow_harness/agent/loop.py`): model call, tool calls, approval pauses, retries,
   context compaction. Every event is appended to a JSONL log first, then streamed (SSE). Runs survive restarts.
3. Site tools are **client tools**: the harness posts each call back to the site (`daemon/callback.py` →
   `callback`). The site checks the token, then `frappe.set_user(session.owner)`, so **tools run with the session
   owner's permissions**, and rolls back the whole transaction on error.
4. Frappe sessions never get the harness's `bash`, `write` or `edit` tools. Harness-side tools are limited to
   `read` and `grep` (on app source code), `subagent`, `web_fetch` and `web_search` (`builtins.py` →
   `SERVER_TOOL_SLUGS`; `flow_agent.py` → `server_tools`).

**Tools (25 in `frappe/flow/tools/builtins.py`; the 5 above run in the harness, the rest on the site).** Read: `find_doctypes`, `describe`, `find_apis`,
`describe_api`, `read_records` (max 200 rows), `run_report`, `search_docs`, knowledge search, attachments,
`read_screen` (what the user has open). Write, each **paused for approval**: `create`, `update`, `delete`
(batch, all-or-nothing with a savepoint; each checks `frappe.has_permission`), `run_action` (submit, cancel,
workflow), `call_api`, `execute`, `request_secret`. A method marked `@frappe.read_only()` by its developer runs
without approval, inside `frappe.db.read_only()`.

**`execute` sandbox.** RestrictedPython with an allow-list where every data function enforces the user's
permissions; raw SQL, query builder, `db.set_value`, `get_all` are left out (`utils/safe_exec.py`). No imports.

**Models and providers.** No model inside. Provider abstraction is **LiteLLM, pinned 1.103.2**
(`harness/pyproject.toml`), plus own adapters for Codex, OpenCode Go and "Grove" (Frappe Cloud's gateway). Built-in
providers: OpenAI, Anthropic, Gemini, OpenRouter, xAI, Groq, DeepSeek, Mistral, Cerebras, Codex, OpenCode Go;
any OpenAI-compatible base URL (Ollama, LM Studio). Keys sit in `Flow Provider` / `Flow Model` Password fields
and are passed to the local harness per session (`lib/model.py` → `model_config`).

**Permissions (`frappe/flow/permissions.py`).** Role "Flow User". Agents and models can be limited by role.
Sessions and personal memories are private to the owner. Triggers run as their `run_as` user. Public agents can
chat with Guest, and their tools run as Guest.

**Guardrails on AI actions.**
- Approval modes: manual, **"Auto" (default)**: a small model reviews each gated call against the user's own
  words and pauses for the user when unsure (`harness/docs/tools.md`; review text in `lib/review.py`), and
  "Auto-approve". **Trigger (scheduled or event) sessions always auto-approve** (`lib/session.py`).
- The assistant prompt (`assistant/assistant.py`) sets the rules. Purposes: discover before acting ("never
  guess a DocType, field, or record name"), read before change, change nothing until the user agrees, stay in
  scope, never widen access or work around a permission error, never ask for secrets in chat, link every record.
- Output cap per tool: 2,000 lines or 50 KB. No check of numbers or totals the model writes; validation is the
  doctype's own.

**What leaves the site.** Prompts, tool results and attachments go to the chosen model provider. `search_docs`
sends the query to docs.frappe.io. `web_fetch` / `web_search` reach the web when the agent has them.

## 5. EPCForge

**What.** "Engineering, Procurement & Construction Management" app for ERPNext v16, by Invento Software Limited.
MIT, beta. Branch `version-16` studied (a newer branch `feature/invento-suite-refresh` has v1.2.3, 11 Nov 2026).

### 5.1 Data model (`epcforge/epcforge/doctype/`)
- `BOQ` (submittable): project (one active BoQ per project), contract type, revision, totals, margin %, advance %,
  retention %, liquidated damages % per week and cap, items table, payment schedule table.
- `BOQ Item` (child): item code (ERPNext Item), description, group, phase, `item_type` (Material, Labour,
  Equipment, Subcontract, Overhead), linked Task, qty, UOM, rate, amount, estimated cost, actual cost, margin %,
  % complete, preferred vendor.
- `BOQ Group` (tree), `BOQ Payment Schedule` (milestone, %, amount, advance deduction, retention, net payable,
  sales invoice), `Project Budget` + `Project Budget Item` (cost head, budget, committed, actual),
  `Budget Cost Head` (tree), `Tender`, `Tender Bidder`, `Tender Document`, `Document Register`.

### 5.2 Estimating method (`boq.py`, class `BOQ`)
1. `_autofill_from_item_master`: for Material rows, rate = Item Price on "Standard Buying" if blank.
2. `calculate_item_amounts`: `amount = qty * rate`; negative values refused.
3. `calculate_totals`: `total_amount = Σ amount`, `estimated_cost = Σ estimated_cost` (typed by hand),
   `gross_margin_pct = (total_amount - estimated_cost) / total_amount * 100`.
4. Actual cost per Material row from submitted Purchase Receipts, Stock Entries and Purchase Invoices
   (parameterised SQL).
5. `calculate_payment_schedule`: per milestone `gross = % * total`, `advance = gross * advance%`,
   `retention = gross * retention%`, `net = gross - advance - retention`.
6. **No rate analysis**: no materials + labour + plant build-up, no waste, no markups beyond the margin figure,
   no rounding.

### 5.3 BoQ to budget
`on_submit` → `create_project_budget_if_not_exists`: a Project Budget with `contract_value = total_amount` and
`approved_budget = estimated_cost`, but **no budget lines**. From reading, `project_budget.py` →
`recalculate_budget` runs on save and sets `approved_budget = Σ budget lines`, so the figure from the BoQ is
overwritten with 0 at insert. Cost-head lines are entered by hand. Earned value (CPI, SPI, EAC) from project %
complete (`calculate_evm`).

### 5.4 Quality and safety (static first look)
- Tests: two empty stub files. CI runs, but there is nothing to test.
- `project_dashboard.py` → `get_projects_list` lists **all** projects with `ignore_permissions=True` to any
  logged-in user. Whitelisted getters (`get_boq_summary`, `get_boq_items_by_group`, `get_boq_dashboard_data`)
  load the BoQ with `frappe.get_doc` and no permission check seen. Possible read leak; not tested.
- Sales Invoice hook computes retention on `grand_total`, i.e. including tax (`budget_hooks.py` →
  `on_sales_invoice_validate`). UK retention is normally on the net valuation.

## 6. BuildSuite Core

**What.** "Construction operations for Frappe/ERPNext v16", by Infraholic Innovations, built with the Frappe
Incubator. MIT, beta. Python backend plus a Vue app at `/core`. Ships its own `AGENTS.md` and `CLAUDE.md` for AI
coding agents.

### 6.1 Data model (`buildsuite_core/buildsuite_core/doctype/`)
- `Construction Rate Master`: rate code, name, category (Material, Labour, Equipment, Others), UOM,
  `current_rate`, `previous_rate`, effective date, **`rate_history`** child (rate, from, to, reason: Initial,
  Manual revision, Purchase-driven, Market revision, Supplier quote; PO and supplier links; who and when).
- `Assembly`: code, name, UOM, category, `rate_per_unit`, components table. `Assembly Component`: resource
  (rate master), coefficient, UOM, rate, amount.
- `BOQ`: project (optional: an estimate can exist before a project), customer, company, **revision** and
  `base_revision`, status (Draft, Submitted, Approved, Superseded), `margin_rate`, `tax_rate`, totals, per work
  package summary.
- `BOQ Group` (code, name), `BOQ Item` (code, unit, `planned_qty`, rate, planned and actual amounts, task, work
  package, `cost_head`, **`quantity_source`**: Manual, Assembly, Template, Takeoff; assembly, `driving_qty`),
  `BOQ Sub Item` (rate master, `qty_per_unit`, UOM, rate, amount, qty, source assembly).
- `Estimate Template` (+ rows of Assembly or Resource with placeholder qty), `BOQ WP Summary`.
- Groups, items and sub-items are separate doctypes linked by `boq`, not child tables, so each can be edited
  on its own.

### 6.2 Estimating method, step by step
1. **Rate library.** `construction_rate_master.py` → `sync_rate_history`: each change of `current_rate` closes
   the open history row and adds a new one with the reason. `api/rate_master.py` → `update_rates_from_po`: after
   a Purchase Order, a governance role can push new prices into the library (threshold default 5%).
2. **Assembly rate.** `assembly.py` → `Assembly.validate`: for each component `rate = current_rate`,
   `amount = coefficient * rate`; `rate_per_unit = Σ amount`.
3. **Explode.** `api/boq.py` → `explode_item` (Draft only, write permission checked): deletes old sub-items and
   makes one per component: `qty_per_unit = coefficient`, `qty = coefficient * driving_qty`, rate
   **snapshotted** from the rate master (`boq_sub_item.py` → `BOQSubItem.validate`), `amount = qty_per_unit * rate`.
4. **Item rate.** `boq_item.py` → `roll_up_item_rate`: `rate = Σ sub-item amount` (per unit of the item);
   `planned_amount = planned_qty * rate`.
5. **BoQ totals.** `boq_rollup.py` → `compute_boq_totals`: `planned = Σ planned_amount`;
   `margin = planned * margin_rate`; `tax = (planned + margin) * tax_rate`; `total = planned + margin + tax`.
   Margin and tax are spread over work packages in proportion to planned share.
6. **Approve.** `approve_boq`: role-gated; refuses duplicate cost codes and refuses dropping a code that already
   carries actuals ("codes are immutable once approved"); supersedes the older approved revision.
7. **Bid.** `create_bid_from_boq`: Approved BoQ only; Quotation or Tender, one line per item or one lump-sum line
   per group (`_bid_lines_from_boq`, rounded to 2 dp).
8. **Won bid to job.** `create_project_from_boq`: contract value = the won bid's net total, or else
   `planned * (1 + margin_rate)`; copies payment milestones; relinks all BoQ revisions; then
   `_set_up_work_from_boq` makes one Work Package per BoQ group with `budget = Σ planned_amount` and one Task per
   item. Idempotent (re-run reuses by code).
9. **Cost control.** `api/cost_report.py` → `cost_vs_budget_by_cost_code`: per group code, Planned (approved
   BoQ) vs Committed (subcontract orders) vs Actual (cost at consumption, not purchase, so POs are not double
   counted). `Variance = Actual - Planned`.

**Not there:** waste or loss factor, rounding to whole boards, lengths or packs, height bands, labour
productivity tables (labour is just a resource with a coefficient, e.g. hours per m2), overheads and
preliminaries as a percentage (only one margin rate), rate validity dates on a quote.

### 6.3 Subcontract bill (a CIS-like pattern)
`subcontractor_bill.py` → `_compute_totals`: taxable value, then `tds = taxable * tds_rate` (Indian withholding,
via ERPNext Tax Withholding Category), `retention = taxable * retention%`, minus advance, gives net payable;
cumulative measurement against a schedule of values; makes a Purchase Invoice on submit.

### 6.4 Quality and safety (static first look)
- 970 test functions, CI and linter workflows, a persona permission-matrix test.
- Pattern: check permission first, then write with `ignore_permissions=True` (e.g. `_require_write`,
  `frappe.has_permission(...)` before inserts in `api/boq.py`). Their own `AGENTS.md` says every whitelisted
  endpoint must check permission first.
- Gap seen: `cost_vs_budget_by_cost_code` and `api/boq_actuals.py` have no permission check and use
  `frappe.get_all` (ignores record permissions). Possible read leak of project costs to any desk user; not
  confirmed (an app-level gate may exist elsewhere).
- Three guest endpoints, each guarded (developer-mode only; guest-safe access probe; signed webhook).
- No AI code. No `eval`/`exec` seen.

## 7. Frappe Assistant Core (FAC)

**What.** MCP server app for Frappe/ERPNext, AGPL-3.0, v3.4.1. Professional services by Promantia. FAC Chat
(in-site chat) is opt-in and runs through the paid FAC Cloud (`chat/cloud_url.py`: `api.fac-cloud.com`).

**How it works.**
1. `api/fac_endpoint.py` → `handle_mcp`: authenticates by OAuth bearer token (looks up Frappe's `OAuth Bearer
   Token`, checks active and not expired, then `frappe.set_user`) or API key and secret. OAuth discovery and
   dynamic client registration in `api/oauth_*.py`. From reading, the token's scope is not checked in this
   function; not confirmed elsewhere.
2. `mcp/server.py` and `protocol.py`: JSON-RPC; tools built per user from a registry
   (`registry.get_available_tool_instances`). Other apps add tools with the `assistant_tools` hook.
3. `core/base_tool.py`: each tool can set `required_roles` and a doctype permission; arguments validated;
   every call writes an **Assistant Audit Log** row with sensitive keys masked; savepoint and rollback on failure.
4. **Consent for destructive calls** (`mcp/confirmation.py`): the first call returns `input_required` with a
   token signed by HMAC-SHA256, bound to user, tool and a hash of the arguments, valid 10 minutes, single use
   (nonce in Redis). Only the retry with that token runs. Tools opt in with `confirmation()` (e.g. delete always).
5. Admins publish **Skills** and **Prompt Templates** for the model.

**Tools (README says 24 built in; plus plugins).** Document CRUD, search, reports, workflows, email, approvals, file extraction,
dashboards; `run_python_code` and `run_database_query` (System Manager only); a migration plugin (chart of
accounts, opening balances, stock, invoices, with dry run).

**Guardrails.** `run_python_code`: System Manager only; regex scan, AST validator (no imports except
pre-loaded libraries, no dunder access, no eval/exec), then a **separate subprocess** with CPU, memory and time
limits and a read-only DB; every run audited. Its error text tells the model: "If the calculation cannot be
completed, tell the user it failed instead of estimating the numbers." `run_database_query`: string checks for
SELECT only, one statement, banned keywords; results not filtered by user permissions. AST and regex sandboxes
are a known weak class; not tested here.

**Models.** None inside. Any MCP client: Claude, ChatGPT, Cursor. Data leaves only to the client the user
connects, or to FAC Cloud if FAC Chat is turned on.

**Dependencies.** Heavy: pandas, numpy, matplotlib, seaborn, plotly, scipy, scikit-learn, bokeh, altair, sympy,
openpyxl, xlrd, lxml and more (`pyproject.toml`). Bigger attack and upkeep surface than Frappe's own MCP.

## 8. UK fit

| | NRM | Metric | GBP | VAT | CIS |
|---|---|---|---|---|---|
| Frappe MCP / Flow | n/a | n/a | n/a | n/a | n/a |
| EPCForge | No | Yes (ERPNext UOM) | Yes (ERPNext currency) | No own logic; retention taken on gross incl. tax | No |
| BuildSuite | No (own codes, groups) | Yes | Yes, but seeds Indian chart, GST templates, Indian invoice terms | Flat `tax_rate` on BoQ; invoices use ERPNext tax templates ("GST, VAT, none") | No; TDS withholding pattern is close to CIS deduction |
| FAC | No | n/a | n/a | n/a | n/a |

None knows NRM, the domestic reverse charge, CIS returns, payment and pay less notices, or UK retention. Same
gaps as the [trial](../requirements/trial-results.md).

## 9. Licence meaning for us

- **MIT (Frappe MCP, Flow, EPCForge, BuildSuite):** we may copy, change and ship the code, closed or open,
  if we keep the copyright and licence notice. No duty to publish our changes.
- **AGPL-3.0 (FAC):** if we change FAC, or build its code into our product, and users reach it over a network,
  we must offer them the full source of that work under AGPL. Running FAC unchanged as a separate app is fine.
  Reading it for ideas and writing our own code is fine. Do not paste its code into our repo.
- Not legal advice; check before shipping anything derived.

## 10. What we could learn or reuse

**Interiors rate build-up engine (m and m2 to boards, studs, track, fixings, labour).**
- Copy BuildSuite's shape: rate library with dated history and a reason per change; assembly = list of
  (resource, coefficient per unit); explode into **snapshot** rows so later price changes never move a sent
  quote; item rate = Σ component amounts; `quantity_source` (Manual, Assembly, Template, Takeoff) to record where
  a quantity came from.
- Add what they lack: waste % per component; job-level rounding to whole boards, stud and track lengths, and
  packs (sum first, then round, not per line); height bands; labour as productivity (hours per m2) times a gang
  rate; separate overheads, preliminaries and profit; rate validity date. Keep it plain code (Rule 6).
- Freeze cost codes at approval (BuildSuite `_validate_codes_for_approval`): the key that later joins estimate,
  budget and actuals.

**BoQ pricing.** Priced lines out as items or as group lump sums (`_bid_lines_from_boq`). Margin and tax spread
by planned share per package. Revisions linked by `base_revision`, older approved one marked Superseded.

**Won bid to job budget.** BuildSuite `create_project_from_boq` is the model: contract value from the won bid,
budget per package from the approved BoQ, tasks per item, idempotent re-runs, then planned vs committed vs actual
by cost code. Note their choice to count cost at consumption, not purchase, to avoid double counting. This also
fixes the trial's "rate build-up not linked to the quote" gap.

**Claude working inside an ERP via MCP.**
- Start with **Frappe's built-in MCP server**: MIT, small, user's own permissions through REST v2, OAuth.
  Add our own whitelisted methods (rate build-up, explode, BoQ to budget) and Claude calls them with
  `call_method`. Set `agent_instructions` with our rules (drafts only, never send).
- Copy ideas from FAC (not code): signed single-use consent bound to the exact arguments; audit row per call;
  tool error text that tells the model to stop rather than guess numbers.
- Copy ideas from Flow: approval as a durable, resumable event; a plain confirm prompt per write ("Create 3
  BOQ Item records: ..."); batch writes all-or-nothing; a prompt that says discover first, never guess names,
  never widen access. Avoid its auto-approve for scheduled runs for anything that prices or sends.
- None of the three checks the numbers a model writes. Our plain-code checks (totals, rounding, rates in range)
  must sit in the ERP methods, not in the prompt.

## Sources

All seen 4 Dec 2026, except F5 (10 Dec 2026). Code read at the commits named.

| # | What | URL | Commit |
|---|---|---|---|
| F1 | Frappe repo, branch version-16 (`frappe/mcp/`, `frappe/flow/`, `flow/`); 11,206 stars, 5,593 forks | https://github.com/frappe/frappe/tree/version-16 | `042b58972f7c9292cbf629e4fbac336d29391195` (4 Dec 2026) |
| F2 | Flow README | https://github.com/frappe/frappe/blob/version-16/flow/README.md | as F1 |
| F3 | Flow harness docs (architecture, tools, authentication) | https://github.com/frappe/frappe/tree/version-16/flow/harness/docs | as F1 |
| F4 | Frappe MCP docs (cited in W1.3; not re-opened) | https://docs.frappe.io/framework/guides-integration/mcp | n/a |
| F5 | Docker image `frappe/erpnext:v16.63.0` (frappe 16.65.0, `bench version`), `apps/frappe/frappe/mcp/` read and run on a local site, 10 Dec 2026 (W2.37) | https://hub.docker.com/r/frappe/erpnext | image tag v16.63.0 |
| E1 | EPCForge, branch version-16; 8 stars, 6 forks, MIT | https://github.com/invento-software-limited/epcforge | `8c0ea28c14cda9793b011cfae183d0d76778a3e2` (18 Oct 2026) |
| E2 | EPCForge newer branch (history only, not read) | https://github.com/invento-software-limited/epcforge/tree/feature/invento-suite-refresh | `47f1b75` (11 Nov 2026) |
| B1 | BuildSuite Core, default branch; 32 stars, 34 forks, MIT | https://github.com/BuildSuite-io/buildsuite_core | `56a448c1446a771b7e68af522a3ecd8427fa854f` (4 Dec 2026) |
| A1 | Frappe Assistant Core, main; 341 stars, 209 forks, AGPL-3.0 | https://github.com/buildswithpaul/Frappe_Assistant_Core | `635f7d304776aeb45358964329f0e852cbcb899e` (29 Nov 2026) |
| A2 | FAC docs (linked from README; not opened) | https://docs.assistantcore.cloud | n/a |
| O1 | OCA vertical-construction, branch 16.0 (`bc3_importer`, AGPL-3, beta) | https://github.com/OCA/vertical-construction/tree/16.0 | `bfe5b03a023ca73edf1e7cc99ecb8b3e5f379859` |
| O2 | OCA vertical-construction, branches 17.0, 18.0 (bc3_importer, sale_certification), 19.0 and 20.0 (no modules) | https://github.com/OCA/vertical-construction | 19.0 `c0e5ba8f05da7e16aa84c3988cb17bef132770b8` |

Stars, forks, created and pushed dates: GitHub search API (`gh search repos`), 4 Dec 2026. Commit and author
counts: `git log` on full clones, 4 Dec 2026. Line and test counts: `wc` and `grep 'def test_'` on the clones.
