# 0005: Reuse builders-takeoff as a read-only library, pinned at one commit

Status: accepted (13 Dec 2026, Florin: "perfect, do that")

## Context

To find which drawing issue a firm's quote was built from (the sweet spot for a fair golden set), we need to read
title blocks, measure drawings and pair lines. builders-takeoff already has plain-code parts for this. Florin wants
no reinvention, no changes to builders-takeoff, and no dependence on its moving branches.

## Decision

- Use builders-takeoff main at commit `fc561eb` (11 Dec 2026), as a snapshot made by `git archive` into
  `.deps/` (git-ignored). Nothing is written to builders-takeoff.
- Only `extract.vectors`, `extract.outline`, `evals.pdftext` and `evals.match` may be used (`tools/takeoff_lib.py`).
- When the night branch is merged to main and builders-takeoff's CI cuts a release tag (v0.2.0), move the pin to
  that tag (P18); then the room finder and money weighting can be added.

## Options considered

- Our own branch in builders-takeoff as a "release": it can move, and it goes around their release rule (tags cut
  by CI from main). Rejected.
- Copy the code into this repo: drifts from the source. Rejected.
- Track their main or night branch: changes under us. Rejected.

## Consequences

- These modules are internal to builders-takeoff, not its public API: moving the pin means re-running our tests.
- A session needs read access to builders-takeoff the first time it makes the snapshot.
