# Bidwright trial: role guide and click paths (W1.12)

Mock data only. Firm "Mock Interiors Ltd", job "J-002 Mock office fit-out". Made-up rates. Bidwright is AGPL;
nothing of its code is in this repo.

## How Claude uses this

Florin is not a construction expert and will not read this page. Claude reads it and walks him through the live
app by voice, one step at a time: "Click **Quotes** at the top. Now click the row **J-002 Mock office
fit-out**." Rules for Claude:

1. Say one step, wait for "next". Use the **bold** labels exactly; they are what the screen shows.
2. Before a task, say in one line what it means in construction terms (each task has an "In construction terms"
   line with links to the [glossary](../glossary.md)).
3. Log in as the role that does the task. Passwords are in AWS Parameter Store, never in chat (see
   [README](README.md)). Florin can read his own password there; Claude never says it aloud or types it.
4. **Never** click **Send Quote**, **Delete Quote**, **Delete Revision**, **Invite member** for a real person, or
   any AI button that would run an agent. Nothing leaves the app. A quote here is a draft for an estimator.
5. If a path below is not marked "checked 5 Dec 2026", say so to Florin before trying it.
6. If the screen does not match, take a screenshot, read it, and say what you see. Do not guess.

**Known problem (5 Dec 2026, must be fixed before a live walkthrough).** In a normal browser the web app at
`https://bidwright.18-169-224-89.sslip.io` shows "Bidwright could not reach its API ... HTTP 404" and login fails.
The published web image calls `/api/...` on its own host, and our Caddy sends that host only to the web app. All
"checked" paths below were clicked in Chromium with a work-around that sends `/api/*` to the API host. Fix on the
server: in the Caddy block for the `bidwright` host, send `/api/*` to `127.0.0.1:3001` and the rest to
`127.0.0.1:3000`.

Other things Florin will notice:

- Money shows **$** although **Settings > Organization > General > Currency** is **GBP** (the quote's currency is
  GBP inside; only the sign is wrong). Seen on screen and in the PDF.
- Date boxes follow the browser's language (mm/dd/yyyy in a US-English browser).
- The PDF page size starts as US Letter; change it under **Page Setup** in PDF Studio (not checked).

## Main areas

| Top menu label | What it is |
|---|---|
| **Dashboard** | Totals of open quotes, margin, win rate |
| **Projects** | Containers that group several quotes (empty in this trial) |
| **Intake** | Upload a tender pack to start a quote (the reading part needs AI, see below) |
| **Quotes** | The list of quotes (bids). Each opens a quote workspace |
| **Clients** | Client records (none yet; the quote has the client name as text only) |
| **Library** | Rate library: **Resources**, **Ratebooks**, **Assemblies**, **Labor Units**, and more |
| **Tools** | File tools: PDF, 2D CAD, BIM, spreadsheet, 3D |
| **Performance** | Pipeline value, profit, margin, win rate |
| **Settings** | Organisation set-up, users |
| **Profile** | Your name and password |

Inside a quote the tabs are **Setup**, **Estimate**, **Documents**, **Summarize**, **Review**, **Activity**, with
**AI** and **Actions** at top right.

```mermaid
flowchart LR
    subgraph roles[Mock users and Bidwright role]
      A[admin, commercial.manager<br/>Admin]
      E[estimator, qs,<br/>assistant.estimator1/2,<br/>procurement.manager<br/>Estimator]
      B[buyer<br/>Viewer]
    end
    A --> S[Settings<br/>Users & Access, Currency]
    A --> SUM[Quote: Summarize<br/>Adjustments = OH and profit]
    A --> PERF[Performance, Dashboard]
    E --> Q[Quotes<br/>quote workspace]
    Q --> EST[Estimate > Worksheets<br/>lines, labour units]
    Q --> SUM
    Q --> PDF[Actions > Generate PDF<br/>proposal, download only]
    E --> LIB[Library<br/>Resources, Ratebooks,<br/>Assemblies, Labor Units]
    B --> Q
    B --> LIB
```

