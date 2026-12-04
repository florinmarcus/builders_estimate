# Estimating and bidding after the take-off: research

Date: 4 Dec 2026. All pages seen on 4 Dec 2026. Numbers in [brackets] point to the Sources list.

**Client profile (as briefed last).** A UK interior fit-out and refurbishment specialist subcontractor. About 150
people, London and Birmingham. Trades: partitions, suspended ceilings, drylining, plastering and screeding, brick and
block, joinery, tiling, painting and decorating. Clients are mostly Tier 1 main contractors. About 6-7 commercial
users (commercial manager, QS, estimator, 2 assistant estimators, buyer, procurement manager). Current software is
not known. The brief started as "small general builder" and changed twice. This report covers the final profile. The
small-builder findings stay in section 7 for reference.

**Rules used.** Prices are as the source shows them: GBP where shown, else USD/EUR/CAD, marked. VAT treatment is as the
source states. "Not confirmed" means no public source was found. Third-party listings (Capterra, GetApp and the like)
are weaker than vendor pages, and the table marks them.

---

## 1. Summary table

Key: **Fit** = fit for a medium UK interiors subcontractor. **AI** = automatic take-off (the software measures by
itself).

| Tool | What it does for this firm | AI take-off | Price (per user unless stated) | Price source | Fit |
|---|---|---|---|---|---|
| Bluebeam Revu | PDF take-off: lengths, areas, counts; Quantity Link to Excel on Complete | No | £264 Basics, £330 Core, £438 Complete, £588 Max per user/year, incl. tax | Vendor UK page [1] | High (common on drawings) |
| Kreo | 2D take-off, UK-based pricing in GBP | Yes on Pro and up (Auto Measure, Auto Count, rooms and walls) | £80 Essential, £125 Pro per user/month, billed yearly (£960 / £1,500 a year); Business £12,600/yr incl. 5 seats; ex VAT | Vendor [2] | High, and overlaps our tool |
| Togal.AI | AI take-off (automated take-offs, chat prompts, symbol search) | Yes | US$299 per user/month billed yearly; custom for 4+ users | Vendor [3] | Medium (US-priced) |
| RIB CostX | 2D/3D take-off plus estimating workbooks; CostXL live link to Excel | Not confirmed. 2026 reviews say no AI yet | Not published. One listing says US$4,500 one-off | Vendor says "quote" [4]; listing [5] | High for QS-led teams |
| Causeway Estimating (CausewayOne) | Take-off (BIM, DWG, PDF), resource libraries, rate build-ups, subcontract package pricing, tender comparison | Not confirmed | Not published. One UK blog says "from £2,400/licence" (not confirmed) | Vendor [6]; blog [7] | High |
| Access ConQuest + Access Coins | ConQuest: BoQs, tenders, take-off. Coins: job costing, applications, CIS, retentions | Not confirmed | Quote only | Vendor [8][9] | High (full suite) |
| Eque2 EValuate (+ Construct for Sage) | Estimating, tendering, bills, post-contract cost control; Construct for Sage 50/200 does CIS, retentions, applications | Not confirmed | From £5,850 per user (listing) | Listing [10]; Eque2 profile [11] | Medium-high |
| Archdesk | All-in-one: cost libraries, rate build-ups, BoQs, bid register with win/loss, estimate to budget, variations, Xero/Sage links, mobile | Take-off from BIM models only | Not on vendor page. Listings say from £330 or £690/month | Vendor [12][13]; listings [14] | Medium-high |
| Chalkstring | Cloud take-off and estimating for specialist subcontractors (drylining, ceilings named) | Not confirmed | Not published | Search result text [15]; TrustRadius [16] | High (trade fit). Check in a demo |
| Zigaflow | Drylining and partitions workflow, take-off to final account, variations, stage invoicing | No | £199/month Go (1 user), +£69 per extra user/month | Vendor [17] | Medium (lighter tool) |
| Buildsoft Cubit (BSS in UK) | On-screen take-off, estimating, BoQ production | Not confirmed | US$2,995 to 4,995 one-off; Cubit Select US$99/user/month (listings) | Listings [18] | Medium-high |
| PlanSwift | Take-off, Windows | No | ~US$2,000/yr; a Sep 2026 capture says Essential $2,000/seat, Core $3,000/seat | Listings [19] | Low-medium (US) |
| Groundplan | Take-off | Not confirmed | US$75/month or US$750/year per licence | Listing [20] | Low-medium (US$) |
| Countfire | Fire alarm, security and sprinkler take-off | Yes (symbol counting) | Quote only | [21] | **Not a fit** (wrong trades) |
| Payapps | Applications for payment for subcontractors | n/a | Basic £32/month for 1 contract; priced by number of contracts | Vendor [22] | High (add-on) |
| Integrity Evolution Mx | Construction accounts: applications, valuations, retentions, CIS | n/a | Not confirmed | Listings [23] | Medium-high |
| Odoo (Custom plan) + BoQ add-on | ERP; BoQ add-ons from third parties; budgets with committed vs actual | No | Custom £46.80, Standard £31.10 per user/month (2026 G-Cloud reseller doc); US$46.70 / 31.10 on Odoo's site | [24][25] | Medium (needs a partner) |
| ERPNext + BoQ app | ERP; project budgets with stop/warn; BoQ only from new or beta apps | No | Software free; Frappe Cloud hosting from US$10/month a site | [26][27][28] | Low-medium (BoQ apps immature) |

