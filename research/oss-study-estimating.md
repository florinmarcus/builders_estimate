# How two open-source estimating projects work: Bidwright and OpenConstructionERP

Date: 4 Dec 2026. Work item W1.5. All code read and pages seen on 4 Dec 2026. Numbers in [brackets] point to the
Sources list. Paths are inside each project's repo at the commit named in Sources.

**Method.** Static study only. Each repo was shallow-cloned into its own empty scratch folder, then its history was
fetched without file contents (to count commits and authors). We read code and docs with grep, sed and cat. We did
not run, build, install or import any of their code. The GitHub API was blocked in this session; stars and forks
come from the GitHub web pages [1][2]. No NRM text is copied here; NRM is cited by name only.

**Words.** *Assembly* = a recipe that turns one unit of work (1 m2 of wall) into materials, labour and plant.
*Labour unit* = hours per unit of output. *Burden* = on-costs added to a wage. *Markup stack* = the ordered list of
overheads, profit, risk and tax added to the direct cost.

---

## 1. Summary

**Bidwright** is an "AI-native" estimating platform for US-style trade contractors, built by one developer since
March 2026 (84 stars, 1,251 commits, 604 of them carry a Claude co-author line) [1]. It is a TypeScript monorepo:
Next.js web app, Fastify API, Prisma on Postgres with pgvector, and a small Python/OpenCV tool set for drawings. Its
best ideas for us are in plain code: **parametric assemblies** with a safe formula parser, **labour units**
(hours per output unit) priced through **rate schedules** with tiers, a **line derivation ledger** that records the
formula and source of every number, a **pack and waste check** (`packsRequired`), and about 16 **estimate validation
rules**. AI is an agent (Claude Code, Codex, or an API model) that drives about 150 tools; the code then checks the
agent's lines. Take-off reads PDF vectors with PyMuPDF (snap, trace, scale from dimension strings) and counts symbols
with OpenCV template matching. UK fit is weak: USD default, NRM only as a free-text tag, no VAT or CIS logic.

**OpenConstructionERP (OCE)** is a very large construction ERP from the DataDrivenConstruction brand, a one-person
German business (COPYRIGHT file), started in this repo in March 2026 (about 1.6k stars, 468 forks, 10,221 commits,
79 contributors listed, but over 99% of commits from one account) [2]. It is Python FastAPI plus React, with 272
backend modules. Estimating is BoQ-first: a **position** is quantity x unit rate, and the rate is the sum of
**resource rows** (material, labour, plant) drawn from a 120,000-item cost database (CWICR). It has clean, pure
Decimal engines we can learn from: **markup cascade** (direct cost or cumulative base), **all-in labour and crew
rates**, **net-to-gross waste factors**, and **1D and 2D cutting optimisers** for bars and sheets. AI is used for
plan reading, BoQ extraction and cost matching, but the newer AI Estimate Builder lets the model only choose among
real catalogue rows; code checks quantities against the source text. UK fit is the best of the two on paper: GBP,
metric, a UK markup template, VAT, CIS and reverse-charge data, NRM 1 cost-plan rollup and NRM validation rules.
But its "GB_LONDON" rates come from a CIS-country norm base repriced per market, and the licence basis of that base
is recorded as "PENDING" in its own NOTICE.

Both are **AGPL-3.0**. If we put their code in a hosted service, we must publish our whole service's source under
the AGPL. We should **reuse ideas, not code** (Section 6).

## 2. Side by side

```mermaid
flowchart LR
  subgraph BW[Bidwright]
    A1[PDF / CAD / model] --> A2[Pickup: count, length, area]
    A2 --> A3[Worksheet line]
    A4[Assembly: params + quantityExpr] --> A3
    A5[Labour unit h/unit x rate tier] --> A3
    A3 --> A6[Estimate factors x hours]
    A6 --> A7[Adjustments: overhead, profit, tax]
  end
  subgraph OC[OpenConstructionERP]
    B1[PDF / DWG / IFC / RVT] --> B2[Take-off measurement]
    B2 --> B3[BoQ position: qty x unit rate]
    B4[Cost item: resource rows] --> B3
    B5[Assembly: factor x qty x cost + waste or burden] --> B3
    B3 --> B6[Markup cascade: prelims, OH, profit, risk, VAT]
  end
```

