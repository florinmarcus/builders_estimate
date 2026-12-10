# 0027: Real data runs on its own small AWS server

Status: Accepted (Florin, in chat, 10 Dec 2026: "yes to all"; settles where W2.38 runs)

```mermaid
flowchart LR
    T[Trial server<br/>mock data only] -.->|never real data| X[ ]
    R[New small AWS server<br/>eu-west-2, real rates and jobs] --> B[Backups: private S3 bucket,<br/>encrypted]
    E[Estimator and Claude<br/>on their machine] -->|HTTPS, own logins| R
    P[Parameter Store] -->|admin password, keys| R
```

## Context

- The ADR 0024 app is built and tested on mock data (W2.34 to W2.37). W2.38 needs one past job end to end with real
  rates.
- The shared trial server holds mock data only and runs other apps (OCE, Bidwright). It must not hold real data.

## Decision

- **A new small AWS server, only for real data.** ERPNext v16 and our app, nothing else. London region (eu-west-2).
- HTTPS only. Admin password and API keys in Parameter Store, never in git, chat or logs.
- Backups to the private jobs bucket, encrypted. No real data in git.
- Its set-up script is in the repo (plain code, no model on it, rule 6). The data is not.
- Size and monthly cost: a guess until the worker prices it; the worker states the price with its source before
  launch.

## Consequences

- One more server to patch and pay for. Teardown script required, like the trial server.
- Who may log in (Florin, an estimator) is set per user; extra network limits are the worker's proposal.
- Work: W2.38, after W2.39 and W2.40.
