# Construction glossary for a non-expert (W1.13)

Plain words for UK interior fit-out estimating and the money side of a job. Written for a software person, not a
quantity surveyor.

**How Claude uses this.** When walking Florin through ERPNext, OpenConstructionERP (OCE) or Bidwright, Claude links
each screen word to an entry here, says what it means for an interior fit-out subcontractor, and points to the mock
job J-002 for numbers. Other knowledge files link here by anchor (`glossary.md#rate-build-up`).

**About the examples.** Every number is mock. J-002 is the made-up "Office fit-out, Level 2" in
`trial/estimate_model.py`: 240 m2 of stud partitions, 180 m2 of MF ceiling, 150 m2 of wall lining, 570 m2 of skim
and paint, 8 door sets, overheads 8%, profit 6%. Cost £31,829.11, quote £36,437.54 before VAT. No real firm, price or
person is named.

**About "In the apps".** ERPNext names are v16 doctypes from `knowledge/erpnext/`; a gap ID (G01 to G21) points to
`knowledge/erpnext/gaps.yaml`. OCE and Bidwright names come from the code study
(`research/oss-study-estimating.md`); for where they sit on screen, see each app's guide.

## Life of a job

```mermaid
flowchart TD
    tp["Tender pack arrives<br/>(drawings, specification, BoQ)"] --> to["Take-off<br/>(measure quantities)"]
    to --> boq["Bill of quantities<br/>(BoQ lines)"]
    boq --> rbu["Rate build-ups<br/>(materials + labour per unit)"]
    rbu --> est["Estimate<br/>(+ preliminaries, overheads and profit)"]
    est --> adj["Adjudication<br/>(review meeting)"]
    adj --> tr["Tender return / quote<br/>(with exclusions, qualifications)"]
    tr -->|won| won["Won: subcontract order"]
    tr -->|lost| lost["Lost: keep rates and feedback"]
    won --> bud["Handover to budget<br/>(cost heads)"]
    bud --> buy["Buying<br/>(RFQ, supplier quote, purchase order)"]
    buy --> site["On site<br/>(variations, programme)"]
    site --> val["Valuations / applications for payment<br/>(payment notice, pay less notice)"]
    val --> ret["Retention and CIS<br/>(held back, tax deducted)"]
    ret --> pc["Practical completion<br/>(snagging, defects period)"]
    pc --> fa["Final account"]
    val -. monthly .-> cvr["CVR<br/>(cost vs value, margin)"]
```

Each box uses words defined below. Read top to bottom: the first half is estimating (our first target), the second
half is the job after the bid is won.

## People and firms

### Main contractor

The firm that holds the contract with the client and runs the whole site. It splits the work into packages and
lets each to a subcontractor. For our target firm, the main contractor is the customer.
Example: "Mock Main Contractor Two Ltd" is the customer on J-002.
In the apps: ERPNext Customer; OCE and Bidwright: see guide.

### Tier 1 / tier 2

Tier 1 is a large main contractor working straight for the client. Tier 2 is a firm working for a tier 1, such as
a specialist subcontractor. Our target firm is tier 2 working for tier 1s.
Example: a tier 1 builds a new office block; the fit-out firm (tier 2) does the partitions and ceilings inside.
In the apps: not a field in any of the three; it is a business relationship.

### Subcontractor

A firm that does part of the work for a main contractor, under a subcontract. It supplies labour, and often
materials too. Our target firm is an interior fit-out subcontractor.
Example: on J-002 the fit-out firm is the subcontractor for drylining, ceilings, decoration and doors.
In the apps: ERPNext has no subcontractor role for a firm selling to a contractor; it is just the Company. When our
firm hires its own subcontractors, they are ERPNext Suppliers.

### Supplier vs subcontractor

A supplier sells goods (boards, studs, paint) and delivers them. A subcontractor does work on site. The difference
matters for tax: CIS and reverse charge VAT apply to construction work, not to plain deliveries of goods.
Example: "Mock Drylining Merchant Ltd" is a supplier on J-002; a labour-only dryliner gang would be a subcontractor.
In the apps: ERPNext Supplier for both; CIS for subcontractors is not in ERPNext (gap G11).

