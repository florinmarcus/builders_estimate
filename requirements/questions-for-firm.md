# Questions for the firm

Questions to ask the interior fit-out subcontractor. No answers with names or prices go in git (ADR 0001); record
only generic facts here, or "answered, kept outside git".

| # | Question | Why | Asked | Answer |
|---|---|---|---|---|
| Q1 | How many tenders do you price a month? | Size of the problem | no | |
| Q2 | What is your win rate? | Value of faster pricing | no | |
| Q3 | What software do you use now for take-off, estimating, accounts? | What we replace or feed | no | |
| Q4 | How many live contracts at once? | Money-side load | no | |
| Q5 | Do main contractors send you NRM 2 bills of quantities, or drawings only, or both? | Our take-off measures to NRM 1; pricing a bill needs NRM 2 (P8) | no | |
| Q6 | Do you re-measure the bill yourselves, or price the quantities as given? | Whether we need our own NRM 2 take-off | no | |
| Q7 | Can you share about 10 past jobs: tender pack plus your final estimate? | Golden set to test every tool (kept outside git) | 4 received (B-001 to B-004), in S3 under `jobs/` (not in git; id-to-folder map on the laptop only, builders-takeoff ADR 0051). Checked 13 Dec 2026: each has a tender pack (zip) and a priced quote (xlsx with qty, unit, rate, total). No pack holds a named bill of quantities: 2 are drawings only, 2 are large packs with specs and some pricing sheets. 6 more wanted | |
| Q8 | Do you keep your own rate library? In what (spreadsheet, software)? | Source of rates for build-ups | no | |
| Q9 | For each of the 4 past jobs: your native pricing workbook with quantities and rates, every version (as first sent, each revision, final) | One quote in S3 is a stripped PDF-to-Excel copy (no qty or rate); others are later revisions, not the quote as sent (audit, 13 Dec 2026) | no | |
| Q10 | Your take-off workings: marked-up drawings, measure sheets, or the take-off software file | Most quote quantities are typed with no workings; on one job storey heights are only in PDF markups | no | |
| Q11 | Which drawing issue did each quote version price? | To score a tool only on the drawings it could have seen (the sweet spot) | no | |
| Q12 | The tender pack exactly as received (not the working copy), with the enquiry letter, scope, programme and terms | Some packs are later working copies with others' markups; one is a re-issue sent on site | no | |
| Q13 | Documents the packs refer to but do not hold (door schedules, specs, acoustic and fire reports, email confirmations, meeting notes) | Listed per job in the private audit files | no | |
| Q14 | Won or lost, and the final agreed sum, per job | Golden set weighting and estimate checks | no | |
