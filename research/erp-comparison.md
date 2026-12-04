# ERPNext vs Odoo for a UK fit-out specialist subcontractor

Research date: 4 December 2026. Every price and feature claim has a numbered source (list at the end, all seen
4 Dec 2026). "Not confirmed" means I could not check it on a current page. Guesses are marked **(guess)**.

**The firm (generic profile, no firm named):** a UK interior fit-out and refurbishment specialist subcontractor,
about 150 people, 10+ years trading. Offices in London and Birmingham, plus one in France. Trades: partitions,
ceilings, drylining, plastering and screeding, brick and block, joinery, tiling, decorating. Clients are mostly
Tier 1 main contractors, plus developers, architects and private clients. Jobs run 6 to 75 weeks. Users: about 25 to
40 office users, plus 20 to 40 site supervisors on phones. Uses Gmail, Google Calendar and Monday.com today.

Two sides of the Construction Act and CIS matter here:

- **Subcontractor side (most of the work):** the firm sends applications for payment to main contractors, receives
  payment notices and pay less notices, has retention held against it, and suffers CIS deductions.
- **Contractor side:** the firm pays its own labour-only subcontractors, so it deducts CIS and files monthly returns.

## Scores

Key: **B** built in. **A** needs an add-on. **C** needs custom work. **M** missing (nothing found, built in or as
an add-on). Sub = the firm as subcontractor; Con = the firm as contractor paying its own subs.

| # | Need | ERPNext (v15/v16) | Odoo Community (v19) | Odoo Enterprise (v19/v20) |
|---|---|---|---|---|
| 1 | Job costing, budget vs actual | B (timesheets roll up to the project; Budget per project) [32][33][34] | B for actual cost (project profitability); budget C or A (no budget module in Community) [9] | B (budgets are not in the Community code, so they come with Enterprise) [9] |
| 2 | Quotes, then variations | Quotes B [35]. Variations C, or A (paid, built to order) [29] | Quotes B [9]. Variations A (paid app) [14] or C | Quotes B. Variations A [14] or C |
| 3a | Construction Act, Sub: send applications, track payment and pay less notices received | C (a paid app, built to order, has interim certificates, not confirmed for UK notices) [30] | C. Only US-style (AIA) billing apps found [15]; no UK notice app found | C (same) |
| 3b | Construction Act, Con: issue payment and pay less notices to own subs | C | C | C |
| 4a | CIS, Sub: record deductions suffered on sales | C (paid ECOSIRE app says it has CIS, not confirmed which side) [28] | C | C. Odoo's monthly return covers vendor bills only [8] |
| 4b | CIS, Con: deduct and file monthly return | C or A (paid, built to order; no open app found) [28] | A (paid app works out deductions; you file yourself) [11] | B (official "UK - Construction Industry Scheme" module sends the monthly return) [8][9] |
| 5 | VAT, domestic reverse charge, MTD | DRC: C (tax template set-up; built-in UK template not confirmed). MTD: A (free app, v15 and v16, updated Jul 2026) [24][25] | DRC: B (UK chart has "Reverse Charge (Domestic)" taxes) [10]. MTD: M (UK reports module is not in Community [9]; old apps only for v10 to v12 [58]) | DRC B [10]. MTD B (sends VAT return to HMRC by API) [8] |
| 6 | Subcontractors: orders, invoices, insurance and RAMS in date | Orders and invoices B (standard buying). Insurance and RAMS expiry: C | Orders and invoices B (Purchase) [9]. Expiry: C | Same as Community; expiry C |
| 7 | Purchasing and materials to a job | B (budget checks on expense against project) [34] | B (purchase, stock and project links in Community code) [9] | B |
| 8 | Timesheets and labour cost by job | B (costing rate per employee and activity) [33] | B (Timesheets in Community code) [9] | B |
| 9a | Retention, Sub: retention held against the firm | A (paid, built to order) [29] or C | A (paid apps, e.g. Probuse retention) [12][13] | A (same) [12][13] |
| 9b | Retention, Con: retention the firm holds on its subs | A or C [29] | A [13] or C | A [13] or C |
| 10 | Gmail, Google Calendar, Monday.com | Calendar B [36]. Gmail: email account set-up (OAuth details not confirmed). Monday: A via Pipedream/Alumio [38] | Calendar B [16]. Gmail B (Gmail module in Community code) [9]. Monday A (Zapier or apps store) [17][18] | Same as Community |
| 11 | Phone use on site | Browser; no official app found, only third-party apps [39] | Browser only; official app is Enterprise only [19][20] | B (official iOS and Android app) [19] |
| - | Multi-company (UK + France), multi-currency | B [37] | B for multi-currency (core); multi-company not confirmed for Community | Multi-company needs the paid **Custom** plan [1][2] |