| Point | Bidwright | OpenConstructionERP |
|---|---|---|
| Maker, licence | One developer; AGPL-3.0-only | DataDrivenConstruction (one-person business, DE); AGPL-3.0-or-later, commercial licence offered |
| Start, last commit | 22 Mar 2026; 3 Nov 2026 (313 commits since 1 Oct) | 18 Mar 2026 in this repo; 4 Dec 2026 (1,418 commits since 1 Nov) |
| Stars, forks [1][2] | 84, 24 | ~1.6k, 468 |
| Authors (git log, distinct emails) | 3 (one person plus a bot) | 83; 10,103 of 10,221 commits from one account |
| Languages, size | TypeScript (2,902 .ts/.tsx files), Python (17 files); ~160k lines of code | Python (9,605 files), TS/TSX (5,921 files); 1.1 GB checkout incl. 78 MB data |
| Data model | Prisma, 100 models in one schema file | SQLAlchemy, tables per module (`oe_<module>_<table>`) |
| Money type | JS float, rounded to cents at each step | Python Decimal stored as strings; 4 dp per line, 2 dp at rollup |
| Assemblies | Yes: typed parameters, `quantityExpr`, nested sub-assemblies, own parser | Yes: `factor x quantity x unit_cost`, typed uplifts (waste, burden, fuel), formula engine, regional factors |
| Labour | Labour units (h per output unit) x rate schedule tiers (normal, OT, DT) | All-in rate = wage + % on-costs + fixed; crew blended rate |
| Waste | `packsRequired` and procurement check; waste kept apart from measured qty | Waste % on material rows; separate net-to-gross factor library; cutting optimiser |
| Markups | Ordered adjustments; base = line subtotal, direct cost, cumulative or scope | Ordered cascade; base = direct cost or cumulative; percentage, fixed, banded, escalation |
| Take-off | PDF vectors (PyMuPDF), OpenCV symbol count, 3D model parsing | PDF vectors and raster (OpenCV), text-layer scale, vision LLM plan reading, DWG/IFC/RVT via own converters |
| AI | Agent with ~150 tools; Claude Code or Codex sessions; MCP server; hybrid vector search | LLM prompts for BoQ, plan reading, rerank; vector search (Qdrant/LanceDB); MCP module |
| AI checked by code? | Yes: derivation ledger, 16 validation rules, labour basis check | Yes in newer paths: LLM only reranks real rows; `text_analyze` caps unsupported quantities |
| UK (NRM, GBP, VAT, CIS) | NRM tag only; USD default; no VAT/CIS | NRM 1 rollup + 7 NRM rules; GBP; VAT 20%; CIS 20/30/0; reverse charge |
| Tests | 282 test files (TS and Python) | ~3,700 Python test files plus e2e |
| Obvious risks | Reflected CORS origin with credentials (bearer auth limits it); Claude Code run with `--dangerously-skip-permissions`; one `new Function()` | Default demo password in README; known-weak JWT default (refused outside dev); invisible marks in 1,491 source files |

## 3. Bidwright in detail

### 3.1 What it is

"The estimating platform that runs the whole bid": intake, knowledge, take-off, pricing, scheduling, review and quote
[1]. Monorepo layout (`README.md`): `apps/api` (Fastify), `apps/web` (Next.js), `apps/worker` (BullMQ),
`apps/model-editor`, `packages/agent`, `packages/ai`, `packages/db` (Prisma), `packages/domain` (pricing logic),
`packages/ingestion`, `packages/mcp-server`, `packages/vector`, `packages/vision`. Needs Postgres + pgvector, Redis
and Ollama.

### 3.2 Data model (key tables in `packages/db/prisma/schema.prisma`)

- `Project` > `Quote` > `QuoteRevision` > `Worksheet` > `WorksheetItem` (the priced line).
- `WorksheetItem`: `quantity`, `uom`, `cost` (per unit), `markup`, `price` (line total), `tierUnits` (hours per
  tier), links to `rateScheduleItemId`, `laborUnitId`, `sourceAssemblyId`, `costSnapshot`, `derivation` (JSON ledger).
- `Assembly`, `AssemblyParameter` (key, type, default, unit), `AssemblyComponent` (type, `quantityExpr`,
  `parameterBindings`, `subAssemblyId`, cost/markup/UOM overrides), `AssemblyInstance` (parameter values used).
- `LaborUnitLibrary`, `LaborUnit` (`outputUom`, `hoursNormal`, discipline, class).
- `RateSchedule`, `RateScheduleTier` (name, `multiplier`), `RateScheduleItem` (`rates`, `costRates` per tier,
  `burden`, `perDiem`), `RateBookAssignment` (which book applies to which customer or project, by priority and date).
