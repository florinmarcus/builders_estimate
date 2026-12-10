# Direction 2: ERPNext agent prices the mock jobs (W2.8, W2.22)

The agent (Claude, in a Claude Code session) enters the build-ups and a draft quotation in ERPNext v16 through its
REST API, logged in as the mock estimator. Plain code then reads each quotation back, turns it into
`estimate.json`, checks it and scores it against the mock sent estimate. Same inputs as direction 3: the mock
requests (with their mapping), the mock rate library and prelims ([options](options.md),
[ADR 0013](../../decisions/0013-direction-2-erpnext-quotation-read-back.md)). Mock data only; nothing is sent.
W2.8 used the request's own mapping; the [blind run](#blind-run) (W2.22) lets a fresh reader choose the items.

```mermaid
flowchart LR
    req[("mock request<br/>mock.v1.json<br/>items + mapping")] --> ag
    lib[("rates.mock.v1.json<br/>prelims.mock.v1.json")] --> ag
    ag["agent: Claude<br/>REST as estimator@example.com"] --> it["Items W28-<br/>resources, systems, prelims"]
    it --> bom["draft BOM per system<br/>waste folded into qty"]
    bom --> q["draft Quotation per job<br/>rate = BOM cost x OH&P<br/>'ref: text' in description"]
    q -- "GET /api/resource/Quotation" --> rd["reader: plain code<br/>erpnext_read"]
    rd --> est[("estimate.json<br/>option d2 erpnext v1")]
    est --> chk["schema checks"] --> sc["score vs mock sent"]
```

## Steps

1. **Items.** Each resource of the systems used becomes a non-stock purchase item `W28-<code>`, costed at the mock
   price (`valuation_rate`). Each system and the prelims become a non-stock sales item. Counted resources used in
   fractions use the UOM "Nr (part)"; lump sums use "Unit" (the site has no lump-sum UOM).
2. **BOMs.** One BOM per system, for one unit. BOM Item has no waste field (G02), so qty = qty per unit x (1 +
   waste %). Left as drafts: a draft BOM already costs its rows.
3. **Quotation.** One draft per job, title `W2.8 mock <job> estimate`, customer `W2.8 mock main contractor`.
   One line per mapped request item: item = the system, qty from the request, rate = BOM `total_cost` x (1 + 8%) x
   (1 + 6%) to the penny, typed by the agent (a quote line has no BOM link, G04). The bill ref goes at the start
   of the description, `2/B/1: ...` (no ref field, G01). Prelims are one lump-sum line at cost x the same uplift
   (G06). VAT note in the terms. Never submitted, never emailed (rule 5).
4. **Read back.** `GET /api/resource/Quotation/<name>`. The reader is plain code with no network
   (`src/builders_estimate/erpnext_read.py`); the trial script does the fetching.
5. **Convert.** Each line: ref and text from the description; system = item code without `W28-`; unit from the UOM
   (`UOM_TO_UNIT`); rate and total = ERPNext's `rate` and `amount`. Prelims item lines go to `totals.prelims`.
   Confidence comes from the request mapping (ERPNext has no field for it). Unpriced request items become
   "not priced" assumptions. Any line without a ref or with an unknown UOM, a discount, another currency or a net
   total that is not lines + prelims is a problem, not a guess. `made_by` is "ERPNext Quotation <name> by an ERPNext
   user": the quotation's `owner` (a user's email) is never copied (W2.16). The command refuses an `-o` that is
   one of its inputs (exit 2).
6. **Check and score.** `schema.check_estimate` and `check_estimate_against_request`, then `score.score` with the
   job's matching table.

## Results on the mock jobs (8 Dec 2026, live trial site)

Logged in as `estimator@example.com` (its roles were enough: Item, BOM, Customer, Quotation). Records made:
35 items (`W28-` + 25 resources, 9 systems, prelims), 9 draft BOMs `BOM-W28-EST-<system>-001`, customer
`W2.8 mock main contractor`, draft quotations SAL-QTN-2026-00002 (J-002), -00003 (J-003), -00004 (J-004), all
docstatus 0, status Draft. A re-run creates nothing new. Made-up data on both sides: this tests the plumbing, not an option (P16).

