# Can Bidwright read our drawings? A live test

Date: 9 Dec 2026. Work item W2.28. Tool: Bidwright, commit 9cc8dfc, AGPL-3.0, code read and run on 9 Dec 2026 in a
private scratch folder. We called Bidwright's own functions and used its own prompt; no Bidwright code or prompt
text is copied here (see [code study](oss-study-estimating.md) for its data model and pricing, and the
[OCE test](oss-test-oce-drawings.md) for the same test on OpenConstructionERP).

**Question.** Same as the OCE test. Give the tool the drawings of a past job. Does it produce wall metres by type
close to what the firm quoted? If not, what can our own take-off learn from it?

**Inputs (private).** The same 4 past jobs of an interior fit-out subcontractor, A to D, 30 plan sheets. Results
are in the firm's private S3 bucket, prefix `overnight2/bidwright/model-tests/2026-12-09/`, with a README. A
non-AI test of Bidwright's web app (PDF ruler, CAD layers) was done on 8 Dec in the same bucket. Only counts and
percentages are given here.

---

## 1. How Bidwright turns a drawing into a quantity

```mermaid
flowchart TD
  U[Estimator uploads PDF] --> I[AI ingest reader:<br/>one picture, one long prompt]
  I --> IX[Text, title block, notes,<br/>key quantities, parts rows]
  IX --> SRCH[Searchable project knowledge<br/>for the agent]
  U --> AG[AI agent with tools]
  AG --> RP[Read page overview<br/>and zoom tiles with text]
  AG --> SC[Detect scale:<br/>'1:N' in text + dimension-line check]
  SC --> CAL{Estimator calibration<br/>kept over the AI's}
  CAL --> ME[Measure: agent picks points,<br/>code snaps them to PDF lines]
  AG --> CO[Count symbols from a template]
  ME --> PK[Pickup: saved mark<br/>with source and quantity]
  CO --> PK
  PK --> ROW[Linked to a priced row:<br/>quantities summed, explicit unit conversion]
  ME -. sheet over 2,000 paths .-> TD[Too dense:<br/>no snap, no trace, no dimension check]
```

- **Two AI paths.** The ingest reader describes a whole sheet in one call. It indexes the drawing; it does not
  measure. The takeoff agent is Claude driving tools: read, zoom, detect scale, measure, count, save.
- **Plain code does the geometry.** The agent gives points; code snaps them to the PDF's own lines, traces
  connected runs and turns points into metres with the calibration.
- **Scale has two checks.** Text such as "1:50", and printed dimensions whose ticks sit on a measured line. If they
  disagree, the tool reports the conflict and does not average.
- **The human stays in charge of scale.** A saved estimator calibration is reused and kept over any AI guess. A
  detail can have its own scale.
- **Every quantity is a saved mark with its source.** A priced row sums the marks linked to it. Waste and
  allowances stay separate from the measured quantity.
- **Hard limits.** Above 2,000 drawn paths or 10,000 segments on a sheet, snap, trace and the dimension check stop
  and answer "too dense".

## 2. How the investigation went

```mermaid
flowchart LR
  A[Read the AI code:<br/>reader prompt, agent tools,<br/>takeoff skill] --> B[Plain-code scale finder<br/>on 30 sheets, $0]
  B --> C[AI reader on the 16<br/>sheets with a quote, $2.01]
  C --> D{Run the agent?}
  D -->|tools refuse our sheets| E[Not run: it would repeat<br/>our earlier tiles test]
```

| Step | What we ran | Cost | Result |
|---|---|---:|---|
| 1 | Bidwright's own scale code: "1:N" from page text, plus the dimension-line check | $0 | Scale right on 24 of 30, blank on 6, never wrong. Dimension check found nothing: 29 of 30 sheets refused as too dense |
| 2 | Count drawn paths on our sheets | $0 | About 3,900 to 117,000 paths per sheet against the 2,000 limit |
| 3 | Bidwright's ingest prompt, unchanged, on Sonnet 4.6 (Bidwright's default is Gemini) | $2.01 | Scale right on 15 of 16. Wall-type key read on 15 of 16. Wall metres by type on 0 of 16: its "lengths" are board and stud thicknesses or single printed dimensions |
| 4 | Takeoff agent | not run | Snap and trace refuse our sheets, so the agent would pick wall ends by eye from tiles. That is step 3 of the OCE test. Guessed cost $10-20 for 30 sheets |

**Compared with OCE.** Plain-code scale: Bidwright 24 of 30, OCE 21 of 30, both never wrong. Neither gives wall
metres by type on real sheets. Bidwright's agent design is the richer one (tools, snapping, saved marks with
sources), but its geometry limits are set for small, simple sheets.

## 3. Lessons

1. **Scale from text works and is safe.** Two tools, two parsers, no wrong answers. Ours should do the same, then
   ask the estimator to confirm.
2. **Cross-check scale with printed dimensions.** A good idea, but UK drawings print bare numbers ("1052"), not
   "1052mm". Our check must accept bare numbers in millimetres.
3. **Plan for big sheets.** Real fit-out sheets have tens of thousands of paths. Filter by layer, colour or line
   weight first, or work on a crop, before any geometry.
4. **The AI picks, code measures.** Let the model point at a wall; let code snap, trace and turn it into metres.
5. **A one-shot reader is an index, not a take-off.** Use it to read the title block, scale, wall-type key and
   notes, which it does well. Not for quantities.
6. **Every number is a saved mark with its source,** linked to the priced row, with waste kept apart. Same lesson
   as OCE: the human check is the product.
7. **Score against drawn work only.** As in the OCE test, quotes include off-drawing items.

## Sources

- Bidwright, https://github.com/braedonsaunders/bidwright, commit 9cc8dfc, files read 9 Dec 2026: the ingest
  prompt in `packages/ingestion/src/drawing-providers/gemini.ts`; agent tools in
  `packages/mcp-server/src/tools/vision-tools.ts` and `takeoff-tools.ts`; geometry and its limits in
  `packages/vision/python/tools/pdf_takeoff.py`; scale text parser in
  `apps/api/src/services/titleblock-scale-service.ts`; takeoff skill in
  `apps/api/src/services/agent-skills/pdf-takeoff.md`.
- Bedrock Sonnet 4.6, eu-west-2, 9 Dec 2026. Cost from token counts at list price; Bedrock price not confirmed.
- Results: private S3, prefix above.