- `CatalogItem`, `ResourceCatalogItem`, `PriceObservation`, `EffectiveCost` (cost with method, vendor, date,
  confidence).
- `Adjustment` (ordered overhead, profit, tax, contingency lines), `EstimateFactor` (productivity multipliers),
  `Pickup` / `PickupLink` (take-off marks linked to lines), `LineDerivationEvent` (history).

### 3.3 How a quantity becomes a price

1. **Quantity.** From a take-off pickup (count, length, area), a 3D model element, an assembly, or typed by the agent
   or estimator. Pickups link to lines; quantities are summed with an explicit multiplier (agent skill
   `apps/api/src/services/agent-skills/pdf-takeoff.md`).
2. **Assembly expansion** (`packages/domain/src/assembly-expansion.ts:expandAssembly`). Each component's
   `quantityExpr` is evaluated with the assembly's parameters by a hand-written recursive-descent parser
   (`evalExpression`: `+ - * / ( )`, `min max ceil floor round abs sqrt pow`, no `eval`). Leaf quantity =
   `evalExpression(quantityExpr, params) x outerMultiplier`. Sub-assemblies get their parameters from
   `parameterBindings` evaluated in the parent scope. Cycles raise an error. Quantities round to 6 dp
   (`roundQuantity`).
3. **Labour.** For a `labor_unit` component: `totalHours = qty x laborUnit.hoursNormal`. All hours go into the
   first (regular) tier. Line cost = `costRate[regular] x totalHours`; price = `rate[regular] x totalHours`
   (same file). OT and DT splits are not modelled at expansion time.
4. **Line pricing** (`apps/api/src/services/calc-engine.ts:calculateItem`). A rate book match wins first. Else by
   the category's calculation type:
   - `manual` / `unit_markup`: `price = qty x cost x (1 + markup)`.
   - `unit_rate`: `price = qty x units x cost x (1 + markup)` (units = sum of `tierUnits`, default 1).
   - `formula`: a per-category formula over `qty, cost, markup, price, totalHours` (uses `new Function()` after a
     character filter).
   - Markup over 1 is read as a percentage (`money.ts:normalizeMarkup`).
5. **Rate book line** (`packages/domain/src/rate-book-pricing.ts:resolveRateBookLine`). For each tier:
   `sell += rate[tier] x units x qty`; `cost += catalogUnitCost x tier.multiplier x units x qty`. Then component
   rules from the book's metadata add burden, per diem and the like, with bases `per_hour`, `per_day`
   (`ceil(hours / 8) x qty`), `per_quantity`, `percent_of_base_cost`, `percent_of_base_price` or `per_line`. If no
   sell rate, `price = cost x (1 + defaultMarkup)` with a warning. Every component is kept in a snapshot.
6. **Estimate factors** (`packages/domain/src/quote-engine.ts:applyEstimateFactorsToLineItems`). Ordered multipliers
   on labour hours, resource units, direct cost or price. Types: fixed multiplier, condition score, temperature and
   humidity productivity (nearest sample), and an extended-duration factor.
7. **Totals and markups** (`quote-engine.ts:calculateTotals`, `calculateModifierAmount`). A "pricing ladder":
   direct cost, line sell subtotal, factor rows, then each `Adjustment` in order:
   `value = amount + base x percentage`, where base is direct cost, line subtotal, running (cumulative) subtotal or
   the selected scope. Categories are guessed from names (overhead, profit, tax, contingency).
8. **Rounding** (`packages/domain/src/money.ts`). `roundMoney` = round to cents at every step; markup ratios to
   4 dp. Floats, not decimals.
9. **Waste and packs** (`packages/domain/src/line-derivation.ts:packsRequired`,
   `reconcileProcurementQuantities`). `packs = ceil(installed x (1 + waste) / packSize)`. The check flags a missing
   unit conversion, an unknown pack size, a shortfall, or buying more than twice what is installed.

### 3.4 Take-off