**Headline.** No product covers the firm's core commercial cycle out of the box: applications for payment, payment
and pay less notices, and retention all need add-ons or custom work in all three. Odoo Enterprise is the only one
with official UK CIS monthly returns and MTD VAT built in. ERPNext and Odoo Community need paid or custom work for
CIS, and Community has no maintained MTD option.

## 1. What each product is

- **ERPNext** (Frappe). Open source, no licence fee. Frappe Cloud sites have "no user limit"; they are limited by
  CPU time per day [22]. Versions 15 and 16 are current (the MTD app supports both) [24].
- **Odoo Community.** Free, open source core. The 19.0 code holds the basic UK chart of accounts (`l10n_uk`) but not
  the UK reports, CIS, budgets, full accounting, Studio, Sign, Planning or Field Service modules [9].
- **Odoo Enterprise.** Paid per user. The UK docs are now at version 20.0 [8]. UK modules: accounting reports with
  MTD VAT, BACS files, CIS monthly return, and the HMRC API connector [8].

## 2. Notes on the hard items

**Construction Act (item 3).** I found no UK payment notice or pay less notice module for either product. Odoo apps
for "progress billing" follow the US AIA forms [15]. One general Odoo contract app lists interim payment
certificates, variations, advance payments and retention for $750.59 [14]. ECOSIRE sells built-to-order ERPNext
apps with interim payment certificates and retention [29][30]. A free community "Construction ERP" app for ERPNext
v15 exists on the Frappe forum [31]; its quality and upkeep are not confirmed. For a firm whose cash depends on
applications to Tier 1 contractors, plan custom work here in any case.

**CIS (item 4).** Odoo Enterprise: set CIS on each subcontractor, enter the HMRC verification number and rate (0%,
20% or 30%), apply the CIS tax to labour lines only, then send the "CIS Deduction (GB)" report to HMRC [8]. The docs
say monthly returns work for vendor bills only [8], so the subcontractor side (deductions suffered) needs set-up or
custom work. Online verification of subs from inside Odoo: not confirmed. Pokutsoft's app ($60.84, v18 to v20,
updated 10 Oct 2026) only works out deductions and statements; you file the CIS300 yourself [11]. ERPNext: no open
CIS app found; ECOSIRE sells one built to order, price not confirmed [28].

**MTD VAT (item 5).** ERPNext: the free "Making Tax Digital (UK VAT)" app by iMORPHr supports v15 and v16 [24]; its
last code change was 23 Jul 2026 (v16.0.3) [25]. It runs through the "iMORPHr MTD Connector" [24]; whether that has a
fee is not confirmed. The older Case Solved UK app supports v14 only and charges per submission [26]; its GitHub page
needed a login on 4 Dec 2026, so its upkeep is not confirmed. A UK partner (Zikpro) said its MTD app had first HMRC
approval, final step pending [27]. Odoo Enterprise: built in [8]. Whether each product is on HMRC's list of
recognised MTD software [48]: not confirmed.

**Insurance and RAMS in date (item 6).** Neither product tracks document expiry for subcontractors out of the box,
as far as I found. Plan a small custom field set with reminders (C).

