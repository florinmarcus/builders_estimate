# Options: the three directions

Three ways to give the estimators a draft. We pick by score, not by opinion ([evals](evals.md),
[ADR 0003](../../decisions/0003-evaluation-first.md)). Harness built (W2.3); direction 3 case B built on mock data
(W2.7): [priced bill](priced-bill.md). Direction 2, ERPNext, run live on the three mock jobs and scored (W2.8):
[direction 2](direction2.md).

```mermaid
flowchart TB
    subgraph d1["1 Commercial tool"]
        bb["Bluebeam Revu Max<br/>take-off, MCP to Claude"]
        est1["one of: Quofix, Nexley,<br/>Chalkstring"]
    end
    subgraph d2["2 Open source, customised"]
        erp["ERPNext v16 + Claude agent<br/>(MCP or REST)"]
        bw["Bidwright<br/>US-centric, adapt"]
        oce["OpenConstructionERP<br/>UK-aware, heavy"]
    end
    subgraph d3["3 Our own"]
        own["Claude reads the pack;<br/>plain-code engine prices"]
    end
    d1 & d2 & d3 --> plug["adapter: output to estimate.json"] --> h["eval harness"]
```

## Candidates

| Direction | Candidate | Set-up it needs | Into the harness by | Evidence so far |
|---|---|---|---|---|
| 1 | Bluebeam Revu (Max) | take-off templates per system; 14-day free trial, work email | Quantity Link to Excel, then a converter; by hand | [trials](../../research/trials-and-anthropic-lists.md): Max has an MCP server for Claude Desktop, confirmed by Bluebeam's page, not Anthropic's (4 Dec 2026) |
| 1 | Quofix | drylining systems, the firm's rates | CSV export, then a converter | [landscape](../../research/interiors-tools-landscape.md): turns walls into board, stud, track; £49.99/mo (vendor, 4 Dec 2026) |
| 1 | Nexley | 20-minute set-up call; the firm's outputs per m2 | xlsx BoQ export | 7 days free, £799/mo (vendor, 4 Dec 2026); AI model not named |
| 1 | Chalkstring | a sample of the firm's rates before the trial | export not confirmed: may be typed | 30 days free, UK specialist contractors only (vendor, 4 Dec 2026) |
| 1 | Causeway, Access, Togal | demo only, no hands-on found | not planned | [trials](../../research/trials-and-anthropic-lists.md) |
| 2 | ERPNext v16 + Claude agent | Items, BOMs (build-ups), price lists from the tuning jobs; custom fields for waste and bill refs | agent writes a Quotation; script reads it back by API | W1.8: a learning agent built a full mock job by API, same total as the plain-sums model ([knowledge](../../knowledge/erpnext/README.md)); 24 gaps, e.g. no bill structure (G01), no waste or pack rounding (G02, G03) ([gaps](../../knowledge/erpnext/gaps.yaml)); W2.8: the agent priced J-002, J-003, J-004 as the estimator, draft quotations read back by plain code: price delta +0.05%, -0.75%, -5.15%, all lines matched; BOM rows rounded to the penny move 4 of 9 rates by 1-3p ([direction 2](direction2.md), [ADR 0013](../../decisions/0013-direction-2-erpnext-quotation-read-back.md)) |
| 2 | Bidwright | UK units, GBP, VAT; the firm's assemblies and labour units | its API, read back | W1.5, W1.12: good ideas (assemblies, labour units, line ledger, pack check); USD, no VAT or CIS; AGPL ([study](../../research/oss-study-estimating.md), [guide](../../knowledge/bidwright/guide.md)) |
| 2 | OpenConstructionERP | the firm's own prices (its UK rates come from a foreign base, licence "pending") | its API, read back | W1.5, W1.11: Decimal engines, waste, cutting optimisers, UK pack; very large; AGPL ([study](../../research/oss-study-estimating.md), [guide](../../knowledge/oce/guide.md)) |
| 3 | Our own | the firm's systems and rates as files; bill wording to systems | writes estimate.json itself | trial model `trial/estimate_model.py` (mock J-002); [ADR 0008](../../decisions/0008-rate-build-up-engine-in-our-own-code.md); W2.7 case B on mock J-002: Claude's mapping by prompt v1, price delta 0.0% vs the made-up sent estimate ([priced bill](priced-bill.md), [ADR 0012](../../decisions/0012-case-b-mapping-file-by-a-versioned-prompt.md)) |

## Order of trials

1. **Direction 3 and the harness first**, on mock jobs: they share the internal form, so the harness is tested by
   the first option through it.
2. **Direction 2: ERPNext first** (most evidence, MCP works, budget hand-off shown). Bidwright and OCE only if
   ERPNext's set-up fails on the tuning jobs.
3. **Direction 1 last, in one short trial window**, once there are held-out jobs to run: trials expire in 7 to 30
   days. Bluebeam for case A; one estimating tool, chosen by the firm's trade mix (drylining-heavy: Quofix or Nexley;
   broader: Chalkstring). Prices and trial terms re-checked on the day (they move).

## Fair play

- All options get the same tuning jobs, the same rates, and the same held-out jobs.
- Set-up time is a score, not hidden: a tool that needs 3 weeks of set-up per firm says so on the sheet.
- AGPL code (Bidwright, OCE) runs as a separate app on a trial server; we never copy its code into ours.
- Rule 6 holds for real data: no model runs on our server. The trial server's Bidwright local model is a mock-data
  exception only (P9).

## Open points

P9, P16, P21, P43-P45. Questions Q3, Q8, Q15.
