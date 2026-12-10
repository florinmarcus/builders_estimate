# 0025: Closed licence: all rights reserved

Status: Accepted (Florin, in chat, 10 Dec 2026; closes P90)

```mermaid
flowchart LR
    R[Public repo:<br/>anyone can read] --> L{Licence}
    L -->|this ADR| C[None granted:<br/>all rights reserved]
    M[MIT code we reuse] -->|keep its notice| C
    A[AGPL or no-licence code] -->|ideas only, never copied| C
```

## Context

- The repo is public but had no licence file. The ADR 0024 app (`erpnext_app/`) said "UNLICENSED: not chosen yet".
- Before anyone installs the app outside a test site, its licence must be set (P90).

## Decision

- **Closed.** No licence is granted to anyone. All rights reserved. A `LICENSE` file at the root says so.
- The app's `hooks.py` and `pyproject.toml` say "Proprietary".
- Public means people can read the code. It does not let them use, copy or change it.
- MIT code we reuse keeps its notice (ADR 0024). AGPL code and code with no licence: ideas only, never copied.

## Consequences

- Nobody outside may install or fork the app without Florin's written permission.
- If the firm or a partner later needs rights, that is a new ADR.
- Keeping the repo public stays Florin's call; this ADR does not change it.