- **PDF vectors** (`packages/vision/python/tools/pdf_takeoff.py`). Reads page drawings with PyMuPDF; flattens Bezier
  curves to segments; a spatial grid for lookups; hard limits (2,000 paths, 10,000 segments) so dense sheets return
  "too dense" instead of half a result.
  - `snap`: moves a clicked point to the nearest line junction or line.
  - `trace`: follows connected linework from a seed (end contacts and T-junctions join; crossings do not).
  - `dimensions`: finds text like `3600mm` or `12'-6"` next to a line with tick marks at both ends, works out the
    page scale, and clusters scales; more than one cluster is reported as `multiple_dimension_scales`.
- **Symbols** (`count_symbols.py`): OpenCV `TM_CCOEFF_NORMED` template matching at one scale, threshold 0.75, 150 dpi.
  Its own notes say multi-scale, SIFT/ORB and OCR matching did worse. `find_symbols.py` finds candidate boxes by
  connected components.
- **Raster geometry** (`analyze_geometry.py`, 2,075 lines): OpenCV lines, circles, text regions.
- **3D models**: element hierarchy, per-element quantities, BOM, revision diff (`packages/domain/src/model-*.ts`).
- **AI vision**: the agent reads page images and tiles (`readDrawingPage`, `readDrawingTile`) and asks for regions.

### 3.5 AI use

- **Providers** (`packages/agent/src/tenant-config.ts`, `llm/adapters/*`): Anthropic (default
  `claude-sonnet-4-20250514`), OpenAI (`gpt-4o`), OpenRouter, Gemini (`gemini-2.5-pro`), LM Studio.
- **Agent runtime**: spawns Claude Code, Codex or OpenCode in a workspace seeded with project documents and a
  generated CLAUDE.md (`apps/api/src/services/claude-md-generator.ts`). The Claude Code adapter passes
  `--dangerously-skip-permissions` unless running as root (`cli-adapters/claude-code.ts:getPermissionArgs`).
- **MCP server** (`packages/mcp-server`): about 100 named tools (estimate, knowledge, model, quote, review, vision).
- **Prompts** (`packages/ai/src/prompts.ts`): five structured prompts with Zod output schemas: package summary,
  phase draft, worksheet draft, equipment draft, quote QA. Example purpose line: "Draft worksheet line items for
  human review." System prompts ask for grounded output: "Never invent citations."
- **Agent skills** (`apps/api/src/services/agent-skills/*.md`): how to measure PDFs, keep waste apart from measured
  quantity, link pickups to lines, count each object once.
- **Matching**:
  - Cost matching is **lexical, not AI** (`packages/domain/src/cost-matcher.ts:matchCostCandidates`): token
    coverage over all text x 0.58 + name x 0.27 + code x 0.10 + precision bonus + phrase bonus, then unit,
    category, source and prior-match scores; `confidence = total / 1.2`, clamped 0-1. Returns reasons.
  - Knowledge and labour search: **hybrid** pgvector cosine + Postgres full-text `ts_rank_cd`, fused by reciprocal
    rank fusion (`packages/vector/src/hybrid-search.ts`). Embeddings default to OpenAI `text-embedding-3-large`
    (Ollama local also offered).
  - Labour unit matching (`apps/api/src/services/labor-unit-matching.ts`) converts units only when the unit family
    matches; ambiguous units (ton, lot, crew-day) get no automatic conversion.
- **Checks on AI output** (code, not model):
  - Line derivation ledger (`line-derivation.ts`): every line can carry formula + inputs + source kind (drawing view,
    document text, rate item, labour unit, vendor quote, assumption, user answer, URL) + status (draft, verified,
    reviewed, stale).
  - `labor-basis.ts:summarizeLaborBasis`: splits hours into sourced (within 10% of the labour unit), adjusted and
    assumed.
  - `estimate-validation.ts`: 16 rules, e.g. zero cost or price, missing source notes, stale price basis, missing
    UOM conversion, suspicious tier x quantity, assembly resource mismatch, price outlier, duplicate line, missing
    take-off link.
  - Quote review: a separate agent session writes coverage (YES / VERIFY / NO), gaps, risks and calibration feedback.

### 3.6 UK fit

- NRM appears only as a classification label in the web app (`apps/web/components/workspace/classification-utils.ts`)
  next to Uniclass, MasterFormat and others. No NRM rules.
