# Architecture

Who talks to whom, and the parts. One diagram per view, few words. Each flow has its own small document in
[design/](#flows). Status: research and trials; most of this is planned (the eval harness comes first,
[ADR 0003](../decisions/0003-evaluation-first.md)).

## 1. Context

```mermaid
flowchart LR
    mc(["Main contractor"]) -- "price request:<br/>drawings, spec, bill or scope" --> est(["Estimator<br/>(the firm)"])
    est --> claude["Claude app<br/>firm's own plan"]
    claude -- "reads the pack" --> be["builders_estimate"]
    be -- "draft estimate .xlsx,<br/>draft quote" --> est
    est -- "quote (sent by the firm,<br/>never by us)" --> mc
    be -. "won bid: budget (later)" .-> erp[("firm's ERP<br/>or accounts")]
    tko["builders-takeoff<br/>(sibling repo)"] -- "draft take-off<br/>(case A, case C to measure)" --> be
    tools["commercial tools<br/>Bluebeam, Quofix, Nexley,<br/>Chalkstring"] -. "scored, not wired" .-> be
    classDef ours fill:#ffe600,stroke:#111,color:#111
    class be ours
```

- No model on our server (rule 6): Claude reads, on the firm's plan; our code adds up and checks.
- Drafts only (rule 5). Business process and the bottleneck: [process](design/process.md).

## 2. Containers (planned)

```mermaid
flowchart TB
    subgraph priv["private store, outside git"]
        jobs[("real jobs:<br/>packs, sent prices")]
        runs[("runs: estimate.json in £")]
    end
    subgraph repo["this repo (plain code)"]
        intake["intake + split<br/>hashes, made-up IDs"]
        eng["build-up engine<br/>library x rates"]
        harness["eval harness<br/>scores vs sent price"]
        out["xlsx and quote writer"]
        lib[("mock systems,<br/>mock rates")]
        ev[("evals/*.vN.json<br/>manifests, mock jobs")]
    end
    claude["Claude (firm's plan)<br/>reads pack -> request.json"]
    jobs --> intake --> ev
    jobs --> claude --> eng
    lib --> eng --> out
    eng --> runs --> harness
    ev --> harness
    trial["trial server (AWS, mock only):<br/>ERPNext, OCE, Bidwright"] -. "direction 2 runs" .-> harness
```

- Intake: [intake](design/intake.md). Where the private store lives: P22. The trial server is described in [trial](design/trial.md).

## 3. Layers (planned)

```mermaid
flowchart TB
    in["Input: tender pack (case A, B, C)"] --> read["Read: Claude, on the firm's plan"]
    read --> form["Internal form: request.json<br/>(checked by plain code)"]
    form --> price["Pricing: one of 3 directions"]
    price --> est["estimate.json"]
    est --> outx["Output: xlsx, draft quote"]
    est --> score["Evals: harness, score sheet"]
```

- Every direction ends in the same `estimate.json` ([ADR 0007](../decisions/0007-one-internal-form-for-all-input-cases.md)),
  so one harness scores all.