Manufacturer calculators (British Gypsum, Knauf, Siniat, Armstrong, Rockfon): **no UK tool found** that turns m and m2
into board, stud, track and fixings counts. Details in section 3.

---

## 2. Take-off tools for interiors work (lengths and areas)

The firm measures partition metres, ceiling m2, board areas and decoration m2. All the tools below measure lengths and
areas on PDF drawings. The real differences are AI auto-measure, Excel output, API, and price.

- **Bluebeam Revu.** Basics measures length and area only, with no perimeter. Core adds perimeter, count, angle and
  volume. Complete adds Dynamic Fill and Quantity Link to Excel [1]. API: the Studio API offers sessions, projects and
  markup lists in JSON. The developer FAQ says a Studio Prime subscription is needed, but another portal page says Core,
  Complete or Max, so this is unclear [29]. No AI take-off was found.
- **Kreo.** AI Auto Measure and Auto Count, plus room, wall, door and window detection, come on Pro and up. Excel
  import and export and PDF reports are on all plans. API: a paid add-on on Pro, billed per file; included on Business
  (200 launches a month). IFC export is on Business [2]. Prices are in GBP. **This is the closest competitor to our
  draft take-off for partition and ceiling quantities.**
- **Togal.AI.** Automated take-offs and chat prompts [3]. Exports and API are not shown on the pricing page (not
  confirmed). US$ pricing only.
- **RIB CostX.** Strong QS tool, with 2D/3D take-off and auto-revisioning. CostXL live-links quantities into Excel
  [5]. 2026 user reviews on Capterra say it has no AI take-off yet [5]. Price is by quote [4].
- **Causeway take-off.** Built into Causeway Estimating: areas, lengths, volumes, and pitched surfaces from BIM, DWG
  and PDF [6]. No separate price was found.
- **PlanSwift, Groundplan, Cubit.** Mature take-off tools, priced in US$ on listings [18][19][20]. UK pounds pricing
  is not confirmed.
- **Esticom (now Procore Estimating).** UK pricing not confirmed. Procore charges by annual construction volume [30].

## 3. Manufacturer system calculators (m2 to boards, studs, track, grid, fixings)

- **British Gypsum.** The online self-help tools found are a plaster coverage calculator and a thermal calculator. A
  2016 BIM "waste estimator" for Revit made a board shopping list; whether it still exists is not confirmed. The White
  Book system pages list components per system [31]. No 2026 partition quantity calculator was found.
