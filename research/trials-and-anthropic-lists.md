# Trials for every product we know, and Anthropic's own lists

Date: 4 Dec 2026. All pages seen on 4 Dec 2026. Numbers in [brackets] point to the Sources list. Work item W1.4.
Products come from [interiors-tools-landscape.md](interiors-tools-landscape.md) and
[estimating-tools.md](estimating-tools.md).

**Goal.** Florin wants hands-on trials, not demos. We test each product on our own mock jobs and check the results
with our own tools. This report says how to get in, what one month costs for one user, and what output we can read by
script.

**Rules used.** Vendor pages beat listings (Capterra, GetApp and the like); the table marks listing-only facts with
"(listing)". "Not confirmed" (nc) means no public source found. Prices as shown, ex VAT unless the source says
otherwise. Nobody was contacted and no account was opened.

---

## 1. Summary table

Key. **OSS** = open source (licence). **Trial path**: what we do to get hands-on use. **1-month cost**: for 1 user, to
trial for one month; "£0" means a free trial or plan covers it. **Evaluate**: how we would check it with our mock jobs
and scripts. **Hands-on?**: Yes = self-serve trial or free tier; Call = trial starts with a call or form; Demo = demo
or quote only (no hands-on found).

### 1.1 Open source (we can run these ourselves)

| Product | OSS | Self-host in a Linux container | Trial path | 1-month cost | Evaluate |
|---|---|---|---|---|---|
| **Bidwright** (AI estimating) | **Yes, AGPL-3.0-only** [1] | Yes: Docker Compose files in repo; needs Postgres + pgvector, Redis, Ollama; macOS/Linux install script [1] | Clone, `docker compose up` | £0 + our model key (Anthropic, OpenAI, etc.) [1] | Its **MCP server** (point Claude Code at it); PDF quotes; CSV/xlsx export nc [1] |
| **OpenConstructionERP** (BoQ, take-off, AI cost matching) | **Yes, AGPL-3.0** (commercial licence offered) [2] | Yes: Docker quickstart; Linux .deb / AppImage; systemd guide [2] | Clone, Docker; "Live demo" link on openconstructionerp.com [2] | £0 + our model key | **REST API**; export Excel, CSV, PDF, GAEB XML; NRM 1/2 rule sets [2] |
| **ERPNext v16 + Frappe Flow** (ERP, AI agents) | **Yes**: ERPNext GPL-3.0 [3]; Flow MIT; frappe_docker MIT [4] | Yes: `docker compose -f pwd.yml up -d` (demo only, no custom apps) [4]; full setup for apps | Self-host free, or Frappe Cloud **14-day free trial** [5] | £0 self-host; Frappe Cloud from US$10/mo [5] | REST API + built-in MCP server `/api/v2/mcp` (see earlier report) |
| **EPCForge** (ERPNext BoQ app) | Yes, MIT (earlier report) | Yes, as a Frappe app on the full Docker setup | Install on our ERPNext | £0 | ERPNext REST |
| **BuildSuite Core** (ERPNext construction) | Yes, MIT (earlier report) | Yes, as a Frappe app | Install on our ERPNext | £0 | ERPNext REST |
| **Raven** (chat + AI agents on Frappe) | Yes, AGPLv3 (earlier report) | Yes, as a Frappe app | Install | £0 + model key | ERPNext REST |
| **Frappe Assistant Core** (MCP server for ERPNext) | Yes, AGPL-3.0; FAC Chat is paid SaaS (earlier report) | Yes, as a Frappe app | Install | £0 | MCP |
| **changAI** (ERPNext chatbot) | Licence nc | nc | nc | nc | nc |
| **Odoo Community** (+ OCA budget apps) | Yes (Community licence not re-checked today); OCA budget app LGPL-3 (earlier report); AI app is in paid Odoo, Community nc (earlier report) | Yes (Odoo publishes images; not checked today) | Self-host; or Odoo Online **One App Free** (1 app, unlimited users) [6]; trial, no card [7] | £0 (One App Free or self-host) | External API on Custom plan [6]; XML-RPC/JSON-RPC (not checked today) |
| **ConstructClaw**, **construction-mcp** | GPL-3.0; MIT (earlier report) | Small, young repos; nc | Clone | £0 | MCP (construction-mcp) |

