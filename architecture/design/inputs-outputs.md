# Inputs and outputs

What comes in (three cases), the one internal form we turn it into, and what goes back to the estimator. Built for
all three cases on mock data ([draft pack](draft-pack.md)). No real pack has been seen: **every line marked (A) is an
assumption**, to confirm with the first real job (Q7, Q9-Q14). Entities: [data model](data-model.md).

```mermaid
flowchart LR
    a["Case A<br/>drawings + spec"] --> tko["own take-off<br/>by the firm's systems"]
    b["Case B<br/>drawings + spec + bill"] --> map["map bill lines<br/>to the firm's systems"]
    c["Case C<br/>MC schedule or scope"] --> mapc["map schedule lines;<br/>measure what has no qty"]
    tko & map & mapc --> nf[("request.json<br/>one internal form")]
    nf --> eng["pricing<br/>(any of 3 directions)"]
    eng --> ej[("estimate.json")]
    ej --> x["draft estimate .xlsx"]
    ej --> qd["draft quote"]
    ej --> h["eval harness"]
```

## Input cases

| | A: drawings and spec only | B: with a bill of quantities | C: other (schedule, scope) |
|---|---|---|---|
| What we get | plans, sections, ceiling plans, door schedules (PDF, maybe DWG); specification | as A, plus a bill measured by the main contractor's QS, usually to NRM 2 (A) | as A, plus the main contractor's own schedule of works or scope list |
| Quantities | none: we measure | given per bill item | some lines have qty, some not |
| Main job | take-off, then pricing | map each bill line to a system, then price | map lines; measure the rest |
| Risk | highest: what rules, what to deduct | lowest: qty given, check only | middle |
| Order | third | **first** ([ADR 0006](../../decisions/0006-input-cases-and-priced-bill-first.md)) | second |

### What each document is

| Document | Format (A) | What it tells us |
|---|---|---|
| Invitation to tender (letter or email) | PDF, email text | return date, scope, form of contract, who to send to |
| Drawings | PDF (vector or scan), sometimes DWG | where the work is; scale; partition types by tag; ceiling zones |
| Specification | PDF or Word | which system each tag means (board, stud, layers, fire and sound rating) |
| Partition and door schedules | PDF or xlsx | types, heights, ratings per wall or door |
| Bill of quantities (B) | xlsx or PDF | numbered items: description, unit, quantity; preambles. NRM 2 cited by section only (rule 4) |
| Scope or schedule (C) | xlsx, Word or PDF | the main contractor's own list of work packages |
| Pricing document or form of tender | xlsx or PDF | where the price must be written back |
| Tender queries and addenda | email, PDF | changes during the tender |

### Measurement rules (case A)

- (A) The firm measures by its own systems, not NRM 1 or NRM 2: m2 of partition type X, m2 of ceiling type Y,
  m of bulkhead, nr of doors. Openings deducted above a size the firm sets. Defaults are guesses until Q10 is
  answered (P19).
- builders-takeoff measures to NRM 1 for cost plans (P8). Its draft (review.vN.json or review.xlsx) is read by
  plain code and its lines mapped to the firm's systems by Claude: [take-off bridge](takeoff-bridge.md) (W2.14).
  A line whose unit or rule does not fit a system is a question, not a conversion.

## Internal form: `request.json`

One file per price request, the same for A, B and C ([ADR 0007](../../decisions/0007-one-internal-form-for-all-input-cases.md)).
Claude fills it; plain code checks it (units, totals, every item mapped or flagged). Schema v1:
`src/builders_estimate/schemas/request.v1.json`; checks: [evals](evals.md#harness) (W2.3). One made-up example per
case is in `evals/mock.v1.json` ([mock jobs](evals.md#mock-jobs), W2.4). A bill that is not a workbook is copied into `request.v2` (v1
plus a source block) by Claude by `transcribe_bill.v1`, and checked against the bill's text (W2.24,
[transcript](priced-bill.md#transcript)); a schedule likewise into `schedule.v2`
([transcript](schedule.md#transcript-the-source-file-into-schedulejson)).

| Part | Holds |
|---|---|
| request | made-up ID (`J-002`), case A/B/C, return date, form of contract, VAT treatment (A: domestic reverse charge) |
| documents | file name, kind (drawing, spec, bill...), sha256, pages; the file itself stays outside git for real jobs |
| items | one per thing to price: ref (bill item no., or our own `T-001`), source (bill, take-off, schedule), description, qty, unit, location, document and page it came from |
| mapping | item -> the firm's system code, with confidence (sure, likely, guess) and why |
| unpriced | items we cannot map or measure, with the reason; they become questions |

## Output: `estimate.json`, then files

Schema v1: `src/builders_estimate/schemas/estimate.v1.json`. Required: lines and totals; materials, labour,
assumptions, questions and trace are optional, so the firm's sent estimate (lines and totals only) fits too.

| Part | Holds |
|---|---|
| lines | per item: system, qty, unit, materials £/unit, labour hours and £/unit, unit rate, line total |
| materials list | per resource over the whole job: net qty, waste, rounded up to packs, price |
| labour | hours per grade, rate, total |
| totals | direct cost, prelims, overheads, profit, net total; VAT note |
| assumptions | each with the item it touches, e.g. "door heights read from schedule, not drawing" |
| questions | for the estimator or the main contractor (tender queries) |
| trace | for each number: formula, source (library, rate date, document page) |

- **Draft estimate: an .xlsx** for the estimator: sheets Summary, Lines, Materials, Labour, Assumptions, Questions
  ([ADR 0009](../../decisions/0009-draft-estimate-as-xlsx-with-a-json-twin.md)). Layout follows the firm's own
  sheet once seen (P23).
- **Case B also writes the prices back into a copy of the bill**, in the bill's order, so the estimator can return
  it: [priced bill](priced-bill.md) (W2.7); into a copy of the main contractor's own workbook, layout kept, when it
  came as `.xlsx`: [bill workbook](bill-workbook.md) (W2.17). The mapping comes from
  Claude as its own `mapping.json`.
- **Case C** (W2.13): Claude reads the main contractor's schedule into a `scope.json` (items with the qty the
  schedule states, or "to measure", excluded, provisional, unmapped; exclusions and assumptions for the quote);
  plain code checks it and makes the request: [schedule](schedule.md). The "measure the rest" step: a
  builders-takeoff draft fills each "to measure" item whose system no other item uses, never a stated qty
  ([take-off bridge](takeoff-bridge.md), W2.14).
- **Draft quote**: cover text, price, inclusions, exclusions, qualifications, validity. Never sent by us (rule 5).
- `estimate.json` is what the [eval harness](evals.md) scores; the xlsx is made from it, never read back.
- Built for direction 3 (W2.6): the [engine](engine.md) writes `estimate.json`, the draft xlsx (the sheets above
  plus Build-ups, Trace and Quote draft) and the draft quote text.

## Open points

P8, P19, P23, P56, P57. Questions Q5, Q6, Q9, Q10, Q12, Q14.
