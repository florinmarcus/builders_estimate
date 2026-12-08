# Constraints

Rules that shape the design. Each comes from [AGENTS.md](../../AGENTS.md) or an ADR. Code and docs must keep them.

```mermaid
flowchart LR
    real[("real jobs, prices,<br/>names, drawings")] -->|never| git[("public git repo")]
    mock["mock or public data"] --> git
    real --> priv[("private store<br/>outside git")]
    priv --> claude["Claude reads<br/>(firm's plan)"]
    claude --> code["plain code sums<br/>(any server)"]
    code --> draft["draft for the estimator"]
    draft -.->|never by us| mc["main contractor"]
    ssm[("AWS Parameter Store")] -.->|keys| code
```

| Rule | What it means for the design | Source |
|---|---|---|
| Public repo | No firm, client or person names. "An interior fit-out subcontractor" | rule 1, [ADR 0001](../../decisions/0001-public-repo-generic-content.md) |
| Mock data only in git | Mock jobs in full; real jobs as made-up IDs and file hashes only; scores as % only | rule 2, [ADR 0005](../../decisions/0005-tuning-and-held-out-split.md) |
| Never invent facts | Prices and features in `research/` have a source and date; "not confirmed" otherwise; guesses marked | rule 3 |
| NRM is RICS copyright | Cite by section number only. Never copy its text, tables or rules into code or docs. Bill lines are read from the firm's packs, outside git | rule 4 |
| Drafts only | We produce a draft estimate and a draft quote. We never send a price, quote or email | rule 5, [ADR 0009](../../decisions/0009-draft-estimate-as-xlsx-with-a-json-twin.md) |
| No model on our server | Claude reads drawings and bills on the firm's own plan; our code only adds, rounds and checks. Plain code may run anywhere | rule 6 |
| Secrets | Keys and passwords in AWS Parameter Store; never in git, chat or logs | rule 7 |
| Manufacturer data | System facts (spacings, layers) typed by the firm, not copied from data sheets into git | [ADR 0002](../../decisions/0002-first-build-interiors-rate-build-ups.md) |
| AGPL tools | Bidwright and OCE: learn ideas, never copy code | [study](../../research/oss-study-estimating.md) |
| Held-out is held out | No set-up, tuning or reading of a held-out job before its frozen run | [ADR 0005](../../decisions/0005-tuning-and-held-out-split.md) |

## Open points

P21 (whose Claude plan reads real jobs during evals), P22 (where the private store is).