- **Knauf UK.** The tools listed are acoustic, U-value and psi-value calculators, not quantity tools [32].
- **Siniat UK.** A "product calculator" page shows up in search, but it returned 404 when fetched. What it calculates
  is not confirmed [32].
- **Armstrong.** The ceiling material calculator found is on the **US** site [32]. A UK version is not confirmed.
- **Rockfon.** Not checked in time (not confirmed).
- **Suppliers.** A UK ceilings supplier, Judge Ceilings, publishes free calculators for grid (main runners, cross
  tees, perimeter trim), C stud and U track, and boards [33].

**Meaning for us.** The step "system spec + m2 → component quantities + labour" is not well served by free
manufacturer tools. Firms appear to do it in their own spreadsheets or inside estimating software resource
build-ups (this is a guess, not sourced). This step is a gap our tool could fill: a system library built from
published system data sheets, checked by the estimator.

## 4. Estimating, bidding and handover for a specialist subcontractor

What this firm needs, and who does it:

| Need | Tools that say they do it (sourced) |
|---|---|
| Price against the main contractor's BoQ | Causeway (BoQs, rate build-ups) [6]; Access ConQuest (BoQs, tenders) [8]; Archdesk (BoQs) [12]; Eque2 EValuate (bills) [11] |
| Rate build-ups (labour + materials per m2) from reusable resources | Causeway resource libraries with drag-in build-ups [6]; Archdesk composite rates [12]; ConQuest live labour and material rates [9] |
| Supplier and subcontract quotes, compared | Causeway tender comparison, with missing or odd rates flagged [6]; Archdesk side-by-side quotes [12] |
| Tender register and win rate | Archdesk tracks win/loss rates and a bid register [12]. Others: not confirmed |
| Won estimate → job budget | Archdesk converts the won estimate to the project budget [12]; ConQuest to Coins Evo [8]; EPCForge (ERPNext) makes a budget record from the BoQ [26] |
| Applications for payment, valuations, retentions, CIS | Access Coins [9]; Evolution Mx [23]; Construct for Sage [11]; Payapps for applications only [22] |
| Variations | Archdesk [12]; Zigaflow (approved lines) [17]; DocuSign variation approvals in Access [9] |

**API and integration status.** Archdesk: Xero certified partner and a Sage integration; an API is not mentioned
[12]. Causeway: says it links to "any back-office" system such as Sage and Xero. On an API, GetApp says none, while a
G-Cloud CausewayOne listing mentions Swagger API docs, so this is unresolved [34]. Access, Eque2, Evolution Mx: API not
confirmed. Kreo: API on Business [2]. Bluebeam: Studio API [29].

## 5. ERPNext and Odoo for estimating

**ERPNext (Frappe).**
- Built in: quotations, projects, and budgets against a project or cost centre. Budgets can Stop, Warn or Ignore on
  material requests, purchase orders and actual spend [28]. **No BoQ or rate build-up is built in.**
- Add-ons:
  - **EPCForge**: BoQ, rates, tasks, material requests, BoQ to budget. MIT licence, free, v16, **beta**, 7 installs [26].
  - **BuildSuite Core**: open source, MIT, v16. A team member says it covers BoQ, procurement and subcontract billing,
    but not client billing [35][36].
  - **"Construction ERP"**: v15, commercial, no public repo, posted June 2026 [35].
  - **ECOSIRE**: paid listing; the vendor page says purchase is not confirmed [37].
- Hosting: from US$10/month a site [27].
- Verdict: possible, but needs custom work. The BoQ apps are young.

**Odoo.**
- Built in: sales quotations and projects. Budgets on analytic accounts show achieved, committed and theoretical
  amounts [38]. Whether budgets are Enterprise-only is not confirmed from Odoo's own page. The OCA `account_budget_oca`
  (LGPL-3, beta, v18) gives budgets on Community, and OCA `project_budget` links them to projects [39].