## Roles

Bidwright has three roles: **Admin**, **Estimator**, **Viewer**. Our firm's seven people map to them like this:

| Mock user (email `<key>@example.com`) | Bidwright role | Why |
|---|---|---|
| admin (also the super admin) | Admin | Set-up account |
| commercial.manager | Admin | Owns markups and sign-off |
| qs, estimator, assistant.estimator1, assistant.estimator2 | Estimator | Price the bid |
| procurement.manager | Estimator | Keeps supplier prices in the library |
| buyer | Viewer | Looks up quantities and prices |

**Important: roles are mostly labels.** Every role sees the same top menu (checked 5 Dec 2026 for admin,
commercial.manager, estimator, buyer). The server only stops non-admins from changing the menu layout
(**Settings > Organization > Navigation**). A Viewer can change prices: the buyer user changed a line cost by the
API and it saved (checked 5 Dec 2026, then put back). From the code, any logged-in user can also add users. So
"what they cannot do" below is what they *should not* do, not what the app stops. Tell Florin this.

"Invite member" makes an active user straight away, with no email and no password; an admin then sets the password
under **Settings > Users & Access**. No email is ever sent.

---

### Admin: admin, commercial.manager

After login: **Dashboard** with "Good morning, <first name>", tiles **ACTIVE VALUE**, **AVERAGE MARGIN**, **WIN
RATE**, **EXCEPTIONS**. Same top menu as above.

**A1. Set the money to pounds and UK dates** (checked 5 Dec 2026)

