# System map v2: house model as the contract, take-off and estimate as views (proposal, 13 Dec 2026)

Status: proposal v2, after [review 1](system-map-review.md); [review 2](system-map-review-2.md) says it cannot be built as drawn (house.v2 blocked). Not an ADR yet: D1-D3 below wait for Florin.

## 1. One model, two views

```mermaid
flowchart LR
    subgraph TK["builders-takeoff (runtime)"]
        R["readers<br/>PDF · DWG · RVT/IFC"] --> H[("house model<br/>house.v2")]
    end
    H -->|"view map: NRM 1"| V1["NRM 1 take-off<br/>(aggregation)"]
    H -->|"view map: fit-out"| V2["fit-out lines<br/>type · layer · storey"]
    subgraph ES["builders_estimate (runtime)"]
        V2 --> P["pricing<br/>rates · labour"] --> E["estimate<br/>+ prelims · OH&P · discount"]
    end
```

## 2. The contract (owned by builders-takeoff, released by tag, pinned here)

```mermaid
flowchart LR
    S["house.v2 schema"] --- VOC["vocabulary<br/>families · {sys} types · edges"]
    VOC --- M1["view map<br/>NRM 1"]
    VOC --- M2["view map<br/>fit-out"]
    T(["tag vX.Y.Z"]) --> S & VOC & M1 & M2
    T -->|pin| ES["builders_estimate"]
```

## 3. House model: what it must carry

```mermaid
classDiagram
    class Job {
        job_id  "B-00x"
        input_view
        schema_version
    }
    class TypeRegister {
        type_key  "sheet · revision · code"
        alias_of
        buildup   "layer · product · thickness · sides"
    }
    class Quantity {
        house_key  "family · type_key · storey/zone · layer"
        unit       "m2 · m · nr"
        qty
        height_basis
        scope      "new · existing · by others · excluded"
        source     "file sha256 · page · revision"
    }
    class Edge {
        kind  "head · bulkhead · shadow gap · trim · access panel"
    }
    class Opening {
        host_type_key
        width_band
    }
    Job "1" --> "*" TypeRegister
    Job "1" --> "*" Quantity
    Quantity <|-- Edge
    Quantity <|-- Opening
```

## 4. Views over the same quantities

```mermaid
classDiagram
    class ViewLine {
        line_id
        view        "nrm1 · fitout"
        house_keys  "1..*"
        combine     "identity · sum · unmapped"
        unit
        qty
    }
    class EstimateLine {
        line_id
        view_line_ids  "1..*"
        money          "Decimal"
        source_cell
    }
    class JobTotals {
        prelims
        ohp
        discount
        provisional_sums
        total
    }
    ViewLine "*" --> "*" EstimateLine
    EstimateLine "*" --> "1" JobTotals
```

## 5. Three parts, never mixed

```mermaid
flowchart TB
    subgraph RT["RUNTIME"]
        direction LR
        iv[("input view only")] --> hh["house"] --> vv["views"] --> pp["price"]
    end
    subgraph GB["GOLDEN BUILDER (offline, code in git)"]
        direction LR
        h["harvest"] --> a["audit"] --> s["sweet spot"] --> k["answer key"]
    end
    subgraph JD["JUDGES (no readers, no drawings)"]
        direction LR
        o["output"] --> c{{"compare by line_id / house_key"}}
        kk["answer key"] --> c
    end
    GB -->|"input view"| RT
    GB -->|"answer key"| JD
    RT --> JD
```

## 6. Storage and access

```mermaid
flowchart LR
    subgraph S3["S3"]
        inp[("jobs/B-00x/input/")]
        nts[("jobs/B-00x/review/<br/>notes, synced")]
        gold[("golden/B-00x/vN/<br/>write-once<br/>key + build.json")]
        ans[("quote/ · overnight*/")]
    end
    sess["work session<br/>(hook sync)"] <--> nts
    sess --> inp
    ev["eval run<br/>(eval role)"] --> inp
    ev -. "no access" .-x gold
    ev -. "no access" .-x ans
    jd["judge<br/>(judge role)"] --> gold
    gb["golden builder"] --> gold
    gb --> ans
```

## 7. Answer key per job

```mermaid
flowchart LR
    q[("quote version<br/>at sweet spot")] --> ln["every quote line"]
    ln --> f1["drawing fit<br/>a · b · c · d"]
    ln --> f2["kind<br/>measured · package · allowance · running"]
    ln --> f3["price position<br/>in total · below line · excluded · by others · rate only"]
    f1 & f2 & f3 --> key[("answer key vN")]
    key --> chk{{"lines add up<br/>to quote total"}}
    bj["build.json<br/>code commit · input sha256 · quote file + tab"] --> key
```

Lines keep the job's own type codes (raw facts). A code-made mapping links them to house.v2 when it lands; the key
never changes with the model. Format and checks: [answer key](golden.md).

## 8. Sweet spot

```mermaid
flowchart LR
    d1["issue 1"] --> d2["issue 2"] --> d3["issue 3"] --> d4["issue 4"]
    q1(["quote v1"]) -. "fits by types + dates<br/>(not by quantities)" .-> d2
    d2 --> iv[("input view:<br/>issues ≤ 2, in scope")]
    d3 & d4 -.-> nb["later items<br/>class b: not scored"]
```

## 9. Scoring

```mermaid
flowchart LR
    hq["house quantities"] --> s1["quantity right<br/>per house_key"]
    v1["NRM 1 view"] --> s2["take-off judge"]
    v2["fit-out view"] --> s3["estimate judge<br/>money right · coverage"]
    s1 --> s2 & s3
    d["class d"] --> n["neutral"]
```

## Decisions waiting (Florin)

| | Question | Recommended |
|---|---|---|
| D1 | Who owns the contract and the golden builder? | contract in builders-takeoff, by tag; golden builder here |
| D2 | How are answers kept from runs? | `golden/` area + eval role that cannot read it |
| D3 | Does consent cover scoring our prices against the firm's? | ask; until then, no rates from golden jobs |

Notes: 4 jobs = development set, not holdout. Target 20 jobs (12 work, 8 holdout); minimum 12.
