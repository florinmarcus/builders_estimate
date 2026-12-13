# Architecture

Early days: research and a trial of two open-source ERPs. Little code yet. This page grows with the product.

## Context (planned)

```mermaid
flowchart LR
    est["estimator<br/>(firm)"] --> claude["Claude app<br/>(firm's own plan)"]
    claude -->|drawings, spec, BoQ| tko["draft take-off<br/>(builders-takeoff)"]
    tko -->|quantities m, m2, nr| price["pricing: rate build-ups,<br/>supplier quotes, prelims, OH&P<br/>(this repo, planned)"]
    price --> quote["draft estimate + quote<br/>(for the estimator to check)"]
    quote -->|won bid| erp[("firm's ERP / accounts:<br/>job budget, variations,<br/>applications, CIS, VAT")]
```

- Which ERP sits on the right is open: the trial (W1.1) runs ERPNext and Odoo Community.
- No model on our server (rule 6). Claude does the reading on the firm's plan.

## Layers

| Layer | Where | State |
|---|---|---|
| Research | `research/` | started |
| ERP trial scripts | `trial/` | W1.1, in progress |
| Repo tools and hooks | `tools/`, `.claude/settings.json` | done |
| Job context sync (real jobs, S3) | `tools/jobsync.py`, `private/jobs/` (git-ignored) | W1.14, done |
| builders-takeoff, read-only, pinned | `tools/takeoff_lib.py`, `.deps/` (git-ignored) | W1.15, done |
| House client (port to builders-takeoff's house) | `tools/house.py` ([house client](design/house-client.md)) | W1.19, in progress |
| Draft writer (house to draft.v0, no prices yet) | `estimate/draft.py` ([draft writer](design/draft-writer.md)) | W1.20, in progress |
| Answer key (golden set) format, write-once | `golden/key.py`, S3 `golden/` | W1.18, in progress |
| Pricing engine | not built | planned |

## Flow documents

The [flow map](flows.md) lists which doc covers which code. `tools/index.py --check` fails when a code file has no
doc, or a doc names a `path:function` that does not exist.

- [loop](design/loop.md): hooks and checks
- [trial](design/trial.md): the ERP trial (written by W1.1)
- [job context](design/job-context.md): real jobs in S3, synced per session (W1.14)
- [takeoff library](design/takeoff-lib.md): builders-takeoff parts reused read-only, pinned (W1.15)
- [draft writer](design/draft-writer.md): house to draft estimate, rules mirrored from builders-takeoff (W1.20)
- [system map](design/system-map.md): take-off, golden set, estimate: ownership, data flow, contract (proposal, P16)
