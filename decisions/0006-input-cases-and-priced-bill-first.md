# 0006: Three input cases; the priced bill (case B) first

Status: Proposed (decided by Claude in discovery W2.2, 8 Dec 2026); waiting for Florin's review

Narrows [ADR 0002](0002-first-build-interiors-rate-build-ups.md) (still proposed, text unchanged): 0002 put bill
pricing after the build-up engine; here the first slice we score end to end is the priced bill, with the engine
inside it.

## Context

- A price request comes as (A) drawings and spec only, (B) the same plus a bill of quantities measured by the main
  contractor's QS, usually to NRM 2, or (C) the main contractor's own schedule or scope.
- Case A needs our own take-off. By what rules is not known: probably the firm's own by-system measurement, not
  NRM 1 or 2 (Q10). builders-takeoff measures to NRM 1 for cost plans (P8).
- The mix of cases at the firm is not known (Q5, Q14).

## Decision

- The spec covers A, B and C ([inputs and outputs](../architecture/design/inputs-outputs.md)).
- Build and score **B first**: map bill lines to the firm's systems, price them with the build-up engine, write the
  prices back into the bill. Then C, then A.
- Case A measures by the firm's systems, with deduction rules set per firm. Defaults are guesses until Q10 (P19).
- The order is changed by a new ADR if the first real jobs show A or C is most of the work.

## Options considered

- **B first (chosen).** Quantities are given, so errors are in mapping and rates, which we can check line by line.
  Likely common with Tier 1 main contractors (not confirmed: Q5). Smallest step to a useful draft.
- **A first.** Biggest time saving if it works, but take-off rules are unknown and errors compound.
- **Engine only first (ADR 0002 as written).** Useful, but an engine without a way in cannot be scored against a
  real job.

## Consequences

- Mock job J-002 becomes the first case B mock job (W2.4).
- NRM 2 is cited by section number only (rule 4); bill text stays in the firm's files, outside git.
- builders-takeoff's NRM 1 output is not used until case A work starts (P8, P24).
