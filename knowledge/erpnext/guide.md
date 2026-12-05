# ERPNext v16 role guide: click paths for the J-002 sample job (W1.10)

**How Claude uses this.** Florin does not read this page. Claude reads it, then walks him through the live trial
site by voice, one step at a time: "click the shopping-cart icon on the far left, it says Buying when you hover".
Every path below gives the exact on-screen labels. "Checked 5 Dec 2026 on v16.62" means a script logged in as
that mock user in a real browser (Chromium) and clicked the path to the end. Paths not marked that way were not
clicked. Each task ends with "In construction terms" and links to the [glossary](../glossary.md).

Site: `https://erpnext.18-169-224-89.sslip.io` (trial, mock data only; ERPNext 16.62.0, Frappe 16.63.1).
Users are `<role>@example.com` (see `trial/erpnext_users.py` USERS). Passwords live in Parameter Store
`/builders-lab/erpnext-trial/users`. Never read them out, type them into chat or show them on screen.

```mermaid
flowchart LR
    CM["Commercial Manager"] --> Q["Selling: Quotation"]
    CM --> P["Projects: Project<br/>Budgets tab"]
    CM --> BV["Accounts: Budget Variance"]
    CM --> PO["Buying: Purchase Order"]
    QS["Quantity Surveyor"] --> Q
    QS --> SO["Selling: Sales Order"]
    QS --> P
    QS --> BV
    EST["Estimator"] --> BOM["Manufacturing: BOM"]
    EST --> IP["Item Price list<br/>(Search)"]
    EST --> Q
    EST --> SQ["Buying: Supplier Quotation"]
    AE["Assistant Estimator"] --> BOM
    AE --> Q
    BUY["Buyer"] --> RFQ["Buying: Request for Quotation"]
    BUY --> SQ
    BUY --> PO
    PM["Procurement Manager"] --> RFQ
    PM --> SQ
    PM --> PO
```

## Getting around (all roles)

Checked 5 Dec 2026 on v16.62, all six roles.

1. Open the site. The login page has **Email**, **Password** and a **Continue** button.
2. After login you land on an **Apps** screen with one tile: **ERPNext**. Click it.
3. You arrive at **Setup > Home** (a dashboard: Orders to Deliver, Active Customers, Total Active Items...).
4. On the far left is a thin strip of icons (the dock). Hovering shows each name. From top: **Search**,
   **Notifications**, then the workspaces **Setup, Accounts, Selling, Buying, Stock, Manufacturing, Projects,
   Assets, Quality**. All six roles see all nine icons. The user's initials are at the bottom (User Menu).
5. Clicking a workspace icon opens its sidebar (the second column). The sidebar only lists screens that user may
   open, so it differs by role (lists below).
6. Sidebar entries with a ">" arrow (**Reports, Setup, Items, Budgeting, Tools**) are groups. Click to open or
   close them. The browser remembers which groups are open. If the entry you want is not showing, click its group
   once. If it vanished, the group was open and you just closed it: click again.
7. Lists show one row per record. Click the first text of the row (customer or supplier name, or the ID) to open it.
8. Records open with tabs along the top (for example **Details / Terms / More Info / Connections**).
9. Anything not in a sidebar: press **Ctrl+K** (or click **Search** at the top), type the name, press Enter.

Safety: never click **Submit**, **Cancel**, **Create**, **Actions** or **New Email** while walking Florin
through. The draft PO shows a banner "Submit this document to confirm". Leave it a draft (AGENTS.md rule 5).

## The J-002 records (mock)

| What | ERPNext record | List row to click |
|---|---|---|
| Tender return | Quotation SAL-QTN-2026-00001, £36,437.54, status Ordered | Mock Main Contractor Two Ltd |
| Won order | Sales Order SAL-ORD-2026-00001, status To Deliver and Bill | Mock Main Contractor Two Ltd |
| Rate build-ups | BOM-EST-PAR70-001, -CEIMF-, -LINDD-, -SKMDEC-, -DOOR- | BOM-EST-PAR70-001 (cost £28.02) |
| The job | Project PROJ-0001 "J-002 Office fit-out, Level 2 (mock)", 6 tasks | J-002 Office fit-out, Level 2 (mock) |
| Budget | BUDGET-00000001/2/3: Materials £8,270.11, Labour £17,559.00, Preliminaries £6,000.00 | BUDGET-00000001 |
| Price request | RFQ PUR-RFQ-2026-00001, 10 materials, 2 suppliers | Mock Interiors Ltd |
| Supplier price | Supplier Quotation PUR-SQTN-2026-00001, £7,557.06 | Mock Drylining Merchant Ltd |
| Order | Purchase Order PUR-ORD-2026-00001, £7,557.06, Draft | Mock Drylining Merchant Ltd |