### Estimator

The person who prices the tender: reads the pack, does or checks the take-off, builds the rates and writes the
quote. Assistant estimators help with take-off and getting supplier prices.
Example: the estimator checks that 0.55 hours per m2 of partition is right for 3 m high walls.
In the apps: a user role, not a record. Our tools only make drafts for the estimator to check (AGENTS.md rule 5).

### Quantity surveyor

A QS manages the money of a job: measures work, prices changes, does valuations and the final account. A main
contractor's QS checks the subcontractor's applications; the subcontractor's own QS makes them.
Example: the subcontractor's QS measures 30 m2 extra partition for a variation on J-002.
In the apps: a user role, not a record.

### Commercial manager

Leads the money side of the firm: signs off tenders at adjudication, oversees QSs, contracts and CVRs.
Example: the commercial manager decides J-002 goes out at 6% profit, not 8%.
In the apps: a user role, not a record.

### Buyer

Places orders with suppliers once a job is won: gets prices, picks a supplier, raises purchase orders.
Example: the buyer orders 311 boards for J-002 from the material schedule.
In the apps: ERPNext Purchase User role works on RFQ, Supplier Quotation and Purchase Order.

### Procurement manager

Leads buying across all jobs: supplier terms, framework deals, lead times, and the buyers.
Example: agrees a yearly board price with a merchant that every job's buyer then uses.
In the apps: ERPNext Purchase Manager role.

## Tender stage

### Tender

An invitation to price a piece of work by a set date, and the priced offer sent back. A main contractor sends
tenders for each package to a few subcontractors and picks one.
Example: J-002 is a tender for the Level 2 fit-out of a made-up office.
In the apps: ERPNext has no tender record (Opportunity exists in its CRM; not used in our trial); the quote is a
Quotation. OCE has a tendering module; Bidwright a Project with Quotes (code study). See guides.

### Tender pack

Everything the main contractor sends for a tender: drawings, specification, often a bill of quantities, the
programme, the subcontract terms, and a form of tender. Packs stay outside git (AGENTS.md rule 1).
Example: the J-002 pack would hold floor plans, a ceiling plan, a door schedule and the partition spec.
In the apps: documents attached to a record; Bidwright and OCE read the files (see guides).

### Drawings

Scaled plans, sections and elevations that show what to build and where. The take-off is measured from them.
Example: a 1:50 Level 2 floor plan showing every partition line and door.
In the apps: OCE and Bidwright have drawing take-off tools (code study); ERPNext has none.

### Specification

The written description of materials and workmanship: which board, which stud size, which fire rating, which
paint. Drawings show where; the specification says what.
Example: "70 mm metal stud, one layer 12.5 mm board each side" is the spec for the J-002 partition.
In the apps: carried in item or line descriptions in all three.

### Package

One trade's slice of a project that a main contractor lets to one subcontractor.
Example: "drylining and ceilings package" on J-002.
In the apps: not a record in ERPNext; Bidwright has a package summary prompt (code study); OCE see guide.

### Scope

What work is in the price and what is not. Getting scope wrong is a main way to lose money.
Example: J-002 scope includes partitions, ceilings, lining, decoration, doors; not flooring.
In the apps: free text on the quote in all three.

### Programme

The timetable for the job: when each trade starts and finishes. It drives labour planning and prelims costs
(longer job, more supervision).
Example: J-002 drylining in weeks 1 to 4, decoration weeks 4 to 6 (made up).
In the apps: ERPNext Project and Task dates; OCE has 4D scheduling; Bidwright scheduling (code study).

### NRM

New Rules of Measurement, a RICS suite of rules for measuring and pricing building work. RICS copyright: never copy
its text into git; cite by name and section number only (AGENTS.md rule 4).
- **NRM 1**: Order of cost estimating and cost planning for capital building works. For early cost plans.
- **NRM 2**: Detailed measurement for building works. For bills of quantities that contractors price.
- **NRM 3**: Order of cost estimating and cost planning for building maintenance works.

