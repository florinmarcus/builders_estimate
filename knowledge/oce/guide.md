# OpenConstructionERP (OCE): role guide with click paths

Trial site: https://oce.18-169-224-89.sslip.io, v20.7.1. Mock data only. Work item W1.11, 5 Dec 2026.
Words in links are explained in the [glossary](../glossary.md).

## How Claude uses this

Florin is not a construction expert and will not read this page. Claude reads it and walks him through the live
app by voice, one step at a time: "Click **Projects** in the left menu. Now click the card **J-002 Mock office
fit-out**." Rules for Claude:

1. Say one step, wait for "done" or "next". Use the labels on this page exactly as written (they are what the screen
   shows, in **bold**).
2. Paths marked **checked 5 Dec 2026** were clicked on the live site by Claude. Paths marked **not checked** come
   from the app's own permission list or menus seen once; say "this may look different" before using one.
3. Log in as the role Florin wants to see. Emails are below. Passwords are in AWS Parameter Store,
   `/builders-lab/oce-trial/users` (SecureString, JSON email -> password). Never read a password aloud, paste it in
   chat or put it in a file. Florin can fetch it himself, or Claude fills it in a browser it controls.
4. Everything on this site is mock. Never type real firm, client or person names, real prices or real drawings.
5. Nothing here sends anything. Do not use "Submit for Review" with real people, invitations, or the e-mail and
   portal features.

## The app in one picture

OCE is one very large web app (271 modules on the server, 202 links in the full left menu). For a fit-out
subcontractor's bid only a few screens matter:

| Area (left menu heading) | Screens we use | In construction terms |
|---|---|---|
| OVERVIEW | **Dashboard**, **Projects** | the job list |
| ESTIMATING | **Bill of Quantities** | the priced [bill of quantities](../glossary.md#bill-of-quantities) |
| COST DATA | **Assemblies**, **Cost Database** | [assembly](../glossary.md#assembly) recipes and rate library |
| TAKEOFF | **PDF Measurements**, **Quantity Takeoff** | [take-off](../glossary.md#take-off) from drawings |
| ESTIMATE DETAIL | **Preliminaries** | [preliminaries](../glossary.md#preliminaries) |
| PROCUREMENT | **Procurement**, **Tenders**, **Subcontract packages**, **Quote capture** | buying after the [tender](../glossary.md#tender) |
| CHANGE | **Variations** | [variation](../glossary.md#variation) |
| System (bottom left) | **Settings**, **Users** (admin) | set-up |

```mermaid
flowchart LR
    subgraph roles[Mock users]
        CM[commercial.manager<br/>manager]
        QS[qs<br/>editor]
        ES[estimator<br/>editor]
        AE[assistant.estimator1 and 2<br/>viewer]
        BU[buyer<br/>editor]
        PM[procurement.manager<br/>manager]
        AD[trial.admin<br/>admin]
    end
    subgraph screens[Main screens]
        P[Projects<br/>J-002 hub]
        B[Bill of Quantities<br/>lines, rates, totals]
        A[Assemblies<br/>rate build-up]
        M[Markups &amp; Overheads<br/>prelims, OH, profit]
        X[Export<br/>Excel, PDF]
        PR[Procurement<br/>RFQ, orders]
        V[Variations]
        U[Users, Settings]
    end
    ES --> P --> B
    ES --> A
    ES --> M
    AE --> B
    QS --> B
    QS --> V
    CM --> M
    CM --> X
    BU --> PR
    PM --> PR
    AD --> U
    B --> X
```

## Users and OCE roles

OCE has four access levels: **viewer < editor < manager < admin**. Its names "estimator", "qs" and "surveyor" are
only other names for editor (`backend/app/core/permissions.py`, ROLE_ALIASES). Project membership adds a project
role (owner, project manager, estimator, member).

| Our role | Email | Display name | OCE role | On J-002 |
|---|---|---|---|---|
| admin | trial.admin@example.com | Trial Admin (mock) | admin | owner (made it) |
| commercial manager | commercial.manager@example.com | Commercial Manager (mock) | manager | project manager |
| [quantity surveyor](../glossary.md#quantity-surveyor) | qs@example.com | Quantity Surveyor (mock) | editor | member |
| [estimator](../glossary.md#estimator) | estimator@example.com | Estimator (mock) | editor | estimator |
| assistant estimator 1 | assistant.estimator1@example.com | Assistant Estimator 1 (mock) | viewer | estimator |
| assistant estimator 2 | assistant.estimator2@example.com | Assistant Estimator 2 (mock) | viewer | estimator |
| buyer | buyer@example.com | Buyer (mock) | editor | member |
| procurement manager | procurement.manager@example.com | Procurement Manager (mock) | manager | member |

Made by `trial/oce_users.py` (functions `admin_login`, `make_users`, `make_project`). Re-running it changes nothing
that is already there.

What each level may do, from the live permission list (`/api/v1/admin/permissions/matrix`, 5 Dec 2026). Rows
marked * were also tried live with that role:

| Action | viewer | editor | manager | admin |
|---|---|---|---|---|
| Open projects, bills, recipes, rates, reports | yes | yes | yes | yes |
| Add or change bill lines and quantities, export the bill * | yes | yes | yes | yes |
| Delete bill lines, import a bill | no | yes | yes | yes |
| Make or change projects | no | yes | yes | yes |
| Make or change assemblies (recipes) and library rates * | no | yes | yes | yes |
| Add or change markups (prelims, overheads, profit) * | **yes in practice** (list says no) | yes | yes | yes |
| Delete markups, delete library rates, delete projects | no | no | yes | yes |
| Make RFQs and purchase orders (draft) | no | yes | yes | yes |
| Approve or issue purchase orders, award a tender, open sealed bids | no | no | yes | yes |
| See the user list * | no | no | yes | yes |
| Make users, change roles | no | no | no | yes |

Seen live: a viewer (assistant estimator) changed a quantity and **also changed a markup** (prelims 10% to 11%,
in the UI and by API), although the list says markups need editor. A viewer was refused "users.list" and
"assemblies.create" (403). So "viewer" is not read-only on bills or markups. Values were set back.

Assemblies (recipes) are private to the user who made them: our recipe MOCK-PART-01 was made by trial.admin, and
the estimator cannot see it (empty list, 404), even as a member of J-002. Each estimator builds their own recipes.

## First login (every user, once)

**Checked 5 Dec 2026** (all eight users).

1. Open https://oce.18-169-224-89.sslip.io . The page **Sign in** shows. Type the email, then the password, press
   Enter.
2. A **SETUP WIZARD** opens (Step 1 of 7). Click **English (UK)**, then **Get started**.
3. Step 2 "How would you like to start?": click **Choose your profile**. (Do not pick **Ready-made pack**: it
   installs sample projects and cost databases.)
4. Step 3 "What does your company do?": click **Subcontractor / Trade Contractor** (42 modules), then **Continue**.
5. Step 4 "Review your modules": click **Continue**.
6. Step 5 "How your platform will look": click **Skip**. (This also skips step 6, Data.)
7. Step 7 "You're all set": click **Start working**. The **Dashboard** opens.
8. If a box "What will you use?" shows (admin only), click **Later**.
9. If a small box "Sidebar navigation, Step 1 of 8" shows, press Esc, then click **Exit tour**.

Do not click **Skip setup - open in English** on step 1: it gives US English labels (**Bid Schedule** instead of
**Bill of Quantities**) and a short 55-link menu without Procurement or Variations. If that happened, Settings has
a "restart onboarding" action (not clicked; we reset it by API, `DELETE /api/v1/users/me/onboarding/complete/`).

Admin only: do **not** run the wizard again as trial.admin, and do not change workspace modules. On 5 Dec 2026 the
app stopped starting after a server restart; the cause was a database password mismatch, but the admin wizard was
under suspicion and the manager asked us to leave it alone.

## What everyone sees after login

**Checked 5 Dec 2026** (admin, estimator, qs). Top bar, left to right: **Select project** (project picker),
the page name, **Project journey**, **Find a module…** search, bell (notifications), language flag, round
initial (account menu). Bottom right: **AI assistant** (no AI key on our server, so AI features do not work).

Left menu, top: **Search**, a drop-down showing **All** (the work mode: **Estimator**, **Site manager**,
**Finance**, **Manager**, **All**), then headings with links. Headings in order: LEARN, OVERVIEW, DESIGN,
TAKEOFF, COST DATA, ESTIMATING, DRAWINGS & FILES, REALITY CAPTURE & 3D, SURVEY & LAND, MODEL COORDINATION,
SCHEDULING, COST CONTROL & RISK, COMMERCIAL, PROCUREMENT, ESTIMATE DETAIL, CHANGE, RECORDS & CAPTURE, FIELD
OPERATIONS, ON SITE, RESOURCES & ASSETS, QUALITY, HANDOVER & COMMISSIONING, SAFETY & ESG, ESG & CARBON,
COMMUNICATION, DOCUMENTS, REAL ESTATE, FINANCE, CONTROLS & BI, RATE BUILD-UP, AI ESTIMATING, AUTOMATION & AI.
Bottom: **System**, **Settings**, **Users**, **Edit menu**, **About**.

All eight users saw the same links (202 for editor roles, 200 to 202 for others); the menu does not shrink by
role. Pages a role may
not use open but refuse the action. Tip: the menu is long; scroll inside it, or use **Find a module…** at the
top and type the page name.

The site also holds 13 **sample projects** from the maker (German, US, Chinese and other jobs) and three seeded
demo accounts. Ignore them; our job is **J-002 Mock office fit-out**.

## Estimator

Main job: price the bill for the [tender](../glossary.md#tender) to the
[main contractor](../glossary.md#main-contractor).

### E1. Open the project

**Checked 5 Dec 2026.**

1. In the left menu click **Projects** (under OVERVIEW). The page **Projects** shows "14 projects".
2. Click the card **J-002 Mock office fit-out**. The project hub opens: status **Active**, currency **GBP**, text
   "Mock data only: an interior fit-out subcontractor's tender for an office floor."
3. The top-left picker now shows **J-002 Mock office…**: other pages now open this project.

In construction terms: open the job file for one tender. See [tender](../glossary.md#tender).

### E2. See the bill and its totals

**Checked 5 Dec 2026.**

1. With J-002 picked, click **Bill of Quantities** (under ESTIMATING). A list "27 estimates across 14 projects"
   shows.
2. Click **Tender bill (mock)** (J-002 Mock office fit-out, 26,629 GBP, 8 pos.). The bill grid opens.
3. Read the grid: columns **Pos.**, **Description**, **Code**, **Unit**, **Quantity**, **Unit Rate**, **Total**.
   Sections **1 PARTITIONS** £7,847.20, **2 CEILINGS** £10,156.00, **3 FINISHES** £4,188.00.
4. Box at top right: **GRAND TOTAL £26,629.44**, "3 sections · 8 positions".
5. Scroll down past the grid: **Direct Cost £22,191.20**, then **Preliminaries (mock) 10.00% £2,219.12**,
   **Overheads (mock) 5.00% £1,109.56**, **Profit (mock) 5.00% £1,109.56**, **Net Total £26,629.44**.

In construction terms: the priced [bill of quantities](../glossary.md#bill-of-quantities); direct cost plus
[preliminaries](../glossary.md#preliminaries) and [overheads and profit](../glossary.md#overheads-and-profit).

### E3. See a rate build-up

**Checked 5 Dec 2026.**

1. In the bill, line **1.1** (Metal stud partition) shows a tag **56% LAB · 44% MAT**: it has a build-up.
2. Click the small arrow **>** at the left of line 1.1 (or the toolbar button "Expand Resources").
3. Rows open under it: **MATERIAL** Plasterboard 12.5 mm, 4.00 m² at 3.20 = £12.80; **MATERIAL** C stud 2.00 m
   at 1.10; **MATERIAL** U track 0.80 m at 1.05; **MATERIAL** Drywall screws 30 nr at 0.02; **LABOR** Dryliner
   labour 0.75 h at 28.00. Sum £37.44 per m², the line's **Unit Rate**.
4. Under the rows: **Add Resource**, **From Database**, **From Catalog**, "Qty per 1 m2".

In construction terms: the [rate build-up](../glossary.md#rate-build-up) for 1 m² of partition, from an
[assembly](../glossary.md#assembly) called MOCK-PART-01.

### E4. Change a rate

**Checked 5 Dec 2026** (admin and estimator).

1. In the bill, find line **2.1** (Suspended grid ceiling).
2. Double-click the number in **Unit Rate** (32.00). It becomes a box.
3. Press Ctrl+A, type the new rate (for example 33.00), press Enter.
4. **Total** for 2.1 and **GRAND TOTAL** change at once. (Seen: 33.00 x 240 = £7,920.00.)
5. To undo: the curved arrow "Undo (Ctrl+Z)" in the toolbar, or type the old rate again.

State on 5 Dec 2026: line 2.1 is back at 32.00 (the estimator set it back); grand total £26,629.44.

In construction terms: re-price one measured item in the [bill of quantities](../glossary.md#bill-of-quantities).

### E5. See or change markups

**Checked 5 Dec 2026** (commercial manager changed prelims 10% to 12% and back).

1. In the bill, scroll down to the box **Markups & Overheads** (with a count, 3).
2. Rows: **MARKUP NAME**, **CATEGORY**, **%**, **AMOUNT**, **ACTIVE**. Our rows: Preliminaries (mock) Overhead
   10.00%; Overheads (mock) Overhead 5.00%; Profit (mock) Profit 5.00%.
3. Buttons: **Add Markup**, **Apply Regional Template** (has a UK template: prelims 13%, overheads 5%, profit 5%,
   then risk, contingency and VAT 20%; no source for the numbers).
4. To change one: click its percentage once (for example **10.00%**). A box opens. Press Ctrl+A, type the new
   number (12), press Enter. **AMOUNT** and **Grand Total** change at once.
5. The **ACTIVE** switch turns a markup off; the bin icon deletes it (manager and up). Set it back after a demo.

In construction terms: [preliminaries](../glossary.md#preliminaries) and
[overheads and profit](../glossary.md#overheads-and-profit) on top of direct cost.

### E6. Export the bill

**Checked 5 Dec 2026.**

1. In the bill toolbar (the row of small icons under **Add Position**), click the icon with an arrow pointing up
   out of a tray (tooltip **Export**).
2. A list opens: tick box "Sale rates: markups in unit rates", **Estimate PDF details**, **Excel (.xlsx)**,
   **CSV (.csv)**, **Internal estimate (PDF)**, **GAEB XML (.x83)**, **GAEB XML (.x84) - with prices**,
   **FIEBDC-3 (.bc3)**, **Check what the file loses…**
3. Click **Excel (.xlsx)**. A file "Tender bill (mock).xlsx" downloads: one sheet BOQ with lines, section
   subtotals, Direct Cost, each markup, Grand Total.

In construction terms: the priced bill to send with the [tender](../glossary.md#tender). (Draft only; we never
send.)

### E7. Open the recipe library

**Checked 5 Dec 2026** (as trial.admin, who made the recipe; the estimator sees "No assemblies yet").

1. Left menu, under COST DATA, click **Assemblies**. Page "Reusable cost recipes for common construction
   elements", buttons **Export**, **Browse Library**, **Import**, **New Assembly**.
2. Click **MOCK-PART-01** (Metal stud partition, 2 x 12.5 mm board each side (mock)).
3. The recipe page shows code, category **Partitions**, unit **m²**, **GBP**; buttons **Apply to BOQ**,
   **Cost DB**, **From Catalog**, **Add material**; a **Parameters** box ("Add parameter"); then a table
   **DESCRIPTION**, **TYPE** (Mat, Labor, Equip, Oper, Sub, OH), **FACTOR**, **QUANTITY**, **UNIT**, **UNIT COST**,
   **TOTAL**.

In construction terms: the [assembly](../glossary.md#assembly) library.

Cannot do (editor): delete markups, delete library rates, delete projects, approve orders, manage users.

## Assistant estimator (1 and 2)

OCE role viewer. Login, wizard and menu **checked 5 Dec 2026** for both; tasks checked for assistant.estimator1.

- Sees: the same menu as everyone.
- Main tasks: E1 open the project, E2 see the bill, then change a quantity: double-click the number in
  **Quantity** (line 3.2, 120.000), Ctrl+A, type 121, Enter (**checked**, then set back to 120). Same clicks as the
  estimator for E3 and E6.
- Cannot do: make assemblies or library rates (refused, checked by API), see users (refused), delete lines, make
  projects. Can, wrongly, change markups (see the table above).

In construction terms: measures and enters quantities from [take-off](../glossary.md#take-off) for the
[estimator](../glossary.md#estimator) to price.

## Quantity surveyor (QS)

OCE role editor. Login, menu and Variations page **checked 5 Dec 2026**; E1, E2, E5, E6 use the same clicks as the
estimator.

- Variations (**checked**): with J-002 picked, left menu under CHANGE click **Variations**. Page text "Track
  variation notices, requests, orders, daywork and EoT claims through to final account." Button **New Notice**;
  counters **OPEN NOTICES**, **PENDING REQUESTS**, **ACTIVE ORDERS**, **COST IMPACT**, **SCHEDULE (DAYS)**,
  **OPEN EOT CLAIMS**; tabs **Notices**, **Requests**, **Orders**, **Daywork**, **EoT Claims**. All zero for J-002.
- Cannot do: delete markups or projects, approve orders, manage users.

In construction terms: the [quantity surveyor](../glossary.md#quantity-surveyor) checks the bill and later
values [variations](../glossary.md#variation).

## Commercial manager

OCE role manager. Login, wizard, menu and E5 (change a markup) **checked 5 Dec 2026**.

- Main tasks: E2 read totals, E5 set markups, E6 export; on the bill page top: **Submit for Review**, **Lock
  Estimate** (locks the bill; changes then need **Create Revision**). Project hub: status drop-down **Active /
  On hold / Finished / Cancelled**.
- After a win: bill page **⋯** (More actions) has **To tender**, **Compare**, **Create Revision**, **Revisions**
  (seen as admin). The API also has "create budget" from a bill (not tried).
- Can also: delete markups and projects, award a tender, see the user list. Cannot: make users.

In construction terms: sets [overheads and profit](../glossary.md#overheads-and-profit), signs off the
[tender](../glossary.md#tender), turns a win into the job [budget](../glossary.md#budget).

## Buyer

OCE role editor. Login, wizard, menu and the Procurement page **checked 5 Dec 2026**.

- Open Procurement (**checked**): pick J-002 (Projects, then the card), then left menu under PROCUREMENT click
  **Procurement**. Page "Manage purchase orders and goods receipts", tabs **Requisitions**, **Purchase Orders**,
  **Goods Receipts**, **Vendors**, **Catalog**; "No purchase orders"; button **New Purchase Order** (not clicked).
- Other pages (menu labels seen): **Procurement** ("Quick vendor quotes (RFQ) through to purchase orders"),
  **Tenders**, **Subcontract packages**, **Quote capture**, **Supplier Catalogues**, all under PROCUREMENT.
- Main tasks: make an RFQ and a draft purchase order from the bill's materials.
- Cannot do: approve, issue or cancel purchase orders.

In construction terms: buys boards, studs and ceiling grid against the job's
[cost heads](../glossary.md#cost-head).

## Procurement manager

OCE role manager. Login, wizard, menu and the Procurement page **checked 5 Dec 2026** (same page as the buyer).
Same pages as the buyer, plus may approve and issue purchase orders and
change procurement settings.

In construction terms: approves orders against the [budget](../glossary.md#budget).

## Admin

**Checked 5 Dec 2026**: login, wizard, Dashboard, Projects, bill, export. **Users** is at the bottom left under
**System**. Dashboard shows counters (14 Projects, 27 BOQs, 271 Modules, 11 Users: our 8 plus 3 seeded demo
accounts).

## Notes for us

Good for UK interiors:

- Bill grid with sections, live totals, markups shown line by line under the bill. Easy to read aloud.
- Rate build-up per line (material and labour rows, "Qty per 1 m2") and recipes (assemblies) you can apply to a
  line; seen working.
- UK English language, GBP, m² and m units. UK markup template (numbers unsourced). Video guides on the
  dashboard name UK topics (NRM 2 pricing, JCT payments, CIS and VAT reverse charge).
- Export to Excel, CSV and PDF; GAEB and BC3 for German and Spanish formats.
- Lock, revisions, compare, "Submit for Review".

Missing or weak (seen 5 Dec 2026):

- **VAT reverse charge** (construction, CIS): not seen in the bill or markups. The code study found reverse-charge
  data in the code; not seen on screen. Not confirmed.
- **NRM 2** (RICS): no NRM 2 bill structure seen; sections are free text. A dashboard video names NRM 2. Not
  confirmed further. (Cite by name only.)
- Unit "nr" shows as **no** in the grid and the Excel file.
- Excel export puts an internal ID in the **Unit** column of each section row.
- Cost breakdown counts lines with no build-up as **Material** (69.2% Material for our bill), which is wrong.
- A resource rate is stored as 1.0499999999999998 (float), shown as 1.05.
- The menu is huge (202 links) and the same for every role; a guide like this one is needed.
- Assemblies are private to their maker: no shared recipe library for the estimating team (seen).
- Project hub showed **GRAND TOTAL £0.00** and **POSITIONS 0** while the bill held £26,629.44.

Risks:

- **Demo login** gave the seeded demo **admin** account with no password (`POST /api/v1/users/auth/demo-login/`).
  Closed at the proxy on 5 Dec 2026 (403). A rebuilt server must keep that block, or turn demo seeding off.
- Permission gaps: a viewer can change markups (above).
- App reports `"env":"development"` in `/api/health`.
- Invisible zero-width characters in the page footer (also seen in its repo by our code study).
- The app stopped starting after a server restart on 5 Dec 2026: database password mismatch; the boot script now
  resets it.
- Demo login: now refused at our proxy (Caddy returns 403). The demo accounts still exist inside the app.