## Commercial Manager (`commercial.manager`)

**Sidebars after login** (after the role change below). Selling: Home, Dashboard, Customer, Quotation, Sales Order, Delivery Note, Sales Invoice,
Reports, Items, POS, Setup. Buying: Home, Dashboard, Supplier, Material Request, Request for Quotation, Supplier
Quotation, Purchase Order, Purchase Receipt, Purchase Invoice, Reports, Items, Setup. Projects: Home, Dashboard,
Project, Task, Timesheet, Reports, Setup. Accounts: Home, Dashboard, Chart of Accounts, Sales Invoice, Purchase
Invoice, Payment Entry, Journal Entry, Reports, Banking, Taxes, Budgeting, Setup. Manufacturing: Home, BOM,
Reports, Subcontracting.

**1. Check the J-002 quote before it goes out.** Checked 5 Dec 2026 on v16.62.
1. Click **Selling** in the dock.
2. Click **Quotation** in the sidebar.
3. Click the row **Mock Main Contractor Two Ltd** (SAL-QTN-2026-00001).
4. On **Details**, scroll down. Items table: 5 measured items and Preliminaries. Then **Total (GBP) £36,437.54**,
   then **Taxes and Charges**: Tax Category "Domestic Reverse Charge (mock)", tax rate 0, Grand Total £36,437.54.
5. Click the **Connections** tab: it shows **Sales Order 1** (the bid was won).

