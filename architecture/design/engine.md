# Build-up engine and xlsx writer

Prices a `request.json` with a rate library into an `estimate.json`, then writes the draft estimate (.xlsx) and a
draft quote (text) from that JSON. Plain code, standard library only, no model, no network (rule 6). Built in W2.6
([ADR 0008](../../decisions/0008-rate-build-up-engine-in-our-own-code.md),
[0009](../../decisions/0009-draft-estimate-as-xlsx-with-a-json-twin.md),
[0011](../../decisions/0011-engine-v1-stdlib-xlsx-mock-library-in-evals.md)). Everything it makes is a draft for an
estimator to check; it never sends anything (rule 5).

```mermaid
flowchart LR
    req[("request.json<br/>items, mapping, unpriced")] --> eng["engine.price<br/>build-ups, waste, packs,<br/>prelims, OH&P, Decimal<br/>rates 3 dp, money to the penny,<br/>half up"]
    lib[("rate library<br/>resources, systems<br/>rates.mock.v1.json")] --> eng
    pre[("prelims per job<br/>prelims.mock.v1.json")] -. "optional" .-> eng
    eng --> est[("estimate.json<br/>+ trace for every number")]
    eng -. "mapped but no system<br/>or unit differs;<br/>unpriced in the request" .-> np["not priced entry<br/>+ question; exit 3"]
    np --> est
    est --> chk["schema checks"]
    est --> xw["xlsx writer"]
    xw --> x["draft .xlsx<br/>9 sheets, all DRAFT"]
    xw --> q["draft quote text<br/>DRAFT, never sent"]
    est --> h["eval harness: score"]
```

## Inputs

| Input | What | Mock file |
|---|---|---|
| request | one `request.v1` (checked first; refused if it has problems) | the requests in `evals/mock.v1.json` |
| rate library | `rates.v1`: name, version, priced-on date, markups, resources (material, labour, plant, subcontract; unit, price, pack), systems (lines: resource, qty per unit, waste %) | `evals/rates.mock.v1.json`, made-up mock data |
| prelims | `prelims.v1`: lump sums at cost per job; optional | `evals/prelims.mock.v1.json`, made-up mock data |

The mock library copies the five trial systems from `trial/estimate_model.py` and adds four made-up ones that the
mock jobs use: EST-PAR92D, EST-BLKHD, EST-CEIGR, EST-MKGD. A firm's real library stays outside git (rules 1-2).

## Build-up rules

- Per unit of a system, one line per resource:
  - material: qty per unit x (1 + waste %) x price;
  - labour: hours per unit x rate;
  - plant and subcontract: qty per unit x price (no waste).
- Cost rate = the sum. Markups `in rates` (the mock default, as the mock sent estimates do):
  unit rate = cost rate x (1 + overheads %) x (1 + profit %); totals.overheads and totals.profit are 0.
  Markups `apart`: unit rate = cost rate; overheads = (lines + prelims) x %; profit = (lines + prelims + overheads) x %.
- Line total = qty x unit rate.
- Prelims = the job's lump sums, marked up like the rates. No lump sums for the job: a library default % of the
  measured cost, and a question asks the estimator to set the real ones (P37).
- Materials to order: net and with-waste quantities summed per resource over the whole job, then rounded up to
  whole packs (sheets, lengths, boxes). Packs are for ordering; the rates price the need with waste, as the trial
  model does (P36).
- Labour: hours per grade over the job, x rate.
- A mapped item whose unit differs from the system unit, or whose system is not in the library: no line, but never
  dropped: a "not priced" assumption (so the quote lists it under exclusions and items not priced) and a question
  to the estimator. The command still writes the draft, prints a `NOT PRICED:` line per such item and exits 3
  (W2.16; before, the item was in neither the inclusions nor the exclusions and the exit was 0). Exit codes for
  all estimating commands: [ADR 0020](../../decisions/0020-command-exit-codes.md) (0 done, 1 input problem,
  2 command wrong or refused, 3 draft written with items not priced); `bill.py`, `schedule.py` and `takeoff.py`
  print the same `NOT PRICED:` lines through `src/builders_estimate/engine.py:not_priced_exit` (W2.20).