Our draft take-off measures to NRM 1; the firm likely prices NRM 2 bills (parking lot P8, questions Q5, Q6).
Example: a main contractor's J-002 bill would be laid out under NRM 2 work sections.
In the apps: no NRM bill structure in ERPNext (gap G01); OCE has an NRM 1 rollup and some NRM rules; Bidwright an NRM
tag only (code study).
Source: RICS NRM page, https://www.rics.org/profession-standards/rics-standards-and-guidance/sector-standards/construction-standards/nrm
(titles via search results, seen 5 Dec 2026; page itself refused our fetch).

### Cost plan

An early estimate of a whole project's cost, by element, made before the design is finished. Usually the client's
QS makes it, to NRM 1. A subcontractor rarely makes one, but may be asked for budget prices for it.
Example: "internal partitions: £X per m2 of floor" in a client's early plan.
In the apps: OCE has a cost plan module (code study); not in ERPNext; Bidwright see guide.

### Take-off

Measuring quantities from drawings: lengths, areas, counts. The output is a list of items with quantities and
units.
Example: J-002 take-off gives 240 m2 of partition, 180 m2 of ceiling and 8 doors.
In the apps: not in ERPNext; OCE and Bidwright have PDF take-off tools (code study). Our sibling repo
builders-takeoff makes draft take-offs.

### Bill of quantities

A list of work items with quantity and unit, which a contractor prices line by line. Often written by the main
contractor's QS to NRM 2 and sent in the tender pack. Short form: BoQ.
Example: the J-002 BoQ has 5 measured lines plus preliminaries.
In the apps: ERPNext Quotation is a flat item list, no bill structure (gap G01); OCE BoQ with positions; Bidwright
Worksheets with items (code study).

### BoQ line

One row of a bill: item number, description, quantity, unit, rate, amount. Amount = quantity x rate.
Example: "Metal stud partition 70 mm ... 240 m2 at £32.07 = £7,696.80".
In the apps: ERPNext Quotation Item; OCE BoQ position; Bidwright WorksheetItem (code study).

### Measured works

The parts of the job that are measured and priced by quantity (m2, m, nr), as opposed to lump sums like prelims.
Example: on J-002 the five measured items cost £25,829.11; prelims cost £6,000 on top.
In the apps: ERPNext Quotation lines with a quantity; same idea in OCE and Bidwright.

### Provisional sum

A sum of money put in a bill for work that is not yet designed or known. The contractor does not price it; it is
spent or adjusted later as instructions come.
Example: "allow £2,000 for making good after services" in a J-002 bill (made up).
In the apps: just a fixed line in all three; no special treatment found.

### Prime cost sum

A sum in a bill for goods or work from a named supplier or specialist, chosen by the client. The contractor adds
its own profit and fixing. Short form: PC sum.
Example: "PC sum £150 per door for client-chosen ironmongery, plus fix" (made up).
In the apps: just a fixed line in all three.

### Daywork

Work paid by time and materials used, not by measured quantity, used when work cannot be measured. Needs signed
daywork sheets as proof.
Example: 6 hours stripping out an old ceiling found on J-002, on a signed sheet.
In the apps: not in ERPNext as such (closest: Timesheet); OCE and Bidwright see guide.

### Dayworks rates

The rates a subcontractor quotes in its tender for any daywork: hourly labour rates and a percentage on materials
and plant. The exact basis is set by the contract; details not confirmed here.
Example: "Dryliner £X per hour, materials at cost plus Y%" in the J-002 tender (made up).
In the apps: a price list or terms text; no special record found.

### Exclusions

What the price does not cover, listed in the quote. Protects the subcontractor from scope creep.
Example: "Excludes fire stopping to services penetrations" on J-002.
In the apps: ERPNext only free terms text (gap G20); OCE and Bidwright see guide.

### Qualifications

Conditions the price depends on: assumptions, limits, terms the subcontractor will not accept.
Example: "Price assumes clear floor areas and working hours 8:00 to 18:00".
In the apps: ERPNext free terms text (gap G20).

