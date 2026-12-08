# Direction 2: ERPNext agent prices the mock jobs (W2.8)

The agent (Claude, in a Claude Code session) enters the build-ups and a draft quotation in ERPNext v16 through its
REST API, logged in as the mock estimator. Plain code then reads each quotation back, turns it into
`estimate.json`, checks it and scores it against the mock sent estimate. Same inputs as direction 3: the mock
requests (with their mapping), the mock rate library and prelims ([options](options.md),
[ADR 0013](../../decisions/0013-direction-2-erpnext-quotation-read-back.md)). Mock data only; nothing is sent.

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

| Job | Case | ERPNext net | Engine net (W2.6) | Sent net | Price delta | Matched / missed / extra | Rate delta (median) | Qty delta |
|---|---|---|---|---|---|---|---|---|
| J-002 | B | £36,455.24 | £36,437.54 | £36,437.54 | +0.05% | 5 / 0 / 0 | 0.03% | n/a |
| J-003 | A | £20,821.40 | £20,821.81 | £20,979.32 | -0.75% | 5 / 0 / 0 | 0.03% | 0.0% |
| J-004 | C | £9,095.89 | £9,095.25 | £9,589.53 | -5.15% | 5 / 0 / 0 | 0.03% | 0.0% |

All three read back with no problems and pass the schema checks. The scores equal direction 3's to the rounding:
same mapping, same library, same prelims. The small gaps are ERPNext's BOM rounding (below).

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
| Mapping | The agent used the request's own mapping, as the engine does: not blind (P44). |

Set-up time: none on top of the W1.7 site and W1.8 roles. The agent's REST calls are written down as a re-runnable
script, so the run is repeatable; a free run through ERPNext's MCP server was not tried (P44).

## Commands

```
python3 trial/erpnext_direction2.py          # live: enter or find, read back, convert, check, score
python3 trial/erpnext_direction2.py --plan   # what would be entered; no network
python3 -m builders_estimate.erpnext_read QUOTATION.json REQUEST.json -o OUT.json --prefix W28- --prelims-item PRELIMS
```

Outputs of the live run go to `trial/out/w28/` (not in git). The test fixture is a trimmed copy of the J-002
read-back: `tests/fixtures/erpnext_quotation.J-002.mock.json`.

## Where in the code

- Reader: `src/builders_estimate/erpnext_read.py:quotation_to_estimate`,
  `src/builders_estimate/erpnext_read.py:split_ref`, `src/builders_estimate/erpnext_read.py:plain_text`,
  `src/builders_estimate/erpnext_read.py:main`.
- Agent run: `trial/erpnext_direction2.py:plan`, `trial/erpnext_direction2.py:bom_lines`,
  `trial/erpnext_direction2.py:uplift`, `trial/erpnext_direction2.py:enter_items`,
  `trial/erpnext_direction2.py:enter_boms`, `trial/erpnext_direction2.py:enter_customer`,
  `trial/erpnext_direction2.py:quotation_doc`, `trial/erpnext_direction2.py:enter_quotation`,
  `trial/erpnext_direction2.py:run`; REST session `trial/erpnext_estimate.py:Site`,
  `trial/erpnext_estimate.py:ensure`.
- Tests: `tests/test_erpnext_read.py:test_recorded_quotation_becomes_a_checked_estimate`,
  `tests/test_erpnext_read.py:test_recorded_quotation_scores_against_the_mock_sent`,
  `tests/test_erpnext_read.py:test_problems_not_guesses`,
  `tests/test_erpnext_read.py:test_quotation_is_a_draft_with_refs_first`.

## Open points

P43 (no materials or labour read back), P44 (scripted agent, not blind, no MCP), P45 (draft BOMs, no per-job
snapshot). P16 (mock data on both sides).
