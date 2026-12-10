# Can ERPNext hold the firm's own pricing? A live test on a past job

Date: 9 Dec 2026. Work item W2.31. Job: past job C of an interior fit-out subcontractor (a large drylining
package). The quote, the scripts and the line-by-line comparison are in the firm's private S3 bucket, under the
job's `derived/erpnext-pricing/` prefix, with a README. Only counts and percentages are given here. No firm,
client, file name or price.

**Question.** Can ERPNext v16 hold this firm's way of pricing? Put in the firm's own quantities and rates, does
it give the same line totals and grand total as the quote they sent?

**Short answer.** Yes for the sums, with one setting changed. With ERPNext's default money precision (2 decimal
places) the total is off by -0.00073% and 12 of 20 priced lines match to the penny, because the firm's rates
have 3 decimals and ERPNext cuts the quote line rate to 2. With currency precision set to 3, all 20 lines and
the total match exactly. The prelims build-up (23 priced lines) also matches exactly as a BOM. What ERPNext cannot hold
is the shape of the quote: rate-only lines, excluded and TBC lines, sections with subtotals, the provisional-sum
tag, and the crew-times-rate formulas behind a prelims rate.

---

## 1. Flow

```mermaid
flowchart TD
  X[Sent quote xlsx<br/>private S3] --> E[extract.py<br/>plain code]
  E --> J[Quote lines JSON<br/>42 rows, 24 prelims]
  J --> L[load_erpnext.py<br/>local ERPNext v16]
  L --> I[Items + selling price list<br/>firm's own rates]
  L --> B[Prelims BOM<br/>weeks x weekly rate]
  I --> Q2[Draft Quotation<br/>precision 2]
  B --> Q2
  I --> Q3[Draft Quotation<br/>precision 3]
  B --> Q3
  I --> SOR[Schedule-of-rates<br/>Quotation, qty 1]
  Q2 --> C[compare.py<br/>plain code]
  Q3 --> C
  J --> C
  C --> R[% delta per line<br/>and total]
```

## 2. Which job, and why

Each sent quote was read first. Job C has the most pricing structure, so it is the hardest fair test.

| Job | Quote structure | Picked? |
|---|---|---|
| A | Small office fit-out. 3 trade sheets (drylining, painting, carpentry), qty x rate, prelims lines in the summary | No: simple |
| B | Residential. Elemental breakdown; build-up layers listed as "included" under one priced line; QS comment columns; old revisions | No: muddied by a QS-assessed column and old versions |
| C | Large drylining package. Main sheet in sections (walls, ceilings, complementary works, design, prelims and OH&P), qty x rate; rate-only lines; excluded and TBC lines; a prelims breakdown sheet (18 sections, weeks x weekly rate, some rates written as crew x rate, one provisional sum); schedule-of-rates sheets; attendance matrix | **Yes** |
| D | Residential, 7 floors. Totals only, no qty or rate | No: nothing to re-price |

Job C's main sheet in counts: 42 rows. 20 priced, 9 rate only, 4 zero (excluded, TBC or "included"), 9 text.
The sent total equals the sum of the 20 priced lines (prelims is one of them, as a lump sum). The prelims
breakdown has 24 lines (23 priced, 1 blank) that add up exactly to that lump sum. No waste %, pack rounding or separate OH&P %
shows in the quote: rates are all-in, and OH&P is marked "included".

## 3. Steps