### Clarifications

Points the estimator asks the main contractor to confirm during the tender, or notes the quote makes plain.
Example: "Please confirm partitions stop at ceiling or run to the slab."
In the apps: not a record in ERPNext; see guides for OCE and Bidwright.

### Proposal

The US word for a priced offer, used by US-made tools. In UK use, read it as "quote" or "tender return".
Example: Bidwright screens may say proposal where a UK estimator says quote.
In the apps: Bidwright's priced output is a Quote with revisions (code study); see guide for the screen words.

## Units and quantities

### m / m2 / nr / item

The units a BoQ line uses. m: a length (track, skirting). m2: an area (partition, ceiling). nr: a count (doors).
item: one lump sum, no quantity measured.
Example: J-002 uses m2 for four items and nr for doors; prelims are an item.
In the apps: ERPNext UOM names are words, like Square Meter, and count units refuse fractions (gap G17).

### Net vs gross

Net quantity is what the drawing measures. Gross is what you must buy, after waste and rounding up. In money,
net can also mean before VAT and gross after VAT; check which.
Example: J-002 needs 894.6 m2 of board gross of waste; that rounds up to 311 sheets (895.68 m2) to order.
In the apps: ERPNext BOM carries gross only (gap G02); OCE has net-to-gross factors; Bidwright keeps waste apart
(code study).

### Waste factor

The extra percentage of material allowed for offcuts, breakage and mistakes. Set per material.
Example: J-002 allows 10% waste on board in partitions, 12% in ceilings, 5% on studs.
In the apps: no waste field on ERPNext BOM Item (gap G02); OCE waste factors; Bidwright waste in its line logic
(code study).

### Pack size

The unit a supplier sells in: a whole sheet, a 3 m length, a box of 50. Orders round up to whole packs.
Example: MF hangers come in boxes of 50; J-002 needs 227 so the buyer orders 5 boxes (mock).
In the apps: ERPNext has no rounding to packs (gap G03); Bidwright `packsRequired`; OCE cutting tools (code study).

### Unit rate

The price for one unit of a measured item: per m2, per m or per nr. Quantity x unit rate = line amount.
Example: J-002 partition sells at £32.07 per m2.
In the apps: ERPNext Quotation Item rate; OCE position unit rate; Bidwright line cost and price (code study).

## Pricing

### Rate build-up

How a unit rate is worked out from its parts: each material (quantity per unit x (1 + waste) x price) plus labour
(hours per unit x labour rate). The heart of estimating; ADR 0002 makes it our first build.
Example: J-002 partition per m2: materials £11.52 + labour 0.55 h x £30 = £16.50, cost rate £28.02, sell £32.07.
In the apps: ERPNext BOM per item, not linked to the quote (gap G04); OCE resource rows and assemblies; Bidwright
assemblies and rate books (code study). Ours: `trial/estimate_model.py:build_up`.

### Assembly

A saved recipe for one type of work: its materials, labour and quantities per unit, sometimes with inputs like wall
height. You apply it to a quantity to get a priced line.
Example: "70 mm stud partition, one layer each side" recipe used for all 240 m2 on J-002.
In the apps: ERPNext BOM is the nearest (a manufacturing record, gap G05); OCE Assembly; Bidwright Assembly with
parameters (code study).

### Labour units

Hours of work needed per unit of output. Multiply by the labour rate to get labour cost per unit.
Example: J-002 partition takes 0.55 hours per m2; ceiling 0.70 hours per m2 (mock).
In the apps: ERPNext puts labour as an hour quantity in the BOM (gap G07); Bidwright LaborUnit (hours per output unit);
OCE labour components (code study).

### Productivity

How much work a person or gang does in a time, such as m2 per hour. The inverse of labour units. Height, access
and site conditions change it.
Example: 0.55 hours per m2 is about 1.8 m2 per hour of partition.
In the apps: Bidwright estimate factors adjust productivity (code study); not in ERPNext; OCE see guide.

### Labour rate

