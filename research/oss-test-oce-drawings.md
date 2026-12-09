# Can OpenConstructionERP read our drawings? A live test

Date: 9 Dec 2026. Work item W2.27. Tool: OpenConstructionERP (OCE) v20.7.1, AGPL-3.0, code read and run on
9 Dec 2026 in a private scratch folder. We called OCE's own functions; no OCE code is copied here
(see [code study](oss-study-estimating.md) for its data model and pricing).

**Question.** Give a tool the drawings of a past job. Does it produce wall metres, room areas and door counts close
to what the firm actually quoted? If not, what can our own take-off learn from it?

**Inputs (private).** 4 real past jobs of an interior fit-out subcontractor, called job A to D here: 30 plan sheets
(A: 3, B: 8, C: 5, D: 14) and the firm's quotes. Drawings, quotes and every result file stay in the firm's private
S3 bucket, prefix `overnight2/oce/model-tests/2026-12-09/`, with a README per run. Nothing from them is in git.
Only percentages are given below.

---

## 1. How OCE turns a drawing into a quantity

```mermaid
flowchart TD
  U[Estimator uploads PDF] --> T[Plain code: read text and tables per page]
  T --> S[Plain code: find '1:50' in the title block]
  S --> C{Estimator confirms scale<br/>or draws a known length}
  C --> R[Suggestion makers]
  R --> V[PDF stored lines:<br/>boxes = areas, long lines = lengths,<br/>repeated small shapes = counts]
  R --> X[Scans: image code<br/>finds rooms and long edges]
  R --> A[AI reads a picture:<br/>rooms, symbols, scale]
  A --> K[Code checks the AI answer:<br/>drop bad shapes, scale sanity band]
  V --> P[Proposals: confidence + reason<br/>top 40 shown]
  X --> P
  K --> P
  P --> H{Estimator: accept, edit, reject}
  H -->|accepted| M[Measurement]
  H -->|rejected| Z[Kept as rejected,<br/>colleagues see the same queue]
  M --> B[Linked to a bill line:<br/>quantity flows into the price]
  P -. any unchecked .-> G[Bill push blocked]
  B --> D[New revision: compare drawings,<br/>show change and cost impact]
```

- **Scale comes first, from text.** A plain-code parser reads scale notes such as "1:50" from the page text and
  offers the best one. A scale the estimator sets beats anything the AI read. An absurd scale is dropped, not used.
- **Three suggestion makers.** The PDF's stored lines (closed boxes and loops become areas, the longest 30% of
  straight strokes become lengths, 3 or more same-size small shapes become a count); image code for scanned sheets;
  an AI picture reader with code checks on its answer.
- **Everything is a proposal.** Each has a confidence and a plain reason ("closed rectangle in the vector layer").
  The screen shows at most 40, best first.
- **Count by example.** The estimator clicks one symbol; code finds every shape of the same width, height and corner
  count.
- **Human in the loop is the design, not an extra.** Proposals are saved as "proposed". A person accepts, edits or
  rejects each one. A bill cannot be pushed while any proposal is unchecked. Only an accepted measurement reaches a
  bill line.

OCE does **not** know wall types, does not join strokes into walls, and builds no building model.

## 2. How the investigation went

```mermaid
flowchart LR
  R1[1. AI reader as shipped] --> R2[2. Ask for metres<br/>per wall type]
  R2 --> R3[3. Tuned: sheet pass +<br/>3x3 detail tiles]
  R3 --> R3b[3b. Same answers,<br/>true scale]
  R3b --> R4[4. Stronger model]
  R4 --> R5[5. OCE plain code,<br/>no AI]
```

Each step kept OCE's mechanism (picture to model to code checks) and changed one thing. Every step was scored
against the quote and against our own scratch measure from PDF lines. Models were Claude Sonnet 4.6 and Opus 4.6
on AWS Bedrock (eu-west-2).

| Step | What changed | Cost | Result |
|---|---|---:|---|
| 1 | Nothing: OCE prompt, one picture shrunk to about 1,568 px | $1.07 | Scale within 15% on 1 of 30 sheets; 0.14x to 3.3x off on the rest, none on 6. No walls. Unusable |
| 2 | Prompt asks for metres per wall type | $1.41 | Lengths unreliable; job C gave no lengths at all |
| 3 | Sheet pass reads scale and legend; 3x3 tiles at full detail draw walls as lines; legend fed to each tile | $5.47 | Model misread paper size on 7 sheets and "As indicated" on 1, so 3b |
| 3b | Step 3 answers re-scored at the true printed scale | $0 | Total wall vs quote: A -1%, B -27%, C -22%. Error per wall type: 60%, 27%, 279% |
| 4 | Step 3 with Opus 4.6 | $6.73 | Not better. Totals A -10%, B -47%, C -75%. Per type 62%, 53%, 83%. Stopped by the daily token limit after 27 sheets |
| 5 | OCE's own plain code, no AI | $0 | Scale right on 21 of 30, blank on 9, never wrong. Lines: every long line (dimensions, grids, furniture, walls), about 30x the quoted wall on job A, no types |

Our own scratch measure for comparison: totals A -25%, B +7%, C -57%; error per type 48%, 46%, 48%.
Room areas from the AI were about twice the quoted ceilings in every job. Job D's quote has only money, no
quantities, so it is scored on cost and counts only. Prices per token are Anthropic list prices; Bedrock's own price
is not confirmed.

**A second finding: the quotes are not drawings-only.** Each job's quote has lines that no drawing shows: work
"not on drawing", items "requested via email", scope cut "as advised in a meeting", a large re-skim area on no
sheet, a discount for other materials. So no tool can match those quotes from drawings alone. A fair score splits
quote lines into "drawn" and "off-drawing" first. The firm is asked to confirm the quotes are final, adjusted prices.

## 3. Lessons

1. **Measuring by pointing at a picture is the weak step.** Bigger pictures (tiles) helped; a stronger model did
   not. Lengths should come from the PDF's own lines, or plain image code on scans.
2. **Read the scale with plain code from the sheet text**, then have the estimator confirm it. The AI got it right
   on 1 of 30 sheets; plain code on 21 of 30 and never wrong. Watch for "1:50 @ A1" printed on an A0 sheet and
   "As indicated".
3. **Use the AI for words, not geometry:** the legend, wall type tags, room names, notes.
4. **Every number is a proposal** with a confidence and a reason, saved, reviewable, and shared by the team.
5. **Block the price until every proposal is checked.** That is what lets OCE get away with simple geometry.
6. **Count by example** (click one symbol, find all) is cheap and worth copying.
7. **Link each quantity to its quote line**, so a changed quantity changes the price; compare revisions and show
   the cost of the change.
8. **Our take-off is ahead on geometry** (it joins lines into walls by type). OCE is ahead on the human workflow
   around it. Copy the workflow, keep our geometry.

## Sources

- OCE v20.7.1 backend, read 9 Dec 2026: `takeoff/plan_read.py` (AI reader, render size, scale checks),
  `takeoff/scale_detect.py` (scale from text), `takeoff/recognize.py` (PDF lines, count by example),
  `takeoff/raster_recognize.py` (scans), `takeoff/service.py` (how they are called, proposals, bill link).
- Run files, scores and logs: the firm's private S3 bucket, prefix above, 9 Dec 2026.