**Phones (item 11).** Odoo's official app says "Odoo 16 or higher (Enterprise only)" [19]; Community users use the
browser [20]. ERPNext has no official app that I found; third-party apps exist (e.g. "insider for Frappe" covers
check-in, material requests, tasks and timesheets) [39].

## 3. How each product charges site supervisors

- **ERPNext:** no per-user charge. Add 20 to 40 supervisors at £0 licence cost; you may need a bigger server [22].
- **Odoo:** every internal user with backend access pays; portal users (clients, suppliers) are free [2]. A "Light
  User" exists (CAD 12.90 on the page I saw) for employees without a full login, covering things like time off,
  expenses and barcode; it needs a quote from an Odoo advisor [2]. Whether Light Users can log timesheets or raise
  purchases: not confirmed. If supervisors need full logins, add 20 to 40 full users.

## 4. Cost for year one (25 and 50 users)

**Exchange rates:** ECB reference rates, 4 Dec 2026: USD 1 = £0.77227; EUR 1 = £0.83413 [50].

**Unit prices used**

| Item | Price | Source |
|---|---|---|
| Odoo Enterprise, Custom plan (needed for multi-company and for custom or third-party modules) | £46.80 per user per month | UK partner G-Cloud list, Jan 2026 [3]. Not confirmed on odoo.com (it showed me CAD prices [1]). |
| Odoo Enterprise, Standard plan | £31.10 per user per month [3]; another source saw about £18 promo, £23 renewal, July 2026 [4] | Conflicting. Standard has no multi-company [1]. |
| Odoo.sh hosting | about $72 per worker per month, $0.25 per GB, $18 per staging branch | Third-party pages [6][7]; Odoo's page showed no figures [5] |
| Odoo Online hosting | £0, up to 100 GB; custom modules need Odoo.sh [1] | [1] |
| Frappe Cloud | site plans $10 to $75 per month; bug-fix warranty from $50 [22]; dedicated servers from $40 per month, sold in pairs (app + database) [21][23] | London region available [23] |
| Self-hosted server | Hetzner dedicated vCPU from €36.99 per month [49] | Size needed for 25 or 50 users: not confirmed |

**Assumptions (guesses):** Odoo.sh with 2 workers and 50 GB for 25 users, 4 workers and 100 GB for 50 users, plus
one staging branch. Frappe Cloud: the $75 site plan for 25 users; two $40 servers (the floor) for 50 users. One
Hetzner server for 25 users, two for 50. Add-on: one Odoo construction contract app at $750.59 = £580 [14].

**Formula:** year one = licences (users x price x 12) + hosting x 12 + add-ons + set-up + custom work.

**Recurring licences and hosting, per year**

| Option | 25 users | 50 users |
|---|---|---|
| Odoo Enterprise on Odoo.sh | 25 x £46.80 x 12 = £14,040 + hosting £1,617 = **£15,657** | £28,080 + £3,067 = **£31,147** |
| Odoo Enterprise on Odoo Online | £14,040 + £0 = **£14,040** (no third-party modules) | £28,080 |
| Odoo Enterprise self-hosted | £14,040 + server £370 = **£14,410** | £28,080 + £741 = **£28,821** |
| Odoo Community self-hosted | £0 + £370 = **£370** | £741 |
| ERPNext on Frappe Cloud | $75 x 12 = £695 | 2 x $40 x 12 = £741 (floor) |
| ERPNext self-hosted | £370 | £741 |

Site supervisors on Odoo, if they need full logins: add 20 to 40 x £46.80 x 12 = **£11,232 to £22,464 a year**. On
ERPNext: £0 licence.

**Year-one totals with set-up (before custom construction work)**

Set-up ranges: Odoo, £20,000 to £45,000 for 15 to 50 users and £45,000 to £80,000 for 50 to 100 users (a UK Odoo
partner's guide, so may run high) [44]. ERPNext, $15,000 to $25,000 for 50 users = £11,584 to £19,307 (a vendor's
guide) [42].

