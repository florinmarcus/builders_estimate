# Loop: hooks, gates and repo tools

How a work item reaches the branch, and the gates on the way. Plain code, no model, except the advisory doc check,
which never blocks and runs only in the developer's own Claude Code session. Ported from the sibling repo
planning-harvest, adapted: no test database, no cards.

```mermaid
flowchart LR
    w["tools/where.py topic:<br/>doc, sections, code, tests, ADRs"] --> d["1 diagram, doc"] --> c["2 code, 3 tests"]
    c --> m{"git commit:<br/>message starts<br/>with the item ID?"}
    m -- no --> x1["blocked"]
    m -- yes --> th{"git push: threads files<br/>changed? they pass the schema"}
    th -- no --> x2["blocked, the schema error"]
    th -- yes --> p{"clean tree; pytest, diagrams,<br/>index pass in 600 s?"}
    p -- no --> x3["blocked, reason"]
    p -- yes --> a["advisory doc check<br/>(local log, never blocks)"]
    p -.->|"each attempt"| sp[("process/.spool/ (untracked)")]
    a -.-> sp
    sp -.->|"next git commit"| pl[("process/&lt;session&gt;.jsonl<br/>(tracked)")]
    pl --> st["tools/process_stats.py"]
    a --> ci["CI: same checks,<br/>doc drift warning, shellcheck"]
    ci --> r["manager review,<br/>Florin merges"]
```

## The gates

- **Claude Code hook** (`.claude/settings.json`, every session on this repo): `tools/gates.py hook` before each Bash
  call (900 s limit). It acts only on `git commit` and `git push`; anything else passes at once. It finds them
  anywhere in the command (`tools/gates.py:git_calls`): after `;`, `&&`, `||`, `|`, `&` or a newline; inside
  `{ }`, `( )`, `$( )` and backticks; in `bash -c '...'`, `sh -c` and `eval`; after `VAR=value` and wrappers
  (`command`, `env`, `sudo`, `timeout`...); as a path (`/usr/bin/git`); and after git's own options
  (`git --no-pager -C dir push`). A here-document body is text, not commands, unless it is fed to a shell. A
  command it cannot read (unbalanced quotes) counts as a push or commit if it names git and the word (fails
  closed). Not caught: a git alias for push, or a script file that pushes (P63).
- **Commit message**: the first line starts with an item ID: `W1.2: ...`, `P7: ...`, `ADR 0003: ...`, a letter
  allowed (`W1.2b: ...`), several joined by commas (`P7, W1.1: ...`). Or `Merge ...`, `Revert ...`,
  `Work plan: ...`. A message given as `-m "$(cat <<'EOF' ... EOF)"` is read from the here-document body. A
  message the hook cannot read (`-F`, an editor) is let through; the git `commit-msg` hook (below) checks it there.
- **Push, in order**: (1) a clean tree (`git status --porcelain -z`, so odd file names are exact): no uncommitted
  change to a tracked file, no untracked file the checks read (`src/`, `tests/`, `tools/`, `trial/`,
  `architecture/`, `decisions/`, `requirements/`, `evals/`, root `.py` and `.toml`); the checks run on the tree,
  not on the commit (P62). (2) Threads files: when the pushed commits change `sessions/*.json`, each must pass
  `sessions/schema.v1.json`. The pushed commits are upstream..HEAD; on a new branch with no upstream,
  origin's default branch..HEAD, else the whole branch (`tools/gates.py:push_range`). (3) `pytest -q -x` (no tests
  collected, exit 5, fails),
  `tools/render_diagrams.py --check`, `tools/index.py --check`, within 600 s in all. They run under
  `uv run --frozen python` when the clone has `.venv` (from `uv sync`), else under this Python. The first failure
  blocks the push with its last lines. A timeout or an error in the gate also blocks (fails closed); other commands
  are never blocked by a gate error. The hook checks the tree before the command runs: rebuild the index and commit
  in one call, push in the next.
- **Index check** (`tools/index.py --check`): every code file (`.py`, `.sh`, `.js`) has its own row in the
  [flow map](../flows.md); a folder row (ending in `/`) is allowed only for `tests/` (a test file is tied to its
  code by its imports) and `trial/` (the ERP trial scripts, one flow: `FOLDER_ROWS` in tools/index.py), so a new file
  elsewhere fails until it gets a row (W2.16: catch-all `src/` and `tools/` rows had made this never fail). Every
  row's doc exists; every path.py:function a doc names **in backticks** is a real function or class (a name
  outside backticks is not checked: write code refs in backticks); `architecture/index.json` is current. The map
  holds only files git tracks or has staged.
- **Diagram check** (`tools/render_diagrams.py --check`): the first Mermaid block of each design doc, and each block
  of `ARCHITECTURE.md`, has a PNG in `architecture/img/` drawn from the current source (sha256 in
  `architecture/img/diagrams.sha256`). The check needs only Python. Redraw with `python3 tools/render_diagrams.py`:
  it needs Node (`npx`, Mermaid CLI 11.4.2) and a Chromium; it finds the preinstalled one, or set
  `PUPPETEER_EXECUTABLE_PATH`. Without Node it stops with a plain message (exit 3).
