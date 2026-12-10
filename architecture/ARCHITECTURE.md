# Architecture

Who talks to whom, the parts, and how a tender becomes a draft. Diagrams first, few words. Each flow has its own
small document: [design docs](#design-docs). State of each part: [status by layer](#status-by-layer); the full
story: [status](../requirements/status.md). Status: research and trials. **Mock data only so far: no real job
seen** (Q7). Every ADR from 0003 is proposed and waits for Florin's review ([list](../decisions/README.md#for-florins-review)).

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

- No model on our server (rule 6): Claude reads, on the firm's plan; our code checks, adds up and writes.
- Drafts only (rule 5). Business process and the bottleneck: [process](design/process.md).

## 2. Containers

```mermaid
flowchart TB
    subgraph firm["firm's side"]
        store[("private store, outside git:<br/>real packs, sent prices<br/>(not set up: P22)")]
        jf[("job folder:<br/>tender files +<br/>Claude's small JSON files")]
        claude["Claude, firm's plan:<br/>reads by versioned prompts"]
    end
    subgraph repo["this repo: plain code, no model"]
        pr[("prompts/*.v1.md,<br/>schemas/*.v1.json")]
        rd["readers and checks:<br/>bill_xlsx, bill, schedule, takeoff"]
        eng["engine + xlsx writer"]
        pack["pack: one command"]
        ev[("evals/: mock jobs, mock rates,<br/>mappings, scopes, recordings")]
        har["harness + runner:<br/>schema, score, sheet, run"]
        intake["intake: IDs, hashes, split"]
    end
    trial["trial server, AWS, mock only:<br/>ERPNext, OCE, Bidwright"]
    pr --> claude --> jf --> pack --> rd --> eng
    store --> intake --> ev --> har
    eng --> har
    trial -. "d2: recorded read-back" .-> ev
```

- Job intake: [intake](design/intake.md). Trial server: [trial](design/trial.md). Real-data server: [realdata-server](design/realdata-server.md). Runner: [evals](design/evals.md#runner).

## 3. Layers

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

## 4. End to end, per case (direction 3)

```mermaid
flowchart LR
    a["A: drawings only"] --> tko["builders-takeoff<br/>draft take-off"]
    b["B: bill .xlsx<br/>(PDF: typed)"]
    c["C: schedule of works<br/>(typed as clauses)"]
    subgraph cl["Claude, firm's plan: versioned prompts"]
        pa["map_takeoff.v1<br/>-> mapping.json"]
        pb["read_bill_layout.v2 -> layout.json<br/>map_bill.v1 -> mapping.json"]
        pc["read_schedule.v1<br/>-> scope.json"]
    end
    subgraph code["plain code: pack.py, no model"]
        ra["takeoff.py"]
        rb["bill_xlsx.py + bill.py"]
        rc["schedule.py"]
        eng["engine.py: build-ups<br/>-> estimate.json"]
    end
    tko --> pa --> ra
    b --> pb --> rb
    c --> pc --> rc
    pa -. "fills to measure" .-> rc
    ra & rb & rc --> eng --> out[("draft pack: estimate.xlsx + .json,<br/>priced-bill.xlsx (B), questions.txt,<br/>quote.txt, all DRAFT")]
    out --> est(["estimator checks,<br/>changes, sends himself"])
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class est human
```

- Claude reads and writes small files; plain code checks each one (a problem: nothing is priced), prices and
  writes. Items it cannot price are questions, never guesses. How-to for the estimator: [draft pack](design/draft-pack.md).

## 5. Options and the eval loop

```mermaid
flowchart LR
    jobs[("jobs: mock.vN now;<br/>real jobs.vN later,<br/>tuning | held-out")]
    subgraph opt["three directions"]
        d1["d1 commercial tool,<br/>by hand (W2.9, not run)"]
        d2["d2 ERPNext + Claude agent,<br/>read back by plain code"]
        d3["d3 our own:<br/>Claude + engine"]
    end
    jobs --> d1 & d2 & d3 --> ej[("estimate.json")]
    ej --> chk["schema checks"] --> sc["score vs<br/>sent price"] --> sh[("score sheet, % only")]
    sh --> pick(["pick by score:<br/>Florin + firm"])
    sh -. "change a prompt or rule:<br/>keep it if no worse" .-> d3
```

- Set up on tuning jobs, freeze, run once on held-out jobs ([ADR 0003](../decisions/0003-evaluation-first.md),
  [0005](../decisions/0005-tuning-and-held-out-split.md)). Candidates: [options](design/options.md). Scores:
  [evals](design/evals.md). Today's scoreboard is mock only (P16): [status](../requirements/status.md#scoreboard).
- Evidence per direction and case, and a provisional lean (mock only, not a decision):
  [options](design/options.md#provisional-lean-mock-data-only--not-a-decision).

## Status by layer

Built = code and tests in git. Mock-tested = run on made-up data only. Real = waits for the first real job (Q7).

| Layer | Code | State |
|---|---|---|
| Research, how-to notes | `research/`, `knowledge/` | done for now |
| ERP and estimating trials | `trial/` | done (W1.1-W1.13); server still up (P9) |
| Repo tools, hooks, CI | `tools/`, `.claude/settings.json`, `.github/workflows/ci.yml` | built (W2.1, W2.16) |
| Eval harness: checks, scorer, % sheet | `schema.py`, `score.py`, `sheet.py`, `evals.py`, `schemas/` | built, mock-tested (W2.3); real: waits |
| Mock eval jobs J-002 to J-009 | `evals/mock.v1.json`, `mock.v2.json`, `mock.v3.json` | 8 made-up jobs: 3 case B blind, 2 case C blind (W2.4, W2.10, W2.13) |
| Eval runner | `run.py` | built, mock-tested: 11 scored, 5 not run (W2.12, W2.13) |
| Build-up engine, xlsx, quote | `engine.py`, `xlsx.py` | built, mock-tested (W2.6, W2.16) |
| Case B: mapping, priced bill | `bill.py`, `prompts/map_bill.v1.md` | built, blind mock test 23 of 23 (W2.7, W2.10) |
| Case B: bill workbook in and out | `bill_xlsx.py`, `prompts/read_bill_layout.v2.md` | built on made-up workbooks; no real bill seen (W2.17; prelims, overheads and profit placed by the layout, W2.20) |
| Case C: schedule to scope | `schedule.py`, `prompts/read_schedule.v1.md` | built, blind mock test 20 of 20 (W2.13) |
| Source documents to JSON (B and C) | `transcribe.py`, `prompts/transcribe_schedule.v1.md`, `prompts/transcribe_bill.v1.md`, `schemas/schedule.v2.json`, `schemas/request.v2.json` | built; blind on one made-up schedule PDF, 15 of 15 clauses (W2.24, P84, P85) |
| Take-off bridge (case A, case C to measure) | `takeoff.py`, `prompts/map_takeoff.v1.md` | built on made-up take-offs, not blind (W2.14, P56) |
| Draft pack: one command | `pack.py` | built, mock-tested; no estimator has used it (W2.15, P61) |
| Job intake | `intake.py`, `schemas/jobs.v1.json` | built on made-up packs; waits for a real job and the store (W2.11; W2.5, Q7, Q15, P22) |
| Direction 2: ERPNext read-back | `erpnext_read.py`, `trial/erpnext_direction2.py`, `trial/erpnext_tool.py` | run live on 3 mock jobs (W2.8) and 5 blind mock jobs, 43 of 43 as the keys (W2.22, P76) |
| Direction 1: commercial tools | none (by hand) | not started: one trial window on held-out jobs (W2.9) |
| Won bid to job budget | none | later |

Code paths without a folder are in `src/builders_estimate/`.

## Design docs

| Doc | One line |
|---|---|
| [process](design/process.md) | Business process: price request to job budget; where each direction plugs in |
| [inputs-outputs](design/inputs-outputs.md) | Cases A, B, C in; `request.json`; `estimate.json` and files out |
| [data-model](design/data-model.md) | Entities and the fields of the v1 files |
| [constraints](design/constraints.md) | Rules that shape the design |
| [options](design/options.md) | The three directions and their candidates |
| [evals](design/evals.md) | Datasets, phases, scores, harness, mock jobs, runner, scoreboard |
| [intake](design/intake.md) | Real jobs into the evals: private store, made-up IDs, hashes, split |
| [engine](design/engine.md) | Build-up engine, draft xlsx and quote |
| [priced-bill](design/priced-bill.md) | Case B: Claude maps the bill, plain code checks and prices; blind test |
| [bill-workbook](design/bill-workbook.md) | Case B: a layout file in, their own workbook with our rates out |
| [schedule](design/schedule.md) | Case C: schedule of works to a scope file, checks, pricing; blind test |
| [takeoff-bridge](design/takeoff-bridge.md) | A builders-takeoff draft into case A items or case C "to measure" items |
| [draft-pack](design/draft-pack.md) | A job folder in, the estimator's draft pack out; estimator how-to |
| [first-real-job](design/first-real-job.md) | Runbook: the first real past job from the firm's pack to a % score, every command |
| [direction2](design/direction2.md) | ERPNext agent prices; plain code reads the quotation back |
| [trial](design/trial.md) | ERP and estimating tool trials, trial server |
| [realdata-server](design/realdata-server.md) | The real-data AWS server (ADR 0027): plan, price, security, backups |
| [estimating-app](design/estimating-app.md) | Our own Frappe app in ERPNext (ADR 0024): doctypes, mock job |
| [loop](design/loop.md) | Hooks, gates and repo tools |

Which doc covers which code file: the [flow map](flows.md).

## Finding your way

```mermaid
flowchart LR
    code["src/, trial/, tools/, tests/"] --> ix["tools/index.py<br/>(ast, no model)"]
    docs["design docs, ADRs"] --> ix
    ix --> j[("architecture/index.json<br/>--check")]
    j --> w["tools/where.py topic<br/>doc, code lines, tests, ADRs"]
    n["tools/next_id.py<br/>adr · p · w"]
```

- `python3 tools/where.py evals` before reading code. Rebuild the index after a change: `python3 tools/index.py`.

Decisions: [decisions/](../decisions/README.md). Work: [status](../requirements/status.md),
[work plan](../requirements/workplan.md), [parking lot](../requirements/parking-lot.md),
[questions for the firm](../requirements/questions-for-firm.md).