- BoQ add-ons from third parties, all vendor-written:
  - boq_erisp: v17-19, ~US$146 on 18.0.
  - Probuse Project BoQ: v18, ~US$300.
  - Grev BoQ engine: rate libraries, v17/19.
  - Cerevantix: BoQ to purchase orders and progress billing, v17.
  - SDIT BoQ: v12-15 and Enterprise-only, so old [40].
- Pricing: Custom plan (adds the API and Studio) is about £46.80 a user a month per a Jan 2026 reseller document
  [24]. Odoo's site served prices in CAD and US$, not GBP [25].
- Verdict: workable with a partner. Rate build-ups and tender comparison need custom work.

## 6. Price data: SPON'S, BCIS, Laxton's

| Source | Cost | Licence terms (found) |
|---|---|---|
| Spon's Architects' and Builders' Price Book 2026 | £185 hardback (retailer) [41] | Each print copy has one VitalSource eBook code, **one user, until end Dec 2026** [41]. No data feed or API licence found (not confirmed) |
| BCIS Online | £1,194 to £4,576 a year, single licence, ex VAT; firms with 50+ staff must contact BCIS [42] | Subscription, by dataset (CapX includes Minor Works prices) [43]. A BCIS software licence bans passing data to third parties without consent, and bans derivative works [44] |
| Laxton's NRM / SMM 2026 | £140 NRM book; £110 to 130 SMM (ex VAT, retailer) [45] | Licence for reuse not confirmed |
| BCIS Small Works guide | 2023 edition seen; 2026 price not confirmed [46] | n/a |

**Can we use this data inside our tool?** Not without a written licence. The BCIS terms seen say no to sharing or
derivative works [44]. Spon's eBook access is for one user [41]. For a subcontractor, **their own rates and supplier
prices matter more** than published books (this is a judgement, not sourced). A firm could load its own BCIS or Spon's
figures inside its own copy, under its own licence. That needs checking with each publisher.

## 7. What a good estimate contains, and how variations link back

- **FMB guide (19 Aug 2024)** [47]. A quote needs:
  - business details and VAT number, a reference, the date, and who prepared it;
  - client details;
  - a detailed scope;
  - costs for materials (price and quantity), labour, and extras (building control, permits, waste, insurance-backed
    guarantee);
  - the timeline;
  - payment terms and deposits;
  - how long the quote is valid;
  - accreditations, and a place to sign.

  It separates an estimate (approximate) from a quote (fixed price for the agreed scope). It says the contract that
  follows should set a process for cost changes.
- **CIOB New Code of Estimating Practice (8th ed., 2018, Wiley)** [48]. It runs in stages from "consider and assess"
  to bid assembly and adjudication. It covers resource planning and pricing, the estimator's report, preliminaries,
  temporary works, and contract issues. Full contents are not confirmed.
- **RICS NRM.** The firm's measured items follow NRM 2 (bills) when main contractors issue BoQs. Cited by name only;
  no text is quoted.
- **How variations link back (a judgement from the tool features above).** Each priced BoQ line keeps its rate
  build-up. A variation is priced from the same rates, then logged against the job budget. Archdesk, Access and
  Zigaflow say they do this [9][12][17].

## 8. Stacks for this firm (about 7 commercial users)

Assumptions: 3 take-off seats (estimator plus 2 assistants), 7 estimating or commercial seats. Finance, payroll and
site users are **not** counted. Many prices are quote-only, so totals are a **formula plus a known part**, not a
quote.

### Stack A: best-of-breed, lightest lock-in
- Flow: Kreo Pro or Bluebeam Complete (take-off) → Excel rate library or Chalkstring → existing accounts plus Payapps.
- Known cost:
  - Kreo Pro: 3 × £1,500 = **£4,500/yr** ex VAT [2].
  - Or Bluebeam Complete: 7 × £438 = **£3,066/yr** incl. tax [1].
  - Payapps: from £32 a month per live contract. With N contracts at once: N × £384/yr [22].
- Unknown: the Chalkstring price; the accounts package.
- Risks: no single tender register; rates stay in spreadsheets; manual hand-over to the budget.
- **Our tool competes head-on with Kreo here.**

