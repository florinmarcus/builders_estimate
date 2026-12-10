# 0026: App pricing rules and a narrow role for Claude

Status: Accepted (Florin, in chat, 10 Dec 2026: "yes to all"; closes P92, settles P91, P93, P99)

Builds on [ADR 0024](0024-build-our-own-small-estimating-app-inside-erpnext.md) (W2.34 to W2.37).

```mermaid
flowchart LR
    CL[Claude, estimator's machine] -->|own API user,<br/>narrow role| T[read Build-ups and Estimates,<br/>add or change Draft lines]
    T --> V[validate: rates 3 dp,<br/>money half up, GBP]
    V --> Q[draft Quotation,<br/>site on Commercial Rounding]
    CL -.->|refused| X[delete, call_method,<br/>approve, other doctypes]
```

## Decision

- **Rates at 3 decimals** in the app and in `engine.py`. Amounts and totals to the penny (P91). W2.31 showed 2 decimals
  drift on a real job.
- **Half pennies round half up** everywhere. A site that runs the app is set to Commercial Rounding, so the draft
  Quotation matches the Estimate to the penny (P93).
- **Provisional sums** go in at the estimator's amount. No overheads or profit on top, and not in the overheads base.
  Every Estimate is in GBP (P92, as built in W2.35).
- **Claude gets its own narrow role.** Its API user can read Build-ups, Rate Library Items and Estimates, and add or
  change Draft lines. It cannot delete, approve, run `call_method` or touch other doctypes. It never uses the
  estimator's full desk rights (P99).

## Consequences

- `engine.py` and the shared cases change to 3-decimal rates; mock totals move by pennies.
- The narrow role must be enforced on the server (role permissions, and the MCP tools it may call), not only in our
  client.
- Work: W2.39 (rates and rounding), W2.40 (Claude's role).
