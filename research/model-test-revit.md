# Can we read a Revit model without Revit? A live test on a past job

Date: 9 Dec 2026. Work item W2.29. Job: past job D of an interior fit-out subcontractor (residential, 7 floors).
All job files, the model, outputs and scripts are in the firm's private S3 bucket, under the job's `derived/`
prefix, with a README. Only counts and percentages are given here. No firm, client or file name.

**Question.** A job can come with one of three input levels: a 3D model (best), 2D CAD, or PDF only (worst).
At the best level, can plain code read the architect's Revit model without a Revit licence? Do its rooms, doors
and walls match the job's own drawings and schedules?

**Short answer.** Yes, on this job. An open-source reader turned the Revit 2021 model into IFC in 40 seconds.
Rooms, doors and walls all match the drawings closely. The model's wall type names are the same codes as the
firm's quote lines. That is the link from model to price.

---

## 1. Flow

```mermaid
flowchart TD
  RVT[Revit model<br/>from the tender pack] --> R[rvt-rs reader<br/>open source, no Revit]
  R --> IFC[IFC file]
  IFC --> RM[Rooms: outline, area]
  IFC --> DR[Doors: count per floor]
  IFC --> WL[Walls: plan outline,<br/>length, type code]
  RM --> C1{Check vs architect's<br/>room schedule}
  DR --> C2{Check vs door schedules}
  WL --> REG[Line up with the<br/>GA plan PDF, per floor]
  REG --> C3{Model walls on<br/>drawing walls?}
  WL --> Q[Metres per wall type]
  Q -.same codes.-> QL[Quote lines]
```

## 2. Steps

| Step | What | Result |
|---|---|---|
| 1 | DDC converter (approved for evaluation) on the model | Failed: 51,037 of 52,571 elements had no category; 2 walls, 0 rooms. Structural model refused ("unknown worksharing flag"). |
| 2 | Searched GitHub for a Revit reader | Found rvt-rs: a clean-room Revit reader in Rust, Apache-2.0. Revit 2021 support marked experimental. |
| 3 | Built rvt-rs from source (Florin approved) | Build 9 minutes. |
| 4 | Model to IFC (`--large-model` needed: one stream is 503 MB) | 40 s, 21.6 MB IFC. 10 storeys, 2,105 walls, 276 doors, 304 rooms, 109 windows. |
| 5 | Rooms vs the architect's room schedule | See 3.1 |
| 6 | Doors vs the internal and external door schedules | See 3.2 |
| 7 | Walls lined up with the GA plan PDFs (1:100), all 7 floors | See 3.3 |

## 3. Results

### 3.1 Rooms

- 295 of 304 rooms match the schedule by room number.
- Total area: model 2,504 m2, schedule 2,564 m2. The model is about 2% under.
- Per room: median error 4.7%; 55% within 5%; 71% within 10%.
- The worst misses are small stores and shafts.
- Caveat: the schedule was issued months before the model was last saved. Some difference is design change, not
  reader error. Room area here is the plan outline of the IFC space.
- Room outlines placed on the PDF plans land on the drawn rooms (checked by eye on one floor).

### 3.2 Doors

- Model 276. Schedules 256 (223 internal, 33 external).
- Per floor the model has 1 to 7 more. Lift doors and roof hatches explain part of it.

### 3.3 Walls

Method: each model wall becomes its plan rectangle. The rectangles are lined up with the plan PDF: scale 1:100,
the main wall angle, a 90-degree turn search and a mirror search, then a best-overlap shift. Plain code only.

| Floor | Line-up score | Model walls | Model wall length on drawing ink | Thick drawing lines with a model wall |
|---|---|---|---|---|
| B1 | 0.76 | 137 | 99.3% | 82% |
| 00 | 0.63 | 370 | 93.7% | 89% |
| 01 | 0.76 | 324 | 99.3% | 89% |
| 02 | 0.82 | 314 | 99.5% | 91% |
| 03 | 0.75 | 342 | 99.6% | 89% |
| 04 | 0.74 | 330 | 99.8% | 89% |
| 05 | 0.68 | 274 | 99.0% | 85% |

- Almost every model wall is on a drawn wall.
- The thick drawing lines with no model wall (first floor, checked by eye): site boundary, section symbols,
  dimension ticks, outer wall faces. No missing internal wall was seen.
- First floor, top wall types by length: lining 115 m, outer brick 74 m, partition type 1 46 m, partition
  type 2 39 m, 250 mm concrete 33 m.
- Whole model: 2,020 walls are new build, 84 fit-out, 1 existing.

**Limit.** The firm's quote for this job keeps only line totals in pounds; the quantity column is empty. So the
metres per wall type are checked against the drawings, not against the quantities the firm priced.

## 4. What this means for the three input levels

- **3D model.** Rooms, doors and walls come out by plain code, per floor and per wall type, in minutes. The type
  codes match the quote lines, so model metres can go straight to priced lines. This is the most automatic level.
- **Risks.** The reader is experimental for Revit 2021 and reads walls as boxes cut at joins, so lengths at
  corners can be a little off. Other Revit years or worksharing settings may fail. One job only.
- **Bonus.** The model lines up with the PDF plans, so a model job also gives a scored test set for the
  PDF-only level (rooms with known outlines and areas). This was handed to the room-size work in the sibling repo.

## 5. Next (not started)

- Wall height and face area per type, not only length.
- A second model job, another Revit year.
- A job with the quantities the firm priced, to compare model metres with priced metres.
