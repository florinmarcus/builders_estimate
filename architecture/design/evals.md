# Evals

How we pick the best of the three directions: each one prices the firm's past jobs, and we compare its draft with
what the firm's own estimators sent. Same jobs, same scores, for all. Planned, no code yet
([ADR 0003](../../decisions/0003-evaluation-first.md)).

```mermaid
flowchart LR
    subgraph priv["outside git (real jobs)"]
        jobs[("past jobs:<br/>tender pack + what was sent")]
        res[("runs: estimate.json,<br/>prices in £")]
    end
    subgraph git["in git"]
        man[("evals/jobs.vN.json<br/>made-up IDs, case, split,<br/>sha256 per file")]
        mock[("evals/mock.vN.json<br/>mock jobs in full")]
        sheet[("score sheet<br/>% only, no £")]
    end
    jobs --> split["split by date at intake:<br/>tuning | held-out"]
    split --> man
    man --> set["phase 1: set-up<br/>on tuning jobs"]
    set --> frz["freeze option vN"]
    frz --> ev["phase 2: eval<br/>held-out, once"]
    mock --> ev
    ev --> res --> sc["score vs<br/>sent price"] --> sheet
```

## Datasets

| Set | What | Where |
|---|---|---|
| Mock | made-up jobs, one per case A, B, C at least; full packs and a made-up "sent" estimate | `evals/mock.vN.json` in git |
| Tuning | real past jobs we may look at, learn from and set up on | outside git; IDs and hashes in the manifest |
| Held-out | real past jobs never used for set-up; scored once per frozen option | outside git; IDs and hashes in the manifest |

- **Files are versioned, never edited**: `evals/<name>.vN.json`. A change is a new version. Hashes in
  `evals/MANIFEST.json` (convention from planning-harvest; the folder is set up by W2.1).
- **Real jobs never go in git** (rules 1-2): no packs, no prices, no firm or client names. The manifest holds a
  made-up job ID, the case, the split, the return month, and a sha256 per file, so a run can prove which files it
  read. Real files live in a private store (where: P22, Q15).
- **Split at intake, by date** ([ADR 0005](../../decisions/0005-tuning-and-held-out-split.md)): per case, the
  newest third of jobs is held out (at least one once a case has 2 jobs); the rest is tuning. Whole jobs only.
  A single job is tuning only: no held-out score.
- **Burnt held-out**: if we change an option after looking at a held-out result, that held-out set is burnt. It
  moves to tuning in a new manifest version; new jobs make the next held-out set.
- **Rate date**: a past job was priced with the rates of its day. We price it with the firm's rates as at its return
  date if they have them; else today's, and the drift is noted on the sheet (P25).

## Two phases per option

| Phase | Jobs | What we may do | Counted |
|---|---|---|---|
| 1 Set-up | tuning | load the firm's systems, rates and labour outputs; map their bill wording to systems; write prompts and rules; look at every error | set-up hours, licence cost |
| 2 Eval | held-out | run the frozen option once per job; no changes; no looking at a job before it runs | all scores below |

## Scores per job

| Score | How | Why |
|---|---|---|
| Price delta | (our net total - sent net total) / sent, before VAT; also the absolute value | the headline: would the price have been close? |
| Missed lines | firm's lines with no match in ours: count and share of the sent value | a missed partition costs more than a wrong rate |
| Extra lines | our lines with no match in theirs: count and value | double counting, wrong scope |
| Rate delta | on matched lines: median of absolute % difference in unit rate | separates "wrong rate" from "wrong quantity" |
| Quantity delta | on matched lines, cases A and C only (B has given quantities) | take-off quality |
| Estimator time saved | firm's usual hours for the job (Q11) minus hours to check and fix our draft, timed | the real goal: more tenders priced |
| Run cost | Claude use and licence per job | |

- **Line matching**: case B by bill item number (plain code). Cases A and C: Claude proposes matches by system and
  location; a person confirms; the matching table is saved with the run (P20).
- **The sent price is the reference, not the truth** ([ADR 0004](../../decisions/0004-sent-price-is-the-baseline.md)):
  it is what the firm's estimator decided. Won or lost is recorded, not scored. Two of the firm's estimators would
  also differ; Q19 asks how much, to know what "close" means.

## Commercial tools, scored by hand

```mermaid
flowchart LR
    pack["held-out pack"] --> op["a person runs the tool<br/>(set up on tuning jobs)"]
    op --> ex["export: CSV, xlsx, Quantity Link"]
    ex --> cv["typed or converted<br/>to estimate.json"]
    cv --> sc["same scores"]
    op -.-> t["timer: set-up and run hours"]
```

- Same jobs, same split, same sheet. Time is logged by hand. Where a tool has no export, lines are typed.
- Trials are short (7 to 30 days, [trials](../../research/trials-and-anthropic-lists.md)): set-up and held-out runs
  must fit in one trial window.

## Few jobs: comparison, not statistics

- With fewer than about 10 held-out jobs we report each job, side by side. No p-values, no "significant".
- A paired sign test needs at least 6 held-out jobs where one option wins every one to reach p < 0.05 (two-sided,
  6 of 6 gives p = 0.031). Below that, say "better on k of n jobs".
- Mixed cases (A, B, C) are never pooled into one number.

## Score sheet

One row per option and job; one summary row per option, held-out jobs only.

| Option vN | Job | Case | Split | Price delta | Missed (n, % value) | Extra (n, % value) | Rate delta | Qty delta | Set-up h | Check h | Time saved h | Run cost |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| (mock) d3 v1 | J-002 | B | mock | +2.1% | 0, 0% | 1, 0.4% | 3.0% | n/a | 0 | 0.5 | n/a | £0.40 |

The row above is made up, to show the shape. The sheet holds % only; £ amounts stay with the runs, outside git.

## Open points

P16, P17, P18, P20, P21, P22, P25. Questions Q11, Q12, Q13, Q15, Q19.

## Decisions

[0003](../../decisions/0003-evaluation-first.md), [0004](../../decisions/0004-sent-price-is-the-baseline.md),
[0005](../../decisions/0005-tuning-and-held-out-split.md).