In construction terms: house settings, before any [tender](../glossary.md#tender) is priced.

1. Click **Settings** (top menu).
2. On the left, **Organization** is already selected; the tab **General** is open.
3. Under **Regional Formats**, click the **Currency** box, choose **GBP**.
4. Click **Date Format**, choose **DD/MM/YYYY**.
5. Click **Timezone**, choose **Europe/London**.
6. Each choice saves by itself. (Done for this trial: GBP, DD/MM/YYYY, Europe/London.)

**A2. See the users and their roles** (checked 5 Dec 2026)

In construction terms: who in the team can price, who can only look ([estimator](../glossary.md#estimator),
[buyer](../glossary.md#buyer)).

1. Click **Settings**.
2. On the left, click **Users & Access**.
3. The table shows **Name**, **Email**, **Status**, **ROLES**, **Joined** for all 8 mock users.
4. Do not click **Invite member** unless Florin asks for a new mock user (`@example.com` only).

**A3. Set overheads and profit (the markup) on a quote** (checked 5 Dec 2026, as commercial.manager)

In construction terms: [overheads and profit](../glossary.md#overheads-and-profit) on top of the cost; this is the
firm's [markup](../glossary.md#markup).

1. Click **Quotes**, then the row **J-002 Mock office fit-out**.
2. Click the tab **Summarize**, then the sub-tab **Adjustments**.
3. Two rows: **Overheads** 8.00 % and **Profit** 6.00 %, both **Percent Modifier**, base **Cumulative Total**
   (profit is on cost plus overheads), scope **Entire Quote**.
4. To change profit, click the **PERCENT %** box on the **Profit** row, type the new number (e.g. 7), press Tab.
5. The total at top right updates (6 % gives £26,245; 7 % gave £26,493). Put it back to 6 when trying it.
6. **Add Row** adds another line, e.g. a contingency (not checked).

**A4. Read the totals for sign-off** (checked 5 Dec 2026)

In construction terms: cost, [margin](../glossary.md#margin) and selling price of the bid before it goes to the
[main contractor](../glossary.md#main-contractor).

1. Open the quote (A3 step 1). Top right shows **Cost**, **Profit**, **Hrs**, the total, and the margin.
   For J-002: Cost 22,925, Profit 3,320, Hrs 308.4, total 26,245, 13% margin.
2. Click **Summarize**, sub-tab **Price Build**: the price by category the client sees (**CLIENT PRICE**).
3. Sub-tab **Rollup**: each category's **AMOUNT**, **COST** and **MARGIN**.
4. Top menu **Performance**: **PIPELINE VALUE**, **ESTIMATED PROFIT**, **AVERAGE MARGIN**, **WIN RATE**.

**A5. Mark the bid won or lost** (menu checked 5 Dec 2026; not changed)

In construction terms: the result of the [tender](../glossary.md#tender); "won" starts the handover to the job.

1. Open the quote. Click the green **Open** badge next to the title.
2. Choices: **Open**, **Pending**, **Awarded**, **Did Not Get**, **Declined**, **Cancelled**, **Closed**,
   **Other**. Pick one only if Florin asks. There is no handover to a job budget in Bidwright.

What Admin should not do here: **Send Quote**, **Delete Quote**, the **AI** panel, **Integrations** (no AI keys on
this server).

---

### Estimator: estimator, qs, assistant.estimator1, assistant.estimator2, procurement.manager

After login: the same **Dashboard** and top menu. The QS and assistants use the same steps as the estimator.

**E1. Open the bid and see the line items** (checked 5 Dec 2026, as estimator)

In construction terms: the priced [bill of quantities](../glossary.md#bill-of-quantities): each line is a quantity
from the [take-off](../glossary.md#take-off) times a [unit rate](../glossary.md#unit-rate).

1. Click **Quotes**. The table shows **QUOTE #** (BW-261205-0C7A), **TITLE**, **CLIENT**, **ESTIMATOR**,
   **STATUS**, **SUBTOTAL**, **MARGIN**.
2. Click **J-002 Mock office fit-out**. The quote opens on **Setup** (title, client, location, scope).
3. Click the tab **Estimate**, then the sub-tab **Worksheets**.
4. The worksheet tab **Fit-out (11)** lists 11 lines grouped by **Labour**, **Material**, **Subcontractor**,
   **Vendor Services**. Columns: **LINE ITEM NAME**, **DESCRIPTION**, **QTY**, **UOM**, **FACTORS**, **UNITS**,
   **COST**, **EXT. COST**, **MARKUP**, **PRICE**.
5. The bottom row shows the total hours (**Regular 308.4 h**) and the cost total £22,925.40.

**E2. Open one line to see how it is priced** (checked 5 Dec 2026)

In construction terms: the [rate build-up](../glossary.md#rate-build-up) of one line.

1. In the worksheet, click the small arrow icon at the far left of a row (e.g. **Partition labour**).
2. A panel opens on the right with tabs **Details** and **Cost**.
3. **Details** shows **QUANTITY**, **COST**, **MARKUP**, **PRICE**, **EXT. COST**, **MARGIN**, and for labour the
   hours per unit in **REGULAR**.
4. **Cost** says where the price comes from (a ratebook or the line's own fields).
5. Close with the **X** at top right of the panel.

**E3. Labour units: hours per m2 times the hourly rate** (checked 5 Dec 2026)

In construction terms: [labour units](../glossary.md#labour-units) (hours per m2) times the
[labour rate](../glossary.md#labour-rate) (£ per hour).

1. In the worksheet, look at the three **Labour** lines. **UNITS** shows hours per m2: 0.55, 0.6, 0.12.
2. **COST** is per m2: e.g. Partition labour 0.55 h x £28.00 = £15.40; x 240 m2 = £3,696.00.
3. The hourly rates are in **Library > Ratebooks > Mock labour rates 2026** (Dryliner £28, Decorator £24).
4. The hours per unit are in **Library > Labor Units** (catalog **Mock fit-out labour units**, 3 rows).

**E4. An assembly: the build-up of one m2 of partition** (checked 5 Dec 2026, up to the Insert button)

In construction terms: an [assembly](../glossary.md#assembly) is a saved
[rate build-up](../glossary.md#rate-build-up): what goes into one m2 of partition.

To look at it in the library:

1. Click **Library**, then the card **Assemblies**.
2. Click **Metal stud partition 70 mm, 1 x 12.5 mm board each side**.
3. **Components** lists 4 materials with quantity per m2 and **EXT. COST**: C stud 2 m = £3.70, U track 0.67 m =
   £1.07, Plasterboard 2.10 m2 = £6.72, insulation 1 m2 = £2.90. Total £14.39 per m2. One parameter: height (3 m).

To add it to a worksheet:

1. Open the quote, **Estimate > Worksheets**, click **Add** (green button, right).
2. Click **Assemblies** in the box that opens. Type `partition` in **Search categories, libraries, catalogs...**.
3. Click **Metal stud partition 70 mm, 1 x 12.5 mm board each side (ASM-PART70)**. A window opens.
4. Click the assembly in the left list. Fill **Quantity (number of m2)** and **Partition height**.
5. **Preview** shows the 4 lines and cost per m2 ($14.39). Click **Insert into worksheet** to add, or **Cancel**.
   (In J-002 the assembly is already in, at 240 m2: the C stud, U track, Plasterboard and insulation lines.)

**E5. Change a rate** (checked 5 Dec 2026, then put back)

In construction terms: a new [supplier quote](../glossary.md#supplier-quote) changes the
[unit rate](../glossary.md#unit-rate).

1. In the worksheet, open **MF ceiling grid and board** (arrow at far left).
2. In the panel, click the **COST** box (9.8), type the new rate (e.g. 10.2), press Tab.
3. The quote total at top right updates (it went from 26,245 to 26,327).
4. Lines shown in grey italics (labour, assembly parts) take their cost from the library; change them there:
   **Library > Resources** for materials, **Library > Ratebooks** for labour.

**E6. Add a plain line** (menu checked 5 Dec 2026; line not saved)

In construction terms: a measured item or a lump sum such as [preliminaries](../glossary.md#preliminaries).

1. In the worksheet, click **Add**.
2. Under **MANUAL CATEGORIES** pick e.g. **Material** or **Subcontractor**. A new row appears; type the name,
   **QTY**, **UOM** and **COST** in the row.
3. Use **Vendor Services** for preliminaries. Do not use **Other Charges**: those lines have no cost, so the
   margin is wrong (seen 5 Dec 2026).
4. **Labour Units** in the same box adds a labour line and then asks which ratebook rate to use.

**E7. Make the proposal PDF (download only)** (checked 5 Dec 2026)

In construction terms: the [proposal](../glossary.md#proposal) to the
[main contractor](../glossary.md#main-contractor). A draft for the estimator to check; never send.

1. Open the quote. Click **Actions** (top right).
2. Under **PDF**, click **Generate PDF**. **PDF Studio** opens.
3. **Document Type**: **Proposal** (client-facing, no costs), **Cost** (internal, with costs), **Site Copy**.
4. **Sections** switches parts on and off (**Cover Page**, **Scope of Work**, **Line Items**, **Price Build**,
   **Terms & Conditions** ...).
5. Click **Download PDF**. The file has a cover page, scope, notes and the **PRICE BUILD** (total $26,245.00).
6. Close with the **X** at top left. Never use **Actions > Send Quote**.

**E8. Review findings (no AI)** (checked 5 Dec 2026)

In construction terms: a check of the [estimate](../glossary.md#estimate) before it goes out.

1. Open the quote, click the tab **Review**.
2. **Quality** lists warnings without any AI (J-002: 0 errors, 22 warnings, mostly "missing source notes").
3. Do not click **Start Review**: it runs an AI agent (not set up here).

What the estimator roles should not do: change **Settings**, users, or **Summarize > Adjustments** (that is the
commercial manager's call), or send anything.

---

### Viewer: buyer

After login: the same **Dashboard** and the same top menu (checked 5 Dec 2026). Nothing is greyed out.

**V1. Look up quantities to buy** (checked 5 Dec 2026, as estimator; same screens for the buyer)

In construction terms: the material quantities from the [take-off](../glossary.md#take-off), for the
[buyer](../glossary.md#buyer) to get prices.

1. Click **Quotes**, then **J-002 Mock office fit-out**.
2. Click **Estimate > Worksheets**. Read the **Material** group: **QTY** and **UOM** per line, e.g. Plasterboard
   12.5 mm 504 m2.
3. Click **Library > Resources** for the supplier price list (catalog **Mock drylining materials**, 6 items).

What the buyer should not do: change any price or line. The app does not stop a Viewer (see "Roles").

---

## Features that need AI keys (not on this server)

No AI API key is on the server (health shows `integrationsKeyProbe: not-configured`). These need one, so they do
not work here:

- **AI** button in a quote (the "Bidwright Agent" panel: **Question & answer**, **Assist/edit**, **Build
  estimate**).
- **Intake** reading a tender pack into a draft estimate; **New Quote > AI Intake**.
- **Review > Start Review** (AI coverage, gaps and risks).
- **Site Photos** in **Estimate > Takeoff** ("AI scaffolds a Bill of Materials"), and AI drawing reading.

Work without AI: worksheets, library, assemblies, labour units, ratebooks, adjustments, PDF Studio, Review
**Quality** checks, PDF measuring and symbol counting (plain code, not tried). Knowledge search uses the local
Ollama embedding model that ships with the install (not tried).

## Gaps for a UK interior fit-out subcontractor

- **VAT**: no UK VAT and no [reverse charge VAT](../glossary.md#reverse-charge-vat). "Tax" is only an adjustment
  row you add by hand.
- **CIS**: none.
- **NRM 2**: only a classification label (by name). No NRM 2 bill layout or measurement rules.
- **Currency**: GBP can be chosen but the screen and the PDF show "$".
- **Units**: works in m, m2, nr; the UOM list in the line panel did not show "m2" for our lines (box blank).
- **Preliminaries and OH&P**: preliminaries are a plain line; OH&P are adjustments. Fine, but no prelims
  build-up sheet.
- **Roles**: no QS, buyer or assistant roles, and Viewer is not read-only.
- **No handover** of a won bid to a job budget.
- **Bug seen**: **Review > RESOURCE SUMMARY** squares the quantity of lines made from an assembly (Plasterboard
  shown as 254,016 m2 instead of 504 m2). The worksheet and totals are right.
- **Public sign-up**: the login page has **Create account**, so anyone on the internet can make an organisation on
  our trial server. Bidwright has no switch to turn it off.

## The mock bid (J-002)

Made by `trial/bidwright_bid.py`; sums in `python3 trial/bidwright_bid.py --plan`.

| Line | Qty | Cost | Amount |
|---|---|---|---|
| Partition assembly (4 material lines) | 240 m2 | £14.39 / m2 | £3,452.80 |
| Partition labour, 0.55 h/m2 at £28 | 240 m2 | £15.40 | £3,696.00 |
| MF ceiling grid and board | 180 m2 | £9.80 | £1,764.00 |
| MF ceiling labour, 0.60 h/m2 at £28 | 180 m2 | £16.80 | £3,024.00 |
| Decoration materials | 570 m2 | £1.10 | £627.00 |
| Decoration labour, 0.12 h/m2 at £24 | 570 m2 | £2.88 | £1,641.60 |
| Door set FD30, supply and fit (subcontract) | 8 nr | £340.00 | £2,720.00 |
| Preliminaries | 1 item | £6,000.00 | £6,000.00 |
| **Cost** | | | **£22,925.40** |
| Overheads 8% | | | £1,834.03 |
| Profit 6% on cost plus overheads | | | £1,485.57 |
| **Total** | | | **£26,245.00** |

Where in the code: `trial/bidwright_users.py:setup`, `trial/bidwright_users.py:make_users`,
`trial/bidwright_bid.py:Bid.run`, `trial/bidwright_bid.py:totals`.