### 1.2 Commercial: UK interiors and AI estimating

| Product | Trial path | Free tier | 1-month cost (1 user) | Signup needs | API / export for automatic checks | Hands-on? |
|---|---|---|---|---|---|---|
| **Quofix** | Trial nc [8] | Pay per package £9.99 [8] | **£9.99** (one package) or £49.99 QuoPro | nc | **CSV** + Excel workbook + Cubit import CSV [8]; API not mentioned | Yes (pay per use) |
| **Nexley** | **7 days free**, starts with a 20-min setup call [9] | No | £0 for 7 days; **£799** for a full month, monthly rolling [9] | Setup call [9] | BoQ as **.xlsx** [9]; API not mentioned | Call |
| **KOPE** | "Book a demo" only [10] | No | nc | Demo | Tekla import named; exports nc [10] | Demo |
| **Drywall Easy Estimate** | "Free trial" offered; length nc [11] | nc | nc (pricing page 403 earlier) | nc | Excel desktop file [11] | Yes (length nc) |
| **Chalkstring** | **30 days free**, full estimating + take-off [12] | No | **£0** (worth "£167+/user/month") [12] | Form; UK specialist contractors only; send a sample of rates; **no card** [12] | Export / API nc | Call (setup) |
| **Zigaflow** | **14 days free** [13] | No | £0 trial; then £79/mo Essentials (1 user) [13] | Card nc | **API add-on £99/mo incl. an MCP server** [13] | Yes |
| **AI QS** | MAX: **7 days free**; free account; pay per BoQ [14] | Free account + chat [14] | £59 MAX, or **£150** per BoQ [14] | **Card via Stripe** for MAX trial [14] | BoQ as **.xlsx** + .docx report [14]; API not mentioned | Yes |
| **MyQS** | Free plan (sample tools, no credits) [15] | Yes, £0, **no card** [15] | **£20** Pay as you go (12 credits) [15] | Register; no card for free plan [15] | Multi-tab **Excel** + PDF BoQ; take-off Excel [15]; API not mentioned | Yes |
| **PricingPro** | Free plan + **14-day trial** on paid [16] | Yes: 1 estimate/month [16] | £0 trial; then £79.99/mo [16] | **No card** [16] | PDF; **REST API on Enterprise only** [16] | Yes |
| **Judge Ceilings / Bay Drywall calculators** | Free web tools (earlier report) | Yes | £0 | None | No export; screen only. Use as a hand check | Yes |
| **Siniat calculator** | Page 404 (earlier report) | – | – | – | – | No |
| **Rigips System Search** (DE) | Free web nc (earlier report) | nc | nc | nc | nc | nc |
| **British Gypsum White Book selector** | Free web pages (earlier report) | Yes | £0 | None | Component lists on screen; no export | Yes (reference) |

### 1.3 Commercial: take-off tools

