# System map: take-off, golden set, estimate (proposal, 13 Dec 2026)

Status: proposal; reviewed ([review](system-map-review.md)): not ready for an ADR until D1-D3 are decided. Decisions to follow as ADRs (0006: three parts, yardstick split; contract format).

## 1. Who owns what

```mermaid
flowchart LR
    subgraph TK["builders-takeoff"]
        R["readers<br/>PDF · DWG · RVT/IFC"] --> M["one job model"] --> TO["take-off lines"]
        TJ{{"take-off judge"}}
    end
    subgraph GS["golden set (shared, S3 jobs/)"]
        IN[("input/<br/>pack as received")]
        XT[("expected take-off")]
        XE[("expected estimate")]
    end
    subgraph ES["builders_estimate"]
        P["pricing<br/>rates · labour · prelims · OH&P"] --> EO["estimate lines"]
        EJ{{"estimate judge"}}
    end
    IN --> R
    TO --> TJ
    XT --> TJ
    XT --> P
    EO --> EJ
    XE --> EJ
    TO -.->|"end-to-end, later"| P
```

## 2. Three parts, never mixed

```mermaid
flowchart TB
    subgraph RT["RUNTIME (takeoff, estimate)"]
        direction LR
        rr["read + merge sources"] --> mm["measure"] --> pp["price"]
    end
    subgraph GB["GOLDEN BUILDER (offline, once per job)"]
        direction LR
        h["harvest"] --> a["audit"] --> s["sweet spot"] --> k["answer key"]
    end
    subgraph JD["JUDGES (no readers, no drawings)"]
        direction LR
        o["tool output"] --> c{{"compare"}}
        kk["answer key"] --> c
    end
    GB -->|"answer key"| JD
    RT -->|"output"| JD
```

## 3. Golden builder data flow (per job)

```mermaid
flowchart LR
    z[("incoming/<br/>zip")] -->|expand| i[("input/<br/>files")]
    i --> inv["inventory<br/>by kind"]
    i --> rev["revision<br/>timeline"]
    q[("quote/<br/>firm xlsx")] --> ql["quote lines<br/>+ versions"]
    rev --> ss{"sweet spot"}
    ql --> ss
    ss --> cls["class a/b/c/d<br/>per line"]
    cls -->|"a only"| xt[("expected<br/>take-off")]
    cls -->|"a only"| xe[("expected<br/>estimate")]
    au["audit"] -.->|corrections| cls
    xt & xe --> s3[("S3 review/")]
```

## 4. The contract: one line

```mermaid
classDiagram
    class Job {
        id
        drawing_state  "sweet spot date"
        sources        "input/ keys"
    }
    class TakeoffLine {
        nrm1_element   "top group, section no. only"
        system_type    "IWT_01, CT-01, door type"
        layer          "board, skim, paint"
        location       "storey / room"
        unit           "m2 · m · nr"
        qty
        source         "file · page · revision"
        class          "a b c d"
    }
    class EstimateLine {
        takeoff_ref
        material_rate
        labour_rate
        line_total
        below_line     "yes/no"
    }
    class JobTotals {
        prelims
        ohp
        discount
        total
    }
    Job "1" --> "*" TakeoffLine
    TakeoffLine "1" --> "0..1" EstimateLine
    Job "1" --> "1" JobTotals
```

## 5. Reuse between frameworks

```mermaid
flowchart LR
    subgraph OSS["open source"]
        pm["PyMuPDF"]
        ld["LibreDWG"]
        rv["rvt-rs"]
        io["IfcOpenShell"]
    end
    subgraph TKL["builders-takeoff (pinned, read-only here)"]
        vec["extract.vectors"]
        pt["evals.pdftext"]
        mt["evals.match"]
    end
    subgraph USE["used by"]
        run["takeoff runtime"]
        gb["golden builder"]
        ej["estimate judge"]
    end
    pm --> vec --> run
    ld --> run
    rv --> io --> run
    pt --> gb
    vec -.->|evidence| gb
    rv -.->|evidence| gb
    mt --> ej
```

## 6. Sweet spot

```mermaid
flowchart LR
    d1["issue 1"] --> d2["issue 2"] --> d3["issue 3"] --> d4["issue 4"]
    q1(["quote v1"]) -.fits best.-> d2
    q2(["quote v2"]) -.fits best.-> d3
    d4 -.->|"later items<br/>class b: not scored"| x(( ))
```

## 7. Job count

```mermaid
pie title Golden jobs wanted (20)
    "work set" : 12
    "holdout" : 8
```

Now: 4 jobs (risk of overfitting). Minimum: 12 (8 work, 4 holdout).
