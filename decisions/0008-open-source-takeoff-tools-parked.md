# 0008: Open-source take-off tools parked, low relevance for now (Bidwright, OpenConstructionERP, ERPNext)

Status: proposed (17 Dec 2026, after test A; reworded the same day: Florin, "We don't know if we rule out, but
they are low relevance right now")

## Context

Test A ([ADR 0007](0007-test-a-model-key-on-trial-server.md)) ran Bidwright and OpenConstructionERP on real
drawings from two firms (F-007, F-008, F-012, jobs 2 and 3) and scored them with builders-takeoff's judges, with
wrong-house controls. Results and conclusions: `architecture/design/trial.md`, "Test A results".

```mermaid
flowchart LR
    bw["Bidwright<br/>Claude agent"] -->|"near the wrong-house floor;<br/>within 25 % halves run to run"| out(["parked:<br/>low relevance now"])
    oce["OpenConstructionERP"] -->|"0 within 25 %<br/>on every job"| out
    erp["ERPNext"] -->|"no take-off"| out
    ours["our take-off"] -->|"not proven yet"| proof["proof run (P38)"]
```

## Decision

The open-source tools are **parked, not ruled out**: low relevance right now. We stop spending on them now. The
results stand as recorded in `architecture/design/trial.md`. What we saw:

1. **Bidwright.** With UK units and item types it beats its own first run, but stays at or near the score of a
   wrong house's take-off (F-012 run 2: 18 vs 14 old judge, 10 vs 13 plain; job 2: 3 then 0 of 53). Same drawings
   give very different results: the agent picks a different unit per line each run (unit mismatch 18 to 41 on
   F-012). Fixing it means writing our own take-off inside its shell; its value is screens and estimate workflow.
2. **OpenConstructionERP.** No usable quantities from PDF drawings: 0 within 25 % on every job and run.
3. **ERPNext.** No take-off.
4. Our own take-off is **not** proven better (one job, older version, one run). The proof run is P38: 2 runs
   each on F-007, F-008, F-012, job 2 and job 3, same judges and controls, run by the take-off manager in
   builders-takeoff.

## When we would look again

- A tool fixes unit choice so that two runs on the same drawings agree, and it clears the wrong-house floor.
- Or our take-off fails the proof run (P38): then Bidwright's shell with tighter instructions is the first fallback.

## Consequences

- Test A spend stops: Bidwright $132.43 on our meter; OpenConstructionERP about $7 estimated, not confirmed.
- The trial server, its key and the real drawings should go at teardown (P9, P31, P36, P37).
- Bidwright's screens and estimate workflow can still be judged on their own, apart from measuring.