| Option | 25 users | 50 users |
|---|---|---|
| Odoo Enterprise, Odoo.sh | £15,657 + £580 + £20,000 to £45,000 = **£36,237 to £61,237** | £31,147 + £580 + £45,000 to £80,000 = **£76,727 to £111,727** |
| Odoo Enterprise, self-hosted | £14,410 + £580 + £20,000 to £45,000 = **£34,990 to £59,990** | £28,821 + £580 + £45,000 to £80,000 = **£74,401 to £109,401** |
| Odoo Enterprise, Odoo Online | £14,040 + £20,000 to £45,000 = **£34,040 to £59,040** (cannot add retention or contract apps) | £28,080 + £45,000 to £80,000 = **£73,080 to £108,080** |
| Odoo Community, self-hosted | Not costed: needs accounting reports, MTD, CIS and budgets built or found; no reliable figure | Not costed |
| ERPNext, Frappe Cloud | £695 + £11,584 to £19,307 = **£12,279 to £20,002** | £741 + £11,584 to £19,307 = **£12,325 to £20,048** |
| ERPNext, self-hosted | £370 + same = **£11,954 to £19,677** | £741 + same = **£12,325 to £20,048** |

**Custom construction work, all options (guess):** payment and pay less notices, applications, retention both sides,
insurance and RAMS expiry, CIS subcontractor side. For Odoo Enterprise maybe 10 to 25 days; for ERPNext maybe 30 to
60 days, because CIS returns and retention must also be built. At £588 to £1,500 a day [44][46] that is roughly
**£6,000 to £37,500 (Odoo Enterprise)** and **£17,600 to £90,000 (ERPNext)**. These day counts are my guesses, not
quotes. Self-hosting also needs someone to run servers, backups and upgrades: not costed.

## 5. Set-up time and consultants

- **Odoo:** 12 to 20 weeks for 15 to 50 users; 20 to 32 weeks for 50 to 100 users [44].
- **ERPNext:** 8 to 12 weeks for medium firms, 12 to 16+ for complex ones [43]; another guide says 1 to 6 months
  [42]. Frappe's own starter packs are for firms under 50 users, remote only [41].
- **Consultant needed?** Yes, for a firm this size, for either product (accounting set-up, CIS, data move,
  construction custom work). Frappe says firms with 50+ active users or custom apps should use a partner [41].