In construction terms: the [quote](../glossary.md#quote) is the priced [tender](../glossary.md#tender) return to the
[main contractor](../glossary.md#main-contractor). Rates already include [overheads and profit](../glossary.md#overheads-and-profit);
[preliminaries](../glossary.md#preliminaries) is one lump-sum line; VAT is [reverse charge](../glossary.md#reverse-charge-vat),
so none is charged.

**2. See the job and its budget.** Checked 5 Dec 2026 on v16.62.
1. Click **Projects** in the dock, then **Project** in the sidebar.
2. Click the row **J-002 Office fit-out, Level 2 (mock)**. The list shows Estimated Cost £31,829.11.
3. Tabs: **Overview / Details / Tasks / Customer / Costing / Budgets / Progress updates / More Info / Connections**.
4. Click **Budgets**. Three rows: Materials (mock) £8,270.11, Labour (mock) £17,559.00, Preliminaries (mock)
   £6,000.00. Each is Active, 2026-2027, Yearly, "Warns on orders".

In construction terms: the won bid's cost becomes the job [budget](../glossary.md#budget), split by
[cost head](../glossary.md#cost-head) ([handover to budget](../glossary.md#handover-to-budget)). Quote minus cost is the
[margin](../glossary.md#margin): £4,608.43.

**3. Budget against spend.** Checked 5 Dec 2026 on v16.62.
1. Click **Accounts** in the dock.
2. In the sidebar click **Budgeting** to open it, then **Budget Variance**.
3. The report opens with "Nothing to show", because **Budget Against** defaults to Cost Center. Change the
   **Budget Against** box (in the filter row at the top) to **Project**.
4. Three J-002 rows: Budget, Actual 0.000 (nothing bought yet; the PO is a draft), Variance.

In construction terms: a first look at cost against budget, the start of a
[CVR](../glossary.md#cost-value-reconciliation-cvr). ERPNext has no valuation or value side (gaps G09, G12).

**4. See what is about to be ordered.** Checked 5 Dec 2026 on v16.62.
1. Click **Buying** in the dock, then **Purchase Order**.
2. Click the row **Mock Drylining Merchant Ltd** (status Draft, £7,557.06).
3. Banner: "Submit this document to confirm". Do not submit. Items: 10 materials, Required By 08-01-2027.

In construction terms: a draft [purchase order](../glossary.md#purchase-order) to the merchant for J-002 materials.
It sits against the Materials budget of £8,270.11.

Also seen: **Request for Quotation**, **Supplier Quotation**, **Sales Order**, **BOM** and the **Budget** list (Accounts
> Budgeting > Budget) all open for this role. Checked 5 Dec 2026 on v16.62.

**Cannot.** Open the Item Price list (the rate library). Search "Item Price" offers only reports. Enter opens the
**Item Prices** report: read-only, with Valuation Rate, Sales and Purchase Price List and BOM Rate per item.

## Quantity Surveyor (`qs`)

**Sidebars after login.** Selling: same as the Commercial Manager. Projects: Home, Dashboard, Project, Task,
Timesheet, Reports, Setup. Accounts: as the Commercial Manager. Buying: Home, Dashboard, Supplier, Material Request, Request for
Quotation, Supplier Quotation, Purchase Order, Purchase Receipt, Purchase Invoice, Reports, Items, Setup.
Manufacturing: Home, Subcontracting.

**1. Read the quote.** Same clicks as Commercial Manager task 1. Checked 5 Dec 2026 on v16.62.

**2. See the won order.** Checked 5 Dec 2026 on v16.62.
1. Click **Selling** in the dock, then **Sales Order**.
2. Click the row **Mock Main Contractor Two Ltd** (SAL-ORD-2026-00001, To Deliver and Bill, £36,437.54).

In construction terms: the order from the main contractor after the bid is won. The real document is a
subcontract order under a JCT subcontract. ERPNext has no [retention](../glossary.md#retention) or
[variation](../glossary.md#variation) on it (gaps G10, G09).

**3. Job budget and tasks.** Checked 5 Dec 2026 on v16.62.
1. Click **Projects** in the dock, then **Project**, then the row **J-002 Office fit-out, Level 2 (mock)**.
2. Click **Budgets**: the three cost-head budgets (as Commercial Manager task 2).
3. Click **Tasks**: six tasks, one per quote line (EST-PAR70, EST-CEIMF, EST-LINDD, EST-SKMDEC, EST-DOOR,
   EST-PRELIMS), all Open, 11-01-2027 to 26-03-2027, 0%.
4. Or: **Projects** dock > **Task** in the sidebar lists the same six tasks.

In construction terms: the [budget](../glossary.md#budget) by [cost head](../glossary.md#cost-head) is what the
[quantity surveyor](../glossary.md#quantity-surveyor) reports cost against. The tasks mirror the
[bill of quantities](../glossary.md#bill-of-quantities) lines.

**4. Budget Variance report.** Same clicks as Commercial Manager task 3. Checked 5 Dec 2026 on v16.62.

**5. See the RFQ, supplier quote and draft PO.** Checked 5 Dec 2026 on v16.62.
1. Click **Buying** in the dock, then **Request for Quotation**.
2. Click the row **Mock Interiors Ltd** (PUR-RFQ-2026-00001).
3. **Supplier Quotation** and **Purchase Order** in the same sidebar open the same way (row **Mock Drylining
   Merchant Ltd**).

In construction terms: the QS reads what the buyers commit, to check it against the budget.

**Cannot.** Open the Item Price list. It gets the read-only **Item Prices** report, as the Commercial Manager does.

## Estimator (`estimator`)

**Sidebars after login.** Manufacturing: Home, Dashboard, BOM Creator, BOM, Production Plan, Work Order, Job Card,
Stock Entry, Reports, Subcontracting, Tools, Setup. Selling: Home, Dashboard, Customer, Quotation, Sales Order,
Delivery Note, Items, POS, Setup. Projects: Home, Dashboard, Project, Task, Timesheet, Reports, Setup. Buying: Home, Dashboard,
Supplier, Material Request, Request for Quotation, Supplier Quotation, Purchase Order, Purchase Receipt, Reports,
Items, Setup.

**1. See a rate build-up.** Checked 5 Dec 2026 on v16.62.
1. Click **Manufacturing** in the dock.
2. Click **BOM** in the sidebar. Five rows; Total Cost shows each cost rate (EST-PAR70 £28.02).
3. Click the row **BOM-EST-PAR70-001** (Item to Manufacture EST-PAR70). Green tag: Default.
4. Tab **Production Item**: Quantity 1 Square Meter, then **Components**: plasterboard 2.200 m2 at £3.20, studs
   2.100 m at £1.30, track 0.735 m at £1.15, sundries, then labour hours.
5. Click the **Costing** tab: Raw Material Cost £28.02, Total Cost £28.02.

In construction terms: a [rate build-up](../glossary.md#rate-build-up) for 1 m2 of partition. Quantities already
include the [waste factor](../glossary.md#waste-factor); labour is hours times the [labour rate](../glossary.md#labour-rate).
The sell rate £32.07 adds [overheads and profit](../glossary.md#overheads-and-profit). The BOM is not linked to the quote
line (gap G04): our code copies the rate.

**2. Check the rate library.** Checked 5 Dec 2026 on v16.62.
1. Press **Ctrl+K** (or click **Search**), type `Item Price`.
2. The first option is **Item Price List**. Press Enter.
3. 21 rows: materials and labour on **Standard Buying** (plasterboard £3.20, drylining labour £30.00 per hour...),
   and the sale items on **Standard Selling** (EST-PAR70 £32.07...).

In construction terms: the firm's price book for materials and labour, the inputs to every
[unit rate](../glossary.md#unit-rate).

**3. Find the quote that used these rates.** Same clicks as Commercial Manager task 1. Checked 5 Dec 2026 on v16.62.

**4. Read the supplier quote.** Checked 5 Dec 2026 on v16.62.
1. Click **Buying** in the dock, then **Supplier Quotation**.
2. Click the row **Mock Drylining Merchant Ltd** (PUR-SQTN-2026-00001, £7,557.06).
   The RFQ opens the same way (**Request for Quotation** > row **Mock Interiors Ltd**).

In construction terms: a [supplier quote](../glossary.md#supplier-quote) answering the [RFQ](../glossary.md#rfq); the
estimator checks it against the rates used in the tender.

**5. See the job.** **Projects** dock > **Project** > row **J-002 Office fit-out, Level 2 (mock)**. Tabs: Overview,
Details, Tasks, Customer, Costing, Progress updates, Connections. There is no **Budgets** tab for this role.
Checked 5 Dec 2026 on v16.62.

**Cannot.** See the Budget list (no Budget in the Accounts sidebar).

## Assistant Estimator (`assistant.estimator1`, same for `assistant.estimator2`)

**Sidebars after login.** Manufacturing: same as the Estimator. Selling: same as the Estimator. Projects: Home,
Timesheet, Reports. Buying: Home, Items.

**1. See a rate build-up.** Same clicks as Estimator task 1. Checked 5 Dec 2026 on v16.62.

**2. Read the quote.** Same clicks as Commercial Manager task 1. Checked 5 Dec 2026 on v16.62.

In construction terms: the assistant does the [take-off](../glossary.md#take-off) and drafts build-ups for the
[estimator](../glossary.md#estimator) to check.

**Cannot (checked 5 Dec 2026).**
- Open Project PROJ-0001: no Project in the Projects sidebar. The list loads by API, but the record is refused.
- Open the Item Price list. Search "Item Price" then Enter opens **Item Price Stock**, with the message "User
  assistant.estimator1@example.com does not have doctype access via role permission for document Item Price".
- Open the RFQ, Supplier Quotation, Purchase Order or Budget: none are in the sidebars.
- Run Budget Variance: message "You don't have permission to get a report on: Cost Center".

## Buyer (`buyer`)

**Sidebars after login.** Buying: Home, Dashboard, Supplier, Material Request, Request for Quotation, Supplier
Quotation, Purchase Order, Purchase Receipt, Purchase Invoice, Reports, Items, Setup. Stock: Home, Dashboard, Item,
Warehouse, Material Request, Stock Entry, Purchase Receipt, Delivery Note, Reports, Tools, Serial & Batch, Setup.
Manufacturing: Home, Dashboard, BOM, Work Order, Stock Entry, Reports, Subcontracting. Projects: Home only.
Selling: Home, Dashboard, Customer, Sales Order, Delivery Note, Reports, Items, Setup.

**1. Find the price request (RFQ).** Checked 5 Dec 2026 on v16.62.
1. Click **Buying** in the dock, then **Request for Quotation**.
2. Click the row **Mock Interiors Ltd** (PUR-RFQ-2026-00001, Submitted).
3. **Suppliers** table: Mock Drylining Merchant Ltd and Mock Builders Merchant Ltd ("Send Email" off). **Items**: 10
   materials, summed from the build-ups and rounded to whole packs, Required Date 08-01-2027.

In construction terms: an [RFQ](../glossary.md#rfq) to two merchants for the J-002 materials, by
[pack size](../glossary.md#pack-size). Nothing was emailed.

**2. Compare the supplier quote.** Checked 5 Dec 2026 on v16.62.
1. **Buying** dock > **Supplier Quotation** > row **Mock Drylining Merchant Ltd** (£7,557.06, valid till 31-01-2027).

In construction terms: the merchant's [supplier quote](../glossary.md#supplier-quote). Only one of the two has replied
in the mock data.

**3. See the draft PO.** Checked 5 Dec 2026 on v16.62.
1. **Buying** dock > **Purchase Order** > row **Mock Drylining Merchant Ltd** (Draft, £7,557.06).
2. Do not click **Submit**.

In construction terms: the [purchase order](../glossary.md#purchase-order) the [buyer](../glossary.md#buyer) would
place, timed for [lead time](../glossary.md#lead-time) before the work starts on site (11-01-2027).

**4. See the won order and build-ups.** **Selling** dock > **Sales Order** > row **Mock Main Contractor Two Ltd**,
and **Manufacturing** dock > **BOM** > **BOM-EST-PAR70-001**. Both open. Checked 5 Dec 2026 on v16.62.

**Cannot (checked 5 Dec 2026).** Open the Quotation (no Quotation in the Selling sidebar; refused by API). Open
Project PROJ-0001, the Tasks or the Budget. Run Budget Variance ("You don't have permission to get a report on:
Cost Center"). The Item Price list is refused, but Search "Item Price" then Enter opens the read-only **Item Prices**
report. So the buyer cannot see the job budget when ordering. Only the PO's budget warning tells them.

## Procurement Manager (`procurement.manager`)

**Sidebars after login.** Buying: Home, Dashboard, Supplier, Material Request, Request for Quotation, Supplier
Quotation, Purchase Order, Purchase Receipt, Reports, Items, Setup. Stock: adds Stock Reconciliation to the
Buyer's list. Manufacturing: Home, Dashboard, BOM, Stock Entry, Reports, Subcontracting. Projects: Home only.
Selling: Home, Dashboard, Customer, Delivery Note, Items. Accounts: Home, Banking, Taxes, Setup.

**1 to 3. RFQ, supplier quote, draft PO.** Same clicks as Buyer tasks 1 to 3. Checked 5 Dec 2026 on v16.62.

In construction terms: the [procurement manager](../glossary.md#procurement-manager) signs off orders and keeps the
supplier list. **BOM** also opens (Manufacturing > BOM), to see what each item needs.

**Cannot (checked 5 Dec 2026).** Open the Quotation or the Sales Order (neither is in the Selling sidebar; refused
by API). Open the Project, Tasks or Budget. Budget Variance is not in the Accounts sidebar. The Item Price list is
refused: Search "Item Price" then Enter opens **Item Price Stock** with a "does not have doctype access" message.

## Role changes made for this guide (5 Dec 2026)

In `trial/erpnext_users.py` USERS, re-run with `python3 trial/erpnext_users.py`:

| User | Added | Why |
|---|---|---|
| commercial.manager | Accounts Manager, Projects User | Budget is readable only by Accounts Manager in v16; Task needs Projects User |
| qs | Accounts Manager, Stock User | read the job budget; read RFQ, Supplier Quotation and PO |
| estimator | Purchase Master Manager, Stock User | Item Price (rate library) needs a Master Manager role in v16; read RFQs and supplier quotes |

Accounts Manager is broad (all accounting). That is fine on a mock trial. A real firm would want a custom
read-only Budget permission instead. Buyer and procurement manager still cannot see the Project or its budget.
That is left as it is: not their main task in this flow.