### Stack B: UK construction suite
- Flow: Access ConQuest (take-off, BoQ, tenders) → Access Coins (job costing, applications, CIS, retentions).
- Cost: **quote only** [8][9]. Implementation is quoted separately [8].
- Risks: high lock-in; long setup; price not public.
- Our tool fits before ConQuest, as a draft quantity file, if ConQuest can import it (not confirmed).
- **Variant:** Causeway Estimating + Causeway or Sage finance. Price not confirmed (one blog says £2,400 a licence [7]).

### Stack C: all-in-one SaaS, or open ERP
- **C1:** Archdesk (estimating, bid register, budget, variations) + Xero or Sage.
  - Cost not on the vendor page. Listings say from £330 to £690 a month [14].
  - Xero Ultimate £70 a month ex VAT [49].
  - Archdesk prices by user or by annual construction volume [13].
- **C2:** Odoo Custom + BoQ add-on + Kreo or Bluebeam.
  - Formula: users × £46.80 × 12 [24] + add-on ~US$150-300 one-off [40] + partner setup (not confirmed).
  - For 7 users: ~£3,931/yr licence only. A real ERP rollout would also license finance users.
- Risks:
  - Archdesk: a reviewer said estimating was weak [14].
  - Odoo: the subcontractor features (applications, retentions, CIS on applications) need custom work. This is
    judged from the add-on listings.

**Where our draft take-off tool fits.**
- **Kreo Pro and Togal already sell AI auto-measure** of rooms and walls on PDF drawings [2][3].
- Our edge would have to be:
  - reading the spec and the main contractor's BoQ alongside the drawings;
  - mapping to manufacturer system build-ups, which section 3 shows is a gap;
  - output that drops into the firm's estimating tool;
  - running on the firm's own Claude plan.
- On raw partition metres and ceiling m2 from clean PDFs, we compete with tools that cost £1,500 to £3,600 a user a
  year [2][3].

**Open questions for the firm:** how many tenders they price each month; their win rate; their current software
(estimating, take-off, accounts); how many contracts are live at once (this drives the Payapps cost); whether finance
and payroll users count towards the ERP.

---

## Appendix: small general builder (first brief, kept for reference)

- **EstimatorXpress (HBXL).** UK small-builder estimating with a price database. About £899/yr + VAT, or a £995
  perpetual licence (listings, not vendor) [50].
- **Buildxact.** UK plans £99/month (estimating only) and £179/month Pro (listing); links to Xero and QuickBooks [51].
- **Buildertrend.** Quote only. A late-2024 US$ figure was $449 to $989 a month (third party) [52]. CoConstruct is
  being phased out into Buildertrend; new projects in CoConstruct only until 31 Mar 2027 [53].
- **Clear Estimates.** US$79 a month; US cost data only [54]. Not a UK fit.
- **Estimator360.** US$269 a month flat (listings); NRM not confirmed [55].
- **Fieldmotion.** £45 to 55 per user a month, minimum 3 users, 36-month contract mentioned [56]. Field service
  quoting, not BoQ estimating.
- **Procore.** Annual fee by construction volume; no UK rate card [30].
- **Accounts.**
  - Xero UK: Ignite £18, Grow £39, Comprehensive £55, Ultimate £70 a month ex VAT. CIS subcontractor support on all
    plans; contractor CIS returns are a £5 a month add-on; project tracking on Ultimate [49].
  - QuickBooks UK Plus: about £56 a month + VAT, 5 users, projects (third party) [57]. Intuit's page did not load prices.
- **Monday.com.** Standard US$12, Pro US$19 per seat a month, billed yearly, minimum 3 seats [58].

---

## Sources (all seen 4 Dec 2026)

