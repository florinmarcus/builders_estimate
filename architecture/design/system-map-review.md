<!-- Review of system-map.md by a principal data architect subagent, 13 Dec 2026. Findings, not decisions. -->
# Architect review: system map proposal (13 Dec 2026)

Reviewer: principal data architect (independent). Scope: `architecture/design/system-map.md` and its supports
(job-context.md, takeoff-lib.md, ADR 0003-0005, P16, questions-for-firm.md), checked against the 4 private job
audits, Job 4's revision/sweet-spot study, and builders-takeoff main `fc561eb` plus its night branch (ADR 0019,
0020, 0027, 0030, 0032, 0034, 0041, 0043, 0048, 0051, 0052; `takeoff/review.schema.v0.json`; `evals/match.py`,
`evals/score.py`). Read-only. No firm, client, person or job names; jobs are Job 1-4. No prices.

## Verdict

**Direction right, not ready to become ADR 0006.** The three-part split (runtime / golden builder / judges) and
"answer keys come from the firm's quote at the drawing state it priced" are sound. But the proposal ignores
contracts that already exist in builders-takeoff, lets the answer key leak into every session, treats the answer
key as an editable note, and has a line model (one `class`, 1:0..1 take-off-to-estimate, no ids, no versions)
that cannot hold what the 4 quotes actually contain. Fix the 7 high items below first; most are small.

## What holds up

- Judges never read drawings: right, and matches builders-takeoff ADR 0027 (descriptions only).
- Answer key fixed to a drawing state (sweet spot), with class a/b/c/d: right idea; Job 4's study shows it works
  when the quote carries type codes that exist only from a given issue.
- Expected take-off feeds pricing in isolation (estimate tested on perfect quantities) before end-to-end: right.
- Pinning builders-takeoff (ADR 0005): right; keeps the estimate repo off moving branches.

## Findings, ranked

### HIGH

