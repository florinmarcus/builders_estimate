<!-- Second, independent review of system-map.md v2 by a principal data architect subagent, 13 Dec 2026. Findings, not decisions. -->
# Architect review 2: system map v2 (13 Dec 2026)

Reviewer: principal data architect, second and independent. Read-only. Scope: `architecture/design/system-map.md`
(v2, 9 diagrams), review 1 (`system-map-review.md`), builders-takeoff `origin/claude/night-run-w135` (`caed620`):
`extract/house.py`, `extract/draft.py`, `extract/measures.py`, `extract/house_vocab.v1/v3.json`,
`plugin/.../qty-map.v5.json`, `takeoff/review.schema.v0.json`, ADR 0028, 0030, 0048, 0051, 0052,
`architecture/design/evals.md`; this repo's ADR 0003-0005, `job-context.md`, `takeoff-lib.md`, P16-P18,
`tools/jobsync.py`, `.claude/settings.json`; the 4 private job files (context, audit, Job 4 revisions).
Public-repo rules kept: jobs are Job 1-4 / B-00x; no names, no prices, no quantities from the jobs.

## Verdict

**Right shape, not buildable as drawn.** "One measured model, two views" is the right idea for a fit-out
subcontractor. But v2 (1) hangs everything on a contract that a frozen repo cannot ship for months, with no interim
path; (2) regresses review 1 in the data model (layer inside the house key, every estimate line must point at a view
line, no rate and no position at runtime); (3) still leaks answers, now through `review/` notes and through the
input view itself. Fix: build a **vocabulary-neutral answer key** and one job now; **bind** it to house.v2 later as a
separate, regenerable file.

Review-1 fix score: **8 of 23 fixed, 12 partly, 3 not.**

## 1. Does v2 fix review 1?

