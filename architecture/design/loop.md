# Loop: hooks and checks

How the repo keeps docs, diagrams and code together, so any session finds its way (context engineering).

```mermaid
flowchart LR
    s["session starts"] --> w["tools/where.py topic<br/>-> flow doc, sections, code, tests, ADRs"]
    w --> d["change the diagram/doc"] --> c["change code + tests"]
    c --> cm{"git commit"}
    cm -->|"message has no item ID"| no1["blocked"]
    cm --> p{"git push"}
    p -->|"tests fail or index check fails"| no2["blocked"]
    p --> ok["pushed"]
```

## Checks

- **Item ID:** a commit message starts with `W<area>.<n>:`, `P<n>:` or `ADR <nnnn>:`.
- **Push:** `python3 -m pytest -q` passes and `python3 tools/index.py --check` passes.
- **Index check:** every Python file sits under a row of the [flow map](../flows.md); every doc in the map exists;
  every path-and-function reference a doc names (file.py:function, in backticks) is a real function or class in that file.

## Where the hooks run

- Claude Code: `.claude/settings.json` calls `tools/gates.py hook` before each Bash command. It checks only
  `git commit -m` and `git push` commands; everything else passes.
- Other clones: `python3 tools/gates.py install` writes git `commit-msg` and `pre-push` hooks that call the same
  checks.

## Where in the code

`tools/gates.py:hook`, `tools/gates.py:commit_ok`, `tools/gates.py:push_checks`, `tools/gates.py:install`,
`tools/index.py:build`, `tools/index.py:check`, `tools/where.py:find`, `tools/next_id.py:next_p`.
Tests: `tests/test_tools.py`.