The cost of one hour of a worker, including on-costs (holiday, national insurance, pension, and so on), as the firm
sets it.
Example: J-002 drylining labour £30.00 per hour, decorator £26.00 (mock).
In the apps: ERPNext Item Price on a labour item (Standard Buying), and Activity Type costing rate (gap G07); OCE
labour rates with on-costs; Bidwright rate schedules (code study).

### Gang rate

The blended hourly cost of a team that works together, such as two fixers and a labourer.
Example: (2 x £30 + 1 x £20) / 3 = £26.67 per person-hour (made up).
In the apps: OCE crew rate (code study); not in ERPNext; Bidwright see guide.

### Supplier quote

A price from a supplier or a sub-subcontractor for materials or work, used in rate build-ups or for buying.
Example: a merchant quotes £3.20 per m2 for 12.5 mm board (mock).
In the apps: ERPNext Supplier Quotation; OCE and Bidwright see guide.

### Preliminaries

The costs of running the job that are not part of any one measured item: supervision, welfare, skips, access
towers, site set-up. Usually priced as lump sums. Short form: prelims.
Example: J-002 prelims cost £6,000 (supervision £4,200, welfare and waste £1,200, towers £600).
In the apps: ERPNext has no home; a lump-sum line (gap G06); OCE and Bidwright as markup or lines (code study).

### Overheads and profit

Overheads: the firm's running costs not tied to one job (office, staff, insurance). Profit: what is left for the
firm. Both are added on top of job cost. Short form: OH&P.
Example: J-002 adds 8% overheads then 6% profit: cost x 1.08 x 1.06.
In the apps: ERPNext has one margin per line only, so code folds OH&P into the rate (gap G06); OCE and Bidwright
markup stacks (code study).

### Markup

A percentage added to cost to get the sell price. Not the same as margin: margin is profit as a share of the sell
price.
Example: J-002 total markup is about 14.5% on cost (1.08 x 1.06 = 1.1448).
In the apps: ERPNext margin fields on a line; OCE markup cascade; Bidwright Adjustments (code study).

### Margin

Sell price minus cost, often as a percentage of the sell price. What the commercial manager watches.
Example: J-002 sells at £36,437.54 for a cost of £31,829.11: margin £4,608.43, about 12.6%.
In the apps: ERPNext project profit fields; see guides for OCE and Bidwright.

### Contingency

Money added for things that may go wrong but are not yet known. Kept separate so it is visible.
Example: 2% on J-002 for unknown wall conditions (made up; J-002 has none).
In the apps: OCE UK template seeds 3%, no source (code study); Bidwright contingency Adjustment; not in ERPNext.

### Risk

Anything that could cost more than priced: unclear scope, tight programme, bad payment terms. Estimators either
price it (contingency, higher rates) or exclude it (exclusions, qualifications).
Example: J-002 ceiling heights not shown on drawings: a clarification, or a priced risk.
In the apps: OCE design risk markup in its UK template (code study); not in ERPNext.

### Value engineering

Finding a cheaper way to give the same function, often offered after the tender to win it or save the client money.
Example: swapping a two-layer partition for one layer where no fire rating is needed (made up).
In the apps: no special record in any of the three found.

### Estimate

The full priced draft: measured items with rate build-ups, prelims, overheads and profit, and totals. Internal;
the quote is what goes out. Always a draft for an estimator to check (AGENTS.md rule 5).
Example: J-002 estimate: cost £31,829.11, sell £36,437.54.
In the apps: ERPNext has no estimate record; built in our code, then pushed into a Quotation (gap G04). OCE BoQ;
Bidwright Quote revision (code study).

### Adjudication

**Tender adjudication** is the internal meeting before a tender goes out. The commercial manager and estimator
review the price, risks and margin and decide the final figure.
**Other meaning:** under the Construction Act, adjudication is a fast way to settle a contract dispute; the
adjudicator decides within 28 days (extendable), binding until finally settled (s108). Do not mix them up.
Example: at J-002 adjudication, profit drops from 8% to 6% to win the job (made up).
In the apps: no adjudication record in any of the three; it is a meeting.
Source for the dispute meaning: Housing Grants, Construction and Regeneration Act 1996, Part II, s108,
https://www.legislation.gov.uk/ukpga/1996/53/part/II (seen 5 Dec 2026).

