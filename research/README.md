# Research

Every price and feature claim has a source and the date seen (4 Dec 2026). No firm or person is named
(ADR 0001).

| Report | What |
|---|---|
| [erp-comparison.md](erp-comparison.md) | ERPNext vs Odoo Community vs Odoo Enterprise for a ~150-person interior fit-out subcontractor: 11 scored points, yearly cost at 25 and 50 users, set-up, partners, risks, recommendation |
| [estimating-tools.md](estimating-tools.md) | Estimating and bidding after the take-off: AI take-off rivals, interiors estimating tools, construction suites, price books and licences, 2-3 stacks |
| [interiors-tools-landscape.md](interiors-tools-landscape.md) | W1.3 market scan for interiors: tools that turn m and m2 into boards, studs, track and labour (manufacturers, merchants, software); AI estimating; ERPNext Flow, Odoo and open-source AI estimating, and any Anthropic link; corrects the "no UK tool" claim |
| [trials-and-anthropic-lists.md](trials-and-anthropic-lists.md) | W1.4 trial access for every product in the two reports above (free trial, free tier, open source and self-host, 1-month cost, signup, API/export for automatic checks); what Anthropic's own lists (customers, connector and plugin directory, partners, MCP Registry, AWS) show for construction, estimating and ERP, incl. Frappe |
| [oss-study-erpnext.md](oss-study-erpnext.md) | W1.6 static code study of open-source ERPNext pieces: Frappe built-in MCP server, Frappe Flow, EPCForge, BuildSuite Core, Frappe Assistant Core; how each prices a BoQ (rate build-up, assemblies, BoQ to budget), how the AI/MCP parts work and are guarded, UK fit, licences, what to reuse; OCA construction in two lines |
| [erpnext-apps-estimating.md](erpnext-apps-estimating.md) | W2.32 scan of Frappe / ERPNext apps for estimating and AI estimating (GitHub, Marketplace, forum, awesome-frappe): construction BoQ and rate-analysis apps, AI and MCP apps and where their model runs, fit for us; outline of a small app of our own (doctypes, Claude fills Drafts via MCP, plain-code checks, size guess) |
| [oss-study-estimating.md](oss-study-estimating.md) | W1.5 static code study of Bidwright and OpenConstructionERP (both AGPL-3.0): data model, how a quantity becomes a price (assemblies, labour units, waste, markups, rounding) with formulas by file, take-off method, where AI is used and how code checks it, UK fit, quality signs, licence, ideas to reuse for an interiors rate build-up engine |
| [oss-test-oce-drawings.md](oss-test-oce-drawings.md) | W2.27 live test of OpenConstructionERP on 30 sheets of 4 past jobs: how its take-off flow works (scale from text, PDF lines, AI reader, proposals, human check), each step of the test with cost and result, lessons for our take-off |
| [oss-test-bidwright-drawings.md](oss-test-bidwright-drawings.md) | W2.28 live test of Bidwright on the same 30 sheets: its two AI paths (one-shot reader, takeoff agent with tools), plain-code scale finder, the too-dense limit on real sheets, results and lessons |
| [model-test-revit.md](model-test-revit.md) | W2.29 live test of reading a past job's Revit 2021 model without Revit (open-source rvt-rs to IFC): rooms, doors and walls checked against the schedules and plan PDFs, wall type codes equal quote lines, what it means for the 3D input level |
| [erpnext-pricing-test.md](erpnext-pricing-test.md) | W2.31 live test on a local ERPNext v16: past job C's sent quote re-priced with the firm's own rates and quantities (items, price list, prelims BOM, draft Quotation); % delta per line and total at money precision 2 and 3; what ERPNext cannot hold (rate-only, excluded and TBC lines, sections, provisional sums); lessons for direction 2 vs our own small app |

Trial of the two ERPs on a mock job: [trial results](../requirements/trial-results.md).