| Product | Trial path | Free tier | 1-month cost (1 user) | Signup needs | API / export | Hands-on? |
|---|---|---|---|---|---|---|
| **Bluebeam Revu (incl. Max)** | **14 days free, Max plan** [17] | No | £0 for 14 days; then annual only, Max £588/yr (earlier report) [18] | **Work email**; region; **no card**; no phone asked [17] | Quantity Link to Excel (Complete+); Studio API; **Max has an MCP server for Claude Desktop** (Revu 21.9+) [19] | Yes |
| **Kreo** | **7-day trial** on Essential, Pro, Business; pilots "1 month on Pro" [20] | No | £0 for 7 days; no monthly plan; annual from US$1,200 (Essential) as served to us today (GBP prices seen in the earlier report) [20] | Essential/Pro paid by card [20] | Excel import/export all plans; **API on Business, add-on on Pro** [20] | Yes |
| **Togal.AI** | "Try Now" leads to "book your demo" [21] | No | US$299/mo billed yearly [21] | Demo | Not mentioned [21] | Demo |
| **On Center OST / Quick Bid** | "Free Trial" link (Takeoff BOOST), length nc; demo also offered [22] | No | nc | Form | nc | Call |
| **PlanSwift** | **14 days free, no card**, full Core with AI [23] | No | £0 for 14 days; ~US$2,000/yr (listing) [23] | Download (Windows) [23] | Excel export (not checked today) | Yes |
| **STACK** | **Free version** of Takeoff & Estimate [24] | Yes [24] | £0 (free version); paid US$299/user/mo [24] | Card nc | API via partner request [24] | Yes |
| **RIB CostX** | Quote / demo only [25] | No | nc | Form | CostXL Excel link (earlier report) | Demo |
| **Buildsoft Cubit** | **14-day free trial** [26] | No | £0 for 14 days | nc | Excel (not checked today) | Yes |
| **Groundplan** | **7-day free trial** (Xero App Store) [27] | No | £0 for 7 days; US$75/mo (listing, earlier report) | nc | Quantities to a Xero quote [27] | Yes |
| **Beam AI** | No trial found (listings) [28] | No | US$8,000/yr per trade (third-party review) [28] | Quote | nc | Demo |
| **Countfire** (not a fit) | 7 or 14 days, no card (listings disagree) [29] | No | £0 | No card | nc | Yes |

### 1.4 Commercial: estimating suites, accounts, other

| Product | Trial path | Free tier | 1-month cost (1 user) | Signup needs | API / export | Hands-on? |
|---|---|---|---|---|---|---|
| **Causeway Estimating** | Listing says free trial, no card; vendor page nc [30] | No | nc | nc | API unresolved (earlier report) | nc |
| **Access ConQuest + Coins** | Demo, 4-min video, demo library; trial "not available" (Capterra) [31] | No | Quote | Form | nc | Demo |
| **Eque2 EValuate** | Listing says free trial; length nc [32] | No | £5,850 per user one-off (listing) [32] | nc | nc | nc |
| **Esti-mate** | **20-day free trial** [33] | No | £0 for 20 days | nc | Excel nc [33] | Yes |
| **Archdesk** | Price wizard + "Book a Demo"; no trial mentioned [34] | No | Quote [34] | Form | Accounting/ERP sync; API nc [34] | Demo |
| **Procore** (incl. Estimating) | Demo + quote by annual construction volume; no trial [35] | No | Quote | Form | Procore API (not checked today) | Demo |
| **Payapps** | First application free each month (self-manage) [36] | Yes [36] | £0, or £32/mo Basic [36] | nc | nc | Yes |
| **Integrity Evolution Mx** | Listing says trial; demos [37] | No | £500/user/mo (listing, basis unclear) [37] | nc | nc | nc |
| **EstimatorXpress (HBXL)** | **14 days, no card** (third-party; vendor phone line) [38] | No | £0 for 14 days | Windows only [38] | nc | Yes |
| **Buildxact** | **14-day trial**, full features [39] | No | £0 for 14 days; £99/mo Entry (listing) [39] | nc | Xero/QuickBooks links (earlier report) | Yes |
| **Buildertrend** | **No free trial**; demos only (vendor FAQ) [40] | No | Quote | Demo call | nc | Demo |
| **Clear Estimates** (US data) | **30 days, no card** [41] | No | £0; then US$79/mo [41] | No card [41] | Third-party MCP server in the MCP Registry (`dev.cotlet/clear-estimates`) [56] | Yes |
| **Estimator360** | Sources disagree (21-day vs none) [42] | No | ~US$269/mo yearly (listing) [42] | nc | nc | nc |
| **Fieldmotion** | Demo only [43] | No | £45/user/mo, **min 3 users, 36-month contract** [43] | Contract | REST API on Plus/Pro [43] | Demo |
| **Handoff** (US AI estimating) | **7 days, no card** [44] | No | £0 for 7 days; US$149/mo monthly (listing) or US$119 yearly [44] | No card | nc | Yes |
| **Xero** | **One month free** [45] | No | £0 for 1 month [45] | nc | Public API; **Xero connector listed in Claude's directory** [52] | Yes |
| **QuickBooks UK** | **30-day trial** (not with the discount offer) [46] | No | £0 for 30 days [46] | Card nc for UK | **QuickBooks connector listed in Claude's directory** [52] | Yes |
| **monday.com** | Free plan (2 seats) + **14-day Pro trial**, no card [47] | Yes [47] | £0 | No card [47] | **monday.com connector listed in Claude's directory** [52] | Yes |
| **Odoo (paid)** | See 1.1 | One App Free [6] | £0 | No card [7] | External API on Custom [6] | Yes |
| **Spon's, BCIS, Laxton's** (price data) | No trial found; BCIS: contact sales [48] | No | Spon's £185 book (earlier report); BCIS from £1,194/yr | – | Licence bars reuse (earlier report) | No |