- **UK day rates:** Odoo contractor median £425 (England, job adverts) [45]. Odoo partners £600 to £1,400; custom
  development £800 to £1,500 (UK partner's guide) [44]. General ERP consultant median about £588 to £605 [46].
  ERPNext-specific UK rate: not confirmed.

## 6. UK partners and add-ons

**Odoo partners (UK):** Target Integration (lists construction; offices include Birmingham) [47]; SDLC Corp
(Coventry; says CIS ready) [47]; Smart IT (Lancashire; says it is Odoo's largest UK partner) [47]; Portcities UK
[47]. Gold status and construction track record: check on Odoo's partner finder.

**Frappe/ERPNext partners (UK):** Midocean Technologies (certified, London address, on Frappe's directory) [40];
Zikpro (says it is certified; not found on Frappe's directory) [27][40].

**Add-ons and their upkeep**

| Add-on | Product | Versions | Upkeep seen | Price |
|---|---|---|---|---|
| UK - Construction Industry Scheme (official) | Odoo Enterprise | docs at 20.0 [8] | Official | in licence |
| UK - Accounting Reports, MTD VAT (official) | Odoo Enterprise | 20.0 [8] | Official | in licence |
| UK CIS Subcontractor Verification (Pokutsoft) | Odoo | 18, 19, 20 [11] | updated 10 Oct 2026 | $60.84 |
| Retention for construction (Probuse) | Odoo | 18, 19 [12] | not confirmed | not confirmed |
| Retention & IPC Integration (Probuse) | Odoo | 18, 19, 20 [13] | not confirmed | $420.57 |
| Construction Contract Management (Odoo DevHouse) | Odoo | 18 [14] | not confirmed | $750.59 |
| Monday.com connectors | Odoo | 17 to 19 [18] | not confirmed | varies |
| Making Tax Digital (iMORPHr) | ERPNext | 15, 16 [24] | last change 23 Jul 2026 [25] | free listing |
| ERPNext United Kingdom (Case Solved) | ERPNext | 14 only [26] | not confirmed (repo needs login) | per VAT submission |
| UK MTD/VAT + CIS (ECOSIRE) | ERPNext | 15, 16 [28] | vendor claim | not confirmed |
| Contract milestones and retention (ECOSIRE) | ERPNext | 15, 16 [29] | vendor claim | not confirmed |
| Construction ERP (community) | ERPNext | 15 [31] | not confirmed | free |

## 7. Also consider: UK construction ERPs

A firm of 150 people with Tier 1 clients often compares these. Prices are mostly quote-only.

| Product | What I found | Price |
|---|---|---|
| Access Coins (formerly COINS) | Per user; first contract covers set-up; 3-year first term [51]. Said to handle CIS natively [52] | Not confirmed (quote) [51] |
| Eque2 (EVision / Construct, on Sage or Dynamics) | Said to handle CIS natively [52] | Third-party estimate £3,000 to £5,000 per user per year [53]; not confirmed by vendor |
| Causeway commercial suite | Said to handle CIS natively [52] | Not confirmed (quote) [52] |
| Sage 200 + construction add-ons | Sage 200 desktop user about £51 to £62.50 per month (resellers) [55]; Sicon construction modules £569 per site licence (older list) [56] | Partly confirmed, may be old |
| Evolution Mx (Integrity Software) | Listing shows "from £500", unclear if per user or per feature [54] | Not confirmed |
| Viewpoint Vista / Spectrum | Not checked | Not confirmed |

## 8. Main risks

**Odoo Enterprise**
- Per-user cost grows with every supervisor login (up to £22,464 a year more for 40) [2][3].
- UK GBP list price not confirmed on odoo.com; prices differ by country [1][3][4].
- Retention and contract apps are small third-party apps; they need Odoo.sh or self-hosting [1] and may lag
  yearly Odoo upgrades.
- CIS subcontractor side and all Construction Act notices still need custom work [8].

**Odoo Community**
- No maintained MTD VAT, no CIS return, no budgets, no official phone app [9][19][58]. Too much to build for this firm.

**ERPNext**
- UK compliance rests on small apps or paid build-to-order work: CIS has no open, maintained app [28]; MTD depends on
  one small publisher [24][25].
- No official phone app [39].
- Fewer UK partners found [40]; higher custom bill (guess) for CIS, retention and notices.
- Frappe Cloud sites are limited by daily CPU time, so 50 to 90 users likely need dedicated servers [22].

**Both**
- Neither is a construction system. The firm's cash cycle (applications, notices, retention) is custom work, which
  someone must keep working through upgrades.

## 9. Recommendation

**For this firm:** do not pick either open-source product first. A 150-person specialist subcontractor whose cash
depends on applications to Tier 1 contractors, retention and CIS on both sides is the core market of UK construction
ERPs (Access Coins, Eque2, Causeway). Get two or three quotes from them first, with 25 to 40 office users and 20 to
40 site users priced separately.

**If an open-source ERP is chosen,** pick **Odoo Enterprise on the Custom plan, on Odoo.sh**, with a UK partner that
has construction clients. Reasons: official CIS monthly return, MTD VAT and domestic reverse charge built in
[8][10]; multi-company for the French office [1]; official phone app [19]; more UK partners [47]. Budget about
£36,000 to £61,000 for year one at 25 users, or £77,000 to £112,000 at 50, plus custom work for notices and
retention, plus supervisor logins.

**ERPNext is better when:** licence cost for many site users matters most (no per-user fee [22]), the firm has or
hires its own developer to build and maintain CIS, retention and notice features, and it accepts fewer UK partners.

**What I could not confirm**
- Odoo's own GBP prices on odoo.com, Odoo.sh prices on Odoo's page, and Light User rights (timesheets, purchases).
- Whether Odoo Community supports multi-company.
- Whether Odoo, its UK module, or any ERPNext MTD app is on HMRC's recognised software list.
- Online subcontractor verification with HMRC inside Odoo.
- Any maintained open CIS app for ERPNext; ECOSIRE prices.
- ERPNext UK consultant day rates; server sizes for 25 and 50 users.
- Prices for Access Coins, Causeway, Viewpoint; Eque2 and Evolution Mx only from third parties.

## Sources

All seen 4 December 2026. Some third-party pages were read through search result excerpts, not opened in full.

1. Odoo pricing: https://www.odoo.com/pricing
2. Odoo pricing plan and FAQ (paying users, Light User, multi-company): https://www.odoo.com/pricing-plan
3. Target Integration, G-Cloud 15 pricing document (Jan 2026): https://assets.applytosupply.digitalmarketplace.service.gov.uk/g-cloud-15/documents/718848/861677969762032-pricing-document-2026-01-21-1303.pdf
4. ERP Research, Odoo pricing: https://www.erpresearch.com/pricing/odoo
5. Odoo.sh pricing: https://www.odoo.sh/pricing
6. Host4Geeks, Odoo cost: https://host4geeks.com/blog/how-much-does-odoo-cost/
7. OEC.sh, Odoo.sh pricing: https://oec.sh/odoo-pricing/odoo-sh
8. Odoo docs, United Kingdom localisation (20.0): https://www.odoo.com/documentation/latest/applications/finance/fiscal_localizations/united_kingdom.html
9. Odoo Community source, branch 19.0, addons list (commit 32b7343, 4 Dec 2026): https://github.com/odoo/odoo/tree/19.0/addons
10. Odoo Community UK tax template (Reverse Charge (Domestic)): https://github.com/odoo/odoo/blob/19.0/addons/l10n_uk/data/template/account.tax-uk.csv
11. Pokutsoft, UK CIS Subcontractor Verification: https://apps.odoo.com/apps/modules/19.0/gb_uk_cis_subcontractor_verification_stateme
12. Probuse, Retention for construction contracting projects: https://apps.odoo.com/apps/modules/18.0/retention_construction_contracting_projects
13. Probuse, Retention & IPC Integration: https://apps.odoo.com/apps/modules/18.0/retention_integration_ipc_sale
14. Odoo DevHouse, Construction Contract Management: https://apps.odoo.com/apps/modules/18.0/construction_contract_mgmt
15. Pokutsoft, Progress Billing (AIA style): https://apps.odoo.com/apps/modules/18.0/construction_progress_billing_aia
16. Odoo docs, Google Calendar sync: https://www.odoo.com/documentation/18.0/applications/productivity/calendar/google.html
17. Zapier, monday.com + Odoo: https://zapier.com/apps/monday/integrations/odoo
18. Odoo apps, monday.com integration: https://apps.odoo.com/apps/modules/19.0/sh_monday_integration
19. Odoo app, Google Play: https://play.google.com/store/apps/details?id=com.odoo.mobile
20. Odoo forum, Community on mobile: https://www.odoo.com/forum/help-1/odoo17-community-in-mobile-phone-253704
21. Frappe Cloud pricing: https://frappe.io/cloud/pricing
22. Frappe Cloud site plans: https://frappe.io/cloud/sites
23. Frappe Cloud data residency (London region): https://docs.frappe.io/customer-guide/security/data-residency
24. Frappe Marketplace, Making Tax Digital: https://cloud.frappe.io/marketplace/apps/making_tax_digital
25. iMORPHr making-tax-digital repository (last commit 23 Jul 2026): https://github.com/imorphr/making-tax-digital
26. Frappe Marketplace, ERPNext United Kingdom (Case Solved): https://cloud.frappe.io/marketplace/apps/uk
27. Frappe forum, ERPNext UK VAT MTD app (Zikpro): https://discuss.frappe.io/t/erpnext-uk-vat-mtd-app/159246
28. ECOSIRE, ERPNext UK MTD HMRC VAT (with CIS): https://ecosire.com/apps/erpnext/erpnext-uk-mtd-hmrc-vat
29. ECOSIRE, ERPNext contract payment milestones and retention: https://ecosire.com/apps/erpnext/erpnext-contract-payment-milestones
30. ECOSIRE, ERPNext construction site management: https://ecosire.com/apps/erpnext/erpnext-construction-site-management
31. Frappe forum, Construction ERP app: https://discuss.frappe.io/t/construction-erp/162956
32. ERPNext docs, project costing: https://docs.frappe.io/erpnext/project-costing
33. ERPNext docs, activity cost: https://docs.frappe.io/erpnext/activity-cost
34. Frappe blog, Improving ERPNext Projects (budget per project): https://frappe.io/blog/product-updates/improving-erpnext-projects
35. ERPNext docs, quotation: https://docs.frappe.io/erpnext/quotation
36. ERPNext docs, Google Calendar: https://docs.frappe.io/erpnext/google_calendar
37. ERPNext docs, multi-currency and multi-company: https://docs.frappe.io/erpnext/multi-currency-accounting and https://docs.frappe.io/erpnext/user/manual/en/multi-company
38. Pipedream, ERPNext + monday: https://pipedream.com/apps/erpnext/integrations/monday
39. Third-party ERPNext phone apps: https://apps.apple.com/gb/app/erpnext-mobile/id6479046579 and https://apps.apple.com/us/app/-/id6475108611
40. Frappe partners: https://frappe.io/partners and https://frappe.io/partners/india/midocean-technologies-private-limited
41. Frappe, ERPNext success pack: https://frappe.io/erpnext/success-pack
42. ECOSIRE, ERPNext implementation cost guide: https://ecosire.com/blog/erpnext-implementation-cost-guide
43. Ksolves, ERPNext implementation timeline: https://www.ksolves.com/blog/erpnext/erpnext-implementation-timeline-complete-guide
44. Softomate Solutions, Odoo implementation cost UK (updated 1 Oct 2026): https://www.softomatesolutions.com/blog/odoo-implementation-cost-uk/
45. ITJobsWatch, Odoo contracts, England: https://www.itjobswatch.co.uk/contracts/england/odoo.do
46. ITJobsWatch, ERP consultant contracts: https://www.itjobswatch.co.uk/contracts/uk/erp%20consultant.do and https://www.itjobswatch.co.uk/contracts/buckinghamshire/erp%20consultant.do
47. Odoo UK partners: https://erpresearch.com/odoo-partners/target-integration-ltd-uk ; https://sdlccorp.com/uk/odoo-development-company/ ; https://www.odoo.com/partners/smart-information-technologies-ltd-442178 ; https://portcities.net/odoo-gold-partner-uk
48. HMRC, find MTD VAT compatible software: https://www.gov.uk/guidance/find-software-thats-compatible-with-making-tax-digital-for-vat
49. Hetzner Cloud prices: https://www.hetzner.com/cloud
50. ECB reference rates via Frankfurter (4 Dec 2026): https://api.frankfurter.app/latest?from=USD&to=GBP,EUR,CAD
51. Access Group, Access Coins pricing: https://www.theaccessgroup.com/en-gb/construction/pricing/access-coins/
52. Compare the Cloud, UK construction software with CIS: https://www.comparethecloud.net/articles/construction-project-software-uk-contractors-cis-rams
53. SaaSRat, EVision (Eque2): https://saasrat.com/products/evision
54. Capterra UK, Evolution Mx: https://www.capterra.co.uk/software/74419/evolution-mx
55. Sage 200 prices: https://alphalogix.co.uk/?p=3897 and https://erpresearch.com/pricing/sage-200
56. Sicon price lists: https://www.sicon.co.uk/additions-for-sage-200/sicon-price-lists/
57. (not used)
58. Odoo apps, old MTD VAT module (v10 to v12): https://apps.odoo.com/apps/modules/12.0/account_mtd_vat
