# Business process: price request to job budget

How an interior fit-out subcontractor prices work today, where the estimators get stuck, and where each of the three
directions we test plugs in. Words: [glossary](../../knowledge/glossary.md).
Steps 3 and 4 are built as drafts on mock data (direction 3: [draft pack](draft-pack.md)); steps 7-8 are not started.

```mermaid
flowchart LR
    pr["1 Price request<br/>from a main contractor"] --> tri{"2 Price it?<br/>(go / no go)"}
    tri -- no --> dec["decline"]
    tri -- yes --> to["3 Take-off<br/>quantities, no money"]
    to --> est["4 Estimate<br/>qty x rates, prelims, OH&P"]
    est --> adj["5 Check<br/>(adjudication)"]
    adj --> q["6 Quote sent back"]
    q -->|won| wo["7 Order"] --> bud["8 Job budget"]
    q -->|lost| lost["keep rates, feedback"]
    classDef hot fill:#ffd6d6,stroke:#b00,color:#111
    class to,est hot
```

Red: the bottleneck. Three estimators cannot price every request that comes in.

## The steps

| Step | What happens | Who | Today (assumed) |
|---|---|---|---|
| 1 Price request | A main contractor sends a tender pack: drawings, specification, often a bill or a scope | buyer at the main contractor | email with files or a portal link |
| 2 Go / no go | Is it our work, our size, our area, is there time? | estimating lead | by judgement |
| 3 Take-off | Measure m, m2 and nr per system, or check the bill's quantities | estimator | by hand on PDFs or in a take-off tool; not confirmed |
| 4 Estimate | Quantity x rate per line. Rate = materials (with waste, rounded to packs) + labour hours x rate. Add prelims, overheads and profit | estimator | Excel suspected, not confirmed (Q3) |
| 5 Check | A senior person reviews the total, risk and margin | director or commercial manager | not confirmed (Q18) |
| 6 Quote | Priced bill or lump sum, with exclusions and qualifications | estimator | format not known (Q9) |
| 7-8 Won | Order received; estimate becomes the job budget by cost head | QS, buyer | out of scope for now |

- Steps 3 and 4 take the estimators' time. Steps 1, 2 and 5 are short; 7-8 come after the bid.
- So we aim at 3 and 4: a draft priced estimate the estimator checks and corrects (rule 5).

## Where each direction plugs in

```mermaid
flowchart TB
    pack["tender pack<br/>(case A, B or C)"] --> d1 & d2 & d3
    subgraph d1["1 Commercial tool"]
        bb["Bluebeam: take-off"] --> et["Quofix / Nexley / Chalkstring:<br/>estimate"]
    end
    subgraph d2["2 Open source, customised"]
        ag["Claude agent"] --> erp["ERPNext (or Bidwright, OCE):<br/>items, build-ups, quote"]
    end
    subgraph d3["3 Our own"]
        cl["Claude reads pack"] --> eng["plain-code build-up engine"]
    end
    d1 & d2 & d3 --> draft["draft estimate"]
    draft --> h["eval harness:<br/>vs the price the firm sent"]
    draft --> est2["estimator checks"]
```

| Direction | Step 3 take-off | Step 4 estimate | Hand-off to budget |
|---|---|---|---|
| 1 Commercial tool | Bluebeam (case A), or the bill as given | the tool's own build-ups, set up with the firm's rates | export only |
| 2 Open source | Claude reads; agent types items into the app | the app's build-ups (ERPNext BOM, Bidwright assemblies, OCE) | ERPNext: quote, order, project, budget (shown in W1.8) |
| 3 Our own | Claude reads, plain code checks | our engine ([ADR 0008](../../decisions/0008-rate-build-up-engine-in-our-own-code.md)) | xlsx now; an ERP later |

All three are scored the same way: [evals](evals.md). Candidates and set-up: [options](options.md).

## Decisions

[0003](../../decisions/0003-evaluation-first.md) (evaluation first),
[0006](../../decisions/0006-input-cases-and-priced-bill-first.md) (input cases, B first).