### Quote

The priced offer sent to the main contractor: the tender return. Lists items, totals, exclusions, qualifications
and validity. Our tools never send it (AGENTS.md rule 5).
Example: J-002 quote £36,437.54 net, reverse charge VAT.
In the apps: ERPNext Quotation (SAL-QTN-2026-00001 on the trial site); Bidwright Quote; OCE see guide.

## Tax

### Reverse charge VAT

The UK domestic reverse charge for building and construction services. Since 1 March 2021, for most building
services between VAT-registered firms where the payment is reported under CIS, the customer accounts for the VAT
to HMRC, not the supplier. It does not apply when the customer tells the supplier in writing it is an end user or
intermediary supplier. The invoice must show the reverse charge applies, for example "Customer to pay the VAT to
HMRC".
Example: J-002 invoice shows no VAT charged; the main contractor accounts for £7,287.51 (20% of £36,437.54).
In the apps: no reverse charge template in ERPNext; we made a mock one (gap G08). OCE has reverse charge logic;
Bidwright has no VAT logic (code study).
Sources (seen 5 Dec 2026): https://www.gov.uk/guidance/vat-domestic-reverse-charge-for-building-and-construction-services,
https://www.gov.uk/guidance/vat-reverse-charge-technical-guide (start date, who accounts, end users, 5% disregard,
invoice wording), https://www.gov.uk/guidance/how-to-use-the-vat-reverse-charge-if-you-supply-building-and-construction-services.

### CIS

Construction Industry Scheme. A contractor deducts money from a subcontractor's payments and passes it to HMRC, as
an advance on the subcontractor's tax and National Insurance. Rates: 20% if registered, 30% if not, none with gross
payment status. No deduction on the part of a payment for materials or VAT. Contractors verify subcontractors
with HMRC and send monthly returns.
Example: if J-002 was paid without gross status, the main contractor would deduct 20% of the labour part only
(mock: our firm's status is not known).
In the apps: not in ERPNext; a tax withholding workaround cannot split labour from materials (gap G11). OCE has
CIS 20/30/0 (code study); Bidwright none.
Sources (seen 5 Dec 2026): https://www.gov.uk/what-is-the-construction-industry-scheme,
https://www.gov.uk/what-you-must-do-as-a-cis-subcontractor (rates),
https://www.gov.uk/government/publications/construction-industry-scheme-cis-340 (CIS 340, sections 2.17, 3.11,
3.12 on materials and VAT; 4.2 on monthly returns).

## Won bid and buying

### JCT subcontract

Standard subcontract forms from the Joint Contracts Tribunal. Common ones: the Standard Building Sub-Contract
(SBCSub, with a design version) and the Design and Build Sub-Contract (DBSub); the 2024 editions are current.
Main contractors often amend them. By name only; we do not copy their text.
Example: J-002 let on an amended JCT subcontract (made up).
In the apps: not modelled; terms text only.
Source: JCT product pages, e.g. https://www.jctltd.co.uk/product/standard-building-sub-contract-agreement-2024 and
https://www.jctltd.co.uk/product/design-and-build-sub-contract-agreement-2024 (via search, seen 5 Dec 2026).

### Budget

The cost the job is allowed to spend, split by cost head, set from the estimate when the bid is won. Buying and
site costs are checked against it.
Example: J-002 budget: materials £8,270.11, labour £17,559.00, prelims £6,000.00.
In the apps: ERPNext Budget, one per cost head account (gap G14; BUDGET-00000001..3 on the trial site); OCE and
Bidwright see guide.

### Cost head

A bucket of cost used to plan and track a job: materials, labour, prelims, subcontract, plant.
Example: J-002 has three cost heads: Materials, Labour, Preliminaries.
In the apps: ERPNext expense Accounts under "Job costs (mock)", with a Cost Center per job; OCE and Bidwright see
guide.

### Handover to budget

