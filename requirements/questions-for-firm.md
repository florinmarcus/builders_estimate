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
| Q7 | Can you share about 10 past jobs: tender pack plus your final estimate? | Golden set to test every tool (kept outside git) | asked, waiting | |
| Q8 | Do you keep your own rate library? In what (spreadsheet, software)? | Source of rates for build-ups | no | |
| Q9 | What do you send back: a priced bill, a lump sum with a breakdown, a quote letter? In what file format? Can we see one blank template? | Output format (ADR 0009, P23) | no | |
| Q10 | For drawings-only tenders, how do you measure: by your own systems? What openings do you deduct, and above what size? | Case A take-off rules (P19) | no | |
| Q11 | How many hours does an estimator spend on a typical tender, by size? | Baseline for time saved (P17) | no | |
| Q12 | For past jobs, do you keep the estimator's working file (take-off, build-ups), or only the price sent? | Line-level scoring needs the lines | no | |
| Q13 | For past jobs, was the sent price changed later (post-tender talks)? Which were won? | Which price is the baseline (ADR 0004) | no | |
| Q14 | In a typical month, how many requests come as drawings only, with a bill, or with the main contractor's own schedule? | Order of cases A, B, C (ADR 0006) | no | |
| Q15 | Where may your past jobs be kept (your own drive, or a private store we run), who may read them, and on whose Claude plan may they be read? | Data handling for evals (P21, P22) | no | |
| Q16 | Do you keep rates with a date (price lists, supplier quotes per job)? | Price past jobs at their own date (P25) | no | |
| Q17 | Are prelims, overheads and profit separate lines in what you send, or spread in the rates? | Line matching and totals | no | |
| Q18 | Who checks an estimate before it goes out, and what do they look at? | Where the draft fits (process step 5) | no | |
| Q19 | If two of your estimators priced the same job, how far apart would they usually be? | What counts as "close" (ADR 0004) | no | |
| Q20 | For one partition line, how do you get your £ per m2? Show us one: full build-up (materials, labour hours), an all-in rate from memory, a rate from a past job, or a supplier or labour-only quote? | We assumed the firm has build-ups; not confirmed. Sets the shape of the rate library | no | |
