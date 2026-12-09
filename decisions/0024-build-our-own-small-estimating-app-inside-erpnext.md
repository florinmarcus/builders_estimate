# 0024: Build our own small estimating app inside ERPNext

Status: Accepted (pitched in chat 9 Dec 2026, W2.33; Florin said yes the same day)

Changes the last bullet of [ADR 0008](0008-rate-build-up-engine-in-our-own-code.md): an ERP no longer gets only sell
rates; the build-up may live in our own small ERPNext app. Builds on the plugin scan
([ERPNext apps for estimating](../research/erpnext-apps-estimating.md), W2.32).

```mermaid
flowchart LR
    DR[Drawings, specs,<br/>tender bill] --> CL[Claude on the firm's plan<br/>estimator's machine]
    CL -->|built-in MCP or REST<br/>estimator's own login| EL[Estimate Line<br/>Draft]
    RL[Rate Library Item] --> BU[Build-up]
    BU --> EL
    EL --> V[validate hook:<br/>plain code recomputes]
    V --> ES[Estimate, Draft]
    ES --> H{Estimator checks}
    H -->|approve| QT[ERPNext Quotation<br/>draft, never sent by us]
    H -->|fix| EL
```

## Context

- No Frappe or ERPNext app does AI estimating. None has UK fit-out build-ups with waste and rounding to whole packs
  (W2.32, 30-odd apps checked).
- The AI apps that exist run the model on the server (Jarvis, Raven AI, HUF, changAI). That breaks rule 6.
- Bidwright's agent found 47% of the quoted wall metres on one past job's sheet, at $4.53, and stopped at the cap
  (W2.30). OCE and Bidwright cannot measure our drawings as they are.
- Our own engine (`src/builders_estimate/engine.py`) already prices the mock jobs right, with waste, packs and a trace per number.
- ERPNext itself (BOMs, price lists, quotations) has no waste %, no pack rounding and no per-job snapshot (G02 to G05
  in [gaps](../knowledge/erpnext/gaps.yaml)).

## Decision

- **A small Frappe app of our own, inside ERPNext.** Four doctypes: Rate Library Item, Build-up, Estimate, Estimate
  Line. Names are a sketch; fields as in section 5 of the [plugin scan](../research/erpnext-apps-estimating.md).
- **Claude reads; plain code prices.** Claude runs on the firm's own plan, on the estimator's machine. It reaches
  ERPNext through the built-in MCP server or REST, with the estimator's own login. It writes Draft lines only:
  quantity, unit, Build-up and a source ref. It never types a rate.
- **The server recomputes every number** in a `validate` hook: plain Python ported from our engine's rules (waste,
  whole packs, Decimal money, prelims, overheads and profit). No model and no model key on the server (rule 6).
- **Drafts only** (rule 5). Only an estimator role moves an Estimate out of Draft. An issued revision is frozen. The
  app makes a draft ERPNext Quotation; we never send it.
- **Small.** About 6 to 10 work items (a guess). No new platform, no take-off tool, no AI on our server.
- **Code reuse:** MIT apps (the QES module in mradul010/construction_management, Quantbit, BuildSuite,
  commercial_planner) may be reused with their notice kept. AGPL apps and apps with no licence (Reckon): ideas only.

## Options considered

- **Use an existing app (rejected).** None fits; the best (QES module) has no waste or pack rounding and uses other
  countries' terms.
- **Bidwright or OCE as the estimating tool (rejected for now).** They cannot measure our drawings well enough
  (W2.30), and both are AGPL.
- **Keep the build-up only in our repo's engine, ERPNext gets sell rates (ADR 0008, changed).** Still possible and
  simpler, but the estimator would work in two places. Inside ERPNext, the rates, the estimate and the quote sit
  where the job budget will be.
- **An in-server AI app such as Jarvis (rejected).** Model on our server; AGPL.

## Consequences

- Two copies of the pricing rules: `engine.py` in this repo and the port in the app. One shared set of test cases must
  pass on both, or they drift. Parked as P88.
- The W2.31 ERPNext pricing test (one past job priced in plain ERPNext) shows what plain ERPNext cannot hold; the
  app's fields should cover each gap it finds.
- The app needs a test site with real rates that is not the mock-data-only trial server. Where it runs is a later
  decision, put to Florin first.
- Work items for the app go into the work plan after W2.31 reports. Not started by this ADR.