### 1.5 What this means (judgement, not sourced)

- **Free hands-on today, no call:** Bluebeam Max (14 d), Kreo (7 d), PlanSwift (14 d), STACK (free version), Cubit
  (14 d), Esti-mate (20 d), MyQS and PricingPro (free plans), AI QS (7 d, card), Zigaflow (14 d), Handoff, Clear
  Estimates, Buildxact, all the open-source tools.
- **Hands-on after a short call or form:** Chalkstring (30 d, needs a rate sample), Nexley (7 d, setup call), On
  Center.
- **Demo or quote only (Florin's "no demos" rule blocks them):** KOPE, Togal, CostX, Access ConQuest, Archdesk,
  Procore, Buildertrend, Beam AI, Fieldmotion. Causeway, Eque2, Evolution Mx: trial claimed by listings only.
- **Cheapest month that gives a real result:** Quofix £9.99 (one package); MyQS £20; AI QS £150 (one BoQ).
- **Best for automatic checks:** Bidwright (MCP), OpenConstructionERP (REST, CSV/xlsx), ERPNext (REST + MCP), Zigaflow
  (API add-on with MCP), Kreo (API on Business), Quofix and MyQS (CSV/xlsx we can diff), Bluebeam Max (MCP, but
  desktop and document-level only).
- **Suggested eval loop:** one mock fit-out job (drawings + spec + BoQ, all made up) → each tool → export CSV/xlsx →
  a plain-code script compares quantities and rates with our own draft take-off and system library.

---

## 2. Anthropic's own lists: construction, estimating, take-off, ERP

**Correction to the brief.** The first list of "in-app registry" connectors (Bluebeam, Procore, Autodesk, CloudBuild
Estimate, Field Agent CEC, Carbon Lens) was withdrawn by the manager. It was checked from scratch below. The real
in-app registry search found only **Verisk XactRestore**.

### 2.1 Result

| Name | Where found (Anthropic page) | What it is | Fit for us |
|---|---|---|---|
| **Verisk XactRestore** | Claude connector directory: claude.com/marketplace/connectors/verisk-xactrestore [49] | "Natural-language estimating for XactRestore". 18 tools: create rooms and areas, search the construction line-item catalogue, get pricing, add line items. By Verisk Analytics; "Anthropic verified"; added May 2026; listed under Financial services; sign-in required [49] | Low: US restoration and insurance-repair estimating; needs an XactRestore account (likely) |
| **Autodesk Fusion** | Connector directory [50] | "Create, modify, and inspect CAD geometry in Fusion" | Low (product CAD, not building) |
| **Autodesk Product Help** | Connector directory [50] | Autodesk help documents | Low |
| **Trimble SketchUp** | Connector directory [50] | "Create and iterate 3D models for use in SketchUp" | Low-medium (3D massing, not quantities) |
| **Jobber** | Connector directory [50] | Field-service jobs and quotes (home trades) | Low (small trades, not fit-out) |
| **Cotality** | Connector directory [50] | Property and location data | Low |
| **AnythingMCP** | Connector directory [51] | Gateway to "SAP, weclapp, DATEV, **Odoo** ... & 180+ business APIs" | Medium: a route to Odoo; third-party guide says it also reaches Procore (not on the Anthropic page) |
| **Xero, Intuit QuickBooks, monday.com, Oracle NetSuite, Infor, Workday, SAP (dev tools), Zoho Invoice/Books** | Connector directory [52] | Accounts / ERP / project tools | Medium: accounts and job boards a subcontractor may already use |
| **Infor Industry AI for Claude, NetSuite plugins, monday plugins, QuickBooks plugins** | Plugin directory (claude.com/marketplace/plugins) [52] | ERP / accounts plugins | Low-medium |
| **IFS** (customer story) | claude.com/customers/ifs [53] | IFS "Resolve" (equipment fault diagnosis). Says IFS serves "construction and engineering" among others; the named customer is a distillery | Low |
| **Freedom Forever** (customer story) | claude.com/customers/freedom-forever [54] | US residential solar installer; permit email and submission agents on Claude; listed under Energy | Low (but shows permit/paperwork automation in a building trade) |

**Not found on any Anthropic page:** Bluebeam, Procore, CloudBuild Estimate, Field Agent CEC, Carbon Lens, Kreo, Togal,
Causeway, Access, any UK interiors or quantity-surveying product, and **Frappe / ERPNext**. Odoo appears only inside
the AnythingMCP description [51].

**Bluebeam, checked separately.** Bluebeam's own support page says Bluebeam Max includes an MCP server; you turn on MCP
in Revu (Preferences > Admin > MCP), pick Claude for Windows, and Bluebeam then shows under Connectors in the Claude
desktop app; Revu 21.9+ and a Max plan are needed [19]. It lists document search, summaries, markup edits; it does not
mention quantities [19]. It is **not** in the public web directory (claude.com/marketplace/connectors has no Bluebeam
page) [50]. So "Bluebeam works with Claude" is confirmed by Bluebeam, not by an Anthropic page.

**Procore, checked separately.** Procore's own blog (29 Oct 2026) says Procore AI runs on Amazon Bedrock, which offers
"Anthropic Claude" among other models, with agents that call tools over MCP; estimating is not mentioned [55]. No
Procore connector on Anthropic's directory [50]. Third-party Procore MCP servers exist (e.g. `dev.cotlet/procore` in
the MCP Registry [56]).

