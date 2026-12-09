# ERPNext apps for estimating and AI estimating (W2.32)

Scan of Frappe / ERPNext apps that could help an interior fit-out subcontractor estimate: bills of quantities, build-ups
(materials and labour per m or m2), rate libraries, take-off and tender. Most of all: does any app use an AI model to
read drawings, specs or bills and draft priced lines? All facts seen 9 Dec 2026 unless a row says otherwise.

Already studied, not redone here: Frappe built-in MCP server, Frappe Flow, EPCForge, BuildSuite Core and Frappe
Assistant Core in [oss-study-erpnext.md](oss-study-erpnext.md) (W1.6); Raven, changAI, the MCP servers and the Claude
skill package in [interiors-tools-landscape.md](interiors-tools-landscape.md) section 4 (W1.3). This file adds only new
apps and new facts.

## 1. Summary

```mermaid
flowchart LR
    Q[Need: AI drafts priced<br/>fit-out lines in ERPNext] --> A{Frappe app that<br/>does AI estimating?}
    A -->|none found| B{App with a good<br/>build-up model?}
    B -->|partial| C[QES module, Reckon,<br/>Quantbit, BuildSuite]
    B -->|UK fit-out rules| D[none: no wastage + pack<br/>rounding for boards, studs]
    A2{How can Claude<br/>reach ERPNext?} -->|fits rule 6| E[Built-in MCP /api/v2/mcp<br/>or ffc on estimator's PC]
    A2 -->|breaks rule 6| F[Jarvis, Raven AI, HUF,<br/>changAI: model on server]
    C --> G[Own small app:<br/>4 doctypes + plain checks<br/>guess 6-10 work items]
    D --> G
    E --> G
```

- **No Frappe app does AI estimating.** None of the 30-odd apps checked has a model that reads drawings or bills and
  drafts priced lines. The AI apps are general chat, query, OCR or agent runtimes.
- **No app has UK fit-out build-ups.** Several have rate analysis (components x quantity factor, overhead, markup).
  Only one (Reckon) has wastage % per component. None rounds to whole boards, lengths or packs, as our engine does.
- **Best ideas to learn from:** the QES estimating module in mradul010/construction_management (MIT, versioned
  build-ups, pricing scenarios, immutable tender revisions, award baseline to budget), Reckon-Constructions (rate
  analysis and measurement sheets; no licence, ideas only), and BuildSuite Core (MIT, studied in W1.6).
- **AI access that fits rule 6:** the built-in Frappe MCP server, or the MIT `ffc` CLI and local MCP server on the
  estimator's machine. Both keep the model on the client side, on the firm's own Claude plan. In-server agent apps
  (Jarvis, Raven AI, HUF, changAI) run model calls from the server: they do not fit.
- **Verdict:** none fits as is. A small app of our own is the likely path (section 5). Size guess: 6-10 work items.

## 2. Construction and estimating apps (new since W1.6)

Stars, commits and dates from GitHub and a local clone (code read as data, not run). "Tests" = test files.