**H1. The answer key leaks into every session (runtime contamination).**
`jobsync.py hook-start` pulls all 4 jobs' `context.md`, `audit.md`, `revisions.md` into `private/jobs/` and tells
the session to read `context.md` before job work. Those files hold the quote's type list, line counts and sample
quantities: the answer. Any Claude take-off or pricing run in a builders_estimate session, or any session where
these files are on disk, is scored against an answer it has seen. Also in the same bucket: our earlier tool runs
and a prior score per job (`overnight/`, `overnight2/`; audits Job 1 miss 12, Job 2 miss 4).
Second channel: **answer-bearing annotations inside `input/`.** Job 3's sections carry storey heights as PDF
measurement annotations (likely the firm's own; guess); Job 3's mark-ups carry the main contractor's areas;
Job 4's fire diagrams carry 186 door-count marks added after the quote by someone else. A reader that reads
annotations gets someone's take-off.
*Fix:* (a) split per job into `review/notes/` (synced, any session) and `golden/` (answer keys, never synced by
the hook, read only by judges); (b) runtime evals run in a session/container with no `private/jobs/` and an IAM
role that cannot read `golden/`, `quote/`, `review/`, `overnight*/`; (c) the input view (H3) lists annotation
layers to strip or flags them "answer-bearing"; (d) the SessionStart hook must not inject job content into
eval sessions. ADR 0003 rejected a separate prefix for notes; answer keys are a different thing and need it.

**H2. The line contract already exists, twice, in builders-takeoff; the proposal ignores both. Ownership unstated.**
builders-takeoff has a versioned, validated schema (`review.schema.v0.json`, `schema: "review.v0"`, stdlib
validator) with line `ref`, `source.drawing` + `sha256`, `basis`, `nrm1_code`, `origin`, `changes[]`, units
m/m2/m3/nr/item/t, and **15 fixed house-building sections**. ADR 0052 (proposed) adds `line_id`, `faces`,
`storey`, `layer` (board, skim, plaster, paint, ...) and a count-once rule; ADR 0048 adds a line `kind`
(measured, package, allowance, running the job). The proposal's diagram 4 re-invents `layer`, `location` and
`class` under other names, with no id and no version. Two contracts for one boundary is the hidden coupling.
*Fix:* one schema, one owner, one home. Proposal: the **producer owns it** - builders-takeoff publishes
`line.v1` (JSON Schema, released by tag), the estimate repo pins that tag (it already pins takeoff, ADR 0005).
The estimate adds its own `estimate.v1` that references `line.v1` ids. Every file carries `schema` + version;
judges refuse unknown versions; additive change = minor, breaking = major + converter. Owner decision D1.

**H3. The runtime input is "pack as received", but the answer is at the sweet spot. They do not match.**
Diagram 1 feeds `input/` straight to the readers. But: Job 4's `input/` holds sheets issued after the quote
(1 Nov 2024 set-out sheets) and post-quote markups; Job 1's quote was priced on an **earlier** drawing revision
not in the pack (type numbers re-assigned; no sweet spot exists in S3); Job 3's pack holds Stage 4 sheets and an
add-on scope the quote does not price; Job 2's quote is a post-tender revision using information not in the pack.
A tool reading all of `input/` is scored against an answer made from fewer, or different, drawings.
*Fix:* the golden builder emits an **input view** per answer key: `input-view.json` = list of `input/` keys with
sha256, the drawing number and revision each one is, annotation handling, and scope in/out. The runtime under
test reads only that view. A job with no reachable sweet spot (Job 1 today) is type-level only or left out
(builders-takeoff ADR 0020 pattern: `left_out` with a reason).

**H4. Answer keys are mutable notes, built by throw-away scripts. Not reproducible.**
Diagram 3 writes expected take-off/estimate to `S3 review/`, the folder ADR 0003 syncs two-way, edited by any
session, with "keep local" conflict rules. The Job 4 sweet spot and all audits were produced by scripts in a
session scratchpad (`/tmp/.../w116/`, `/tmp/.../audit-*/`) that a reboot wipes. Our IAM user cannot list object
versions (Job 2 audit) or delete. So we cannot say which code, which input bytes and which quote bytes made an
answer, nor stop it changing under a score.
*Fix:* golden builder code goes into git (plain code, mock-data tests, no firm text). Answer keys are write-once:
`golden/JOB/vN/{input-view.json, expected-takeoff.json, expected-estimate.json, build.json}`; `build.json` holds
builder commit, reader pin, quote file sha256 + sheet/tab, input-view hash, author, date. A `golden.vN.json`
index (as builders-takeoff ADR 0019/0020) lists jobs, split and `left_out`. Scores record the golden version.
Corrections make vN+1, never an edit.

**H5. One `class` field carries three different things, and "a only" breaks the estimate.**
In Job 4's study, class a includes 7 exclusion notes and 4 "by others" lines (no quantity), rate-only lines and
provisional items; prelims, BWIC and a discount are class c. Three axes are mixed:
(1) *drawing fit* a/b/c/d (sweet spot), (2) *kind* measured/package/allowance/running (takeoff ADR 0048),
(3) *price position* in-total / below-the-line / excluded / by-others / rate-only / note.
"a only -> expected estimate" (diagram 3) drops prelims, provisionals and discount, so the expected estimate no
longer adds up to the quote total and job-level scoring is impossible. Class d (drawing items with no quote line)
is not stored, so a take-off that measures them is punished as "added".
*Fix:* keep **every** quote line in the expected estimate, with three fields: `fit` (a/b/c), `kind`, `position`.
Store d items in the expected take-off as `fit: d, scored: neutral` (neither hit nor false add). Filtering is a
judge rule, not a deletion. The expected estimate must reconcile to the quote total by a check in code.

**H6. Line identity and type identity are missing; type codes are not keys.**
`TakeoffLine` has no id, yet `EstimateLine.takeoff_ref` points to one. Type codes change meaning between
revisions: Job 1 two wall type numbers re-assigned; Job 4 two wall codes changed meaning between C02 and C03,
one lining code changed meaning, one code is stale on one sheet, one quote code exists on no drawing. Matching by
`system_type` string scores the wrong walls (Job 1 audit, miss 1).
*Fix:* `line_id` (stable, synthetic, per answer key) on every line, plus provenance to the quote cell
(`quote sha256, sheet, row`). `type_key` = (type sheet number, revision, code) and a per-job **type alias table**
(code at revision X = code at revision Y = quote label), built by the golden builder, matched by title/build-up,
never by number alone. Quote version lineage: a row map v1 row <-> v2 row (Job 1 has three tabs; Job 2 a later
revision; Job 3 a missing add-on return).

**H7. Consent and purpose: the second firm's jobs are cleared for take-off evals only.**
builders-takeoff ADR 0051 (accepted 12 Dec): purpose "evals only. Testing and scoring our take-off drafts. Not for
pricing, rate cards, marketing or any other use"; ids B-001 to B-004, map on the laptop only; "No B-00x quantity,
verdict or price goes into git" without an ADR 0034 record. The proposal uses the same 4 jobs to build an
**expected estimate** and test pricing. Scoring our prices against theirs may fit "evals"; harvesting their rates
into a library does not. Not confirmed either way. Also: two id schemes (folder names here, B-00x there).
*Fix:* a consent line for estimate evals (owner decision D3) before any expected estimate is built; state
"no rates from golden jobs enter any rate library"; adopt the B-00x ids in every golden artefact.

### MEDIUM

**M1. The estimate test is circular unless rates come from somewhere else.** Expected take-off qty = quote qty,
and quote line total = qty x rate. With perfect quantities the estimate test is a **rate test**. That is useful
only if runtime rates come from an independent source (the firm's rate library, Q8; or mock build-ups, ADR 0002).
If rates are learnt from these 4 quotes, the test is identity. *Fix:* say in the map what each test measures:
estimate-in-isolation = rate build-up + prelims/OH&P logic on fixed quantities; end-to-end = both errors, split
into qty error x firm rate + rate error x firm qty. Rate source must be disjoint from golden jobs.

**M2. Cardinality is wrong.** `TakeoffLine 1 -> 0..1 EstimateLine` fails on the quotes: one priced line with an
all-in rate covers several layers ("other layers included", Job 1); prelims, provisionals, BWIC, making good and
allowances have no take-off line; rate-only lines have a rate and no qty (Job 2, Job 4); Job 2 has the same item
above and below the total. *Fix:* `EstimateLine.takeoff_refs: 0..*`; `included_in` on take-off lines priced
inside another; `qty` nullable with `rate_only: true`.

**M3. NRM 1 as top group does not fit fit-out lines.** One firm line (partition, boarded, skimmed, painted) spans
NRM 1 2.7 (internal walls and partitions) and 3.1 (wall finishes); ceilings sit in 3.3; openings in 2.8.
builders-takeoff ADR 0030 drops a "covers" across NRM 1 groups, so a correct all-in fit-out line can be scored a
miss. review.v0's 15 sections are house-building groups. And the firm prices main contractors' NRM 2 packages
(P8, Q5/Q6 still unasked). *Fix:* primary grouping key = `type_key + layer + location`; `nrm1_code` per layer as
a derived reporting attribute, not the group. Judge rule for fit-out: covers allowed across 2.7/3.1/3.3 within
one `type_key`. Ask Q5/Q6 before freezing.

**M4. Units and basis.** Contract allows m2/m/nr only. Quotes also hold item, sum, weeks, rate-only, and the same
office wall type priced in lm, not m2 (Job 4). Heights differ inside one quote by layer (paint, making good and
partition at three different heights, Job 2), so layer quantities are not one area. *Fix:* units = review.v0 set
+ `sum`, `week`; `unit_basis` (net area, girth, count, item); each layer is its own line with its own qty; a
`qty_basis` flag (drawing / firm assumption / outside info) so a judge does not blame the tool for a firm height.

**M5. Money is under-specified.** No currency, no VAT flag, no Decimal rule, no column provenance (Job 1's summary
pulls the main contractor QS's column, not the firm's: audit miss 6), no discount allocation, Job 4 totals are
pasted floats with qty/rate cleared. *Fix:* money as Decimal strings in pence, `vat: excluded`, provenance cell
for every money figure, discount and OH&P as job-level lines with a stated base, a reconciliation check
(lines in total + prelims + OH&P - discount = quote total within 1p).

**M6. Sweet spot can be selection bias.** Diagram 6 says "fits best". If "best" is chosen by quantity fit, the
answer is tuned to look like the quote. *Fix:* pick the sweet spot from metadata and code existence only (as Job 4
did: codes, titles, file dates); never from quantity agreement. Record confidence and the runner-up state; score
both if close.

**M7. Shared-instrument bias in the golden builder.** The golden builder uses the same pinned readers as the
runtime (diagram 5) to count tags and decide class d. A reader blind spot then hides a d item from the key and
the runtime is not penalised for the same blind spot. *Fix:* reader output may set `fit` only, never quantities;
record reader version in `build.json`; spot-check d lists by eye on each job.

**M8. Merging PDF/DWG/RVT into "one job model" needs a revision rule.** Job 4's Revit model is older than the
residential drawings (audit miss 9); DWG and PDF revisions conflict in places (file name vs title block, 5 cases);
builders-takeoff P121 notes bid-stage input is usually PDF only. *Fix:* the merge keys every source by drawing
number + revision; only sources inside the input view merge; a newer revision wins; conflicts are reported, not
averaged.

**M9. Holdout with 4 jobs is not possible honestly.** Usable quantity answers: Job 4 has no quantities (type
level only); Job 1's basis drawings are missing; Job 2 is post-tender; Job 3 lacks the add-on and re-measure
returns. All 4 have been read line by line by the people designing rules, so none is a clean holdout.
*Fix:* call all 4 "development set; no claims". Holdout starts with the next jobs, keys built by the golden
builder and **not read** by whoever tunes (builders-takeoff ADR 0027 rule 4 pattern). Fix the counts (L4).

**M10. Estimate judge reuses `evals.match` (word Jaccard).** builders-takeoff found it pairs badly (ADR 0027:
3.8% coverage; ADR 0032: 15 of 892 pairs). Estimate-in-isolation needs no matching: pair by `line_id`. End-to-end
needs builders-takeoff's judge output (`same/covers` verdicts), consumed as data, not `evals.match`.
Also `evals.match` is internal, not takeoff's public API (`takeoff/api.py`): more coupling to an internal module.

### LOW

**L1. Diagram 6 mislabels class b.** In Job 4's study, b = a quote line only explained by a later drawing state.
Drawing items issued after the sweet spot are "later-state items, not scored". The diagram calls the latter b.

**L2. Diagram 2 vs 3 order.** Diagram 2: harvest -> audit -> sweet spot. Diagram 3: audit is a side input that
corrects classes after the sweet spot. Pick one.

**L3. Diagram 5.** `rvt-rs -> IfcOpenShell` implies RVT is converted to IFC by rvt-rs: not confirmed (guess it is
wrong); `extract.outline` (allowed by ADR 0005) is missing; the takeoff runtime is drawn as using the *pinned*
copy, but the pin is the estimate repo's, not takeoff's own runtime.

**L4. Job counts disagree.** Pie: 20 wanted (12 work, 8 holdout). Text: minimum 12 (8 work, 4 holdout). Q7: about
10. A pie for two numbers adds nothing; use a sentence or a table.

**L5. Missing from the map:** contract versions and their home; the golden index (`golden.vN.json`); the input
view; the IAM/session boundary for evals; the end-to-end judge (diagram 1 shows the path, no judge on it).

**L6. Job 1 has an unexpected free gift:** the main contractor's QS re-measured some lines in its own column.
Where both exist, that is human-vs-human disagreement: a natural noise floor for quantity tolerances. Guess at
value; worth one check.

## Refinement: the house model as the contract (owner's proposal)

Read on builders-takeoff `origin/claude/night-run-w135` (read-only): `extract/house.py`, `extract/draft.py`,
`extract/measures.py`, `extract/house_vocab.v1/v3.json`, `plugin/.../qty-map.v5.json`, `extract/prompts/house.v7.md`,
`architecture/design/measures.md`. Not on main (`fc561eb`), so not in our pin.

**Verdict on the idea: yes, right shape.** One measured model, and two views over it (NRM 1 take-off, fit-out
estimate), is better than making the NRM 1 take-off the contract. It removes M3 (one fit-out line spanning 2.7,
3.1 and 3.3) because the estimate view groups house cells by system type, not by NRM 1 group. **But house.json
today is not fit to be the contract.** It is a house-builder model with storey-level buckets, and it has no
system types, no edges and no sweet-spot input.

### What house.json carries today

| Needed for fit-out | In house.json / vocab v3 | Gap |
|---|---|---|
| Stable ids | Fixed vocab ids (`wall_lining_dry_{st}`, `int_wall_{t}_{st}`, `ceiling_finish_{f}_{st}` ...) are stable. Other quantity and element ids are chosen by the model per run; `merge` renames clashes | Only vocab ids may cross the repo boundary |
| System type | `{t}` is a **fixed house list**: block100, block140, block215, brick102, brick215, cavity, stud70, stud89, stud100, metalstud, other. Ceilings are split only dry / wet / fire. `build_ups` hold layers as free text | **Fatal for fit-out.** Every partition, lining and ceiling type the firm prices (typically 10-60 per job) collapses into `metalstud` / `other`. The firm prices by the job's own type codes |
| Layer | Not in the house. Layer is on the measure (qty-map v5, ADR 0052 proposed: board, skim, plaster, paint ...) | OK as a view attribute, if a build-up gives a structured layer list per type |
| Storey | Yes (`{st}`), plus totals | OK |
| Room | Room sizes go **in** as grounding; quantities come **out** per storey only | Needed only for checks and per-room quotes; optional |
| Height | `storeys` floor-to-ceiling per storey | Fit-out needs height per type or zone (Job 2: three heights in one storey; Job 3: heights differ by storey and section) |
| Openings | `wall_opening_*_{st}` as gross m2; `elements` with tag, size, count | Not linked to the wall type they sit in. Fit-out prices "forming openings in type X, width band Y" by count |
| Edges / runs | Skirting and trims only | Missing: deflection heads, bulkheads and upstands, shadow gaps, perimeter trims, beads, abutments, curtain boxes, access panels, cut-outs, pattresses. These are priced lines in all 4 quotes |
| Scope | "Notes are work"; no package or scope field | Refurb needs existing / retained / by others / excluded / in which package |
| Revision provenance | Refs cite sheet refs (`P334:d12`); `_meta.sheets`, `_meta.superseded`. **`latest()` keeps only the newest revision of each drawing number** | No sha256, no drawing revision on a quantity, no `as_of`. `latest()` takes Job 4's post-quote sheets: the **opposite of the sweet spot** (H3) |
| Schema version | `_meta.schema: "house.v1"` plus a vocab version; no JSON Schema for the house itself; vocab moved v1 to v3 in days (v3 changed gross/net meaning, ADR 0050); ADR 0052 is proposed, with its flag off | Not stable enough to pin yet. Needs a release and semver |
| Determinism | Filled by a model (3-4 calls). Code checks the arithmetic and grounding | Fine for the runtime; the contract is the schema plus vocab, not one run's values |
| Scale | Prompt aimed at a house ("60 to 150 quantities"); facts of every sheet go into one call | Fit-out packs of 300-1,500 files (Jobs 3, 4): will likely not fit one call. **Guess, not tested** |

### What must be added (smallest set)

1. **Job type families from the job's own type sheets**, the way `{f}` already comes from the finish schedule.
   Something like `{sys}` = the job's partition, lining and ceiling codes, normalised. New ids:
   `partition_{sys}_{st}` (m2, and m run), `lining_{sys}_{st}`, `ceiling_{sys}_{st}`. Keep the fixed `{t}` list
   as a second split (house jobs). Each `{sys}` points to a structured build-up: layers as a list of
   `{layer, product, thickness, sides}`, not free text.
2. **A type register in the house**: `{sys}` -> (type sheet number, revision, code, title). This gives the
   `type_key` and alias table from H6, inside the model.
3. **An edges family**: `head_{sys}_{st}` (deflection / abutment, m), `bulkhead_{st}` (m, with girth band),
   `upstand_{st}`, `shadow_gap_{st}`, `trim_{kind}_{st}`. Counts: `access_panel_{kind}_{st}`,
   `cut_out_{kind}_{st}`, `pattress_{st}`.
4. **Openings per host type**: `opening_{sys}_{band}_{st}` (nr) next to the m2 deduction ids.
5. **Height per type or zone**, cited, instead of one per storey.
6. **Scope per cell**: `scope` in {new, existing_retained, by_others, excluded, provisional}, cited to the note.
7. **Provenance**: every cited sheet carries drawing number, revision, sha256. The house is built from an
   **input view** (`as_of` or an explicit file list), never from `latest()` over the whole pack. `_meta` records
   the input-view hash.
8. **Contract packaging**: a JSON Schema `house.v2` (stdlib validator as for review.v0), a vocab version and a
   qty-map version, released together by tag. The estimate view pins all three.

### How the golden set should then be keyed

The firm's quote gives **views**, not a house: quantities per type, per storey (sometimes), per layer. Nobody has
the firm's measured model (Q10 unanswered; most quote quantities are typed with no workings). So:

- **Do not hand-author an expected house.** It would be invented, it costs a lot, and it bakes our model's
  shape into the answer.
- **Golden = expected view lines**, each keyed to house cells: `house_key = {family, sys/t/f, storey|*, layer}`
  plus `combine` (identity, sum of listed cells, or `unmapped`). One quote line "type X, L1, board" =
  `partition_x_l1` with layer board. Lines the house cannot express (prelims, allowances, rate-only) are `unmapped`
  and scored only by the estimate judge.
- **Judge at the house-cell level where the mapping is identity or a known sum.** That tells you whether the house
  or the view is wrong. Where it is not, judge at view level. Score NRM 1 view and fit-out view against the same
  cells, so the two never disagree on the quantity.
- **Partial expected house cells** may be derived from a quote line only where identity holds (one type, one
  storey, one layer). Store them as `derived_from: quote_cell`, never as measured facts.
- **Freeze the view definitions**: an expected view is valid for one (house schema, vocab, qty-map, estimate-view)
  version set; `build.json` records it. A vocab change means re-keying the golden (a new golden version), not
  editing it.
- **House-only checks need no answer** (consistency, grounding, parts adding up). Keep them as a separate gate,
  not a score.

```mermaid
flowchart LR
    iv[("input view<br/>sweet spot, sha256")] --> H["house.json v2<br/>vocab cells: family, sys, storey<br/>+ type register, edges, scope"]
    H --> V1["NRM 1 view<br/>qty-map"] --> TO[("take-off")]
    H --> V2["fit-out view<br/>sys x layer x storey"] --> EST[("estimate lines")]
    G[("golden: expected view lines<br/>each with house_key + combine")] --> J{{"judge"}}
    H -->|"cells where key is identity or sum"| J
    TO & EST -->|"view level otherwise"| J
```

### Effect on the findings above

- **H2:** the contract becomes `house.v2` + vocab + view maps (all from builders-takeoff, released together),
  not `line.v1`. `line.v1` stays only as the view-line format, with `house_key` on each line.
- **M3:** solved by the fit-out view, once `{sys}` exists.
- **H3:** gets sharper. `latest()` must give way to the input view, or the house measures sheets issued after
  the quote.
- **H6:** the type register belongs in the house (point 2 above).
- **New risk:** the contract now rests on builders-takeoff's least stable part (vocab v1 to v3 in a week, ADR 0052
  still proposed, branch not merged). Do not pin until a tag exists (same as P18).

## Scoring design the judges need

| Level | Take-off judge | Estimate judge (isolation) | End-to-end |
|---|---|---|---|
| Line | qty within tolerance on `fit a, kind measured` (start: takeoff's 5% m/m2, 10% m3; nr 0% is harsh for door counts, propose +/-1 or 5%) | rate error % per line, money-weighted | qty-error x firm rate, rate-error x firm qty |
| Type (`type_key` + layer) | coverage of types; qty summed to the key's grain (storey if both have it, else job) | type rate error | type money error |
| Job | coverage on kinds measured + package (ADR 0048); d items neutral; adds outside d counted | job total error %; prelims %, OH&P %, discount handled; position (below-line) scored separately | job total error % |
| Aggregate | per job, never pooled across firms | money-weighted mean abs error | same |

Rules: compare like units only; aggregate to the coarser grain of the two sides (count-once rule from takeoff
ADR 0052); report coverage and accuracy apart; tolerances are starting guesses until a noise floor exists
(two runs a side, takeoff ADR 0036; L6). Job 4: type-level coverage only, no quantity score.

## Proposed diagram changes

### Ownership (replaces diagram 1)

```mermaid
flowchart LR
    subgraph TK["builders-takeoff"]
        SCH[["line.v1 schema<br/>(released by tag)"]]
        R["readers"] --> M["job model<br/>(input view only)"] --> TO["take-off lines<br/>line.v1"]
        TJ{{"take-off judge"}}
    end
    subgraph GOLD["golden (S3, write-once, judges only)"]
        IV[("input view<br/>keys + sha256")]
        XT[("expected take-off<br/>line.v1")]
        XE[("expected estimate<br/>estimate.v1")]
        IDX[("golden.vN.json<br/>split, left_out")]
    end
    subgraph ES["builders_estimate"]
        GB["golden builder<br/>(code in git)"]
        P["pricing<br/>(rates not from golden jobs)"] --> EO["estimate lines<br/>estimate.v1"]
        EJ{{"estimate judge"}}
        E2E{{"end-to-end judge"}}
    end
    SCH -.->|pinned tag| GB & P & EJ
    GB --> IV & XT & XE & IDX
    IV --> R
    TO --> TJ
    XT --> TJ & P
    EO --> EJ
    XE --> EJ & E2E
    TO -.->|later| P
```

Note: placing the golden builder in builders_estimate vs builders-takeoff is decision D1.

### The contract (replaces diagram 4)

```mermaid
classDiagram
    class AnswerKey {
        golden_version
        job_id  "B-00x"
        schema  "line.v1 / estimate.v1"
        quote_ref "sha256, tab, version"
        input_view_hash
        build  "builder commit, reader pin"
    }
    class TakeoffLine {
        line_id
        type_key "sheet, rev, code"
        layer
        location "storey [room]"
        unit
        unit_basis
        qty "nullable"
        qty_basis
        nrm1_code "derived, section no. only"
        source "file sha256, page, rev"
        fit "a b c d"
        kind "measured package allowance running"
        included_in "line_id, nullable"
    }
    class EstimateLine {
        line_id
        takeoff_refs "0..*"
        rate "Decimal, nullable"
        total "Decimal"
        position "in_total below_line excluded by_others rate_only note"
        quote_cell "sheet!row"
    }
    class JobTotals {
        prelims
        ohp "base stated"
        discount
        total "reconciles to quote"
    }
    class TypeAlias {
        type_key
        code_at_rev
        quote_label
    }
    AnswerKey "1" --> "*" TakeoffLine
    AnswerKey "1" --> "*" EstimateLine
    AnswerKey "1" --> "1" JobTotals
    AnswerKey "1" --> "*" TypeAlias
    EstimateLine "*" --> "*" TakeoffLine
```

### Golden builder flow (replaces diagram 3)

```mermaid
flowchart LR
    i[("input/")] --> rev["revision timeline"]
    q[("quote/ every version")] --> ql["quote lines + cell refs<br/>+ version row map"]
    rev & ql --> ss{"sweet spot<br/>(codes, titles, dates;<br/>never qty fit)"}
    ss --> iv[("input view")]
    ss --> tag["fit a/b/c/d + kind + position<br/>+ type aliases"]
    au["audit"] --> tag
    tag --> chk{"reconciles to<br/>quote total?"}
    chk -->|yes| w[("golden/JOB/vN/<br/>write-once")]
    chk -->|no| stop["stop: left_out or fix"]
```

### Sweet spot (fixes diagram 6 labels)

```mermaid
flowchart LR
    d1["issue 1"] --> d2["issue 2"] --> d3["issue 3"] --> d4["issue 4"]
    q1(["quote v1"]) -.codes and dates fit.-> d2
    q2(["quote v2"]) -.codes and dates fit.-> d3
    d4 -.->|"later-state items:<br/>not in the input view"| x(( ))
    q1 -.->|"line only explained by issue 3:<br/>fit b, not scored"| d3
```

## Smallest changes, in order

1. Split `golden/` from `review/`; keep answer keys out of the SessionStart sync; eval runs without
   `private/jobs/` (H1).
2. One schema: adopt takeoff's review.v0 / ADR 0052 keys as the base of `line.v1`; add `type_key`, `fit`,
   `kind`, `position`, `included_in`; version field on every file (H2, H5, H6).
3. Input view per answer key (H3).
4. Golden builder code into git with mock tests; answer keys write-once with `build.json` (H4).
5. Keep all quote lines, flag don't filter; reconciliation check (H5, M5).
6. Consent line for estimate evals; B-00x ids; no rates from golden jobs (H7, M1).
7. Fix diagrams 5, 6, 7 labels and counts (L1-L4).

## Open questions for the owner

0. **D0 (refinement):** Make the house model (house.v2 + vocab + view maps) the contract, with fit-out `{sys}`
   families, edges, scope and input-view provenance added by builders-takeoff? Recommended. And will the golden set
   hold expected view lines keyed to house cells, with no hand-made expected house?
1. **D1:** Who owns `line.v1` and the golden builder: builders-takeoff (producer; estimate pins it), this repo,
   or a small shared package? Recommendation: schema in takeoff, golden builder here, both versioned.
2. **D2:** Is the answer key separated from the runtime by S3 prefix + IAM role (recommended), or by convention?
   This reverses part of ADR 0003's "notes in the job folder" reasoning for answer keys only.
3. **D3:** Does the second firm's consent cover building an expected estimate and scoring our prices against
   theirs? If yes, record it (builders-takeoff ADR 0051 says "not for pricing").
4. Should Job 1 be left out until the firm sends the drawing set it priced from (Q11)?
5. Is NRM 1 kept as the top group, or do we wait for Q5/Q6 (NRM 2 bills) before freezing the contract?
6. Do you accept that no holdout exists today and no number from the 4 jobs is a claim?
7. Tolerances: who sets the first accepted error for a job total (estimator's view), and is the Job 1 QS
   re-measure usable as a noise floor?