### 2.2 Official MCP Registry (registry.modelcontextprotocol.io)

This is the MCP project's public registry. Whether Anthropic runs it is not confirmed here; listing is not a review or
endorsement. Searches run on 4 Dec 2026 [56]:

- **Take-off / estimating:** `ai.aginera/preconstruction` (drawings to take-offs, schedules, estimates);
  `com.esti-maite/construction-takeoff-estimating` (measure a drawing PDF, export a priced estimate; remote MCP;
  repo github.com/nickpanagios/estimaite-mcp); `com.portravo/construction-takeoff`; `io.github.Kentucky-ai/opentakeoff`
  (load plans, set scale, measure, count, export); `io.github.jdhart81/quantity-takeoff` (auditable take-offs, waste
  rules); `com.landtakeoffs/takeoffs` (earthworks); `io.github.tresor4k/takeoffmetric-mcp` (calculators);
  `dev.cotlet/estimateone` (EstimateOne tenders); `dev.cotlet/clear-estimates`.
- **Construction admin:** `dev.cotlet/procore`; `io.github.CSOAI-ORG/construction-iso-19650-mcp` (UK BIM / ISO 19650);
  `software.brainiac/construction-commercial` (paid payment-application audit).
- **Autodesk:** `com.autodesk.aps.api/fusion-local-mcp`, `com.autodesk.aps.api/product-help-mcp`; community
  `io.github.Sam-AEC/autodesk-revit-mcp-server`.