| Job | Case | ERPNext net | Engine net (W2.6; 3-dp rates, W2.39) | Sent net | Price delta | Matched / missed / extra | Rate delta (median) | Qty delta |
|---|---|---|---|---|---|---|---|---|
| J-002 | B | £36,455.24 | £36,438.01 | £36,437.54 | +0.05% | 5 / 0 / 0 | 0.03% | n/a |
| J-003 | A | £20,821.40 | £20,822.08 | £20,979.32 | -0.75% | 5 / 0 / 0 | 0.03% | 0.0% |
| J-004 | C | £9,095.89 | £9,094.61 | £9,589.53 | -5.15% | 5 / 0 / 0 | 0.03% | 0.0% |

All three read back with no problems and pass the schema checks. The scores equal direction 3's to the rounding:
same mapping, same library, same prelims. The small gaps are ERPNext's BOM rounding (below).

## Blind run

W2.22 (8 Dec 2026). A fresh reader prices the five blind mock jobs (J-005 to J-007 bills, J-008 and J-009
schedules) in ERPNext, choosing the ERPNext item and qty itself. Same jobs, keys and library as direction 3's blind
tests ([case B](priced-bill.md#blind-test), [case C](schedule.md#blind-test)); [ADR 0022](../../decisions/0022-direction-2-blind-reader-chooses-items-plain-code-types-rates.md).

```mermaid
flowchart LR
    subgraph reader["blind reader (fresh headless claude -p)"]
        r["short task prompt<br/>+ bill and schedule copies"]
    end
    r -- "items" --> tool["trial/erpnext_tool.py<br/>plain code"]
    tool -- "W28-EST-* items,<br/>sell rate, build-up" --> r
    r -- "quote JOB --lines" --> chk{"check lines:<br/>every item or clause,<br/>units, qty words"}
    chk -- "problems" --> r
    chk -- "ok" --> q["draft Quotation 'W2.22 JOB'<br/>rate = BOM cost x OH&P<br/>not priced: in the terms"]
    q -- "record" --> rec[("recorded/erpnext.mock.v2.json")]
    rec --> run["runner: erpnext_read<br/>score vs sent"]
    rec --> key["choices vs answer keys"]
```

- **Reader**: `claude -p`, model claude-opus-5-5, started in a scratch folder outside the repo. Its prompt (about 40
  lines, kept in the scratch folder) said: you are the firm's estimator; read only the five copies (bills with
  empty mapping, schedules only: no key, no sent); call only `erpnext_tool.py items`, `quote`, `read`; per bill item
  or clause give an item and qty, or a status (unmapped, to measure, excluded, provisional, note) with a note;
  units must agree, never convert a unit or work out a qty; a schedule qty with the clause's own words. It is
  shorter than `map_bill.v1` and `read_schedule.v1`, with their core rules; no confidence (no ERPNext field).
  Tools allowed: Read, Write and Edit in the scratch folder and the three tool commands; Glob, Grep, web and
  subagents off. Its log shows it read only the 5 copies. Two shell calls were refused (a heredoc and a loop); it
  used Write and single commands instead. 28 turns, about 3 minutes.
- **Tool**: lists the 9 system items (W2.8's, with ERPNext's sell rate and BOM rows); checks the lines (every bill
  item once, every clause used, item unit = bill unit, a schedule qty read from its clause by
  `schedule.py`'s check); then makes or replaces the draft and types each rate from the BOM `total_cost` x 1.1448
  (as W2.8). Items not quoted go into the terms, one `Not priced: <ref> (<status>[, <item>][, to <who>]): <text>`
  paragraph each: no zero lines (a 0 line would score as matched). The prelims line comes from
  `prelims.mock.v3.json`.
- **First `quote`**: 3 of 5 passed. J-005 F/05 and J-006 B4.2 were sent as "to measure" in the bill's unit; the
  tool refused (the item is per m and per m2). The reader re-filed both as unmapped with a question; no qty or
  item changed.
- **Read back**: `erpnext_tool.py record` wrote `evals/recorded/erpnext.mock.v2.json`: W2.8's three read-backs
  unchanged (not blind) plus the five W2.22 ones (`"blind"` list). A schedule job is read against a request made
  from the schedule and the quotation (`erpnext_read.schedule_request`). All pass the checks.

Records made (all drafts, docstatus 0, never submitted or emailed): SAL-QTN-2026-00008 (J-005), -00009 (J-006),
-00005 (J-007), -00006 (J-008), -00007 (J-009); titles "W2.22 <job>". One test draft (title "W2.22 tool test") was
made and deleted before the run; its number was reused. W2.8's items, BOMs and customer were used, not changed.

| Job | Items | d2 right / wrong / unmapped right / wrong | Traps | d2 net | d2 price delta | Matched / missed / extra | Missed value | d3 blind price delta |
|---|---|---|---|---|---|---|---|---|
| J-005 | 8 | 4 / 0 / 4 / 0 | 3 of 3 | £28,169.20 | -16.4% | 4 / 3 / 0 | 19.4% | -12.6% |
| J-006 | 8 | 5 / 0 / 3 / 0 | 3 of 3 | £26,372.88 | -30.9% | 5 / 3 / 0 | 36.1% | -30.9% |
| J-007 | 7 | 5 / 0 / 2 / 0 | 1 of 1 | £21,834.50 | -3.7% | 5 / 1 / 0 | 4.4% | -0.4% |

| Job | Items | d2 right / wrong / missing / extra | Traps | d2 net | d2 price delta | Matched / missed / extra | Missed value | d3 blind price delta |
|---|---|---|---|---|---|---|---|---|
| J-008 | 10 | 10 / 0 / 0 / 0 | 8 of 8 | £18,344.94 | -45.1% | 4 / 4 / 0 | 51.9% | -45.1% |
| J-009 | 10 | 10 / 0 / 0 / 0 | 8 of 8 | £10,891.42 | -25.3% | 6 / 2 / 0 | 32.1% | -25.3% |

Rate delta (median) 0.0-0.02%, qty delta 0.0%. Made-up data on both sides (P16).

- **Reading: 43 of 43 as the keys**, as direction 3's readers (23 of 23, 20 of 20); 0 wrong, every trap caught.
- **One difference from d3**: the two "close" items, J-005 F/03 (partition 4.2 m high, system to 3.0 m) and J-007
  7.3 (moisture resistant board), were left unmapped with a question. The key takes either; d3 mapped both to
  EST-PAR70 as "guess". So d2 misses one more sent line on each: J-005 -16.4% (d3 -12.6%), J-007 -3.7% (d3 -0.4%).
  More cautious, not wrong. Every other choice and qty is d3's.
- **Same nets as d3 to the rounding** where the choices agree (J-008 +£0.32, J-009 +£0.24, J-006 -£1.96): ERPNext's
  BOM rounding, as in W2.8.
- **What this does not show** (P76, P77): the reader was the same model as the setter and as d3's readers; the
  bills and schedules are in git, so it is blind only to the keys, not to the repo's past; the tool's checks are
  ours (from `bill.py` and `schedule.py`), not ERPNext's, and they steered two items; no free run through ERPNext's
  MCP server; confidence not held.

## Fair test: what the agent did by hand, what ERPNext could not hold

Facts from this run (8 Dec 2026), with the gap ids of [knowledge/erpnext/gaps.yaml](../../knowledge/erpnext/gaps.yaml).

| Topic | What happened |
|---|---|
| Bill refs (G01) | No ref field on a quotation line. The agent typed `ref: ` at the start of each description; the reader parses it back. |
| Waste (G02) | No waste field. Folded into each BOM row's qty; net qty and waste % are not visible in ERPNext. |
| Packs (G03) | No pack rounding. No price effect (rates price the need with waste, as the engine does, P36), but no material order list comes back. |
| Rate from build-up (G04) | A quote line has no BOM link. The agent read each BOM's `total_cost` and typed rate = cost x 1.1448. |
| Prelims, OH&P (G06) | No home for either. Prelims: one lump-sum line at cost x 1.1448. Overheads and profit: inside every typed rate. |
| Labour | Labour is a BOM row (hours x rate) like a material. Hours per grade over the job are not on the quotation; the reader brings no labour or materials list (P43). |
| BOM rounding | Each BOM row amount is rounded to the penny before the sum (EST-CEIMF £29.51 vs £29.516 unrounded). The paint row shows qty 0.0275 x £42.00 with amount £1.18, not £1.155 (amount seen on the site; cause not confirmed). So 4 of 9 systems' sell rates differ from the engine's by 1 to 3p (EST-PAR70 32.08 vs 32.07, EST-CEIMF 33.78 vs 33.79, EST-BLKHD 39.14 vs 39.13, EST-SKMDEC 17.45 vs 17.42); J-002 is £17.70 over. |
| Units | No lump-sum UOM: "Unit" holds `item`, "Nos" holds `nr`, "Nr (part)" holds counted resources in fractions. |
| Confidence, questions | No field for mapping confidence or tender queries. Confidence comes from the request; unpriced items come from the request as assumptions. |
| VAT | Text in the quotation terms only; no tax template applied (J-004's VAT is "not confirmed"). Grand total = net. Not scored. |
| Mapping | W2.8: the agent used the request's own mapping, as the engine does: not blind. W2.22: a blind reader chose the items ([blind run](#blind-run)). |

Set-up time: none on top of the W1.7 site and W1.8 roles. The agent's REST calls are written down as a re-runnable
script, so the run is repeatable; a free run through ERPNext's MCP server was not tried (P76).

## Commands

```
python3 trial/erpnext_direction2.py          # live: enter or find, read back, convert, check, score
python3 trial/erpnext_direction2.py --plan   # what would be entered; no network
python3 -m builders_estimate.erpnext_read QUOTATION.json REQUEST.json -o OUT.json --prefix W28- --prelims-item PRELIMS
python3 trial/erpnext_tool.py items [--plan]                     # W2.22 blind run: the reader's tool
python3 trial/erpnext_tool.py quote J-005 --lines L.json [--plan]
python3 trial/erpnext_tool.py read J-005
python3 trial/erpnext_tool.py record evals/recorded/erpnext.mock.vN.json   # not for the reader; a new N only
```

Outputs of the live run go to `trial/out/w28/` (not in git). The test fixture is a trimmed copy of the J-002
read-back: `tests/fixtures/erpnext_quotation.J-002.mock.json`.

## Where in the code

- Reader: `src/builders_estimate/erpnext_read.py:quotation_to_estimate`,
  `src/builders_estimate/erpnext_read.py:split_ref`, `src/builders_estimate/erpnext_read.py:plain_text`,
  `src/builders_estimate/erpnext_read.py:main`.
- Reader, W2.22: `src/builders_estimate/erpnext_read.py:terms_notes`,
  `src/builders_estimate/erpnext_read.py:schedule_request`, `src/builders_estimate/erpnext_read.py:choices`,
  `src/builders_estimate/erpnext_read.py:as_mapping`; runner `src/builders_estimate/run.py:run_d2`.
- Blind tool: `trial/erpnext_tool.py:item_list`, `trial/erpnext_tool.py:check_lines`,
  `trial/erpnext_tool.py:quotation_doc`, `trial/erpnext_tool.py:terms_text`, `trial/erpnext_tool.py:live_items`,
  `trial/erpnext_tool.py:offline_items`, `trial/erpnext_tool.py:put_quotation`, `trial/erpnext_tool.py:record`.
- Agent run: `trial/erpnext_direction2.py:plan`, `trial/erpnext_direction2.py:bom_lines`,
  `trial/erpnext_direction2.py:uplift`, `trial/erpnext_direction2.py:enter_items`,
  `trial/erpnext_direction2.py:enter_boms`, `trial/erpnext_direction2.py:enter_customer`,
  `trial/erpnext_direction2.py:quotation_doc`, `trial/erpnext_direction2.py:enter_quotation`,
  `trial/erpnext_direction2.py:run`; REST session `trial/erpnext_estimate.py:Site`,
  `trial/erpnext_estimate.py:ensure`.
- Tests: `tests/test_erpnext_read.py:test_recorded_quotation_becomes_a_checked_estimate`,
  `tests/test_erpnext_read.py:test_recorded_quotation_scores_against_the_mock_sent`,
  `tests/test_erpnext_read.py:test_problems_not_guesses`,
  `tests/test_erpnext_read.py:test_quotation_is_a_draft_with_refs_first`,
  `tests/test_erpnext_read.py:test_recording_v2_keeps_v1_jobs_and_holds_five_blind_drafts`,
  `tests/test_erpnext_read.py:test_blind_choices_against_the_answer_keys`,
  `tests/test_erpnext_tool.py:test_bill_lines_are_checked_against_the_bill_and_the_items`,
  `tests/test_erpnext_tool.py:test_a_made_up_read_back_becomes_an_estimate_with_questions`,
  `tests/test_run.py:test_runner_reproduces_the_recorded_scores`.

## Open points

P43 (no materials or labour read back), P45 (draft BOMs, no per-job snapshot), P76 (no free MCP run; one model),
P77 (the tool's checks are ours, not ERPNext's). P16 (mock data on both sides).
