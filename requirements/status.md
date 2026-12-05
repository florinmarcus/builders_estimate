# Status

4 Dec 2026. Repo set up (W1.0): rules, architecture, flow map, hooks, where/index/next_id tools.

| Item | State |
|---|---|
| W1.0 Repo set-up | done |
| W1.1 ERPNext and Odoo Community trial | done |

W1.1 (4 Dec 2026): ERPNext v15 and Odoo 19 Community installed from source and run on a mock fit-out job.
Both carry the money flow (quote, order, project, purchases, timesheets, invoices). Neither covers variations,
applications for payment, notices, retention or CIS without custom work. ERPNext has project budgets; Odoo Community
has the UK VAT chart with domestic reverse charge. ERPNext desk UI not tested (P2).
[Trial results](trial-results.md).

W1.3 (4 Dec 2026): market scan. The "no UK tool" claim was wrong: Quofix, Nexley, KOPE and merchant calculators turn
m and m2 into materials. ERPNext v16.60 has Frappe Flow (AI, alpha/beta, bring your own key; Anthropic is one
provider) and an MCP server; no Anthropic sponsorship found. Bluebeam Max links Claude via MCP.
[Landscape](../research/interiors-tools-landscape.md).

W1.4 (4 Dec 2026): trial paths for about 60 products; 10 open source (Bidwright, OpenConstructionERP, ERPNext and
apps, Odoo Community). Anthropic's connector directory (1,285 entries) has one construction-estimating connector,
Verisk XactRestore (US restoration). Bluebeam, Procore, Frappe/ERPNext are not on Anthropic's pages.
[Trials](../research/trials-and-anthropic-lists.md).

W1.5, W1.6 (4 Dec 2026): static code studies of open-source tools. Methods worth learning: BuildSuite Core (rate
library, assemblies, BoQ to budget; MIT), OpenConstructionERP (Decimal engines, waste, cutting optimisers; AGPL),
Bidwright (assemblies, labour units, audit ledger, draft checks; AGPL). Reuse ideas, not AGPL code or data.
[Estimating study](../research/oss-study-estimating.md), [ERPNext study](../research/oss-study-erpnext.md).

W1.7, W1.8 (5 Dec 2026): ERPNext v16 live on AWS (mock data). A sample fit-out estimate runs end to end by script:
items, rate build-ups (BOM), quote £36,437.54 net with reverse charge, sales order, project, budgets by cost head,
RFQ, supplier quote, draft PO. Same total as the plain-sums model. Learnings in `knowledge/erpnext/` (24 gaps).
W1.9: one EC2 runs ERPNext, OpenConstructionERP and Bidwright. ERPNext login links now https (P12 fixed), so Claude can connect by OAuth.

Next: Florin decides on ADR 0002 (proposed); demos of Quofix and Nexley; the firm's documents and estimates.
