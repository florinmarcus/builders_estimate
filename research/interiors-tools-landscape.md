# Interiors tools landscape: quantities to materials, AI estimating, open ERPs with AI

Date: 4 Dec 2026. All pages seen on 4 Dec 2026 unless a source says otherwise. Numbers in [brackets] point to the
Sources list. Work item W1.3. This builds on [estimating-tools.md](estimating-tools.md) and corrects it where it was
wrong (section 6).

**Firm profile.** A UK interior fit-out specialist subcontractor, about 150 staff. Partitions, suspended ceilings,
drylining, plastering, joinery, decorating. Works for Tier 1 main contractors. Measures in m and m2.

**Rules used.** Prices as the source shows them. "Not confirmed" means no public source found. Vendor pages are
stronger than listings and blogs; the table says which. "AI model" means the outside model a product names. Most
products name none.

---

## 1. Summary table

Key. **Q→M** = turns measured quantities (m, m2) into materials (board, stud, track, grid, fixings).
**Lab** = also gives labour. **AI** = uses an AI model (which one, if named). **OSS** = open source (licence).

| Product | Kind | Q→M | Lab | AI (model) | OSS | UK fit | Price (source) | API |
|---|---|---|---|---|---|---|---|---|
| **Quofix** | UK drylining estimating app | Yes: board, stud, track, wool from walls measured | Yes (day rate) | Not mentioned | No | High for drylining; British Gypsum, Knauf, Siniat; UK merchants | £9.99/package, £49.99/mo, £99/mo ex VAT (vendor) [1] | CSV for Excel and Cubit |
| **Nexley** | UK AI back office for drylining | Yes: studs, tracks, board layers, insulation, screws, tape | Yes (your outputs per m2) | Yes (model not named) | No | High (UK drylining) | £799/mo Standard (vendor) [2] | Not confirmed |
| **Drywall Easy Estimate** | UK Excel estimating package | Not confirmed (500+ base rates, 40+ specs) | Not confirmed | Not mentioned | No | High: British Gypsum, Knauf, Siniat, Speedline, Tradeline | Not confirmed (pricing page 403) [3] | No (Excel) |
| **KOPE** | UK AI platform, drylining layout | Yes: places every stud, track, board, insulation piece; QTO | Not confirmed | Yes (model not named; says "deterministic product rules") | No | Medium-high: onboarded British Gypsum, Knauf, Siniat systems; needs 2D/3D model | Not published [4][5] | Not confirmed |
| **Judge Ceilings calculators** | UK merchant, free web tools | Yes: MF ceiling (MF7, MF5, MF6A, clips, angles), stud and track, grid, tiles, board, resilient bar | No | No | No | High for a rough check; tied to Judge's own stock and prices | Free [6][7] | No |
| **Bay Drywall calculators** | UK merchant, free web tools | Yes: MF ceiling incl. hangers, board, screws; partition studs, track, boards, screws with doors; grid ceiling | No | No | No | Medium (rough check) | Free [8] | No |
| **Siniat product calculator** | Manufacturer tool | Was: board, metals, screws, compounds from area | No | No | No | Not confirmed now: page returns 404 | Free (was) [9] | No |
| **Rigips System Search** (Germany) | Manufacturer tool | Yes: item quantities | Yes: install times by work step, gross list prices | No | No | Low (German systems only) | Not confirmed [10] | No |
| **Chalkstring** | UK specialist estimating | Through your rate templates | Yes | Not mentioned | No | High (drylining, ceilings named) | Not published [11] | Not confirmed |
| **Zigaflow** | UK quoting and job flow | No: take-off entered as costed lines | Yes (lines) | Not mentioned | No | Medium | £199/mo Go (earlier report) | Not confirmed |
| **Causeway Estimating** | UK estimating suite | Through resource build-ups | Yes | Says AI is being embedded; no named model | No | High | Not published [12] | Unresolved (earlier report) |
| **Access ConQuest, Eque2, Esti-mate, Cubit, CostX** | UK/AU estimating | Through rate build-ups or libraries | Yes | Not confirmed; CostX reviews say no AI | No | High (QS-led) | See earlier report; Esti-mate "from £2,375" (listing) [13] | Not confirmed |
| **Togal.AI** | US AI take-off | Yes: Assemblies give studs, track, board, screws | Yes (labour hours) | Yes (model not named) | No | Medium (US) | US$299/user/mo, yearly (vendor) [14] | Not confirmed |
| **On Center OST + Quick Bid** | US take-off and estimating | Yes: wall and ceiling assemblies (board, studs, channel, grid, tile, mud, tape) | Yes, plus burden and OH&P | Yes: "Takeoff BOOST" (model not named) | No | Not confirmed (US numbers only) | Not published [15] | Not confirmed |
| **STACK** | US take-off | Yes: material assemblies | Yes (crew labour) | "AI Takeoff" in menu; not detailed | No | Not confirmed | Not published [16] | Not confirmed |
| **Kreo** | UK AI take-off and estimating | Custom assemblies on all plans | Yes (assemblies) | Yes; help centre says Caddie AI search uses ChatGPT | No | High | £80/£125/£210 per user/mo yearly (vendor) [17][18] | Yes (add-on or Business) |
| **Bluebeam Max** | PDF take-off + AI | No (measures only) | No | Yes: **Claude via MCP** (vendor) | No | High (common tool) | £588/user/yr intro (vendor) [19][20] | Studio API (earlier report) |
| **AI QS** | UK AI BoQ service | BoQ lines, not component lists | Rates applied | Yes (model not named); human reviews every BoQ | No | Medium (general building) | £150 per BoQ; MAX £59/mo (vendor) [21] | Not confirmed |
| **MyQS** | UK AI BoQ pricing | BoQ lines to NRM1/NRM2 layout | Rates applied | Yes (model not named) | No | Medium | £20 to £549/mo (vendor) [22] | Not confirmed |
| **PricingPro** | UK AI estimating, live supplier prices | Not confirmed | Not confirmed | Yes (model not named) | No | Low-medium (small builders) | Free; £79.99/mo (vendor blog) [23] | Not confirmed |
| **Bidwright** | Open-source AI estimating platform | Assemblies, labour units | Yes | Anthropic, OpenAI, OpenRouter, Gemini, LM Studio; runs Claude Code or Codex | AGPL-3.0 | Low (US-style; young) | Free [24] | MCP server |
| **OpenConstructionERP** | Open-source construction ERP | BoQ, take-off, "AI cost matching" | Not confirmed | Any of Anthropic, OpenAI, Gemini, Mistral, Groq, DeepSeek | AGPL-3.0 (commercial licence offered) | Medium: NRM 1/2 rules named | Free [25] | REST |
| **ERPNext v16 + Frappe Flow** | Open-source ERP with built-in AI agents | No interiors build-ups | No | Bring your own key: OpenAI, Anthropic, Gemini and others (section 4) | MIT (Flow) | Low-medium (no BoQ built in) | Software free; hosting from US$10/mo (earlier report) | REST + built-in MCP server |
| **Odoo 19 AI app** | ERP with AI | No | No | OpenAI (ChatGPT) and Google Gemini (vendor docs) | No (AI app is in Odoo's paid product; Community not confirmed) | Low-medium | Odoo plan + model costs [26] | Yes |

---

## 2. Method

**Sources used.** Vendor sites (fetched directly); Apple App Store search API (UK store); GitHub search API and raw
files; Frappe docs, forum, blog and Cloud marketplace; Odoo docs and app store; trade press (SpecFinish, AEC Magazine,
Bluebeam press); listings (Capterra, Software Advice, GetApp, SourceForge) only where no vendor page existed; FIS
(Finishes and Interiors Sector) awards pages.

**Search queries run** (web search unless marked):

- Manufacturers: "British Gypsum partition quantity calculator boards studs track"; "British Gypsum online tool
  materials list partition system specification selector"; "Knauf UK drywall material calculator partition
  estimator"; "Knauf Partition Specifier material requirements"; "Siniat UK estimating tool partition materials
  calculator"; "Siniat calculator app iOS Android"; "Zentia ceiling grid calculator UK Armstrong"; "Rockfon
  calculator ceiling tiles grid quantity UK"; "SAS International OR Knauf Ceiling Solutions OR AMF ceiling quantity
  calculator"; "Gyproc OR Placo OR Rigips calculator app partition materials". App Store (UK) search for: siniat,
  british gypsum, knauf, etex, armstrong, rockfon, zentia, gyproc.
- Merchants: "CCF OR Minster OR Nevill Long OR Encon free take-off estimating service"; "SIG Interiors estimating
  service calculator"; "CCF interiors OR Minster drylining online calculator"; direct fetch of Judge Ceilings and Bay
  Drywall calculator pages.
- Software: "Esti-mate estimating software drylining ceilings UK"; "QSPro estimating software UK subcontractor";
  "drywall estimating software assemblies studs track boards labour (On Center, STACK, Trimble)"; "Chalkstring
  drylining ceilings build-ups"; "UK partitions ceilings estimating software system library build-ups per m2";
  "Zigaflow drylining partitions estimating from m2 AI"; "Causeway / ConQuest / Archdesk AI"; "RIB CostX AI auto
  takeoff 2026"; "Bluebeam Max AI features 2026"; "Kreo Auto Measure API ChatGPT Claude"; "KOPE drylining
  manufacturer"; "FIS Innovation Awards 2026 winners".
- AI estimating: "AI prices bill of quantities automatically rates UK 2026"; "AI estimating software subcontractor
  drywall pricing (Beam AI, Bild, Handoff, XBuild, Kreo AI)".
- Open source and ERP AI: "Frappe ERPNext AI features Raven AI agents"; "Frappe MCP server Claude ERPNext Anthropic";
  "Frappe Assistant Core Claude"; "frappe.io blog AI ERPNext 2026"; "Frappe Flow AI agents v16"; "Anthropic Frappe
  partnership OR customer OR sponsor"; "site:anthropic.com OR site:claude.com Frappe"; "Frappe funding sponsors";
  "Odoo 19 AI app providers". GitHub search API: code search "anthropic org:frappe"; repo searches "construction
  estimating llm", "bill of quantities ai", "boq estimating", "takeoff drywall", "construction erp ai", "quantity
  surveying ai".

**Not done.** G2 was not fetched directly. Google Play was not searched. No vendor was contacted. No demo was run.

---

## 3. Question A: quantities to materials and labour

### 3.1 Manufacturers

| Maker | Quantity tool found? | Detail |
|---|---|---|
| British Gypsum | **No** (calculator). Yes (component lists) | White Book Specification Selector system pages list the components of each system (boards, studs, track, screws, sealant, insulation) [27]. No tool found that multiplies them by your m2. The 2016 BIM waste estimator (Revit) made a board shopping list; current status not confirmed (earlier report). App Store: only a 2016 White Book AR companion app [28]. |
| Knauf UK | **No** | UK tools are acoustic, U-value, psi-value and system finder. The Partiwall Estimator gives a material quantities list but is on Knauf's **Australian** site (page 403 when fetched) [29]. A Partition Specifier with "material requirements" was reported around 2012; not live as far as found [30]. |
| Siniat (Etex) UK | **Was yes; now not confirmed** | The search index still holds Siniat's text: the calculator finds "how much board, metals, screws and compounds you need", "also available to download from ios and android app stores" [9]. The page now returns 404 (title still "Siniat Product Calculator"). The Tools & services page lists no calculator [31]. No Siniat UK app in the UK App Store; only a German-language "Siniat Systeme" document app [28]. |
| Armstrong / Zentia | **No** (UK) | Zentia's published tool is an acoustic calculator. Armstrong's material calculator is on the US site (earlier report). |
| Rockfon | **No** (UK) | UK tools page: NBS spec generator, reverberation time, product comparison only [32]. A quantity calculator (tiles, panels, grid components) exists on the **US** site [33]. |
| SAS International | Not found | No quantity tool in search results. |
| Knauf Ceiling Solutions (AMF) / USG | Not found | Acoustic calculator only [29]. |
| Rigips (Saint-Gobain, Germany) | **Yes, abroad** | System Search gives item quantities, gross list prices, and installation times by work step, from standard time catalogues [10]. German systems only. Shows the idea is buildable by a manufacturer. |

### 3.2 Merchants and distributors

- **Judge Ceilings** (Lancashire). Free calculators: MF ceiling, suspended ceiling, spring tee grid, grid, stud and
  track, resilient bar, plasterboard, tile [6]. The MF calculator takes length, width, drop and lists MF7 primary
  channel, MF5 furring, MF6A trim, MF9 clips, MF17 angles, with prices ex VAT; it assumes furring at 400 mm and primary
  at 1200 mm [7]. The stud calculator assumes 600 mm centres and asks you to call for 400 mm [7]. Rough, tied to their
  stock.
- **Bay Drywall** (Devon). Free calculators: MF ceiling (incl. hangers, board, screws), partition (studs, track,
  boards, screws, with doors), grid ceiling [8].
- **CCF, SIG Interiors, Minster, Encon, Nevill Long.** No public calculator or estimating tool found. SIG Interiors
  lists products and branches only [34]. Not confirmed either way; check with each.

### 3.3 Software that does it

- **UK, trade-specific:** Quofix [1], Nexley [2], Drywall Easy Estimate [3], KOPE [4][5]. All four name British
  Gypsum, Knauf and Siniat systems (KOPE says "onboarded"). Quofix exports CSV for Cubit.
- **UK, general estimating:** Chalkstring, Causeway, ConQuest, Eque2, Esti-mate, Cubit and CostX do it through the
  firm's own rate build-ups or resource libraries, not a manufacturer library [11][12][13].
- **US:** On Center Quick Bid, STACK and Togal Assemblies do it from assemblies the firm sets up [14][15][16].
  Togal says "Assemblies and the AI come with the seat" [14].

### 3.4 The "no UK manufacturer tool" claim

- Our earlier report said: "Manufacturer calculators ... **no UK tool found** that turns m and m2 into board, stud,
  track and fixings counts." ADR 0002 repeats it.
- **As written, it was wrong.** Siniat UK did publish a calculator for board, metals, screws and compounds, with apps
  [9]. It is offline now, so it was easy to miss.
- **In spirit, it was more wrong.** UK products that turn m and m2 into boards, studs, track and fixings do exist:
  Quofix and Nexley (and merchant calculators from Judge and Bay). KOPE does it from a layout, with British Gypsum,
  Knauf and Siniat rules.
- I could not see which two products the other session named. Most likely candidates (a guess): **Quofix** and
  **Nexley**, or **KOPE** and the **Siniat** calculator.
- **What still holds:** no live, free **manufacturer** tool in the UK does it for partitions and MF ceilings with
  labour. ADR 0002's context line should be corrected by a new ADR or before it is accepted (it is still "proposed").

---

## 4. Question B: ERPNext (Frappe) and AI, and any link to Anthropic

**Short answer.**
- **"ERPNext has AI built in": partly true, and only very recently.** Frappe v16.60 (announced 18 Nov 2026) ships
  **Frappe Flow**, an AI assistant and agent framework, labelled alpha in the release post and beta in the docs
  [35][36]. It contains **no model**. You bring your own provider key [35]. ERPNext itself has no AI estimating.
- **"Built with the help of, or sponsored by, Anthropic": no link found.** No source shows Anthropic sponsoring,
  funding or partnering with Frappe. Frappe's only public investor found is Zerodha's Rainmatter (2020) [37].
- **Real links that do exist (all technical, none commercial):** Flow lists Anthropic as one of its providers; Flow's
  README example uses a Claude model; Frappe's built-in MCP server docs name Claude Desktop and Claude Code as clients;
  third parties ship Claude connectors.

| Link | What it is | Made by | Model it calls | Source |
|---|---|---|---|---|
| Frappe Flow (in Frappe v16 core) | AI assistant in the site plus agent framework; MIT | Frappe Technologies | None included. Providers: OpenAI, Anthropic, Gemini, OpenRouter, xAI, Groq, DeepSeek, Mistral, Cerebras, Codex, OpenCode Go, Ollama, any OpenAI-compatible | [35][36][38] |
| Flow README example | `model="Claude Sonnet 4.6"` in sample agent code | Frappe | Claude (example only) | [38] |
| "Grove" gateway in Flow code | Frappe's AI gateway: one key; sends `claude-*` models to Anthropic's API, others to OpenAI's. Code says the one Grove model working today is an OpenAI model | Frappe | Claude and OpenAI | [39] |
| Frappe built-in MCP server | `/api/v2/mcp`, 13 tools, Frappe v16+. Lets Claude Desktop, Claude Code or Codex use the site. Links to Anthropic's connector guides | Frappe | None (the client brings the model) | [40] |
| Raven | Chat app, now "part of the Frappe product stack"; AI agents | The Commit Company | "your own OpenAI or compatible provider"; AGPLv3 | [41][42] |
| Frappe Assistant Core (FAC) | MCP server for ERPNext; 1.1k installs; FAC Chat is paid SaaS | Promantia (third party) | Client's choice: "Claude, ChatGPT, Cursor"; AGPL-3.0 | [43] |
| changAI | Chatbot for ERPNext | ERPGulf (third party) | Google Gemini core; Claude optional | [44] |
| Community MCP servers | e.g. rakeshgangwar/erpnext-mcp-server, vyogotech/frappe-mcp-server | Individuals | Client's choice | [45] |
| Claude skill packages for Frappe dev | Skills to help Claude write Frappe code | Third parties | Claude | [46] |

**Where I looked and found no Anthropic sponsorship or partnership:** frappe.io v16.60 release post [35]; Frappe docs
(Flow, MCP) [36][40]; Frappe forum thread on native AI (Frappe staff, Mar-Apr 2026, "we haven't found a lot of useful
use cases") [41]; GitHub code search in the frappe org (hits are provider adapters, not partnership text); Frappe
Cloud marketplace [43]; web search for Anthropic + Frappe partner/customer/sponsor; Frappe funding news [37]. I did
not find a public Anthropic customer, partner or sponsor list that names Frappe; Anthropic's own sites did not appear
in site-restricted search, so that check is not complete.

### 4.1 Other open-source ERPs and estimating tools with AI

- **Odoo 19.** AI app supports OpenAI (ChatGPT) and Google Gemini; Claude is not mentioned [26]. Keys required on
  Odoo.sh and on-premise. Third-party Odoo apps add Claude and others (vendor claims). No Anthropic link found.
- **OpenConstructionERP** (DataDrivenConstruction). AGPL-3.0, ~1,567 GitHub stars, BoQ, PDF/CAD/BIM take-off, NRM 1/2
  rule checks, "AI cost matching". Connects to Anthropic, OpenAI, Gemini, Mistral, Groq, DeepSeek with your key [25].
  No Anthropic partnership found.
- **Bidwright.** AGPL-3.0, ~84 stars. "AI-native construction estimating": take-off, assemblies, labour units,
  pricing, quotes. Anthropic, OpenAI, OpenRouter, Gemini, LM Studio; can launch Claude Code or Codex sessions; MCP
  server [24]. No Anthropic partnership found.
- **ConstructClaw** (GPL-3.0, 2 stars), **construction-mcp** (MIT, 4 stars, "for Claude, Cursor"): small and young
  [47].

---

## 5. Question C: AI estimating beyond take-off

| Product | Prices a BoQ or builds rates? | Model | Notes |
|---|---|---|---|
| Nexley | Builds drylining rates per m2 line by line; drafts variation notices | Not named | UK, £799/mo [2] |
| AI QS | Drawings to Excel BoQ with "current UK market rates", NRM2 | Not named | Human reviews each BoQ; £150 a BoQ [21] |
| MyQS | Measures and prices each line against UK rates, NRM1/NRM2 | Not named | Says a bill is "typically 80 to 90% complete"; tender comparison on Business [22] |
| PricingPro | Estimates from text or drawings with live prices from 100+ UK suppliers | Not named | Vendor's own "comparison" blog [23] |
| Togal.AI | Classified walls drive material and labour assemblies | Not named | US [14] |
| On Center Takeoff BOOST + Quick Bid | AI first-pass take-off, then assemblies price it | Not named | US [15] |
| Bidwright | Agent edits line items, checks labour basis, searches market prices | Your choice incl. Claude | Open source [24] |
| OpenConstructionERP | "AI cost matching" against 120,000+ priced items | Your choice incl. Claude | Open source [25] |
| Causeway | Says AI is being embedded in pre-construction | Not named | Marketing only so far [12] |
| Beam AI, Handoff | AI estimating (US) | Not named | Listings only; not checked further |

No independent accuracy test of any of these was found.

---

## 6. Corrections to estimating-tools.md

1. Section 1 and 3, "no UK tool found": wrong (section 3.4 above).
2. Section 3, Siniat "404, not confirmed what it calculates": it calculated board, metals, screws and compounds [9].
3. Section 3, Rockfon "not checked": checked; no UK quantity tool, US one exists [32][33].
4. Section 1, Bluebeam "AI take-off: No" stands, but **Bluebeam Max (£588) has AI features and a Claude
   integration via MCP** [19][20]. That was missed.
5. Section 1, Kreo Business: £210/user/mo, billed £12,600/yr incl. 5 seats [17]. Consistent; no change.

---

## 7. Gaps that remain

- No free, live, UK **manufacturer** tool for partitions and MF ceilings with labour.
- None of the UK tools found reads a **main contractor's BoQ** and maps its lines to systems (Nexley and MyQS come
  closest; not confirmed in depth).
- Most AI products **do not name their model**. Data handling for tender documents is not clear on any vendor page.
- Prices not public: Chalkstring, KOPE, Drywall Easy Estimate, On Center, STACK, Causeway, ConQuest.
- Not reached: Siniat calculator (404), Knauf Partiwall (403), Drywall Easy Estimate pricing (403), the GitHub API for
  the Raven repo (blocked in this session; raw README read instead), G2, Google Play.

## 8. Worth a demo

1. **Quofix**: cheapest and closest to our planned build-up engine. Check depth of system library and labour.
2. **Nexley**: AI build-ups and variations for UK drylining. Check model, data handling, BoQ reading.
3. **KOPE**: manufacturer rules for British Gypsum, Knauf, Siniat. Check if a subcontractor can buy it.
4. **Chalkstring**: specialist subcontractor estimating. Check build-up templates.
5. **Bluebeam Max**: the firm may already own Revu; check what Claude via MCP can do with markups and quantities.

## 9. What our product could still add

- Read the tender pack (spec, drawings, the main contractor's BoQ) and map BoQ lines to systems, for the estimator
  to confirm. No tool found does all of this for interiors.
- A system library the firm owns, with labour hours, open in format, not tied to one merchant.
- Plain code for the sums (rule 6). Claude only reads, on the firm's own plan. Every assumption shown.
- Output that drops into what the firm already uses (Excel, Cubit CSV, Causeway or ConQuest import: not confirmed).
- Honest scope: on board/stud/track counts alone, Quofix (£49.99/mo) and merchant calculators (free) already compete.

---

## Sources (all seen 4 Dec 2026)

1. Quofix drylining pricing — https://www.quofix.app/drylining-pricing
2. Nexley drylining — https://nexley.ai/trades/drylining/
3. Drywall Easy Estimate — https://drywall-easy-estimate.co.uk/ (pricing page https://drywall-easy-estimate.co.uk/pricing returned 403)
4. KOPE — https://kope.ai/
5. SpecFinish on KOPE (FIS Innovation Awards 2026 winner logo; onboarded British Gypsum, Knauf, Siniat) — https://specfinish.co.uk/innovation-hub/kope-2/ ; https://specfinish.co.uk/innovation-hub/kope/
6. Judge Ceilings calculators — https://judge-ceilings.co.uk/calculators
7. Judge Ceilings MF ceiling and stud calculators — https://judge-ceilings.co.uk/jcs-calculator ; https://judge-ceilings.co.uk/stud-calculator
8. Bay Drywall calculators — https://www.baydrywall.co.uk/calculators/
9. Siniat product calculator (text from search index; page now 404) — https://siniat.co.uk/en-gb/uk/product-calculator
10. Rigips System Search upgrade — https://www.rigips.de/en/topthema/rigips-system-search-upgrade
11. Chalkstring rate build-up — https://www.chalkstring.com/rate-build-up
12. Causeway, AI in pre-construction — https://www.causeway.com/blog/ai-in-pre-construction-estimating-guide-and-faqs
13. Esti-mate listing — https://slashdot.org/software/p/esti-mate/
14. Togal.AI drywall — https://www.togal.ai/trade/drywall-takeoff-software
15. On Center walls and ceilings — https://www.oncenter.com/sub-contractor/walls-ceiling-estimating-software/
16. STACK drywall — https://www.stackct.com/drywall-estimating-software/
17. Kreo pricing — https://www.kreo.net/pricing
18. Kreo Caddie AI help — https://help-takeoff.kreo.net/en/articles/7895351-caddie-ai
19. Bluebeam Max UK — https://www.bluebeam.com/uk/bluebeam-max/
20. Bluebeam press, Max launch (19 May 2026) — https://press.bluebeam.com/2026/05/bluebeam-max-launches-globally-bringing-ai-powered-productivity-to-aec-teams-everywhere/
21. AI QS — https://theaiqs.co.uk/
22. MyQS — https://www.myqs.ai/
23. PricingPro blog (vendor, 5 Apr 2026) — https://pricingpro.co.uk/blog/best-construction-estimating-software-uk/
24. Bidwright — https://github.com/braedonsaunders/bidwright
25. OpenConstructionERP — https://github.com/datadrivenconstruction/OpenConstructionERP
26. Odoo 19 AI API keys — https://www.odoo.com/documentation/19.0/applications/productivity/ai/apikeys.html
27. British Gypsum White Book Specification Selector — https://www.british-gypsum.com/specification/white-book-specification-selector/internal-partitions-walls
28. Apple App Store UK search API — https://itunes.apple.com/search?term=siniat&country=gb&entity=software ; https://apps.apple.com/gb/app/bg-companion-app/id1135855513 ; https://apps.apple.com/gb/app/siniat-systeme/id1662858613
29. Knauf UK ceiling solutions and AU Partiwall Estimator — https://knauf.com/en-GB/our-services/knauf-ceiling-solutions ; https://knauf.com/en-AU/our-tools/partiwall-estimator
30. Knauf Partition Specifier (old article, date unclear) — https://www.barbourproductsearch.info/knauf-makes-drywall-specification-even-simpler-news012712.html
31. Siniat tools and services — https://siniat.co.uk/en-gb/tools-services
32. Rockfon UK tools — https://www.rockfon.co.uk/resources/tools/
33. Rockfon quantity calculator (US) — https://www.rockfon.com/documents-and-tools/quantity-calculator/
34. SIG Interiors directory listing — https://www.barbourproductsearch.info/sig-interiors-comp100565.html
35. Frappe v16.60 release post (18 Nov 2026) — https://frappe.io/blog/product-updates/announcing-framework-erpnext-and-frappe-hr-v1660
36. Frappe Flow docs (updated 18 Nov 2026) — https://docs.frappe.io/framework/flow/introduction
37. Zerodha / Rainmatter invests in Frappe (2020) — https://frappe.io/blog/announcements/frappe-zerodha
38. Frappe Flow README and provider docs — https://github.com/frappe/frappe/blob/version-16/flow/README.md ; https://github.com/frappe/frappe/blob/develop/flow/harness/docs/authentication.md
39. Frappe Flow Grove provider and setup code — https://github.com/frappe/frappe/blob/version-16/flow/harness/src/flow_harness/model/providers/grove.py ; https://github.com/frappe/frappe/blob/version-16/frappe/flow/api/setup.py
40. Frappe MCP docs (updated 4 Nov 2026) — https://docs.frappe.io/framework/guides-integration/mcp
41. Frappe forum, native AI in ERPNext (Sep 2025 to Apr 2026) — https://discuss.frappe.io/t/is-ai-integrated-in-the-erpnext-natively-and-if-there-are-any-plans-to-do-so/153609
42. Raven README — https://github.com/The-Commit-Company/raven
43. Frappe Assistant Core, Frappe Cloud — https://cloud.frappe.io/marketplace/apps/frappe_assistant_core
44. changAI launch (27 Mar 2026) — https://discuss.frappe.io/t/announcing-the-launch-of-the-changai-the-ai-agent-for-erpnext/161720
45. Community MCP servers — https://github.com/rakeshgangwar/erpnext-mcp-server ; https://github.com/vyogotech/frappe-mcp-server
46. Claude skill packages for Frappe — https://github.com/Impertio-Studio/Frappe_Claude_Skill_Package
47. ConstructClaw, construction-mcp — https://github.com/avansaber/constructclaw ; https://github.com/constructelligence-lab/construction-mcp
