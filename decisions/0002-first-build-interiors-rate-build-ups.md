# 0002: First build: interiors rate build-ups from take-off quantities

Status: proposed (4 Dec 2026), waiting for Florin's yes

## Context

- Research W1.2 said no UK tool turns m and m2 into boards, studs, track and fixings. **W1.3 found that wrong**
  (`research/interiors-tools-landscape.md`): Quofix (£49.99/mo, British Gypsum, Knauf, Siniat systems), Nexley (AI,
  £799/mo), KOPE (layout from a model), Drywall Easy Estimate (Excel), free merchant calculators. What still holds: no
  live, free UK manufacturer tool that also gives labour. So the engine is not unique; its edge must be reading the
  tender pack and BoQ with Claude, the firm's own rates and library, and handing over to the job budget.
- AI take-off is already sold (Kreo, Togal). Raw metres alone are not our edge.
- The ERP trial (W1.1) left the ERP choice open. Variations, applications, retention and CIS need custom work in
  either. That is post-contract; the bid comes first.
- builders-takeoff already drafts quantities. The next step in the flow is pricing them.
- Rule 6: plain code on any server. Claude reads drawings and BoQs; code does the sums.

## Decision

Build first a **rate build-up engine** for interiors systems, plain Python, no ERP:

```mermaid
flowchart LR
    tko["take-off quantities<br/>(m, m2, nr per system code)"] --> eng["build-up engine"]
    lib[("system library<br/>components per m/m2, waste,<br/>labour hours")] --> eng
    rates[("firm rates<br/>materials £, labour £/hr")] --> eng
    eng --> lines["priced lines:<br/>unit rate, total"]
    eng --> mats["materials list:<br/>boards, studs, track, fixings"]
    lines --> xlsx["draft estimate xlsx<br/>(estimator checks)"]
    mats --> xlsx
```

- **System library**: one file per system type (partition, ceiling, drylining lining). Each says components per m
  or m2, waste %, pack size, labour hours per unit. Mock systems only in git, made up and marked as such. A firm's
  real library and prices stay outside git.
- **Engine**: quantities × library × rates → component counts (rounded up to packs), labour hours, unit rate,
  line total. Money in Decimal, pence rounding stated once.
- **Output**: one xlsx for the estimator: priced lines, materials list, every assumption shown. A draft only
  (rule 5).
- **Later, not now**: mapping a main contractor's BoQ lines to system codes (Claude reads, estimator confirms),
  supplier quote comparison, prelims, OH&P, the quote document, won bid to job budget.

## Options considered

- **Rate build-ups first (chosen).** Core of every priced line; rivals exist (Quofix, Nexley), so demo them first; sits right after builders-takeoff; needs no ERP.
- **BoQ pricing first.** Needs rates to price with; the build-up engine is under it anyway. Comes second.
- **ERP custom apps first (variations, applications, CIS).** Post-contract; ERP not chosen; CIS carries HMRC risk.
- **Better AI take-off.** Head-on with Kreo and Togal; no clear edge.

## Consequences

- New code folder `estimate/` with a flow doc `architecture/design/pricing.md` and a flow-map row.
- Library format becomes a contract: changes need care once firms hold their own libraries.
- Needs builders-takeoff's output format to read its quantities (not checked yet).
- Manufacturer data sheets are copyright: system facts (spacings, boards per side) are typed by the firm, not copied
  into git.