- Currency defaults to USD in the schema (`EffectiveCost.currency`); GBP is a dropdown choice.
- Units handle metric and imperial (`laborUnitConversion`, `dimension_meters`), but examples and fixtures are US
  (LF, 5/8" drywall sheets).
- No VAT or CIS logic found (grep: 0 files). Tax is just an adjustment named "tax".

### 3.7 Quality and safety (static first look)

- 282 test files; CI workflow `ci-cd.yml`.
- No real keys found by pattern search; `.env.example` files hold blank keys.
- CORS: `origin: true, credentials: true` (`apps/api/src/server.ts`) reflects any origin. Auth uses a bearer header
  (`apps/api/src/middleware/auth.ts`), which limits the risk. Not confirmed safe.
- `new Function()` in `calc-engine.ts:calcFormula` after stripping all but letters, digits and math signs. Low risk,
  but still code evaluation.
- Claude Code sessions run with permissions skipped (above). Risky on a shared server.
- 144 distinct direct npm dependencies across the workspace packages.
- One maintainer; quiet since 3 Nov 2026.

## 4. OpenConstructionERP in detail

### 4.1 What it is

"The open-source construction ERP": BoQ, BIM and CAD take-off, 4D scheduling, 5D cost and tendering, self-hosted
[2]. Backend `backend/app/modules/*` (272 folders), auto-discovered at start; React SPA in `frontend/`. Postgres
(embedded for local use), LanceDB or Qdrant for vectors. CAD/BIM via the maker's own "DDC" converters; the Windows
converter is proprietary freeware, not AGPL (`NOTICE`).

### 4.2 Data model (key tables)

- `backend/app/modules/boq/models.py`: `oe_boq_boq` (bill; `base_date`, `tax_date`, lock and revision),
  `oe_boq_position` (`ordinal`, `unit`, `quantity`, `unit_rate`, `total` as Decimal strings; `classification` JSON;
  `source`, `confidence`, `cad_element_ids`; resources in metadata), `oe_boq_markup` (`markup_type`, `category`,
  `percentage`, `apply_to`), `oe_boq_quantity_link` (live model-to-position quantity), snapshots, branches.
- `backend/app/modules/assemblies/models.py`: `Assembly` (`unit`, `total_rate`, `bid_factor`,
  `regional_factors`, `parameters`), `Component` (`resource_type` material / labor / equipment, `factor`,
  `quantity`, `quantity_formula`, `unit_cost`, `total`, tax fields), `AssemblyTemplate`.
- `backend/app/modules/costs/models.py`: cost items with `components` (resource breakdown) from CWICR.
- Also `labor_rates`, `waste_factors`, `resources`, `cutting`, `cost_plan`, `validation`, `takeoff`.

### 4.3 How a quantity becomes a price

1. **Quantity** from take-off, a CAD/BIM quantity link, an import (Excel, GAEB, PDF) or typing. Stored to 4 dp.
2. **Unit rate from a cost item** (`costs/buildup.py` → `buildup_rate`): sum over component rows of `cost`, or else
   `quantity x unit_rate` (missing quantity = 1), rounded half up to 2 dp. Items with variants have no single rate.
3. **Unit rate from resource rows** (`boq/service.py` → `_derived_unit_rate_str`): per-unit rows give
   `sum(qty x rate)`; whole-position rows give `sum / position quantity`. FX converts each row to the project
   currency.
4. **Assembly** (`assemblies/service.py`):
   - `_compute_component_total`: `factor x quantity x unit_cost`.
   - `_compute_typed_total`: material `x (1 + waste_pct / 100)`; labour `x (1 + burden_pct / 100)`; equipment
     `+ rental_days x fuel_cost`.
   - `_compute_assembly_total`: `sum(component totals) x bid_factor`.
   - Applied to a BoQ: `effective_rate = total_rate x regional_factor` (if a region is set), then FX.
   - Quantities can come from `formula_engine.py` → `FormulaEvaluator` (`${height} * ${length}`, `if()`, `lookup()`),
     a hand-written safe parser.
5. **Labour rate** (`labor_rates/rate_math.py` → `build_up`, `crew_rate`):
   `all_in_rate = base_wage + sum(base_wage x pct / 100) + sum(fixed)`. Percentages are not compounded. Crew:
   `total = sum(count x all_in_rate)`, `blended = total / headcount`. Decimal, half up at 2 dp.
6. **Waste** (`waste_factors/waste_math.py` → `apply`, `batch_net_to_gross`): `gross = net x factor` (factor >= 1),
   factor looked up by category, 4 dp half up; unmatched categories use 1.0 and are flagged.
7. **Cutting** (`cutting/linear.py`, `cutting/sheet.py`): 1D cutting stock (first-fit decreasing, swaps, small
   branch and bound) and 2D guillotine sheet packing (largest pieces first, best area fit, kerf, trim, grain lock,
   offcuts reused). Purpose stated: "Replaces a flat waste percentage with a measured one".
8. **Position total** (`boq/service.py` → `_compute_total`): `quantity x unit_rate`, 4 dp, banker's rounding.
9. **Markup cascade** (`boq/service.py` → `_calculate_markup_amounts`): in order; base = direct cost, or direct cost +
   preceding markups for `cumulative` / `subtotal`; tax lines exclude tax-inclusive costs. Types: percentage
   (`base x pct / 100`), fixed, banded (rate table), escalation (`base x (index factor - 1)`). Rollup quantised to
   2 dp half up (`_round_currency`). A second engine (`methodology.cascade`) rounds each step and is knowingly not
   reconciled with this one (its own docstring).
10. **UK template** (`boq/markup_templates.py`, key `UK`): prelims 13%, overheads 5%, profit 5% on direct cost; then
    design risk 3%, contingency 3% and VAT 20% cumulative. Percentages are seeds, no source given.

### 4.4 Take-off

- **Vector** (`takeoff/recognize.py`): from the PDF drawing layer, proposes areas (rectangles, closed loops), lengths
  (long straight strokes) and counts (repeated small closed shapes), each with a confidence and reason. Never saved
  without the user.
- **Raster** (`takeoff/raster_recognize.py`): OpenCV on scanned pages: rooms (light areas sealed by dark walls) and
  wall edges; counts left out on scans on purpose.
- **Scale** (`takeoff/scale_detect.py`): reads "SCALE 1:100" style notes from the text layer; a one-click
  calibration the user confirms.
- **Vision LLM** (`takeoff/plan_read.py` + `ai/prompts.py` → `PLAN_READ_VISION_PROMPT`): the model proposes a scale
  reference, room polygons and symbol points in 0-1 coordinates; code recomputes area (shoelace), checks
  self-intersection and scale plausibility. The prompt tells the model to treat text in the image as labels, not
  instructions.
- **PDF parsing** in a child process with memory and time limits (`takeoff/pdf_extract_worker.py`). PDF reading
  moved from PyMuPDF (AGPL) to pypdfium2 (`README.md`, licence section).
- **DWG / IFC / RVT**: `dwg_takeoff` (ezdxf for DXF, DDC parser for DWG), `bim_hub`, `match_elements`.

### 4.5 AI use

- **Client** (`ai/ai_client.py`): plain httpx calls to Anthropic (`claude-sonnet-4-6`, `claude-opus-4-8`,
  `claude-haiku-4-5`), OpenAI (`gpt-4o`, `gpt-4.1`), Gemini (`gemini-2.5-flash`) and others named in the README
  (Mistral, Groq, DeepSeek).
- **Prompts**:
  - `ai/prompts.py`: text estimate, photo estimate, smart import (text and vision), CAD import, plan reading. User
    text is fenced as untrusted (`<<<UNTRUSTED_USER_CONTENT>>>`). **The older "text estimate" prompt asks the model
    for unit rates** ("Use market-rate unit prices for the specified location"); the README then says to replace
    "AI-guessed rates" by cost matching.
  - `ai_estimator/prompts.py`: classify sources, refine groups, reason over matches, extract intake, ask questions.
    The service rule is: the model "NEVER invents a unit rate or a code" (`ai_estimator/service.py`).
  - `boq/ai_prompts.py`: improve a description, suggest missing prerequisite items, check scope, escalate a rate.
- **Matching**:
  - `cost_match/matcher.py` → `score_match` (no AI): accent folding, multilingual synonym concepts, unit families.
    `base = 0.65 x query_coverage + 0.35 x term_overlap`; `confidence = base x unit_factor` (0.55 on a unit
    mismatch). Green >= 0.75, review >= 0.45.
  - `costs/matcher.py`: rapidfuzz lexical, optional semantic, hybrid `0.6 x lexical + 0.4 x semantic`.
  - `match_elements` 7-stage pipeline (convert, load, schema, filter, group, match, rollup) with vector search
    (bge-m3, multilingual-e5-small or all-MiniLM-L6-v2 embeddings; bge-reranker-v2-m3) and an optional LLM rerank
    (`match_elements/matchers/llm.py`): the model sees only code, description and unit of a shortlist (never rates),
    can only reorder it, and output is capped at 600 tokens. Without a key it falls back to vector order.
- **Checks on AI output**: `takeoff/text_analyze.py` caps the confidence of any extracted quantity not found in the
  source text; `plan_read.py` recomputes geometry; the validation engine scores the bill. The newer AI paths are
  "AI suggests, the human confirms" with state-machine checkpoints.

### 4.6 UK fit

- `uk_pack/config.py`: GBP, en-GB, metric, A4; standards list NRM 1, NRM 2 (work section titles), NRM 3, SMM7;
  JCT and NEC4 contract options; VAT standard 20%, reduced and zero; CIS 20%, 30% and gross; interim valuation and
  final account templates with a CIS deduction line.
- `tax_withholding/data.py`: UK CIS (materials and VAT excluded from the deduction) and the VAT domestic reverse
  charge with invoice wording.
- `cost_plan/engine.py` → `build_nrm1_cost_plan` and `cost_plan/data/nrm1_elements.json`: regroups bill lines into NRM 1
  groups and elements by the line's or its parent's code; group 0 kept apart from groups 1-8.
- `app/core/validation/rules/__init__.py`: NRM rules (classification required, valid element, completeness, base
  date, cost-plan stage, contractor costs present, risk allowance present) and UK rules (contract form, payment
  regime, retention declared).
- **Caveat 1:** the repo carries NRM element and work section titles. We must not copy those files (RICS copyright,
  our rule 4).
- **Caveat 2:** UK prices. The global CWICR base (55,719 items, repriced into 30 markets incl. a London region) is
  built on CIS-country GESN/FER/TER norms, and its licence basis is "PENDING" (`NOTICE`, Data Sources). Not a UK
  price book.
- **Interiors:** `assemblies/templates_seed.py` has drywall partition recipes (per m2: board factor, stud m, insulation
  m2, labour h). No track, screws or tape found in the first recipe, and no source for the factors. A guess at best.

### 4.7 Quality and safety (static first look)

- About 3,700 Python test files; 28 CI workflows incl. CodeQL, secret scan, dependency review, OpenSSF Scorecard,
  SBOM and licences.
- CORS from settings; wildcard refused in production (`backend/app/main.py`).
- JWT default secret `openestimate-local-dev-key` in `config.py`; the app refuses to start with it outside
  development (`config.py`).
- README publishes the demo password for three demo accounts; it tells hosts to change or disable them.
- `exec(compile(...))` in `cli.py` (multiprocessing helper) and `core/country_coverage.py` (loads a repo file). Not
  user input as far as read. Formulas use a safe parser and `simpleeval`.
- 48 core Python dependencies plus optional extras; 59 frontend npm dependencies.
- **Invisible characters:** 1,491 of 4,732 backend Python files hold zero-width characters, often at the start of a
  docstring. Purpose not confirmed. Guess: a hidden mark to trace copied code. One more reason not to copy code.
- Size and pace (about 1,100 commits a month, almost all from one account) suggest heavy machine-assisted
  writing. Guess, not confirmed. Code comments are long and careful, but two markup engines that disagree by
  design show the risk of size.

## 5. What we can learn for an interiors rate build-up engine

Target: m and m2 of partitions, linings and ceilings to boards, studs, track, fixings and labour, then BoQ pricing.

| Idea | Seen in | How we would use it (our own code) |
|---|---|---|
| Parametric assembly: parameters (height, stud centres, layers, board width) + quantity formula per component | BW `expandAssembly`; OCE `FormulaEvaluator` | One recipe per system type; formulas like `ceil(length / centres) + 1` studs; a small safe parser, no `eval` |
| Nested recipes | BW `subAssemblyId` + `parameterBindings` | "Wall" = frame + lining x faces + insulation; reuse the lining recipe for both faces |
| Labour as hours per unit x rate | BW `LaborUnit.hoursNormal`; OCE labour component | Our labour norms (h/m2, h/m) with a source column; firm's own rates |
| All-in labour and crew rate | OCE `rate_math.build_up`, `crew_rate` | Wage + % on-costs (not compounded) + fixed; gang blended rate |
| Waste kept apart from measured quantity | BW skill text; OCE `waste_math` | Store net (measured) and gross (ordered); factor per material class; flag "default used" |
| Packs and lengths | BW `packsRequired`; OCE `cutting/linear.py`, `sheet.py` | Boards: whole sheets; studs and track: stock lengths; screws: boxes; later, a real cut plan instead of a flat % |
| Procurement check | BW `reconcileProcurementQuantities` | Fail if bought < installed, or no unit conversion, or pack size unknown |
| Decimal money, round once | OCE Decimal strings, 4 dp lines, 2 dp rollup | Python `Decimal`; one rounding policy, written down and tested |
| Ordered markup stack with a named base | BW `calculateModifierAmount`; OCE `_calculate_markup_amounts` | Prelims, overheads, profit on direct cost; risk and VAT on a cumulative base; one engine only |
| Derivation ledger per line | BW `line-derivation.ts` | Every number keeps formula, inputs and sources; edits mark dependants stale; answers "how did you get 32 studs?" |
| Code checks on the draft | BW `estimate-validation.ts`; OCE NRM/UK rules | Rules: zero price, no source, unit mismatch, price outlier, duplicate line, missing take-off link, missing prelims |
| Explainable matching | BW `cost-matcher.ts`; OCE `cost_match/matcher.py` | BoQ line to our rate items: token coverage + unit family + reasons; thresholds for green / review / none |
| AI only picks from real rows | OCE `match_elements/matchers/llm.py`; `ai_estimator` rules | Claude chooses among our rate items; it never writes a rate; code checks the pick |
| Quantity must appear in source | OCE `text_analyze.py` | When Claude reads a tender BoQ, cap confidence if the number is not in the text |
| PDF vector take-off tricks | BW `pdf_takeoff.py` (snap, trace, scale from dimensions); OCE `scale_detect.py` | For builders-takeoff: read the scale note, cross-check with dimension strings, report conflicts, never average |
| Rate book by customer / date | BW `RateBookAssignment` | Rates with valid-from dates and per-client overrides |

**What not to copy:**

- Asking a model for unit rates (OCE's older text-estimate prompt).
- Float money rounded at every step (BW).
- Two markup engines that disagree (OCE).
- Seed percentages and factors with no source (OCE UK template, drywall recipes).
- Running an agent with permissions skipped (BW).

## 6. Licence: what AGPL-3.0 means for us

- AGPL-3.0 is GPL plus section 13: if we change the program and let users use it over a network, we must offer those
  users our full corresponding source under the AGPL.
- If we copy or link their code into our service, our service becomes a covered work. **We would have to publish
  our source.** Our repo is public anyway, but client deployments and private parts would be caught too.
- OCE offers a commercial licence that lifts this (`docs/legal/COMMERCIAL-LICENSE.md`; price not confirmed). Bidwright
  offers none that we found.
- Running either one unchanged as a separate trial tool (W1.4) does not by itself put our code under the AGPL.
- **Ideas, methods and formulas are not covered by copyright.** We can write our own code for: parametric
  recipes, labour units x rates, all-in and crew rates, net-to-gross waste, pack rounding, cutting optimisation, the
  markup cascade, the derivation ledger, validation rules, scoring by token coverage and unit family, and
  "AI picks, code checks". We write it from this note, not with their files open side by side (clean-room habit).
- Do not copy their data files either: OCE's NRM titles (RICS copyright), CWICR rates (basis pending) and the
  NRM 1 element table.

## 7. Open questions (not confirmed)

- Real stars and contributor counts beyond the web page figures (API blocked).
- Whether Bidwright is still maintained (no human commit since 3 Nov 2026).
- What the zero-width characters in OCE are for.
- OCE commercial licence price.
- Whether either tool's PDF take-off works on UK interiors drawings: needs the runtime trial (later step).

## Sources

All seen 4 Dec 2026.

1. Bidwright repo — https://github.com/braedonsaunders/bidwright — commit studied
   `9cc8dfc15601f8470160db7efe3bd434fca9a401` (3 Nov 2026). Web page: 84 stars, 24 forks, 1,251 commits.
2. OpenConstructionERP repo — https://github.com/datadrivenconstruction/OpenConstructionERP — commit studied
   `57db09140e7368f63653472258e0ab1c5d775489` (4 Dec 2026). Web page: ~1.6k stars (1,538 on 2 Dec per its README),
   468 forks, 79 contributors, 10,221 commits.
3. GNU Affero General Public License v3.0 — https://www.gnu.org/licenses/agpl-3.0.html (section 13).
4. Earlier reports: [interiors-tools-landscape.md](interiors-tools-landscape.md) (W1.3) and
   [trials-and-anthropic-lists.md](trials-and-anthropic-lists.md) (W1.4).