- Unpriced items in the request: no line; a "not priced" assumption and a question (to the main contractor when the
  reason says "ask" or "main contractor"). The command prints a `NOT PRICED:` line for each and exits 3 too (W2.20;
  before, only a mapped item it could not price gave 3).

## Rounding

- Decimal everywhere; numbers read from JSON as Decimal, written back exactly (never through float).
- Round half up, twice: the unit rate to 3 decimals, then the line total (qty x that rate) to the penny. Prelims,
  overheads, profit and every total to the penny. The same as the app's `pricing.py`, so the two agree to the penny
  on every shared case (`tests/cases/pricing_cases.json`;
  [ADR 0026](../../decisions/0026-app-pricing-rules-and-a-narrow-role-for-claude.md), W2.39). Before W2.39 the rate went to the penny: a
  0.333 resource priced 1,000 m2 at £330.00, not £333.00 (P91).
- Per-unit materials and labour on a line are shown to the penny but the rate is made from the unrounded values.
- The xlsx shows the unit rate to 3 decimals (`#,##0.000`) and money to 2, so qty x the shown rate is the shown
  total.
- Quantities to 0.001; labour hours per grade to 0.01 h; effective waste % to 0.01.

## Trace

Every number in `lines`, `materials`, `labour` and `totals` has a trace entry: `ref` (line ref, resource, grade,
`prelims` or `totals`), `field`, `formula` with the numbers, and `source` (library name, version and date; system
code and version; request item, document and page; prelims file). Each line also has one `build_up:<resource>`
entry per build-up line and a `cost_rate` entry. A test checks the cover.

## xlsx and quote

The writer reads only `estimate.json` (its JSON twin) and never reads an xlsx back. Plain zip and XML text, no
library ([ADR 0011](../../decisions/0011-engine-v1-stdlib-xlsx-mock-library-in-evals.md)). Same estimate, same bytes.

| Sheet | Holds |
|---|---|
| Summary | job, case, option, rates date, lines, prelims, overheads, profit, net total, VAT note |
| Lines | per line: system, qty, unit, materials £/unit, labour h and £/unit, unit rate, total (live formula `ROUND(qty*rate,2)`), confidence |
| Build-ups | the build-up formulas from the trace |
| Materials | per resource: net qty, waste %, pack, order qty, cost of whole packs |
| Labour | per grade: hours, rate, total (live formula `ROUND(hours*rate,2)`) |
| Assumptions, Questions | as in the JSON |
| Trace | every trace entry |
| Quote draft | the quote text |

- Row 1 of every sheet: "DRAFT - for an estimator to check. Not sent".
- The workbook recalculates on open (`fullCalcOnLoad`), so each line and labour formula rounds to the penny like
  the JSON: Excel's ROUND is half away from zero, which is half up for our positive amounts. Without it, 40 lines
  of 0.333 x £1.50 were £20.00 in the JSON and £19.98 in Excel (W2.16).
- Quote draft: "DRAFT QUOTE - NOT SENT"; cover, price net of VAT, VAT note, inclusions (lines, prelims), exclusions
  and items not priced, qualifications, tender queries, validity (30 days: our guess, P23). The estimator fills in
  the recipient and sends it themselves. The engine and writer import no mail or network module (a test checks).

## Commands

```
python3 -m builders_estimate.engine evals/mock.v1.json --job J-002 --rates evals/rates.mock.v1.json \
    --prelims evals/prelims.mock.v1.json -o J-002.json --xlsx J-002.xlsx --quote J-002.txt
python3 -m builders_estimate.xlsx ESTIMATE.json -o OUT.xlsx [--quote OUT.txt]
```