- **Frappe / ERPNext (third parties only):** `app.awsel/erpnext`, `dev.cotlet/erpnext`, `com.crenya/frappe-mcp`,
  `io.github.muthanii/frappe_mcp`, `io.github.SajmustafaKe/frappe-dev-mcp-server`, `io.github.Belius303/frappe-inspector`,
  `io.github.DannyFiallo030503/mcp-frappe`. None from Frappe itself (Frappe's MCP server is built into v16, not listed).
- **Odoo:** about 25 servers, all third party (e.g. `com.erpipe/odoo`, `dev.cotlet/odoo`, `es.bancada/odoo-mcp`).
- **No hits:** Bluebeam, Trimble.

These are leads for hands-on trials (several are free), not confirmed products. Each needs a licence and data-handling
check before use with real tender documents.

### 2.3 Where we looked

| Place | Result |
|---|---|
| anthropic.com/customers | 308 redirect to claude.com/customers [53] |
| claude.com/customers | 299 stories; industry filters have no construction or real estate; all 300 story URLs in the sitemap scanned by name; relevant: IFS, Freedom Forever, AppFolio (property management), Tahoe Lead Removal (environmental) [53][54][57] |
| claude.com/sitemap.xml | 5,158 URLs; 1,285 connector pages, 596 plugin pages, 51 agent products; all slugs searched for construction, estimating, take-off, ERP and vendor names [57] |
| claude.com/connectors (directory page) | Shows ~30 of 1,285; categories have no construction or AEC [50] |
| claude.com/marketplace/connectors/<name> | Probed bluebeam, procore, autodesk, cloudbuild-estimate, field-agent-cec, carbon-lens, frappe, erpnext, odoo, togal, kreo: all **404**; verisk-xactrestore **200** [49] |
| claude.com/marketplace/service-partners (Claude Partner Network) | 380 partners; industry filter has no construction (nearest "Manufacturing & Industrial"); only ~12 shown, so Frappe absence not fully confirmed [58] |
| claude.com/partners, /partners/powered-by-claude, /partners/claude-on-aws | No construction, Procore, Autodesk, Bluebeam or Frappe text found [57] |
| claude.com/solutions/manufacturing | Mentions estimating and quotes for manufacturers, not construction [57] |
| claude.com/skills; github.com/anthropics/skills | General skills (docx, pdf, pptx, xlsx, design, dev); nothing on construction [59] |
| github.com/anthropics/claude-plugins-official | Plugin names not visible on the page; third-party plugins now go via claude.ai/directory [60] |
| claude.com/docs/llms-full.txt (5 MB docs dump) | No match for Bluebeam, Procore, Autodesk, XactRestore, construction, Frappe, ERPNext, take-off [57] |
| claude.ai/directory | **Failed**: 403 (bot check) |
| api.anthropic.com/mcp-registry/v0/servers | **Failed**: returns 0 servers for any query, even "slack" (probably needs sign-in) |
| registry.modelcontextprotocol.io | Worked; results in 2.2 [56] |
| AWS Marketplace search | **Failed**: search page returned navigation only, no listings [61] |
| Web search: AWS Marketplace / Bedrock + Claude + construction | No Claude take-off product found; Procore AI on Bedrock names Claude [55]; BIM Monkey (Revit drafting on Bedrock, model not named) seen in results only, not opened |
| Web search: site:anthropic.com construction | Only Anthropic's own data-centre news and job ads |

---

## 3. Gaps

- Trial length nc: Drywall Easy Estimate, On Center, Causeway, Eque2, Odoo paid trial, Quofix.
- Signup needs (company email, UK phone) are rarely stated. Only Bluebeam (work email, no phone, no card), Chalkstring
  (no card, UK specialist contractors), AI QS (card), MyQS / PricingPro / Clear Estimates / Handoff / monday (no card)
  are confirmed.
- GitHub API was blocked in this session; licences come from the repo web pages or the earlier report.
- Kreo showed US$ prices to us today; the earlier report saw GBP. Region may change the currency.
- claude.ai/directory could not be read; the in-app search covers only part of the directory (manager's note).

---

## Sources (all seen 4 Dec 2026)

1. Bidwright repo — https://github.com/braedonsaunders/bidwright
2. OpenConstructionERP repo — https://github.com/datadrivenconstruction/OpenConstructionERP
3. ERPNext repo (GPL-3.0) — https://github.com/frappe/erpnext
4. frappe_docker (MIT, pwd.yml quick start) — https://github.com/frappe/frappe_docker
5. Frappe Cloud pricing (14-day trial, from US$10/mo) — https://frappe.io/cloud/pricing
6. Odoo pricing (One App Free; Custom includes External API) — https://www.odoo.com/pricing
7. Odoo trial ("No credit card required") — https://www.odoo.com/trial
8. Quofix drylining pricing — https://www.quofix.app/drylining-pricing
9. Nexley drylining (7 days free, setup call, £799/mo) — https://nexley.ai/trades/drylining/
10. KOPE — https://kope.ai/
11. Drywall Easy Estimate — https://drywall-easy-estimate.co.uk/
12. Chalkstring 30-day free trial — https://www.chalkstring.com/estimating-30dayfree
13. Zigaflow plans — https://www.zigaflow.com/plans
14. AI QS — https://theaiqs.co.uk/
15. MyQS — https://www.myqs.ai/
16. PricingPro — https://pricingpro.co.uk/
17. Bluebeam UK trials — https://www.bluebeam.com/uk/trials/
18. Bluebeam UK pricing — https://www.bluebeam.com/uk/pricing/
19. Bluebeam support, "Set up Revu and Claude" — https://support.bluebeam.com/revu/how-to/mcp-claude.html
20. Kreo pricing — https://www.kreo.net/pricing
21. Togal.AI pricing — https://togal.ai/pricing
22. On Center walls and ceilings — https://www.oncenter.com/sub-contractor/walls-ceiling-estimating-software/
23. PlanSwift free trial — https://www.planswift.com/free-trial/ ; https://planswift.com/ ; price listing https://www.capterra.com/p/70808/PlanSwift/pricing/
24. STACK pricing — https://www.stackct.com/pricing/
25. RIB CostX pricing — https://www.rib-software.com/en/rib-costx/pricing
26. BSS Cubit FAQ (14-day trial) — https://bsssoftware.co.uk/?p=33
27. Groundplan on Xero App Store (7-day trial) — https://apps.xero.com/uk/app/groundplan
28. Beam AI listings — https://www.capterra.com/p/10017154/Beam-AI/ ; https://www.softwareadvice.com/construction/beam-ai-profile/ ; https://androidexperto.com/apps/beam-ai/
29. Countfire listings — https://www.softwareadvice.co.uk/software/17880/countfire ; https://trustradius.com/products/countfire/reviews
30. Causeway Estimating listings — https://www.softwareworld.co/software/causeway-estimating-reviews/ ; https://www.capterra.com/p/126565/Causeway-Estimating/
31. Access ConQuest demo forms and Capterra — https://www.theaccessgroup.com/en-gb/construction/form/estimating-demo/ ; https://theaccessgroup.com/en-gb/construction/landing-pages/conquest-demo-library ; https://www.capterra.com/p/227822/Access-ConQuest-Estimating-Software/
32. Eque2 EValuate listings — https://www.capterra.co.uk/software/141175/evaluate ; https://www.sourceforge.net/software/product/EValuate
33. Esti-mate (20-day trial) — https://www.estimate.co.uk/
34. Archdesk pricing — https://archdesk.com/en-gb/pricing
35. Procore pricing — https://www.procore.com/pricing
36. Payapps UK subcontractor pricing — https://www.payapps.com/uk/pricing-subcontractors/
37. Evolution Mx listings — https://www.capterra.com/p/74419/Evolution-Mx/ ; https://www.softwareadvice.co.uk/software/456997/Evolution-Mx
38. EstimatorXpress trial (third-party) — https://europeanpurpose.com/tool/hbxl-estimatorxpress ; https://calliope-herring-6hpz.squarespace.com/blog/free-trials-of-builder-estimating-software
39. Buildxact trial (help centre) and UK listing — https://help.buildxact.com/en/articles/3038681-is-the-software-i-am-using-for-trial-a-full-version-or-will-i-have-a-full-version-when-i-buy-it ; https://www.capterra.co.uk/software/173135/buildxact
40. Buildertrend FAQ (no free trial) — https://buildertrend.com/frequently-asked-questions/
41. Clear Estimates FAQ and invoicing page — https://www.clearestimates.com/faqs ; https://go.clearestimates.com/invoicing
42. Estimator360 listings — https://www.capterra.com/p/157622/Estimator360/pricing/ ; https://www.saasworthy.com/product/estimator360/pricing
43. Fieldmotion pricing — https://fieldmotion.com/pricing/
44. Handoff pricing and trials — https://handoff.ai/pricing ; https://www.handoff.ai/trials ; https://www.capterra.com/p/10026318/Handoff/pricing/
45. Xero UK pricing (one month free) — https://www.xero.com/uk/pricing-plans/
46. QuickBooks UK free trial — https://quickbooks.intuit.com/uk/free-trial/
47. monday.com pricing — https://monday.com/pricing
48. BCIS contact (FAQ PDF) — https://www.bcis.co.uk/assets/2022/12/FAQs-NEO-Friendlies-Launch.pdf
49. Claude directory, Verisk XactRestore — https://claude.com/marketplace/connectors/verisk-xactrestore
50. Claude connector directory — https://claude.com/connectors ; https://claude.com/marketplace/connectors/autodesk-fusion ; https://claude.com/marketplace/connectors/autodesk-product-help ; https://claude.com/marketplace/connectors/sketchup ; https://claude.com/marketplace/connectors/jobber ; https://claude.com/marketplace/connectors/cotality-mcp-server
51. Claude directory, AnythingMCP — https://claude.com/marketplace/connectors/anythingmcp
52. Claude directory, accounts and ERP — https://claude.com/marketplace/connectors/xero ; https://claude.com/marketplace/connectors/quickbooks ; https://claude.com/marketplace/connectors/monday ; https://claude.com/marketplace/connectors/oracle-netsuite ; https://claude.com/marketplace/connectors/infor ; https://claude.com/marketplace/plugins/infor-industry-ai-for-claude
53. Claude customers and IFS story — https://claude.com/customers ; https://claude.com/customers/ifs
54. Freedom Forever story — https://claude.com/customers/freedom-forever
55. Procore AI on Amazon Bedrock (29 Oct 2026) — https://www.procore.com/blog/announcing-procore-ai-on-amazon-bedrock
56. MCP Registry API searches — https://registry.modelcontextprotocol.io/v0/servers?search=construction (also search=estimat, takeoff, procore, autodesk, erpnext, frappe, odoo, quantity, bluebeam, trimble)
57. claude.com sitemap and pages — https://claude.com/sitemap.xml ; https://claude.com/partners ; https://claude.com/partners/powered-by-claude ; https://claude.com/solutions/manufacturing ; https://claude.com/docs/llms-full.txt
58. Claude Partner Network service partners — https://claude.com/marketplace/service-partners
59. Claude skills — https://claude.com/skills ; https://github.com/anthropics/skills
60. Official Claude plugins repo — https://github.com/anthropics/claude-plugins-official
61. AWS Marketplace search — https://aws.amazon.com/marketplace/search/results?searchTerms=construction+estimating
