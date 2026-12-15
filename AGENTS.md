# builders_estimate

Estimating and bidding for UK building firms: from drawings and a tender pack to a priced estimate, a quote, and a
won bid handed over to the job budget. First target: an interior fit-out specialist subcontractor. Builds on the
draft take-off work in the sibling repo builders-takeoff. Status: research and trials. Public repo.

## Read first

[Architecture](architecture/ARCHITECTURE.md) (layers, flow map), then [status](requirements/status.md) and the
[work plan](requirements/workplan.md) item you were given. **Before reading code, run
`python3 tools/where.py <topic>`**: it names the flow doc, doc sections, code, tests and ADRs for a topic.
Next free number: `python3 tools/next_id.py adr|p|w [N]`.

| To... | Read |
|---|---|
| Understand the system | [architecture](architecture/ARCHITECTURE.md), [flow map](architecture/flows.md) |
| Run or read the ERP trial | [trial design](architecture/design/trial.md), `trial/` |
| Work on a real past job | `private/jobs/JOB/context.md` and `sources.md` (synced from S3 by hooks; [job context](architecture/design/job-context.md)) |
| See research | `research/` |
| Make a decision | `decisions/` (add an ADR; check the next free number) |
| Change a hook or check | [loop](architecture/design/loop.md), `tools/gates.py` |

## Rules

1. **Public repo.** No real firm, client or person names. No prospect details, prices from a customer, drawings or
   tender documents. Those stay outside git. Write "an interior fit-out subcontractor", not a name.
2. **Mock data only** in git. Test inputs are made up or public, referenced by source.
3. **Never invent facts.** Every price and feature claim in `research/` has a source and the date seen. If not
   confirmed, say "not confirmed". Guesses are marked as guesses.
4. **NRM is RICS copyright.** Never in git. Cite by section number only.
5. **Drafts only.** An estimate or quote is a draft for an estimator to check. Never send a price, quote or email.
6. **No model on our server.** Plain code only on any server. Claude does the reading, on the firm's own plan.
7. **Secrets never in git, chat or logs.** Keys live in AWS Parameter Store.
8. **Plain English.** Short sentences, common words. Diagrams first (Mermaid), few words.
   **Replies to Florin: caveman style** (his ask, 4 Dec 2026, every session). Tiny words. No filler, no politeness.
   Facts, numbers, asks first. Code, commits and docs stay plain English. Never drop a fact, risk or ask to be short.
9. **Small steps.** The manager plans, briefs and reviews; workers do one work item and report back, or say
   `BLOCKED: <reason>`. Before a new decision, say what and why in a few lines and wait for Florin's yes.

## How to do a work item

1. Diagram and doc first: if behaviour changes, change the flow's diagram.  2. Code.  3. Tests.
4. Checks: `uv run pytest -q` and `python3 tools/index.py --check`.
5. Commit message starts with the item ID (`W1.2: ...`, or `P7:`, `ADR 0003:`).

Hooks enforce 4 and 5 ([loop](architecture/design/loop.md)).

## Definition of done

1. Tests pass (`uv run pytest -q`) and `python3 tools/index.py --check` passes (every code file is in the flow map; every
   `path:function` a doc names exists).
2. Diagrams and docs updated in the same commit. A doc's "Where in the code" names real functions.
3. Shortcuts go into the parking lot with a new, unique ID. When an item is done, remove its row. IDs never reused.
4. A decision made or changed: a new ADR. Never rewrite an accepted one.

## Branches

Work on a branch. Fetch and merge the remote branch before every push. Only Florin merges into `main`.

## Commands

```
uv sync --group dev                   # once per session: deps, and builders-takeoff's house API at its tag (ADR 0006)
uv run pytest -q                      # tests
python3 tools/index.py [--check]      # rebuild / check architecture/index.json (doc <-> code links)
python3 tools/where.py <topic>        # where a topic lives
python3 tools/next_id.py adr|p|w [N]  # next free number
python3 tools/gates.py install        # git commit-msg and pre-push hooks for clones outside Claude Code
```
