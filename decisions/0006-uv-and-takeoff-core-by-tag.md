# 0006: uv for this repo; builders-takeoff's house API as a uv dependency at its release tag

Status: accepted (13 Dec 2026, Florin: "go for it"). Builds on ADR 0005; replaces its loading of the public API.

## Context

builders-takeoff released its house-quantities API (`takeoff.quantities`, its ADR 0062) at tag
`takeoff-house-api-v1.0.0` (commit `4f1f2e7`). It ships in its wheel `builders-takeoff-core` (package `takeoff`,
standard library only), built with uv. This repo had no `pyproject.toml`: tests ran on plain `python3`, and
builders-takeoff code came only through a `git archive` snapshot (ADR 0005).

```mermaid
flowchart LR
    tag[("builders-takeoff<br/>tag takeoff-house-api-v1.0.0")] -->|"uv git dependency<br/>pinned in uv.lock"| core["builders-takeoff-core<br/>takeoff.quantities (public API)"]
    tag -->|"git archive snapshot<br/>(ADR 0005, research only)"| snap[".deps/: extract/, evals/<br/>readers, storey words"]
    core --> house["tools/house.py<br/>House port"] --> draft["estimate/draft.py"]
    snap --> research["research scripts, pin tests"]
```

## Decision

- Add `pyproject.toml` and `uv.lock`. Tests run with `uv run pytest`; `uv sync` sets up a session.
- `builders-takeoff-core @ git+https://github.com/florinmarcus/builders-takeoff@takeoff-house-api-v1.0.0` is a
  dependency. `uv.lock` holds the exact commit. The house API is imported as `takeoff.quantities`.
- The `git archive` snapshot (ADR 0005) stays only for modules outside the wheel (`extract/`, `evals/`), at the same
  commit, for research tools and pin tests. Never for the house API.
- Moving to a new release: change the tag in `pyproject.toml`, `uv lock`, run the tests.

## Options considered

- Keep the snapshot for everything: works, but the public API then comes by a side door, and two pins can drift.
  Rejected for the API.
- Install from a published package index: builders-takeoff publishes none. Not possible today.

## Consequences

- A fresh session runs `uv sync` once; it needs read access to builders-takeoff (as before).
- `python3 -m pytest` alone no longer has the API; the docs and hooks say `uv run pytest`.
