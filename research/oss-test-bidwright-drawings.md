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
  C --> D{Fair? Audit}
  D --> F[Limits lifted:<br/>scale check, trace]
  D --> G[Reader again:<br/>whole PDF, thinking on]
  D --> H[Agent emulated:<br/>its skill and tools]
```

| Step | What we ran | Cost | Result |
|---|---|---:|---|
| 1 | Bidwright's own scale code: "1:N" from page text, plus the dimension-line check | $0 | Scale right on 24 of 30, blank on 6, never wrong. Dimension check found nothing: 29 of 30 sheets refused as too dense |
| 2 | Count drawn paths on our sheets | $0 | About 3,900 to 117,000 paths per sheet against the 2,000 limit |
| 3 | Bidwright's ingest prompt, unchanged, on Sonnet 4.6 (Bidwright's default is Gemini) | $2.01 | Scale right on 15 of 16. Wall-type key read on 15 of 16. Wall metres by type on 0 of 16: its "lengths" are board and stud thicknesses or single printed dimensions |
| 4 | Dimension check and trace with every density limit lifted | $0 | Runs in seconds. Dimension check still never right (it only finds scale-bar labels such as "2m"). Trace from a wall runs into everything joined to it: mostly 50 to 370 m per seed, hundreds of branches, no wall type |
| 5 | Reader again, fair to Bidwright's setup: whole PDF (text and lines, not a picture), thinking on, 32k output | $3.10 | Same answer: scale right on 14 of 16 (1 reply not valid JSON), wall-type key read, wall metres by type on 0 of 16 |
| 6 | Takeoff agent, emulated: Sonnet 4.6 with Bidwright's skill text and the same tools, running Bidwright's own Python; page set to its true scale, as a human would | $11.31 | Job A, 2 sheets. Two runs at $3 a sheet: read tiles only, 0 walls saved. One run at $7 on the small sheet: 50 turns, 28 test measures, 0 walls saved, then stopped by the model's daily token limit |

**Compared with OCE.** Plain-code scale: Bidwright 24 of 30, OCE 21 of 30, both never wrong. Neither gives wall
metres by type on real sheets. Bidwright's agent design is the richer one (tools, snapping, saved marks with
sources), but its geometry limits are set for small, simple sheets.

**Is the test fair?** We checked each setting against Bidwright's own code and against the OCE test.

- *Version.* Commit 9cc8dfc is the latest upstream commit on 9 Dec 2026.
- *Reader input.* The first run sent a picture; Bidwright sends the whole PDF. Rerun with the PDF and thinking on
  (step 5): no change. The model is Sonnet 4.6, not Bidwright's default Gemini; Gemini is not tested, as that
  would send the firm's drawings to another provider.
- *Blank scales.* 5 of the 6 are job C, which writes "1.50" with a dot; the parser wants a colon. The 6th says
  "As indicated", so blank is right. Bidwright can also read the title block by OCR (Azure); not tested, no key.
- *Layers.* None of the 30 sheets has PDF layers, so layer filtering cannot help.
- *Density limits.* Lifted (step 4): faster than feared, but the answers do not get better. The limit is not the
  real problem; unlabelled UK dimensions and walls joined to everything else are.
- *Agent effort.* OCE got 4 tuned AI steps (about $15) on 30 sheets. Bidwright's agent got 3 untuned runs
  (about $11) on 2 sheets and was cut off by our caps and the daily token limit, not by Bidwright. It used
  prompt caching. A longer run (W2.30, below) got $5 and no turn cap on the small sheet: it saved 47% of the
  quoted metres. So the agent **can measure some walls** once it finds its way, but slowly and at more than $5
  a sheet.
- *Not tested.* Gemini; Azure OCR; Bidwright's own web chat (it would run an agent on the trial server); a run
  with no cost cap, to see if it finishes the sheet.

### Longer agent run (W2.30)

Same emulated agent and sheet as step 6 (job A, the small sheet, about 8.2 m quoted in two wall types). Caps:
$5 for the whole run, 60 minutes. Turn caps lifted.

| Step | Cost | Result |
|---|---:|---|
| First try, stopped by our cost guard (its bound was too loose) | $0.76 | 15 turns, 0 walls |
| Main run | $3.50 | 55 turns, 73 tool calls (35 tile reads, 29 test measures, 4 traces), 6 minutes. 1 wall saved, then deleted |
| Resumed from the saved chat | $0.27 | 5 turns, 4 walls saved, then stopped by the $5 cap |
| Total | $4.53 | 8 minutes. 47% of quoted metres saved: first wall type 59%, second 0% (never mentioned) |

- 2 of the 4 saved walls match our own measure to 0.2% or better. The other 2 (a short leg and a door stub) are
  not in our measure.
- Where it went wrong: 35 tile reads before it measured. Trace found nothing (the sheet is over the density
  limits), and the agent took that to mean the lines were a picture. The page is turned 90°, and it took until
  turn 52 to map tile positions to page positions, so most test measures ran along the wrong axis. It leaned on
  printed dimensions. Two cache misses after old pictures were dropped cost $0.32 and $0.39.
- It never said it was done. At this rate a sheet costs more than $5; how much more is not known.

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
8. **An agent that looks before it measures is slow.** Bidwright's agent spent most turns reading tiles. Ours
   should hand the model a short list of candidate walls from code and ask it to pick and label, not to search.

## Sources

- Bidwright, https://github.com/braedonsaunders/bidwright, commit 9cc8dfc, files read 9 Dec 2026: the ingest
  prompt in `packages/ingestion/src/drawing-providers/gemini.ts`; agent tools in
  `packages/mcp-server/src/tools/vision-tools.ts` and `takeoff-tools.ts`; geometry and its limits in
  `packages/vision/python/tools/pdf_takeoff.py`; scale text parser in
  `apps/api/src/services/titleblock-scale-service.ts`; takeoff skill in
  `apps/api/src/services/agent-skills/pdf-takeoff.md`.
- Bedrock Sonnet 4.6, eu-west-2, 9 Dec 2026, prompt caching on for the agent. W2.30 run on 9 Dec 2026, same set-up. Cost from token counts at list price; Bedrock price not confirmed.
- Results: private S3, prefix above.