1. Bluebeam UK pricing — https://www.bluebeam.com/uk/pricing/
2. Kreo pricing — https://www.kreo.net/pricing
3. Togal.AI pricing — https://togal.ai/pricing
4. RIB CostX pricing (quote) — https://www.rib-software.com/en/rib-costx/pricing
5. RIB CostX listings and reviews (Capterra, Software Advice), CostXL — https://www.capterra.co.uk/software/75416/costx ; https://www.softwareadvice.com/za/construction/itwo-costx-profile/ ; https://www.rib-software.com/en/rib-costx/xl
6. CausewayOne Estimating — https://campaign.causeway.com/causeway-one-estimating-software
7. Meltplan, UK estimating software compared (18 Aug 2026) — https://www.meltplan.com/blogs/best-construction-estimating-software-in-the-uk-compared.md
8. Access Group construction pricing — https://theaccessgroup.com/en-gb/construction/pricing/
9. Access Group for subcontractors — https://theaccessgroup.com/en-gb/construction/industries/subcontractors
10. Eque2 EValuate, Capterra UK — https://www.capterra.co.uk/software/141175/evaluate
11. Eque2 company profile / Construct for Sage — https://yespress.io/eque2-ltd ; https://uk-marketplace.sage.com/en-GB/apps/81699/about:blank
12. Archdesk estimation — https://archdesk.com/en-gb/solutions/estimation
13. Archdesk pricing — https://archdesk.com/en-gb/pricing
14. Archdesk listings (Capterra UK, Software Advice UK, Slashdot) — https://www.capterra.co.uk/software/159905/archdesk ; https://www.softwareadvice.co.uk/software/168676/archdesk ; https://slashdot.org/software/p/Archdesk/
15. Chalkstring (search result for its specialist contractor page) — https://www.chalkstring.com/specialist-contractor-construction-estimating-software ; https://www.chalkstring.com/estimating-30dayfree
16. Chalkstring, TrustRadius — https://www.trustradius.com/products/chalkstring/pricing
17. Zigaflow plans and drylining page — https://www.zigaflow.com/plans ; https://zigaflow.com/industries/construction/drylining-partitions
18. Cubit listings and BSS — https://www.capterra.com/p/126183/Cubit/pricing/ ; https://www.softwareadvice.co.uk/software/477701/Cubit ; https://bsssoftware.co.uk
19. PlanSwift listings — https://www.capterra.com/p/70808/PlanSwift/pricing/ ; https://pricingsaas.com/companies/planswift/diffs/2026W38
20. Groundplan, Capterra — https://capterra.com/p/154585/Groundplan/
21. Countfire — https://countfire.com/security-estimating-software ; https://www.softwareadvice.com/construction/countfire-profile
22. Payapps UK subcontractor pricing — https://www.payapps.com/uk/pricing-subcontractors/
23. Evolution Mx listings — https://www.getapp.co.uk/software/2077941/evolution-mx ; https://www.capterra.co.uk/software/74419/evolution-mx
24. G-Cloud 15 Odoo reseller pricing document (21 Jan 2026) — https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/718848/861677969762032-pricing-document-2026-01-21-1303.pdf
25. Odoo pricing — https://www.odoo.com/pricing
26. EPCForge, Frappe Cloud marketplace — https://cloud.frappe.io/marketplace/apps/epcforge
27. Frappe Cloud pricing — https://frappe.io/cloud/pricing
28. ERPNext budgeting docs — https://docs.frappe.io/erpnext/user/manual/en/budgeting
29. Bluebeam developer / Studio API — https://support.bluebeam.com/developer/getting-started-dev-portal.html ; https://community.bluebeam.com/discussion/7846/file-downloads-with-markups-for-studio-sessions-via-api
30. Procore pricing — https://www.procore.com/pricing
31. British Gypsum White Book / BIM estimator — https://www.british-gypsum.com/Systems/internal-partitions-walls/gypwall-single-frame ; https://specificationonline.co.uk/articles/2016-03-23/british-gypsum-launches-revolutionary-bim-waste-estimator
32. Knauf, Siniat, Armstrong calculators — https://knauf.com/en-GB/our-services/knauf-ceiling-solutions ; https://siniat.co.uk/en-gb/uk/product-calculator ; https://armstrongceilings.com/drop-ceiling-calculator/en-us
33. Judge Ceilings calculators — https://judge-ceilings.co.uk/calculators
34. Causeway integration and API — https://www.causeway.com/construction-erp ; https://www.getapp.com/construction-software/a/causeway-estimating ; https://www.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-14/services/183537711292323
35. Frappe forum, "Construction ERP" thread — https://discuss.frappe.io/t/construction-erp/162956
36. BuildSuite, Frappe incubator — https://frappe.io/incubator/project/BuildSuite
37. ECOSIRE ERPNext construction app — https://ecosire.com/apps/erpnext/erpnext-construction-site-management
38. Odoo 19 budget docs — https://www.odoo.com/documentation/19.0/applications/finance/accounting/reporting/budget.html
39. OCA account_budget_oca / project_budget — https://apps.odoo.com/apps/modules/18.0/account_budget_oca ; https://apps.odoo.com/apps/modules/18.0/project_budget
40. Odoo BoQ apps — https://apps.odoo.com/apps/modules/18.0/boq_erisp ; https://apps.odoo.com/apps/modules/18.0/project_boq_construction_contracting ; https://apps.odoo.com/apps/modules/17.0/grev_od_construction_boq ; https://apps.odoo.com/apps/modules/17.0/cerevantix_construction_management ; https://apps.odoo.com/apps/modules/15.0/bill_of_quantity_sdit
41. Spon's A&B 2026 (Routledge, Wildy) — https://www.routledge.com/Spons-Architects-and-Builders-Price-Book-2026/AECOM/p/book/9781041079354 ; https://www.wildy.com/isbn/9781041079354/spon-s-architects-and-builders-price-book-2026-151st-ed-hardback-crc-press
42. BCIS Online subscription price (seen via search snippet; page 404 on fetch) — https://bcis.co.uk/?p=484
43. BCIS Schedule of Rates datasets — https://www.bcis.co.uk/?p=16401
44. BCIS software licence (Analysis XML Writer) — https://download.bcis.co.uk/BCISAnalysisXMLWriter/Licence.html
45. Laxton's 2026 prices (Dandy Booksellers, Professional Books) — https://www.dandybooksellers.com/acatalog/LAXTONS-NRM-Building-Price-Book-2026.html ; https://www.professionalbooks.co.uk/laxtons-smm-building-price-book-2026-pdf-994758
46. BCIS Small Works guide 2023 — https://bcis.co.uk/product/bcis-guide-to-estimating-for-small-works-price-book-2023-29th-edition-copy/
47. FMB, "Create winning quotes" (19 Aug 2024) — https://www.fmb.org.uk/resource/create-winning-quotes-and-win-more-projects-a-guide-for-uk-builders.html
48. CIOB New Code of Estimating Practice — https://www.ciobacademy.org/product/new-code-of-estimating-practice/ ; https://designingbuildings.co.uk/wiki/Code_of_estimating_practice
49. Xero UK pricing — https://www.xero.com/uk/pricing-plans/
50. EstimatorXpress listings — https://saasrat.com/products/estimatorxpress ; https://europeanpurpose.com/tool/hbxl-estimatorxpress ; https://www.capterra.com/p/126437/EstimatorXpress/
51. Buildxact, GetApp UK and UK site — https://www.getapp.co.uk/software/114407/buildxact ; https://www.buildxact.com/uk/features/construction-cost-tracking-software/
52. Buildertrend pricing (third party) — https://www.projul.com/blog/buildertrend-pricing
53. CoConstruct migration — https://coconstruct.com/migration
54. Clear Estimates — https://go.clearestimates.com/remodeling-estimating
55. Estimator360 listings — https://www.capterra.com/p/157622/Estimator360/pricing/
56. Fieldmotion pricing — https://fieldmotion.com/pricing/
57. QuickBooks UK price (Startups.co.uk; Accounts OS, Oct 2026) — https://startups.co.uk/accounting/quickbooks-cost ; https://accounts-os.com/blog/quickbooks-price-increase-2026
58. monday.com pricing — https://monday.com/pricing