| Layer | Where | State |
|---|---|---|
| Research | `research/`, `knowledge/` | done for now |
| ERP and estimating trials | `trial/` | done (W1.1-W1.12); server still up (P9) |
| Repo tools and hooks | `tools/` (gates, index, where, next_id, threads, render_diagrams, doccheck, process_stats, nav_stats), `.claude/settings.json`, `.github/workflows/ci.yml` | done (W2.1, ported from planning-harvest) |
| Eval harness | `src/builders_estimate/` (schema, score, sheet; schemas/*.v1.json) | built on test fixtures (W2.3) |
| Mock eval jobs | `evals/mock.vN.json` | proposed (W2.4) |
| Build-up engine, xlsx and quote writer | `src/builders_estimate/` (engine, xlsx), `evals/rates.mock.v1.json`, `evals/prelims.mock.v1.json` | built on mock data (W2.6): [engine](design/engine.md) |
| Direction 3, case B: mapping checks, priced bill copy | `src/builders_estimate/bill.py`, `prompts/map_bill.v1.md`, `evals/mappings/` | built on mock J-002 (W2.7): [priced bill](design/priced-bill.md) |
| Case B bill workbook: read the main contractor's xlsx by a layout file, write our rates into a copy of it | `src/builders_estimate/bill_xlsx.py`, `prompts/read_bill_layout.v1.md` | built on made-up workbooks (W2.17): [bill workbook](design/bill-workbook.md) |
| Direction 3, case C: scope file checks, request, draft with questions and exclusions | `src/builders_estimate/schedule.py`, `prompts/read_schedule.v1.md`, `schemas/schedule.v1.json`, `schemas/scope.v1.json`, `evals/scopes/` | built on mock J-008, J-009, blind (W2.13): [schedule](design/schedule.md) |
| Take-off bridge: read a builders-takeoff draft, case A request, case C "to measure" fill | `src/builders_estimate/takeoff.py`, `prompts/map_takeoff.v1.md` | built on made-up take-offs (W2.14): [take-off bridge](design/takeoff-bridge.md) |
| Draft pack: one command over a job folder, any case, writes the estimator's drafts | `src/builders_estimate/pack.py` | built on mock jobs (W2.15): [draft pack](design/draft-pack.md) |
| Job intake: made-up IDs, hashes, split, manifest `evals/jobs.vN.json` | `src/builders_estimate/intake.py`, `schemas/jobs.v1.json` | built on made-up packs (W2.11): [intake](design/intake.md); waits for the first real job and the store (W2.5) |
| Direction 2: ERPNext agent, quotation read back | `trial/erpnext_direction2.py`, `src/builders_estimate/erpnext_read.py` | run live on mock J-002, J-003, J-004 (W2.8): [direction 2](design/direction2.md) |

## Finding your way

```mermaid
flowchart LR
    code["trial/, tools/, tests/"] --> ix["tools/index.py<br/>(ast, no model)"]
    docs["design docs, ADRs"] --> ix
    ix --> j[("architecture/index.json<br/>--check")]
    j --> w["tools/where.py topic<br/>doc, code lines, tests, ADRs"]
    n["tools/next_id.py<br/>adr · p · w"]
```

- `python3 tools/where.py evals` before reading code. Rebuild the index after a change: `python3 tools/index.py`.
- The [flow map](flows.md) says which doc covers which code.

## Flows

| Flow | Document |
|---|---|
| Business process: price request to job budget | [process.md](design/process.md) |
| Inputs (cases A, B, C) and outputs | [inputs-outputs.md](design/inputs-outputs.md) |
| Data model | [data-model.md](design/data-model.md) |
| Evals: datasets, phases, scores, sheet | [evals.md](design/evals.md) |
| Job intake: private store, made-up IDs, hashes, split, `evals/jobs.vN.json` | [intake.md](design/intake.md) |
| Build-up engine, draft xlsx and quote | [engine.md](design/engine.md) |
| Direction 3, case B: Claude maps the bill, plain code checks, prices, writes a priced copy | [priced-bill.md](design/priced-bill.md) |
| Case B bill workbook: a layout file in, their own workbook with our rates out | [bill-workbook.md](design/bill-workbook.md) |
| Direction 3, case C: Claude reads a schedule of works into a scope file, plain code checks, prices what has a qty | [schedule.md](design/schedule.md) |
| Take-off bridge: a builders-takeoff draft into case A items or case C "to measure" items | [takeoff-bridge.md](design/takeoff-bridge.md) |
| Draft pack: a job folder in, the estimator's draft pack out (estimate, priced bill, questions, quote); estimator how-to | [draft-pack.md](design/draft-pack.md) |
| Direction 2: ERPNext agent prices, plain code reads the quotation back | [direction2.md](design/direction2.md) |
| Options: the three directions and candidates | [options.md](design/options.md) |
| Constraints: rules that shape the design | [constraints.md](design/constraints.md) |
| ERP and estimating tool trials, trial server | [trial.md](design/trial.md) |
| Hooks and checks | [loop.md](design/loop.md) |

Decisions: [decisions/](../decisions/README.md). Work: [status](../requirements/status.md),
[work plan](../requirements/workplan.md), [parking lot](../requirements/parking-lot.md).