When a bid is won, the estimate's cost lines become the job budget and the quantities become the buying list. In
UK firms the estimator hands the job to the QS and site team.
Example: J-002 estimate cost £31,829.11 becomes the project's estimated cost.
In the apps: ERPNext Sales Order to Project maps the sell price as cost unless set first (gap G13).

### Lead time

How long from order to delivery. Long-lead items (doors, special boards) must be ordered early.
Example: fire doors at 6 weeks lead time on J-002 must be ordered in week 1 (made up).
In the apps: ERPNext Item has a lead time field (not checked on the trial site); see guides for OCE and Bidwright.

### RFQ

Request for quotation: a request sent to several suppliers to price a list of materials or work. The buyer then
compares the supplier quotes.
Example: J-002 RFQ asks two merchants to price boards, studs, track and MF sections.
In the apps: ERPNext Request for Quotation (PUR-RFQ-2026-00001 on the trial site, no emails sent); OCE and Bidwright
see guide.

### Purchase order

The firm's order to a supplier: items, quantities, price, delivery date. A commitment to pay. Short form: PO.
Example: J-002 PO to "Mock Drylining Merchant Ltd" for 311 sheets of board (draft).
In the apps: ERPNext Purchase Order (PUR-ORD-2026-00001, draft); checked against the Budget.

## On site and getting paid

### Variation

A change to the work after the contract is let: more, less or different work, instructed by the main contractor.
Priced from the same rates where possible. Get the instruction in writing before doing the work.
Example: extra 30 m2 of partition on J-002, priced at £32.07 per m2 = £962.10.
In the apps: no variation record in ERPNext; a second Sales Order is the workaround (gap G09); see guides for OCE and
Bidwright.

### Valuation

A measure of the value of work done to date, usually monthly, as the basis for payment.
Example: by month 1 on J-002, 120 m2 of partition done = £3,848.40 at the quoted rate.
In the apps: no cumulative valuation in ERPNext (gap G12); see guides.

### Application for payment

The subcontractor's claim for payment: gross value to date, less retention, less what was paid before. Sent by the
contract's dates.
Example: J-002 month 2: gross £20,000, less 5% retention £1,000, less paid £3,656, applied £15,344 (mock).
In the apps: not in ERPNext; a Sales Invoice on measured quantity is the workaround (gap G12).

### Payment notice

Under the Construction Act, the contract must require the payer (or a named person, or the payee) to give a notice
of the sum due and how it is worked out, no later than 5 days after the payment due date. The sum can be zero. If
the payer gives none, the payee can give its own notice, which pushes the final date back.
Example: the main contractor's notice to J-002 says "£15,344 due, measured as attached" (mock).
In the apps: no notice dates in ERPNext (gap G12); see guides.
Source: Housing Grants, Construction and Regeneration Act 1996 (as amended), Part II, ss110, 110A, 110B,
https://www.legislation.gov.uk/ukpga/1996/53/part/II (seen 5 Dec 2026).

### Pay less notice

A notice from the payer that it will pay less than the notified sum, saying how much and why. It must arrive no
later than the "prescribed period" before the final date for payment; the contract sets that period, or the
Scheme for Construction Contracts if it does not. Without a valid one, the notified sum must be paid.
Example: main contractor sends a pay less notice cutting J-002's £15,344 by £500 for a contra charge (mock).
In the apps: not in ERPNext (gap G12). The Scheme's default period is not confirmed here.
Source: Housing Grants, Construction and Regeneration Act 1996 (as amended), Part II, s111,
https://www.legislation.gov.uk/ukpga/1996/53/part/II (seen 5 Dec 2026). The same Part bans pay-when-paid clauses
(s113, except on insolvency) and gives a right to suspend work on 7 days' notice if not paid (s112).

### Retention

A percentage of each payment the main contractor holds back as security for defects. Often half is released at
practical completion and half at the end of the defects period (common practice, not confirmed for this firm); the
subcontract sets the percentage and dates.
Example: J-002 retention 5% (mock).
In the apps: no retention in ERPNext; a negative tax row is the workaround (gap G10); see guides for OCE and
Bidwright.

