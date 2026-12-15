# 0007: Test A: a capped Claude key and real drawings on the trial server, pilot first

Status: accepted (15 Dec 2026, Florin, in the test A grilling: key "fine, we use a key", cap "$100", trial server
"don't worry about the weak logins", pilot "one project each ... one of the first firm's")

## Context

Before telling the firm anything about open source, Florin wants real numbers: how well Bidwright and
OpenConstructionERP turn real drawings into quantities ("test A"), scored by one judge against a firm's real quote.
Both tools read drawings with an AI model. Their plain-code measuring needs a person clicking, which would score
the person, not the tool. No model key is on the trial server today (rule 6; the 5 Dec exception covers only
Bidwright's small local embedding model, which reads no drawings).

```mermaid
flowchart LR
    ssm[("Parameter Store<br/>/builders-lab/estimate/anthropic-key<br/>SecureString")] --> bw["Bidwright<br/>native Claude calls"]
    ssm --> oce["OpenConstructionERP<br/>native Claude calls"]
    bw -->|"ANTHROPIC_BASE_URL"| meter["meter on the server<br/>logs tokens and cost,<br/>stops at about £80"]
    meter --> api["Claude API<br/>workspace trial-testA"]
    oce -->|"address fixed in its code"| api
    api --- cap["Console: organisation limit $100"]
```

## Decision

1. **Key.** One Claude API key in its own Console workspace (`trial-testA`), stored only in Parameter Store
   (`/builders-lab/estimate/anthropic-key`, SecureString). Trial only: deleted in the Console at teardown. Model:
   the current Sonnet. This is a second trial-only exception to rule 6, wider than the 5 Dec one; it ends at
   teardown.
2. **Cost.** Hard stop: the Console organisation limit, $100 a month. Bidwright goes through our own meter
   (it honours `ANTHROPIC_BASE_URL`), stopping at about £80 and read after every run. OpenConstructionERP has the
   Anthropic address fixed in its code (`backend/app/modules/ai/ai_client.py`); routing it through its OpenAI-style
   "vLLM" option would change how it behaves, so it calls Claude directly and its cost is read from the
   workspace spend, with one tool running at a time. If one run costs more than about £10, stop and ask Florin.
3. **Data.** Real drawings go into the two tools on the current trial server, logins as they are (P31). First
   firm's drawings are covered by ADR 0043 in builders-takeoff (consent for evals); the second firm's by its
   ADR 0051. Nothing from either firm goes into git: job ids and counts only.
4. **Pilot first.** One job, F-012 (first firm, mid-size, the most complete pack), one run per tool. Scored with
   builders-takeoff's judge as it is today, against F-012's existing answer key. Our own take-off's older F-012
   score is shown beside it, marked "older version, not a fair comparison yet" (the take-off manager says ours is
   not ready for a 3-tool comparison, 15 Dec). The full run (the second firm's jobs 2 and 3, F-007, F-008) waits for Florin
   after the pilot.
5. **Eval rules for the full run**, written before any run: one answer key and one judge for all tools; same
   files and drawing revision; found and quantity right (within an agreed tolerance) as counts; a wrong-job
   control; two runs per tool per job; no tuning on scored jobs; a few jobs show the method, not a verdict.

## Options considered

- Bedrock through a translator (LiteLLM): no new key and one AWS bill, but half a day of set-up and an OpenAI-style
  translation for OpenConstructionERP. Florin chose the key.
- A separate locked server for real drawings: safer, a few pounds a day more. Florin chose the current server.
- Plain-code measuring only, no model: scores the person clicking, not the tool. Rejected.

## Consequences

- The trial server now holds a model key and real drawings, so it must be torn down (or the key deleted and the
  drawings removed) when test A ends. P9 and P31 track this.
- `architecture/design/trial.md` no longer says "no secrets on the server" for these two tools.