| Step | What | Result |
|---|---|---|
| 1 | ERPNext v16.63.0 in Docker on the work container (frappe_docker `pwd.yml`, local port only, made-up company) | Up inside the 30-minute budget. Removed after the test. Not the public trial server (mock data only). |
| 2 | Read the quote into JSON (plain code) | 42 rows, 24 prelims lines. Line sums equal the sent total and the sent prelims total. One prelims line had qty and unit swapped; fixed in the reader. |
| 3 | One non-stock item per quote line; selling price list at the firm's rates | 29 items (20 priced + 9 rate only). The price list keeps all 3 decimals. |
| 4 | Prelims as a BOM: 23 resource items (one blank line skipped), qty = weeks or 1, rates in a buying price list | BOM total = sent prelims total, exactly. |
| 5 | Draft Quotation, default precision 2: 19 measured lines + prelims line at the BOM total | Total -0.00073%. 12 of 20 lines to the penny. Largest line delta 0.0066%. 8 rates cut from 3 to 2 decimals. |
| 6 | System Settings currency precision set to 3; same Quotation again | Total and all 20 lines match exactly. Set back to 2 after. |
| 7 | Rate-only lines at qty 0 | Refused: "Quantity cannot be zero". |
| 8 | Rate-only lines in a separate schedule-of-rates Quotation at qty 1 | Holds all 9; its total is meaningless and must not be added to the bid. |

## 4. Results

| Run | Total delta | Lines matched to the penny | Largest line delta | Rates cut |
|---|---|---|---|---|
| Precision 2 (default) | -0.00073% | 12 of 20 | 0.0066% | 8 |
| Precision 3 | 0.00000% | 20 of 20 | 0% | 0 |
| Prelims BOM (23 lines) | 0.00000% | 1 of 1 | 0% | 0 |

The money gap at precision 2 is small, but a quote total that is not the firm's total will be noticed by a QS.

## 5. What ERPNext can and cannot hold

| Thing in the quote | Held? | How, or the workaround | Gap |
|---|---|---|---|
| Qty x rate lines | Yes | Item + price list + Quotation line | - |
| Rates with 3 decimals | Only with a site-wide setting | Currency precision 3. It changes every money field on the site (invoices, ledgers); not tested there | new: rate precision |
| Prelims build-up, weeks x weekly rate | Yes | BOM of resource items; BOM total typed as the prelims line rate | G04, G06 |
| Prelims rate written as crew x rate (e.g. 2 people x day rate) | No | Only the product is kept; the "why" is lost | G02-like: no build-up note |
| Provisional sum in prelims | No tag | A normal item at qty 1; nothing marks it as a provisional sum | G06 |
| Lump-sum lines (prelims, a design item) | Yes, as qty 1 "Unit" | No lump-sum UOM | G06 |
| Sections with subtotals | No | Item code prefix or item group; no subtotal on the quote | G01 |
| Rate-only lines (rates for work not yet measured) | No | qty 0 refused; separate schedule-of-rates Quotation at qty 1 | new: rate-only line |
| Excluded, TBC, "included" lines | No | Text in the terms | new: line status |
| OH&P | Not needed here | "Included" in the firm's rates | G06 |
| Waste %, pack rounding | Not needed here | Rates are all-in in this quote; not tested | G02, G03 |
| Alternatives / options | Not in this quote | Not tested | - |

Counts: of 42 quote rows, 20 held as priced lines, 9 needed a workaround (rate only), 13 had no place but text
(4 zero, 9 text). Of 24 prelims lines, all 23 priced ones held in the BOM (1 was blank).

## 6. Lessons for direction 2 vs our own small app

1. **The sums are not the problem.** ERPNext multiplies and adds the firm's own numbers to the penny once the
   precision is right. Direction 2's maths is safe.
2. **Precision 3 is a site-wide switch.** A real site would need it set on day one, before any invoice, and
   checked through invoices and the ledger. That is a set-up rule, not code.
3. **The quote's shape is the problem.** A third of the rows (rate only, excluded, TBC, included, section text)
   have no home in a Quotation. These are exactly what a main contractor reads to compare bids. Our own small
   doctype (bill, section, line with a status: priced / rate only / excluded / TBC / included / provisional)
   holds them; a plain Quotation does not.
4. **The prelims BOM works but hides the reasoning.** Crew x rate and the provisional-sum tag are lost. A small
   build-up table with a note column keeps them.
5. **So:** keep ERPNext for items, prices and the won-bid path; put the bid's structure in our own small app
   inside ERPNext (the ADR 0024 pitch, waiting on Florin's yes), and print the quote from that, not from a Quotation.
