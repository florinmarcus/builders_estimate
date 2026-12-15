"""Gates: the item-ID rule on commits, and tests + index check on pushes.

  python3 tools/gates.py hook       # Claude Code PreToolUse hook (reads the tool call on stdin)
  python3 tools/gates.py install    # git commit-msg and pre-push hooks for other clones
  python3 tools/gates.py commit-msg FILE
  python3 tools/gates.py pre-push

Exit 2 blocks the command in Claude Code; the message goes to stderr so the session sees why.
"""
from __future__ import annotations

import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ITEM = re.compile(r"^(W\d+\.\d+|P\d+|ADR \d{4})(, (W\d+\.\d+|P\d+|ADR \d{4}))*: \S")


def commit_ok(message: str) -> bool:
    """A commit message starts with an item ID: `W1.2: `, `P7: ` or `ADR 0003: ` (merges pass)."""
    first = message.strip().split("\n")[0]
    return bool(ITEM.match(first)) or first.startswith("Merge ")


def push_checks(root: Path = ROOT) -> list[str]:
    """Problems that block a push: failing tests, a broken doc <-> code index."""
    out = []
    if (root / "tests").exists():
        cmd = (["uv", "run", "pytest", "-q", "-x"] if (root / "pyproject.toml").exists() and shutil.which("uv")
               else [sys.executable, "-m", "pytest", "-q", "-x"])   # ADR 0006: uv when the repo has a pyproject
        r = subprocess.run(cmd, cwd=root, capture_output=True, text=True)
        if r.returncode not in (0, 5):  # 5 = no tests collected
            out.append("tests fail:\n" + "\n".join(r.stdout.strip().splitlines()[-15:]))
    r = subprocess.run([sys.executable, "tools/index.py", "--check"], cwd=root, capture_output=True, text=True)
    if r.returncode:
        out.append("index check fails:\n" + r.stdout.strip())
    return out


def _message(cmd: str) -> str | None:
    """The -m message of a `git commit` command, or None when there is no -m."""
    try:
        parts = shlex.split(cmd)
    except ValueError:
        return None
    for i, p in enumerate(parts):
        if p in ("-m", "--message") and i + 1 < len(parts):
            return parts[i + 1]
        if p.startswith("-m") and len(p) > 2 and not p.startswith("--"):
            return p[2:]
    return None


def hook(payload: dict) -> tuple[int, str]:
    """Decide a Bash tool call. Returns (exit code, reason)."""
    cmd = (payload.get("tool_input") or {}).get("command", "")
    if re.search(r"\bgit\b[^;&|]*\bcommit\b", cmd):
        msg = _message(cmd)
        if msg is not None and not commit_ok(msg):
            return 2, ("BLOCKED: the commit message must start with an item ID, e.g. `W1.2: ...`, `P7: ...` or "
                       "`ADR 0003: ...` (AGENTS.md, How to do a work item).")
    if re.search(r"\bgit\b[^;&|]*\bpush\b", cmd):
        problems = push_checks()
        if problems:
            return 2, "BLOCKED: push checks fail.\n" + "\n\n".join(problems)
    return 0, ""


def install(root: Path = ROOT) -> None:
    """Write git hooks that call these checks (for clones outside Claude Code)."""
    hooks = root / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    for name, arg in (("commit-msg", 'commit-msg "$1"'), ("pre-push", "pre-push")):
        p = hooks / name
        p.write_text(f'#!/bin/sh\nexec python3 "$(git rev-parse --show-toplevel)/tools/gates.py" {arg}\n')
        p.chmod(0o755)
    print("installed commit-msg and pre-push hooks")


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "hook":
        try:
            payload = json.loads(sys.stdin.read() or "{}")
        except ValueError:
            return 0
        code, why = hook(payload)
        if why:
            print(why, file=sys.stderr)
        return code
    if cmd == "install":
        install()
        return 0
    if cmd == "commit-msg" and len(argv) > 1:
        if commit_ok(Path(argv[1]).read_text()):
            return 0
        print("commit message must start with an item ID, e.g. `W1.2: ...`", file=sys.stderr)
        return 1
    if cmd == "pre-push":
        problems = push_checks()
        for p in problems:
            print(p, file=sys.stderr)
        return 1 if problems else 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