`REQUEST.json` may be a plain `request.v1` file (then no `--job`). Exit 0: written; 1: not priced (problems
listed); 2: an output path is an input file or is used twice (nothing written; the same guard for the xlsx command);
3: written, but some items are not priced (a mapped item it could not price, or an item the request leaves
unpriced; see above). Outputs for real jobs go to the private store,
not git.

## Results on the mock jobs (8 Dec 2026)

Engine v1 with `rates.mock.v1.json` and `prelims.mock.v1.json`, scored against the made-up sent estimates by
`score.py`. Made-up data on both sides: this tests the plumbing, not an option (P16). Re-run on 10 Dec 2026 with
rates to 3 decimals (W2.39).

| Job | Case | Engine net | Sent net | Price delta | Matched / missed / extra | Rate delta (median) | Qty delta |
|---|---|---|---|---|---|---|---|
| J-002 | B | £36,438.01 | £36,437.54 | 0.0% | 5 / 0 / 0 | 0.01% | n/a |
| J-003 | A | £20,822.08 | £20,979.32 | -0.75% | 5 / 0 / 0 | 0.01% | 0.0% |
| J-004 | C | £9,094.61 | £9,589.53 | -5.16% | 5 / 0 / 0 | 0.02% | 0.0% |

- J-002: the same five sell rates as the trial model once rounded to the penny, same prelims (£6,000 at cost),
  same packs. The engine keeps 3 decimals (e.g. EST-PAR70 £32.072, the trial's £32.07), so its net is 47p over the
  trial's £36,437.54 (W2.39; before it was equal). Paint is per 10 litre tub here (the v1 unit list has no litre),
  per litre in the trial: same money.
- J-003 and J-004 differ where the sent estimate used other quantities or rates: the four new made-up systems
  (EST-PAR92D £56.787 vs £54.60; EST-BLKHD £39.134 vs £41.50; EST-CEIGR £21.126 vs £24.60; EST-MKGD £439.901 vs
  £450.00), the firm's own measure (J-003 E-01, E-03; J-004 4.2) and the made-up prelims. The median rate delta is
  near 0 because three of five lines per job use the trial systems the sent estimates also used; it is not 0 since
  W2.39 because the engine's rates have 3 decimals and the sent ones 2.

## Where in the code

- Engine: `src/builders_estimate/engine.py:price`, `src/builders_estimate/engine.py:build_up`,
  `src/builders_estimate/engine.py:packs_needed`, `src/builders_estimate/engine.py:money`,
  `src/builders_estimate/engine.py:rate_round`,
  `src/builders_estimate/engine.py:check_library`, `src/builders_estimate/engine.py:job_prelims`,
  `src/builders_estimate/engine.py:load_request`, `src/builders_estimate/engine.py:dumps`,
  `src/builders_estimate/engine.py:main`.
- Writer: `src/builders_estimate/xlsx.py:sheets`, `src/builders_estimate/xlsx.py:sheet_xml`,
  `src/builders_estimate/xlsx.py:write_xlsx`, `src/builders_estimate/xlsx.py:write_workbook`,
  `src/builders_estimate/xlsx.py:quote_text`,
  `src/builders_estimate/xlsx.py:main`.
- Tests: `tests/test_engine.py:test_j002_reproduces_the_trial_model_net`,
  `tests/test_engine.py:test_every_number_has_a_trace_entry`, `tests/test_engine.py:test_scores_on_the_mock_jobs`,
  `tests/test_xlsx.py:test_workbook_has_the_sheets_and_draft_marks`,
  `tests/test_xlsx.py:test_quote_is_a_draft_with_the_price_and_no_send_action`.

## Open points

P23 (layout and quote wording are guesses), P36 (packs not priced), P37 (prelims), P38 (xlsx writer limits),
P39 (unit conversion). Case B mapping and the priced bill copy: [priced bill](priced-bill.md) (W2.7).