- **Process log**: every push attempt, passed or blocked, appends one JSON line to an untracked spool,
  `process/.spool/<session id>.jsonl` (git-ignored, so a push leaves the tree clean). The next `git commit` moves the
  lines into the tracked `process/<session id>.jsonl` and stages it (`CLAUDE_CODE_SESSION_ID`, else the host name;
  one file per session, so no merge conflicts). Not in a call that also merges, pulls, rebases, checks out, stashes
  or resets. Each line: time, head and upstream, the item IDs pushed, each check (`uncommitted`, `threads` when a
  threads file changed, `tests`, `diagrams`, `index`) with pass/fail and seconds, the blocked reason, gate seconds,
  and the doc check's flows and flags. No secrets.
- **CI** (`.github/workflows/ci.yml`, every push): `uv lock --check`, `uv sync --frozen`, pytest, the diagram and
  index checks, `tools/gates.py drift` (a warning when a code file changed while no architecture doc naming it
  changed; never a failure), and shellcheck on `trial/*.sh`.
- **Other clones** (Florin's PC): `python3 tools/gates.py install` writes git `commit-msg` and `pre-push` hooks
  that call the same checks.
- **Emergency bypass** (manager only): `BE_GATES_SKIP=1 git push ...` (or `git commit`), or the variable in the
  environment. Say so in the report with the reason. CI still runs.

## Advisory doc check

After the push checks pass, and only when the push changes code an architecture doc names: `tools/doccheck.py`
asks a small fast model (`claude -p --model haiku`, on the developer's own plan) whether the diff still matches the
doc's first diagram, for at most 2 docs. Answer: `{"match": true|false, "issues": [at most 3]}`. Never blocks. The
result is shown to the session and appended to `evals/results/doccheck.jsonl` (git-ignored, local to each clone).
The child run has hooks off (`disableAllHooks`, `BE_GATES_CHILD=1`), no tools, runs outside the repo, and stops at
60 s. No `claude` installed: "skipped". Prompt: `tools/doccheck_prompt.v1.md` (a new version file for any change).
By hand: `python3 tools/doccheck.py A..B`. A local development tool only: never on a server (rule 6).

## Session threads and compaction

Each session may keep its open items (promises, waits, decisions for Florin, reviews, child sessions) in
`sessions/<role>.json`, overwritten, at most 40 items, schema `sessions/schema.v1.json`. The role comes from
`BE_SESSION_ROLE` or the untracked file `sessions/.role`. `.claude/settings.json` runs `tools/threads.py show`
after a compaction (SessionStart, matcher `compact`) and `show --summary` before one (PreCompact, auto and manual),
so the items survive. `autoCompactWindow` is 200,000 tokens. No role or no file: the hooks print nothing.

## Finding your way

- `python3 tools/where.py <topic>`: flow docs, doc sections, code with line ranges, tests (by name or by the code
  they import), ADRs (by title or linked from the flow doc), doc lines with the phrase.
  `python3 tools/where.py --file gates.py`: one file's function map.
- `python3 tools/next_id.py adr|p|w [N]`: the next free number (files and git history; IDs never reused).
- `python3 tools/process_stats.py [--since DAY] [--json]`: push attempts, blocks by reason, median gate time,
  retries after the remote moved, doc-check flags fixed or left.
- `python3 tools/nav_stats.py [FOLDER] [--tasks]`: on Florin's PC, counts from Claude Code transcripts (reads and
  searches before the first edit, tokens per call). Counts only: never message text, file names, commands or keys.

## Where in the code

- Gates: `tools/gates.py:hook`, `tools/gates.py:git_calls`, `tools/gates.py:strip_heredocs`,
  `tools/gates.py:is_push`, `tools/gates.py:push_range`, `tools/gates.py:message_ok`, `tools/gates.py:commit_message`,
  `tools/gates.py:run_checks`, `tools/gates.py:dirty`, `tools/gates.py:threads_check`,
  `tools/gates.py:flush_spool`, `tools/gates.py:drift`, `tools/gates.py:install`; tests `tests/test_gates.py`.
- Index and search: `tools/index.py:build`, `tools/index.py:check`, `tools/where.py:find`,
  `tools/where.py:file_map`, `tools/next_id.py:next_p`, `tools/next_id.py:next_w`; tests `tests/test_tools.py`.
- Diagrams: `tools/render_diagrams.py:sources`, `tools/render_diagrams.py:drifted`,
  `tools/render_diagrams.py:render`; tests `tests/test_render_diagrams.py`.
- Doc check: `tools/doccheck.py:check`, `tools/doccheck.py:flows_for`, `tools/doccheck.py:ask`,
  `tools/doccheck.py:parse`; tests `tests/test_doccheck.py`.
- Threads: `tools/threads.py:check_file`, `tools/threads.py:show`; tests `tests/test_threads.py`.
- Stats: `tools/process_stats.py:summary`, `tools/nav_stats.py:rows_for`; tests `tests/test_gates.py`,
  `tests/test_nav_stats.py`.
- Evals manifest: tests `tests/test_evals_manifest.py`. C4 model: `architecture/workspace.dsl`.