| App | Licence | Last commit | ERPNext | What it does for estimating | AI | Maturity | Fit |
|---|---|---|---|---|---|---|---|
| [mradul010/construction_management](https://github.com/mradul010/construction_management) [S1] | MIT (template copyright line) | 2026-12-04 | v16 | "QES" module: estimating resource, resource rate with price evidence, activity with versions (a build-up), estimate, pricing scenario and cost heads, estimate revision (frozen when issued), tender BoQ snapshot, BoQ import with column mapping, awarded baseline, execution budget, budget vs actual | No | 170 commits since 2026-06, 8 authors, 2 stars, ~34,900 Python lines, 311 test files | **Partial**: best estimating model found and reusable (MIT), but UAE/India terms and no wastage or pack rounding confirmed |
| [TechwithZakir/Reckon-Constructions](https://github.com/TechwithZakir/Reckon-Constructions) [S2] | **None** (README: copyright a company; all rights reserved) | 2026-11-25 | v16 | Rate analysis: components with item, quantity factor, unit, **wastage %**, unit rate, rate source; overhead % and markup % to a proposed rate; assemblies; measurement sheet rows (L x W x H x count x factor, sign) with formula templates; BoQ with sections; variations | No. README: "Build deterministic, auditable calculations before any AI-assisted features" | 56 commits since 2026-09, 1 author, 0 stars, ~5,200 Python lines, 29 test files | **Partial**: closest to our build-up model, but no licence (ideas only) and young |
| [QuantbitERP/Quantbit-Construction-Management](https://github.com/QuantbitERP/Quantbit-Construction-Management) [S3] | MIT (template copyright line) | 2026-10-09 | v16 | BoQ with BoQ items (contract, internal and actual rate per line), BoQ rate analysis (component, qty, unit, %, source, rate), BoQ revision; drawing register, transmittals, RFIs; progress claims | No | 303 commits since 2026-04, 11 authors, 5 stars, ~17,800 Python lines, 87 test files | **Partial**: plain rate analysis, no wastage or rounding; strong on drawings and claims, which we do not need yet |
| [girumtibebu/commercial_planner](https://github.com/girumtibebu/commercial_planner) [S4] | MIT | 2026-11-30 | v16.6+ | Cost plan per quotation (a cost tree under each quote line), quote templates with cost lines, frozen versions (Quotation, Sales Order, Budget, Forecast), sync to a draft Quotation | No | 17 commits since 2026-10, 3 authors, 0 stars, ~5,500 Python lines, 67 test files | **Partial**: good idea for quote-to-budget, no rate library or build-up |
| [MohamedElrefae/constructionerp](https://github.com/MohamedElrefae/constructionerp) [S5] | MIT | 2026-12-09 | v15/16 (not confirmed which) | BoQ cost analysis, resource price history, payment certificates, variation orders, plant; Arabic and English | No (its MCP server and agent files are coding tools for the developers) | 640 commits, 7 authors, 3 stars, ~150k Python lines, 2,834 test files | **No**: Egypt-style certificate focus; README says work happens in a private repo |
| [cepho/construction_management_suite](https://github.com/cepho/construction_management_suite) [S6] | README badge says MIT; no licence file | 2026-05-20 | v15 | BoQ, BoQ template, rate analysis, cost estimation, cost codes, budget, retention, subcontracts. README names interior fit-out | No | 3 commits on one day, 1 author, 11 stars, ~1,900 Python lines, 0 tests; install line points at another repo | **No**: thin scaffold, untested |
| [Asgar0304/erpnext-contracting-suite](https://github.com/Asgar0304/erpnext-contracting-suite) [S7] | MIT (template) | 2026-09-29 | v15 | README: RFQ, estimation sheet, revisions, project quotation, project; names fit-out | No | 1 commit, 264 Python lines, no doctypes found | **No**: a shell |
| [mrhj26ali/buildpolaris_bff](https://github.com/mrhj26ali/buildpolaris_bff) [S8] | AGPL-3.0 | 2026-11-23 | v16 | Construction back end; estimating content not confirmed | Yes: a separate AI/RAG sidecar over REST/MCP | 88 commits, 0 tests | **No**: AGPL and AI on a server |
| [zuilsoft03/erpnext_construction_ph](https://github.com/zuilsoft03/erpnext_construction_ph) [S9] | None | 2026-10-05 | v15/16 (not confirmed) | Philippines progress billing | No | 1 commit, 546 tests | **No**: billing only, other country |
| [yassinidyhya/construction_ERP](https://github.com/yassinidyhya/construction_ERP) [S10] | MIT | 2026-09-25 | not confirmed | Site reports and cash; no estimating | No | 16 commits | **No** |
| BuildSuite Core (studied in W1.6) [S11] | MIT | 2026-12-04 (no change since W1.6, commit 56a448c) | v16 | Rate master, assemblies, BoQ revisions, BoQ to bid to budget. A team member on the forum (16 Nov 2026): no client progress billing yet | No | 1,560 commits; Frappe Incubator project | **Partial** (as in W1.6) |

Also seen, too small or dead to matter: what-the-sherlock/BOQ-Manager-Frappe (3 commits, 2025), amet123/ERPNext-
Construction-Module (3 commits, 2026-05), two tender apps from 2019-2020 (ErpNext_V12_TenderMangement,
tender_management), a fork of BuildSuite for Azerbaijan, and QuantbitERP/ProcurexBundle (procurement, not estimating;
not studied).

Closed or paid, no code to check: a v15 "Construction ERP" with tender, BoQ, WBS, budget and progress billing, sold
as a commercial product, no public repo (forum, 10 Jun 2026) [S12]; a paid build-to-order "construction site
management" app for v15/v16 with "BOQ cost estimation", 2-4 week delivery (vendor page via web search; details not
confirmed) [S13].

**Frappe Cloud Marketplace** (~400 apps) [S14]: the only construction BoQ app is EPCForge (studied in W1.6). No
listed app does estimating with AI.

**Forum signal** [S15]: a small construction and interior-finishing firm asked (24 Oct 2026) what ERPNext for its
needs would cost. Replies: most of it is set-up of standard ERPNext plus "a few custom doctypes" or "a small custom
app"; the hard part is getting the site team to use it; phase it. No reply named an estimating app.

## 3. AI and LLM apps for Frappe (new facts)

None does construction estimating. "Could it?" means: could it draft priced lines if we gave it a rate library.

| App | Licence | Last commit | Where the model runs | Could it estimate? | Maturity | Fit (rule 6) |
|---|---|---|---|---|---|---|
| [nasroykh/foxmayn_frappe_cli](https://github.com/nasroykh/foxmayn_frappe_cli) (`ffc`) [S16] | MIT | 2026-10-25 | **Client side**: a CLI, local MCP server and desktop app on the user's machine, calling Frappe REST. Read-only by default, per-site allow and deny lists, approvals, dry runs, local JSONL audit log. Works with Claude Desktop and Claude Code | Yes, as Claude's hands: Claude reads the drawings, `ffc` writes Draft lines | 179 commits, 16 stars | **Good**: plain REST to the server, model on the firm's plan |
| Frappe built-in MCP server (W1.6) [S17] | MIT (in Frappe core) | in core | Client side; the server only runs tools with the user's own permissions | Yes, same as above | Core | **Good** (already chosen path in W1.6) |
| [frappe/mcp](https://github.com/frappe/mcp) standalone app [S18] | MIT | 2026-10-27 | Client side | Yes | 171 stars | **No longer**: README marks it deprecated for the built-in server |
| [aerele/jarvis](https://github.com/aerele/jarvis) [S19] | AGPL-3.0 | 2026-12-09 | **On the server**: an agent runtime; Claude Pro/Max signs in through a browser relay into a Claude CLI on the server (code comment in `jarvis/hooks.py`); ChatGPT via Codex sign-in; Gemini by key. File Box reads documents into drafts; Approval Board; skills, macros, triggers | Generic: could draft documents from a price list; no estimating logic | 6,550 commits, 27 authors, 116 stars, 35 Marketplace installs, Frappe 15/16 | **No**: model runtime on our server; AGPL. Whether a consumer plan may be used from a server is not confirmed |
| [frappe/flow](https://github.com/frappe/flow) (old separate app) [S20] | AGPL-3.0 | 2026-08-12 | Server | Generic | 357 commits, 89 stars | **No**: replaced by Flow in core (W1.6) |
| [ERPGulf/changai](https://github.com/ERPGulf/changai) [S21] | MIT | 2026-11-29 | Server (text to query, own embedding model, v3 in work) | No: answers questions about data | 481 commits, 85 stars | **No** |
| [tridz-dev/huf](https://github.com/tridz-dev/huf) [S22] | AGPL-3.0 | 2026-11-29 | Server: self-hosted multi-agent runtime with RAG | Generic | 6,058 commits, 129 stars | **No** |
| [The-Commit-Company/raven](https://github.com/The-Commit-Company/raven) (Raven AI) [S23] | AGPL-3.0 | 2026-12-09 | Server: agents call "your own OpenAI or compatible provider" | Generic | 4,724 commits | **No** |
| [soumyasethy/lazychat-erpnext](https://github.com/soumyasethy/lazychat-erpnext) [S24] | MIT | 2026-05-28 | Browser: own key kept in the browser; writes need an "apply" click | Generic | 22 stars, ERPNext 15 | Partial: idea of apply-gated writes is good; key-in-browser is not our plan model |
| [navdeepghai NextAssist](https://github.com/navdeepghai/nextassist) [S25] | MIT | 2026-04-13 | Server (OpenAI, Claude or Gemini by key; RestrictedPython) | Generic | 14 stars | **No** |
| [byt3crafter ERPNext Copilot](https://github.com/byt3crafter/erpnext-copilot) [S25] | MIT | 2026-04-11 | Server, by key | Generic | 22 stars | **No** |
| [amsys/crema](https://github.com/amsys/crema) [S25] | MIT | 2026-12-09 | Server: OCR and document extraction into records | Could read a priced supplier list into rates; not drawings | 4 stars | Partial idea; server-side model |
| [john-broadway/pacioli](https://github.com/john-broadway/pacioli) [S25] | AGPL-3.0 | 2026-12-05 | Governance layer for AI touching the books | No | 8 stars | No; idea of an audit trail is useful |
| [rakeshgangwar/erpnext-mcp-server](https://github.com/rakeshgangwar/erpnext-mcp-server) [S26] | MIT | 2026-04-25 | Client side (TypeScript, 11 tools) | As Claude's hands | 131 stars | Partial: older; built-in server now does this |

Other AI apps on the Marketplace (ChatNext, Ask ALYF, Noviz, Sales AI, Next AI, OpenAI Integration, InstaGPT, Doc
Intelligence, AI invoice importers, AI Translate and others) are chat, OCR or text helpers. None does estimating [S14].
Older: Kai (2024), Doppio Bot (2023), next_ai (custom non-commercial licence).

**Claude skills worth knowing** (not Frappe apps):
- [kuikiun/qs-skills](https://github.com/kuikiun/qs-skills) [S27]: MIT, 19 Claude Code skills for Australian
  measurement rules (ANZSMM 2018, ACMM), last commit 2026-05-02, 4 stars. Same idea could hold UK measurement steps,
  citing NRM by section number only, never its text.
- [Impertio-Studio Cross-Tech AEC skill package](https://github.com/Impertio-Studio/Cross-Tech-AEC-Claude-Skill-Package)
  [S28]: MIT, 9 stars, 2026-03-30; a skill `crosstech-impl-ifc-erpnext-costing` (IFC model quantities to ERPNext
  costing). Relevant to the 3D input level (W2.29).

## 4. Where I looked

- GitHub search (repos and code) for frappe or erpnext with: boq, bill of quantities, rate analysis, estimat*,
  tender, construction, fit-out, interior, quantity survey; then for frappe or erpnext with ai, llm, mcp, agent.
- [awesome-frappe](https://github.com/gavindsouza/awesome-frappe) [S25]: no construction or BoQ entries.
- Frappe Cloud Marketplace [S14], Frappe Incubator.
- discuss.frappe.io search (construction, BoQ, estimation, tender, rate analysis, AI estimating) [S12, S15].
- Clones: code read as data, grepped for openai, anthropic, litellm, gemini and llm; doctype JSON read for fields.
- One public repo plans take-off for a named real fit-out firm. Not linked here (rule 1).

## 5. If none fits: what a small app of our own would need

None fits, so this is the outline. The idea: ERPNext holds the rate library and the draft estimate; Claude, on the
firm's own plan and on the estimator's machine, reads the drawings and fills Draft lines; plain code on the server
re-checks every number. Nothing is sent: an estimator checks and approves.

```mermaid
flowchart LR
    DR[Drawings, specs,<br/>tender bill] --> CL[Claude on firm's plan<br/>estimator's PC]
    CL -->|MCP /api/v2/mcp or REST v2<br/>user's own permissions| EL[Estimate Line<br/>status Draft]
    RL[Rate Library] --> BU[Build-up]
    BU --> EL
    EL --> V[validate: plain code<br/>recompute, flag]
    V --> ES[Estimate<br/>Draft]
    ES --> H{Estimator<br/>checks}
    H -->|approve| QT[ERPNext Quotation<br/>draft, never sent by us]
    H -->|fix| EL
```

**Doctypes** (names are a sketch):

| Doctype | Key fields | Idea taken from |
|---|---|---|
| Rate Library Item | resource (Item link), kind (material, labour, plant), unit, rate, pack size, source (price list, supplier quote ref), effective date; old rates kept | our rate library; QES resource rate with price evidence |
| Build-up | output unit (m, m2, nr), version, components: resource, quantity per output unit, wastage %, round to pack (yes/no); labour hours per unit x labour rate | our `engine.py` `build_up`; Reckon rate analysis and assembly; QES activity versions |
| Estimate | job, revision, status (Draft, Checked, Issued), prelims, overhead %, markup %, option (d2/d3 level), frozen copy when issued | QES estimate revision; commercial_planner frozen versions |
| Estimate Line | description, quantity, unit, Build-up link, rate, amount, source ref (sheet and grid or spec clause), confidence, needs-check flag, not-priced reason | our estimate.json lines and `not_priced` |

**How Claude fills it.** Claude Code or Claude Desktop on the estimator's machine connects to the site's built-in MCP
server (or `ffc`, or REST v2) with that estimator's own API key or sign-in. It reads the drawings, then creates or
updates Estimate Lines in Draft only: quantity, unit, Build-up choice and a source ref per line. It never sets the
rate by hand; the server works it out. No model and no API key for a model sit on the server (rule 6).

**What plain code checks** (a Frappe `validate` hook, reusing our engine's ideas; ported, not imported, as the server
app is its own package):
- Recompute each line from its Build-up and the Rate Library on the line's date: quantity x factor x (1 + wastage),
  rounded up to whole packs (`engine.py` `packs_needed`), money to 2 places (`money`), quantities to 3 (`qround`).
- Check the library (`check_library`): every resource has a unit and a rate; units match the Build-up.
- Block a line with no source ref or no Build-up from leaving Draft; list them like `not_priced`.
- Add prelims per job (`job_prelims`), overhead and markup, totals.
- A role rule: only an estimator role can move an Estimate out of Draft. Issued revisions are frozen.
- Make the ERPNext Quotation from an approved Estimate as a draft; our `erpnext_read.py` already reads one back
  (`quotation_to_estimate`), so a round-trip test is cheap.

**Size (a guess, not a plan):** about 6-10 work items. Roughly: doctypes and fixtures (1-2), validate and recompute
with tests from our engine's cases (2), Estimate to Quotation and revisions (1-2), MCP/REST fill by Claude with a
mock job and a check list (1-2), install on a test site and one past job run end to end (1-2). AGPL apps (Jarvis,
Raven, buildpolaris): ideas only, never code. Reckon: ideas only (no licence). MIT apps (QES module, Quantbit,
BuildSuite, commercial_planner): code may be reused with their notice kept.

## Sources

All seen 9 Dec 2026.

| Ref | Source |
|---|---|
| S1 | https://github.com/mradul010/construction_management (clone, commit 8759ffa) |
| S2 | https://github.com/TechwithZakir/Reckon-Constructions (clone, commit 573f24b) |
| S3 | https://github.com/QuantbitERP/Quantbit-Construction-Management (clone, commit 70b6740); linked from forum topic 164265 |
| S4 | https://github.com/girumtibebu/commercial_planner (clone, commit f966b97) |
| S5 | https://github.com/MohamedElrefae/constructionerp (clone, commit e83e3d5) |
| S6 | https://github.com/cepho/construction_management_suite (clone, commit 758a29c) |
| S7 | https://github.com/Asgar0304/erpnext-contracting-suite |
| S8 | https://github.com/mrhj26ali/buildpolaris_bff |
| S9 | https://github.com/zuilsoft03/erpnext_construction_ph |
| S10 | https://github.com/yassinidyhya/construction_ERP |
| S11 | https://github.com/BuildSuite-io/buildsuite_core ; https://frappe.io/incubator/project/BuildSuite ; https://discuss.frappe.io/t/162956 |
| S12 | https://discuss.frappe.io/t/162956 (Construction ERP, 7 Jun 2026); https://discuss.frappe.io/t/159614 |
| S13 | https://ecosire.com/apps/erpnext/erpnext-construction-site-management (via web search; not confirmed) |
| S14 | https://cloud.frappe.io/marketplace |
| S15 | https://discuss.frappe.io/t/165374 |
| S16 | https://github.com/nasroykh/foxmayn_frappe_cli |
| S17 | [oss-study-erpnext.md](oss-study-erpnext.md) |
| S18 | https://github.com/frappe/mcp |
| S19 | https://github.com/aerele/jarvis ; Frappe Cloud Marketplace listing |
| S20 | https://github.com/frappe/flow |
| S21 | https://github.com/ERPGulf/changai |
| S22 | https://github.com/tridz-dev/huf |
| S23 | https://github.com/The-Commit-Company/raven |
| S24 | https://github.com/soumyasethy/lazychat-erpnext |
| S25 | https://github.com/gavindsouza/awesome-frappe (README) and the repos it links |
| S26 | https://github.com/rakeshgangwar/erpnext-mcp-server |
| S27 | https://github.com/kuikiun/qs-skills |
| S28 | https://github.com/Impertio-Studio/Cross-Tech-AEC-Claude-Skill-Package |