| # | Finding (review 1) | v2 | Why |
|---|---|---|---|
| H1 | Answer key leaks into sessions | partly | `golden/` prefix and an eval role (diag. 6) are right. Not fixed: the SessionStart hook still pulls every `review/` file and tells the session to read `context.md` (`tools/jobsync.py:hook`, line 463); those notes hold the quote's quantities, types and (Job 3) money. Eval role reads all of `input/`, not the input view. Annotation stripping (Job 3 heights, Job 4 count marks) not shown. Scratchpad quote copies not covered. |
| H2 | Two contracts, owner unstated | partly | Owner named (takeoff, by tag; D1). But the estimate-side schemas (view line, estimate, answer key) have no owner or version in diag. 2. And the owner is frozen (see F1). |
| H3 | Runtime input vs sweet spot mismatch | partly | Input view exists (diag. 5, 8). Its content (file keys + sha256, drawing no. + revision, annotation handling) is not defined. "In scope" in the input view leaks the quote (F4). No `left_out` rule for Job 1. |
| H4 | Mutable answer keys, throw-away scripts | partly | Write-once `golden/B-00x/vN/` + `build.json` + code in git: good. Missing: golden index (`golden.vN.json`, `left_out`), vocab / view-map / judge versions in `build.json`, and how write-once is enforced (our IAM user cannot even delete; no object lock today). |
| H5 | One `class` carries three axes | partly | fit / kind / position split, every quote line kept, reconciliation check: fixed. Class d is "neutral" (diag. 9) but has no home: the key is built only from quote lines (diag. 7), and d items are drawing items with no quote line. |
| H6 | No line or type identity | partly | `line_id`, `type_key (sheet, rev, code)`, `alias_of`, `source_cell`: fixed. Missing: quote version row map (Job 1 three tabs, Job 2 post-tender revision). `alias_of` sits in the runtime house; the alias to the *quote label* is golden-builder knowledge and must live in the key. |
| H7 | Consent for estimate evals | fixed | D3 asked, "no rates from golden jobs", B-00x ids used. (Still pending Florin.) |
| M1 | Estimate test circular | partly | "No rates from golden jobs" only in D3. The map does not say what each test measures, nor show a rate source. The "estimate on perfect quantities" path review 1 liked has disappeared from the diagrams. |
| M2 | Cardinality | partly | View line 1..* house keys: good. But `EstimateLine.view_line_ids 1..*` is still wrong (prelims, provisional sums, BWIC, allowances, discount have no view line); no nullable qty, no `rate`, no `included_in`. |
| M3 | NRM 1 as top group | fixed | Fit-out view groups by type, not by NRM 1. (NRM 2 questions Q5/Q6 still open.) |
| M4 | Units and basis | partly | `height_basis` added. Units still m2 · m · nr only; no item / sum / week; no `qty_basis` (drawing / firm assumption / outside info) in the key. |
| M5 | Money under-specified | partly | Decimal, `source_cell`, job totals, reconcile check. No currency / VAT / pence rule; no "which column" (Job 1 summary pulls the reviewer's column); discount has no base. |
| M6 | Sweet spot selection bias | fixed | "fits by types + dates (not by quantities)". Confidence and runner-up not recorded (minor). |
| M7 | Shared-instrument bias in the golden builder | not | Not addressed anywhere. |
| M8 | Merge revision rule | partly | House built from input view only; `source` has revision. "Newer wins, conflicts reported" not stated. |
| M9 | No honest holdout with 4 jobs | fixed | "4 jobs = development set, not holdout". |
| M10 | Judge reuses word Jaccard | fixed | Compare by `line_id` / `house_key`. |
| L1 | Class b mislabelled | not | Diag. 8 still labels later drawing items "class b". In Job 4's study b = a quote line only explained by a later state. |
| L2 | Diagram order | fixed | One order: harvest, audit, sweet spot, key. |
| L3 | rvt-rs arrow | fixed | Removed. |
| L4 | Job counts disagree | fixed | One sentence. ("Minimum 12" has no split; minor.) |
| L5 | Missing from the map | partly | Contract versions, input view, IAM: in. Golden index and end-to-end judge: still out. |
| L6 | Reviewer re-measure as noise floor | not | Not mentioned. |

### Where I disagree with review 1

- **H2, "the producer owns the contract".** Right long term, wrong now: the producer may not change until its 60%
  target. A consumer-driven contract is better here: this repo writes the fit-out quantity shape it needs (v0, with
  tests on mock data); builders-takeoff implements it later as its fit-out view map. Ownership moves to takeoff at
  the first tag.
- **H4, write-once by IAM / object lock.** Over-built for 4 development jobs, and it fights ADR 0051 rule 7
  (removal on request). Cheaper and enough: content-addressed keys (sha256 in the object name) and an index in git
  that holds only ids and hashes (no numbers, so ADR 0051 rule 6 holds). Any edit is then visible.
- **H1 (b), eval IAM role now.** With no holdout, the answers are already known to everyone who tunes. What matters
  now is that an *automated run* cannot read them. A run with the hook off and no `private/jobs/` gets most of the
  value. Build the role split when the first holdout job arrives.
- **Refinement, "layer is a view attribute".** Review 1 was right; v2 went the other way (F2).

## 2. Findings, ranked

### HIGH

**F1. The contract cannot exist for months, and v2 has no interim path.** builders-takeoff is frozen until 60%
quantity right and 60% money right across its work set (`architecture/design/evals.md`, target of 12 Dec). Its
house today is house.v1, model-filled, house-builder focus lists, `{t}` a fixed list of 11 masonry/stud kinds, no
JSON Schema, vocab v1 to v3 in about a week. Every fit-out addition (`{sys}`, type register, edges, scope, input
view instead of `latest()`) is a change to that repo. So house.v2 is blocked, and every v2 diagram depends on it.
*Fix:* split the answer key from the house. (a) **Answer key v0 is vocabulary-neutral**: each line keyed by the
job's own type reference (code + sheet + revision), storey or `*`, faces, layer, unit, sides. This repo owns it now.
(b) **Binding** = a separate file per (answer key, vocab version, view-map version) mapping each key line to house
keys and a combine rule. Made by code, regenerable, never hand-edited. (c) This repo writes a `fitout-qty.v0`
shape (consumer-driven) as the requirement for takeoff's future fit-out view map.

**F2. The data model regresses on review 1 in four places.**
- `house_key = family · type_key · storey · layer` puts layer in the house. In takeoff the house holds faces, and
  layer belongs to the measure (qty-map v5, ADR 0052). One wall area then exists 3-5 times in the house (board,
  skim, paint ...), which breaks "parts never overlap" and the count-once rule.
- `EstimateLine.view_line_ids 1..*`: prelims, provisional sums, BWIC, allowances, design items and discount have no
  view line. Must be 0..*.
- No `rate` and no nullable `qty` on `EstimateLine`. Rate-only lines and whole schedules of rates (Job 3 has two
  schedule-of-rates sheets; Jobs 1, 2, 4 have rate-only lines) cannot be held. The estimate test (M1) is a rate
  test, so it needs the rate.
- `combine = identity · sum · unmapped` is too weak. qty-map v5 already uses `add` and `minus` (net of openings).
  Job 3's wall paint is a weighted sum of partition types by sides. Also `unmapped` with `house_keys 1..*` is a
  contradiction.
*Fix:* layer on the view line, not in the house key; `view_line_ids 0..*`; `qty` and `rate` nullable,
`rate_only` flag; combine = `{add: [(key, weight)], minus: [(key, weight)]}` or `unmapped` with 0 keys. Mermaid
fix A below.

**F3. Answers still reach runs through `review/` and local copies.** `context.md` and `audit.md` hold the quote's
type list, line counts, per-line quantities and, for Job 3, money. The hook pulls them into every session and tells
it to read them. Scratchpad folders hold full quote copies. Diag. 6 draws `review/` as harmless "notes".
*Fix:* (a) move every quote fact out of `context.md` / `audit.md` into `golden/B-00x/notes/` (never synced);
`context.md` keeps input-side facts only. (b) An eval run sets one env var that turns the hook into a no-op and
refuses to start if `private/jobs/` or a quote copy exists on disk. (c) Eval runs never in a container that did
harvest work. (d) No project memory note holds job facts.

**F4. The input view leaks the answer.** It is chosen from the quote (diag. 8: "issues ≤ 2, in scope"). File
selection by date and revision is fine: that is what the firm had. "In scope" is not: scope (excluded, by others,
add-on left out) is part of the answer. Annotations are a second leak: Job 3's section sheets carry measured storey
heights (likely the firm's own; guess), Job 3's mark-ups carry the main contractor's areas, Job 4's fire sheets carry
186 door count marks added after the quote. And the eval role reads all of `input/`, so the view is advice only.
*Fix:* input view = file list by date/revision only, never scope from the quote. Materialise it as a copy under
`eval/B-00x/vN/input/` with annotations stripped (both hashes in `build.json`). The eval role reads only `eval/`.
Report that this is easier than real life (real tenders arrive with later and earlier sheets mixed).

### MEDIUM

**F5. Only one of the 4 jobs can give quantity keys at a sweet spot.** Job 1: quote type numbers come from an earlier
revision not in S3 (two types re-assigned); quantities exist but the drawings they fit do not. Job 2: post-tender
revision using information not in the pack; quantities mostly typed, no workings. Job 3: the quote names its basis
(the P01 wall type mark-ups and Addendum 1, in the pack); quantities present; later returns missing. Job 4: quantity
and rate columns cleared; type-level and line-money only. *Fix:* say per job what each key can score: Job 1 type
level by title alias (or left out until Q11 answered); Job 2 quantities, many lines fit c; Job 3 quantities; Job 4
type coverage and line money only. Put this in `golden.vN.json`.

**F6. Edges and openings are under-modelled.** `Edge` has only `kind`. Real lines: bulkheads per adjacent ceiling
type with a girth band (Job 4), bulkheads job-wide in m (Job 3), shadow gaps (Job 1), extra-over deflection heads
rate-only (Job 3), low- and high-level strips (Job 3). `Opening` has `host_type_key, width_band`, but the bands
differ per quote (Job 3: single up to one width and weight, double up to another; Job 4: three width x height bands
plus "entrance door"), and Job 2 prices door install by the *door type* code. *Fix:* the house stores raw facts
(edge: host type, length, girth; opening: host type, door type ref, structural width, height, leaves, fire rating).
Bands are a view rule, per job, in the binding. Add `extra_over` as a kind on view lines.

**F7. Quantity shape: one unit per house key is not enough.** A partition is length x height. Job 4 prices office
walls in lm, others in m2; Job 2 uses three heights on one storey (partition slab-to-slab, paint, making good).
*Fix:* store run length and height (with basis and source) per type and storey; area is derived; the view picks
unit and height basis. In the key, record the firm's height and `qty_basis`.

**F8. Scoring double counts and hides coupling.** Diag. 9 feeds "quantity right per house_key" into both judges.
If any headline adds them, one house error is counted two or three times. And both views share one map: a vocab
change (v1 to v3 changed gross/net) moves fit-out numbers with no fit-out change. Diag. 9 also has no answer key in
it. *Fix:* three separate, never-summed scores, each blaming one stage: (1) house: quantity right at house-key grain,
only where the binding is identity or a weighted sum; (2) view: given the house, did the map build the line (coverage,
mapping error); (3) estimate in isolation: rates on fixed quantities (money right, rate error). End-to-end: money
error = qty error x firm rate + rate error x firm qty. Contract tests in this repo on mock house fixtures catch map
drift on every pin move. Mermaid fix C.

**F9. "Estimate on fixed quantities" needs a path that does not open the key.** Pricing in isolation needs the
key's quantities; the eval role may not read `golden/`. *Fix:* the golden builder writes a
`fixed-quantities.json` (line ids, units, quantities; no rates, no money, no fit) into `eval/B-00x/vN/`. Gate it on D3.

**F10. Two golden systems for the same B-00x jobs.** builders-takeoff keeps its golden/ideal sets on the laptop
(ADR 0019, 0020) with kind tags (ADR 0048) and area tags (ADR 0052), and ADR 0051 plans a B-00x gate test there.
v2 builds a second golden for the same jobs here. They will disagree. *Fix:* one key per job, one schema, both
judges read it. Add to D1: "golden builder here, and takeoff's B-00x tests read our key".

**F11. Governance is a tag and nothing else.** Missing: a version set per score (house schema, vocab, view map,
answer-key schema, binding, judge); a rule for what invalidates what. *Fix:* answer key changes only on new quote
facts or a correction (vN+1). A vocab or view-map change makes a new binding, never a new key. A judge change makes
a new score series. `build.json` and each score row record the whole version set. Removal on request (ADR 0051
rule 7) must cover `golden/` and `eval/`, which now sit outside the job folder (ADR 0003 chose the job folder for
exactly this reason): record that in an ADR, and keep delete possible (no compliance-mode lock).

**F12. Class d has no home; M7 not handled.** The key is built from quote lines; d items are drawing items. And if
the golden builder finds d items with the same readers the runtime uses, a shared blind spot is never scored.
*Fix:* d list stored in the key (`fit: d`, type ref, sheet, tag count), made by tag search and checked by eye per
job; reader output may set `fit` only, never a quantity; reader pin in `build.json`.

### LOW

**F13. Diagram faults** (fixes below): diag. 1 leaves the two views outside both repos, so who runs them is unclear;
diag. 2 omits the estimate-side schemas; diag. 4 `unmapped` with `1..*` keys; diag. 6 has no `eval/` input copy, no
runtime output store, and `review/` shown as safe; diag. 8 class b label (L1); diag. 9 has no answer key and feeds
one score into two.

**F14. Scope enum too small.** Job 1 has about 21 walls marked "type A, or type B if required, TBC on site", and
areas on hold. Add `alternative` and `on_hold` to scope, and `option` to position.

**F15. Money column provenance.** Job 1's summary pulls the reviewer's column; Job 4's total uses a formula for a
discount; Job 3 has OH&P "included"; Job 2 has one item both above and below the line. Reconciliation must name the
column, and list each exception in `build.json`.

## 3. Real quote line shapes through v2

Generic shapes from the 4 private quotes. No names, codes, quantities or prices.

| # | Shape (jobs) | Lands in v2 | Home? |
|---|---|---|---|
| 1 | Wall type per storey; first layer carries qty and all-in rate, other layers "included" (Job 1) | House: partition/lining cell per type and storey. View: fit-out line, layer = whole. NRM 1 view: 2.7 + 3.1 per layer | Yes, once layer leaves the house key (F2); included layers need `included_in` |
| 2 | Type per storey as length x height, other trades (paint, making good) at different heights (Job 2) | One qty + `height_basis` per key | Partly: needs run length + height per basis (F7) |
| 3 | Type for the whole job, one office type set in lm (Jobs 3, 4) | View sum over storeys | Partly: lm needs length (F7) |
| 4 | Wall paint = sum of partition types times their sides (Job 3) | `combine: sum` | **No**: needs weights (F2) |
| 5 | Edges: bulkheads by adjacent ceiling type and girth band; shadow gap; EO deflection head rate-only; strips (Jobs 1, 3, 4) | `Edge.kind` | Partly: no host type, girth, extra-over (F6) |
| 6 | Openings: forming openings by width / weight band; door install by door type; ply lining per door through a wall type (Jobs 1-4) | `Opening host_type_key, width_band` | Partly: bands differ per quote, door type missing (F6) |
| 7 | Priced lines below the total; one item both above and below (Jobs 1, 2) | Key: position | Key yes; runtime no (no position on `EstimateLine`) |
| 8 | Provisional sums, BWIC provisional, risk allowance; making good sometimes measured, sometimes "assumed" (Jobs 1, 2, 4) | `JobTotals.provisional_sums`; measured making good via scope = existing | Mostly; prov sums need line identity, not one field |
| 9 | Discount as % of subtotal by formula (Job 4) | `JobTotals.discount` | Partly: no base |
| 10 | Rate-only lines and schedules of rates by girth (Jobs 1-4) | nothing | **No**: no rate field (F2) |
| 11 | Prelims itemised, in weeks (Jobs 1, 2, 3); OH&P "included" (Job 3) | `JobTotals.prelims`, `ohp` | Partly: items and week unit lost |
| 12 | Exclusions, "by others", clarifications answered by email (Jobs 3, 4) | Key position; house scope | Key yes; runtime has no note line |
| 13 | "Type A or type B, TBC on site"; on-hold areas (Job 1) | nothing | **No** (F14) |
| 14 | Other trades: floor build-up types, door install, skirting by type (Jobs 1, 2) | `{sys}` "types" (walls, linings, ceilings only) | Partly: `{sys}` must cover floors, skirtings, doors |
| 15 | Lines priced from information outside the pack (Jobs 1, 2) | fit c | Yes, with `qty_basis: outside` |

Three shapes have no home (4, 10, 13); most others need small additions. The view idea holds; the classes do not yet.

## 4. Smallest first slice (no change to builders-takeoff)

```mermaid
flowchart LR
    s0["0 hygiene<br/>quote facts out of context.md<br/>hook off in eval runs"] --> s1["1 answer-key.v0 schema<br/>vocab-neutral, mock tests,<br/>reconcile check"]
    s1 --> s2["2 golden builder, one job<br/>Job 2: small, has qty,<br/>every position kind"]
    s2 --> s3["3 key judge<br/>type coverage + qty right<br/>by type x storey, by line_id"]
    s3 -.->|"after D3"| s4["4 estimate in isolation<br/>fixed-quantities.json,<br/>rates from mock build-ups"]
    s3 -.->|"after takeoff tag"| s5["5 binding to house.v2<br/>contract tests on mock house"]
```

0. **Hygiene (hours).** Move quote facts from `review/` notes to `golden/B-00x/notes/`; one env var makes the hook a
   no-op for eval runs; eval runs refuse to start with `private/jobs/` present.
1. **`answer-key.v0` JSON Schema** (stdlib validator, as takeoff's review.v0). Line: `line_id, quote_cell
   (file sha256, sheet, row, column), section, description_hash, unit, qty?, rate?, money?, rate_only, fit, kind,
   position, type_ref (code, sheet, rev), storey|*, faces, layer, sides, qty_basis, firm_height?, included_in?`.
   Plus d list, type alias table, job totals with base, reconciliation in code. Mock tests only.
2. **One job, Job 2** (13 PDFs, about 80 priced lines, three trades, below-line items, a duplicate, a provisional
   sum, prelims, a single sweet spot = the pack with post-tender lines as fit c). Write `golden/B-00x/v1/` +
   `build.json`; hashes and ids into a git index. Job 3 second (schedules of rates, sides, bands).
3. **Key judge**: given any output in the key's shape (for example a Claude take-off of the input view, run in this
   repo as a trial), score type coverage and quantity right at type x storey, d neutral. Take-off evals are inside
   ADR 0051's purpose.
4. **Estimate in isolation** only after D3: `fixed-quantities.json`, rates from ADR 0002 mock build-ups.
5. **Binding to house.v2** only when takeoff tags it: binding files per vocab version, contract tests on mock
   houses. Until then send takeoff the `fitout-qty.v0` shape as a requirement, nothing more.

## 5. Cut or defer

| Cut / defer | Why | Until |
|---|---|---|
| IAM eval/judge roles, object lock | Dev set only; answers known to tuners; lock fights removal | First holdout job |
| NRM 1 view for fit-out jobs | The firm prices by type; takeoff already has its NRM 1 judge | A fit-out NRM question from Florin (Q5/Q6) |
| RVT / IFC / DWG readers in the map | Job 4's model is older than its drawings; bid input mostly PDF (takeoff P121) | A job that needs them |
| General sweet-spot algorithm | Job 3 states its basis; Job 4 done by hand; Job 1 has none; Job 2 is post-tender | 5+ jobs |
| House class diagram detail (subclasses, zones) | Not buildable until takeoff unfreezes | Takeoff tag |
| End-to-end judge | Needs house.v2 | Takeoff tag |
| 20-job target text | Not a design item | Firm agreement |

## 6. Mermaid fixes

### A. Data model (replaces diagrams 3 and 4)

```mermaid
classDiagram
    class HouseCell {
        house_key  "family · sys · storey"
        run_m
        height_m
        height_basis
        area_m2  "derived"
        scope  "new · existing · by others · excluded · alternative · on hold"
        source  "sha256 · page · rev"
    }
    class TypeRegister {
        sys
        type_ref  "code · sheet · rev"
        buildup  "layer · product · thickness · sides"
    }
    class EdgeCell {
        kind
        host_sys
        length_m
        girth_band
    }
    class OpeningCell {
        host_sys
        door_type_ref
        width_mm
        height_mm
        leaves
        fire
    }
    class ViewLine {
        line_id
        view  "nrm1 · fitout"
        layer
        unit
        add  "0..* (house_key, weight)"
        minus  "0..* (house_key, weight)"
        extra_over
        qty
    }
    class EstimateLine {
        line_id
        view_line_ids  "0..*"
        qty  "nullable"
        rate  "Decimal, nullable"
        money  "Decimal, nullable"
        rate_only
        position  "in total · below line · excluded · by others · option · note"
        included_in  "nullable"
    }
    class JobTotals {
        subtotal
        prelims_lines  "0..*"
        ohp  "base stated"
        discount  "base stated"
        total
    }
    TypeRegister "1" --> "*" HouseCell
    HouseCell <.. ViewLine : add / minus
    EdgeCell <.. ViewLine
    OpeningCell <.. ViewLine
    ViewLine "*" --> "*" EstimateLine
    EstimateLine "*" --> "1" JobTotals
```

### B. Storage and access (replaces diagram 6)

```mermaid
flowchart LR
    subgraph S3["S3"]
        inp[("jobs/B-00x/input/")]
        nts[("jobs/B-00x/review/<br/>input-side notes only")]
        gold[("golden/B-00x/vN/<br/>key · d list · build.json<br/>notes with quote facts")]
        evl[("eval/B-00x/vN/<br/>input view copy, annotations stripped<br/>fixed-quantities.json (after D3)")]
        ans[("quote/ · overnight*/")]
        out[("runs/RUN/<br/>run output")]
    end
    idx[["git: golden index<br/>ids + sha256 only"]]
    gb["golden builder"] --> gold & evl
    gb -. reads .-> inp & ans
    gold -.-> idx
    sess["work session<br/>(hook sync)"] <--> nts
    ev["eval run<br/>hook off, no private/jobs"] --> evl
    ev --> out
    ev -. "no access" .-x gold
    ev -. "no access" .-x nts
    jd["judge"] --> gold & out
```

### C. Scoring (replaces diagram 9)

```mermaid
flowchart LR
    key[("answer key")] --> bind["binding<br/>(per vocab + view map)"]
    house["house cells"] --> s1["1 house: qty right<br/>where binding is identity<br/>or weighted sum"]
    bind --> s1
    view["view lines"] --> s2["2 view: coverage,<br/>map error given the house"]
    key --> s2
    fq[("fixed quantities")] --> price["pricing"] --> s3["3 estimate in isolation:<br/>rate error, money right"]
    key --> s3
    s1 & s2 & s3 --> rep["report side by side,<br/>never summed"]
    d["fit d"] --> neu["neutral"]
```

### D. Sweet spot (replaces diagram 8; fixes L1 and F4)

```mermaid
flowchart LR
    d1["issue 1"] --> d2["issue 2"] --> d3["issue 3"]
    q1(["quote v1"]) -. "codes, titles, dates" .-> d2
    d2 --> iv[("input view:<br/>files by date and revision,<br/>annotations stripped,<br/>no scope from the quote")]
    d3 -.-> later["later-state items:<br/>not in the view"]
    q1 -. "line only explained by issue 3" .-> b["fit b: not scored"]
```

## 7. Open questions for Florin

1. Accept a vocabulary-neutral answer key now, with house.v2 binding later (F1)?
2. Accept that only Job 2 and Job 3 can give quantity keys; Job 4 type and line money only; Job 1 left out until the
   firm sends the drawing set it priced from (F5)?
3. Defer IAM roles and object lock until the first holdout job; use hashes in git instead (F11)?
4. One golden per B-00x job, read by both repos' judges (F10)?
5. D3 still decides whether step 4 runs.
