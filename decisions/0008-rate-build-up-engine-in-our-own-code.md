# 0008: The rate build-up engine lives in our own code (P13)

Status: Proposed (decided by Claude in discovery W2.2, 8 Dec 2026); waiting for Florin's review

Answers parking-lot item P13. Keeps [ADR 0002](0002-first-build-interiors-rate-build-ups.md)'s engine design
(library x rates, waste, packs, Decimal); decides only where it lives.

## Context

- ERPNext BOMs have no waste % (G02), no rounding to packs (G03), no link from BOM to quote line (G04), and no
  per-job snapshot (G05) ([gaps](../knowledge/erpnext/gaps.yaml)). Our trial model does waste and packs in plain
  code (`trial/estimate_model.py`).
- BuildSuite Core has assemblies but no waste or pack rounding, and is India-first (W1.6).
- Bidwright and OCE have good engines but are AGPL: ideas only, no code (W1.5).
- The harness needs one engine it trusts to recompute any draft's sums.

## Decision

- The engine is a plain-Python package in this repo: system library and rates as files, Decimal money, waste per
  line, materials summed per job then rounded up to packs, a trace per number. No model, no network.
- Direction 3 uses it to price. The harness uses it to check sums.
- Direction 2 trials (ERPNext and others) use their own build-ups, as they would in real use; we do not bolt our
  engine into them for the trial.
- If an ERP is chosen later for the job budget, it receives sell rates and budgets from us; the build-up stays here.

## Options considered

- **Our own code (chosen).** Testable, no licence trouble, fits rule 6, already sketched in the trial model.
- **ERPNext custom fields and hooks.** Ties the engine to one ERP before the ERP is chosen.
- **BuildSuite Core.** Missing waste and packs; India-first; a big dependency.

## Consequences

- W2.6 moves the trial model into the engine package with tests.
- P13 is closed by this ADR once accepted.
- Two engines may disagree in direction 2 trials; that difference is part of what we measure.