### Contra charge

A cost the main contractor deducts from a subcontractor's payment for something it says the subcontractor caused:
cleaning, damage, delay. Often disputed.
Example: £500 contra charge on J-002 for skip use (mock).
In the apps: not a record in ERPNext; a credit note at best; see guides.

### Cost value reconciliation (CVR)

A monthly check per job of cost to date against value earned to date, to see the real margin and spot losses
early. Short form: CVR.
Example: J-002 month 1: value £8,000, cost £7,600, margin 5% against 12.6% tendered (made up): look into it.
In the apps: ERPNext project costing and Budget variance give part of it (own labour may be missing, gap G15).

### Snagging

Listing and fixing small faults near the end of the job before handover.
Example: dented board corners and paint misses on J-002 Level 2.
In the apps: not in the three apps' estimating parts; see guides.

### Practical completion

The point when the work is finished apart from minor items and handed over. Often triggers the first half of
retention release and the start of the defects period.
Example: J-002 practical completion certified in week 7 (made up).
In the apps: a Project status or date at most.

### Defects period

A set time after practical completion when the subcontractor must come back and fix defects. The rest of retention
is released at the end. Length set by the contract.
Example: 12 months on J-002 (made up).
In the apps: not modelled.

### Final account

The agreed final value of the subcontract at the end: original price, plus or minus variations, dayworks, contra
charges and provisional sum adjustments.
Example: J-002 final account £36,437.54 + £962.10 variation - £500 contra = £36,899.64 (mock).
In the apps: not a record in ERPNext; see guides.

## Fit-out work types

### Drylining

Building walls, linings and ceilings from plasterboard on frames or dabs, instead of wet plaster. The core trade of
our target firm.
Example: all of J-002's partitions, linings and ceilings are drylining.
In the apps: just item names.

### Stud partition

A non-load-bearing wall made of a metal (or timber) stud frame with board each side.
Example: J-002: 70 mm metal stud, one layer 12.5 mm board each side, up to 3.0 m high.
In the apps: an Item with a BOM in ERPNext; an assembly in OCE and Bidwright.

### Metal frame

The light steel parts that hold the board: C studs, U track (head and floor), ceiling sections and hangers.
Example: J-002 uses 70 mm C studs in 72 mm U track, both in 3 m lengths.
In the apps: material Items.

### Plasterboard

Gypsum board in sheets (often 2400 x 1200 mm) fixed to frames, then taped and jointed or skimmed. Comes in types
such as fire, moisture or sound rated.
Example: J-002 uses 12.5 mm board; 311 sheets ordered.
In the apps: a material Item priced per m2 or per sheet.

### Suspended ceiling

A ceiling hung below the structure on hangers, leaving a void for services. Can be tiles in a grid or a solid
board ceiling.
Example: J-002 Level 2 has a suspended board ceiling, 180 m2.
In the apps: item names.

### MF ceiling

A suspended plasterboard ceiling on a metal furring (MF) frame: hangers, primary and secondary sections, then board.
Gives a flat, jointless finish.
Example: J-002 MF ceiling: 3.2 m of section and 1.2 hangers per m2, 0.70 hours per m2 (mock).
In the apps: an Item with a BOM in ERPNext; an assembly in OCE and Bidwright.

## Where each word lives in ERPNext (quick map)

| Word | ERPNext v16 doctype or gap |
|---|---|
| Quote, tender return | Quotation |
| Won order | Sales Order |
| Job | Project, Task, Cost Center |
| Rate build-up, assembly | BOM (not linked to quote, G04) |
| Material, labour resource | Item, Item Price (Standard Buying) |
| Budget by cost head | Budget per Account (G14) |
| RFQ, supplier quote, PO | Request for Quotation, Supplier Quotation, Purchase Order |
| Reverse charge VAT | Sales Taxes and Charges Template (mock DRC, G08) |
| CIS | none (G11) |
| Variation, valuation, retention | none (G09, G12, G10) |
| BoQ structure, NRM | none (G01) |
| Prelims, OH&P | lump-sum line; folded into rates (G06) |
