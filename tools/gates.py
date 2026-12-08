"""Hard gates for every work item: plain code, deterministic, fast to read. Ported from the sibling repo
planning-harvest, adapted (no database, no cards).

  python3 tools/gates.py hook               # Claude Code PreToolUse hook (.claude/settings.json): reads the tool call
  python3 tools/gates.py commit-msg FILE    # git commit-msg hook (install puts it in .git/hooks)
  python3 tools/gates.py pre-push           # the push checks by hand (also the git pre-push hook)
  python3 tools/gates.py drift [A..B]       # CI warning: code changed, the doc that names it did not (never fails)
  python3 tools/gates.py install            # git commit-msg and pre-push hooks for clones outside Claude Code

On `git commit -m` the hook checks the message starts with an item ID ("W1.2: ...", "P7: ...", "ADR 0003: ...", or
several: "P7, W1.1: ...") or is a merge, a revert or "Work plan: ...".

On `git push` it checks, in this order: a clean tree (no uncommitted change to a tracked file, no untracked file in
the code folders); changed threads files pass sessions/schema.v1.json; then pytest -q, the diagram check
(tools/render_diagrams.py --check) and the index check (tools/index.py --check), within 600 s in all. The first
failure blocks the push with a short reason. A timeout or an error blocks too (fails closed). Then the advisory model
check (tools/doccheck.py), which never blocks.

Each push attempt adds one JSON line: time, items, each check with pass/fail and seconds, the blocked reason, gate
seconds, the doc check's flags. It goes first to an untracked spool (process/.spool/<session id>.jsonl, ignored by
git, so a push leaves the tree clean); the next `git commit` moves the spooled lines into the tracked
process/<session id>.jsonl and stages it, so the commit carries them (one file per session: no merge conflicts).
tools/process_stats.py sums them.

Emergency bypass (the manager only, say so in the report): put BE_GATES_SKIP=1 in front of the command
(`BE_GATES_SKIP=1 git push ...`) or in the environment. Exit code 2 blocks the tool call (Claude Code hooks)."""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_ID = r"(?:W\d+\.\d+[a-z]?|P\d+|ADR \d{4})"                     # this repo's IDs (tools/next_id.py)
ITEM = re.compile(rf"^{_ID}(?:\s*[,/+&]\s*{_ID})*:\s+\S")
ALLOWED = re.compile(r"^(?:Merge\b|Revert\b|Work plan:\s+\S)")
_START = r"(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*"                    # a command's start, after VAR=value prefixes
PUSH = re.compile(_START + r"git(?:\s+-[cC]\s+\S+)*\s+push\b")
COMMIT = re.compile(_START + r"git(?:\s+-[cC]\s+\S+)*\s+commit\b")
MOVES_TREE = re.compile(_START + r"git(?:\s+-[cC]\s+\S+)*\s+(?:merge|pull|rebase|cherry-pick|checkout|switch|stash|reset)\b")
BLOCK = 2
BUDGET = 600              # seconds for all push checks; below the hook's own 900 s limit (.claude/settings.json)
CODE_DIRS = ("src/", "tests/", "tools/", "trial/")
DRIFT_DIRS = ("src/", "tools/", "trial/")                        # code whose doc should move with it
LOGS = ("process/", "evals/results/doccheck.jsonl")   # written by the gate itself: never "uncommitted changes"


def message_ok(msg: str) -> tuple[bool, str]:
    """(ok, why not): the first line starts with an item ID, or is a merge, a revert or a work-plan edit."""
    first = (msg or "").strip().splitlines()[0] if (msg or "").strip() else ""
    if ITEM.match(first) or ALLOWED.match(first):
        return True, ""
    return False, ("commit message must start with the work item ID, e.g. \"W1.2: ...\", \"P7: ...\" or "
                   f"\"ADR 0003: ...\" (or \"Merge ...\", \"Work plan: ...\"); got: {first[:60]!r}")


def commit_message(command: str) -> str | None:
    """The -m/--message text of a `git commit` command, or None when there is none to read (-F, an editor)."""
    m = COMMIT.search(command)
    seg = command[m.start():].lstrip(";&|(\n \t") if m else command
    seg = re.split(r"\s(?:&&|\|\||;|\|)\s", seg)[0]
    try:
        words = shlex.split(seg)
    except ValueError:
        return None
    parts: list[str] = []
    i = 0
    while i < len(words):
        w = words[i]
        if w in ("-m", "--message") and i + 1 < len(words):
            parts.append(words[i + 1])
            i += 2
            continue
        if w.startswith("--message="):
            parts.append(w.split("=", 1)[1])
        elif re.fullmatch(r"-[a-zA-Z]*m", w) and i + 1 < len(words):            # -qm "msg", -am "msg"
            parts.append(words[i + 1])
            i += 2
            continue
        elif re.fullmatch(r"-[a-zA-Z]*m.+", w) and not w.startswith("--"):        # -m"msg"
            parts.append(w[w.index("m") + 1:])
        i += 1
    return "\n\n".join(parts) if parts else None


def skipped(command: str = "") -> bool:
    return os.environ.get("BE_GATES_SKIP") == "1" or bool(re.search(r"(^|\s)BE_GATES_SKIP=1\s", command))


def session_id() -> str:
    """This Claude Code session (CLAUDE_CODE_SESSION_ID), else the machine's name; safe as a file name."""
    raw = os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("CLAUDE_SESSION_ID") or socket.gethostname()
    return re.sub(r"[^A-Za-z0-9_.-]", "_", raw)[:80] or "unknown"


def process_dir() -> Path:
    """BE_PROCESS_DIR if set (tests), else process/ in the repo."""
    return Path(os.environ["BE_PROCESS_DIR"]) if os.environ.get("BE_PROCESS_DIR") else ROOT / "process"


def process_log() -> Path:
    """Where a push attempt's line goes first: BE_PROCESS_LOG if set (tests), a temp file under pytest, else the
    untracked spool process/.spool/<session id>.jsonl."""
    if os.environ.get("BE_PROCESS_LOG"):
        return Path(os.environ["BE_PROCESS_LOG"])
    if "PYTEST_CURRENT_TEST" in os.environ and not os.environ.get("BE_PROCESS_DIR"):
        return Path(tempfile.gettempdir()) / "process-test.jsonl"
    return process_dir() / ".spool" / f"{session_id()}.jsonl"


def flush_spool(runner=subprocess.run, cwd: Path | None = None) -> int:
    """Before a commit: move the spooled lines into the tracked process/<session>.jsonl and stage it, so the commit
    carries them. Returns lines moved. Never blocks: any error leaves the spool for the next commit."""
    spool = process_dir() / ".spool" / f"{session_id()}.jsonl"
    if "PYTEST_CURRENT_TEST" in os.environ and not os.environ.get("BE_PROCESS_DIR"):
        return 0
    try:
        lines = [l for l in spool.read_text().splitlines() if l.strip()] if spool.exists() else []
        if not lines:
            return 0
        target = process_dir() / f"{session_id()}.jsonl"
        with target.open("a") as fh:
            fh.write("\n".join(lines) + "\n")
        spool.write_text("")
        runner(["git", "add", str(target)], cwd=cwd or ROOT, capture_output=True, text=True, timeout=30)
        return len(lines)
    except Exception:                                               # noqa: BLE001 - the log never blocks a commit
        return 0


def append_process(entry: dict, log: Path | None = None) -> None:
    log = log or process_log()
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def git_out(*args: str, runner=subprocess.run) -> str:
    try:
        r = runner(["git", *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:                                               # noqa: BLE001
        return ""


def pushed_items(runner=subprocess.run) -> list[str]:
    """Item IDs at the start of the commits this push sends (upstream..HEAD), merges left out."""
    subjects = git_out("log", "--no-merges", "--format=%s", "@{u}..HEAD", runner=runner).splitlines()
    out = []
    for s in subjects:
        for m in re.findall(rf"^({_ID}(?:\s*[,/+&]\s*{_ID})*):", s):
            for i in re.split(r"\s*[,/+&]\s*", m):
                if i not in out:
                    out.append(i)
    return out


def threads_check(runner=subprocess.run, root: Path = ROOT) -> tuple[bool, str]:
    """(triggered, why blocked or ""). The pushed commits' changed sessions/*.json (still present) must pass the
    schema (tools/threads.py)."""
    files = sorted({f for f in git_out("log", "--no-merges", "--name-only", "--format=", "@{u}..HEAD",
                                       runner=runner).splitlines()
                    if f.startswith("sessions/") and f.endswith(".json") and f != "sessions/schema.v1.json"})
    files = [f for f in files if (root / f).exists()]
    if not files:
        return False, ""
    import importlib.util
    spec = importlib.util.spec_from_file_location("threads", root / "tools" / "threads.py")
    threads = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(threads)
    schema = root / "sessions" / "schema.v1.json"
    bad = [e for f in files for e in threads.check_file(root / f, schema)]
    if bad:
        return True, ("push blocked: a threads file breaks sessions/schema.v1.json (python3 tools/threads.py check): "
                      + "; ".join(bad[:3]))[:400]
    return True, ""


def dirty(runner=subprocess.run) -> str:
    """Why the working tree is not the commit being pushed, or "". The checks run on the tree, so it must be clean:
    no uncommitted change to a tracked file, no untracked file in the code folders."""
    r = runner(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return "git status failed"
    lines = [l for l in r.stdout.splitlines() if l.strip()]
    lines = [l for l in lines if not l[3:].startswith(LOGS)]
    tracked = [l[3:] for l in lines if not l.startswith("??")]
    loose = [l[3:] for l in lines if l.startswith("??") and l[3:].startswith(CODE_DIRS)]
    if tracked or loose:
        names = ", ".join((tracked + loose)[:4]) + (" ..." if len(tracked + loose) > 4 else "")
        return f"uncommitted changes ({names}): commit or stash them first, the checks run on the working tree"
    return ""


def python_cmd(root: Path = ROOT, which=None) -> list[str]:
    """The checks run in the uv environment (uv run --frozen python: exactly uv.lock) when this clone has one (.venv
    from `uv sync`); otherwise this Python, so a clone without uv keeps working."""
    import shutil
    which = which or shutil.which
    if which("uv") and (root / "uv.lock").exists() and (root / ".venv").is_dir():
        return ["uv", "run", "--frozen", "python"]
    return [sys.executable]


def run_checks(env: dict | None = None, runner=subprocess.run, budget: float = BUDGET,
               clock=time.monotonic, steps_out: list | None = None) -> tuple[bool, str]:
    """A clean tree, valid threads files, then pytest, the diagram check and the index check, within `budget` seconds
    in all. Fails closed: a timeout or any error blocks the push with its reason. Returns (ok, reason); steps_out, if
    given, gets {check, ok, seconds} for each check run."""
    env = dict(os.environ) if env is None else env
    steps_out = [] if steps_out is None else steps_out
    t0 = clock()
    try:
        why = dirty(runner)
    except Exception as e:                                          # noqa: BLE001 - fail closed
        why = f"could not read git status ({type(e).__name__})"
    steps_out.append({"check": "uncommitted", "ok": not why, "seconds": round(clock() - t0, 1)})
    if why:
        return False, f"push blocked: {why}"
    t0 = clock()
    try:
        triggered, why = threads_check(runner)
    except Exception as e:                                          # noqa: BLE001 - fail closed
        triggered, why = True, f"push blocked: the threads check failed ({type(e).__name__})"
    if triggered:                                                   # logged only when a threads file changed
        steps_out.append({"check": "threads", "ok": not why, "seconds": round(clock() - t0, 1)})
    if why:
        return False, why
    py = python_cmd()
    steps = [("tests", [*py, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"]),
             ("diagrams", [*py, "tools/render_diagrams.py", "--check"]),
             ("index", [*py, "tools/index.py", "--check"])]
    end = clock() + budget
    for name, cmd in steps:
        t0 = clock()
        left = end - t0
        if left <= 0:
            return False, f"push blocked: the checks took longer than {budget:.0f} s (before {name})"
        try:
            r = runner(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=left)
        except subprocess.TimeoutExpired:
            steps_out.append({"check": name, "ok": False, "seconds": round(clock() - t0, 1)})
            return False, f"push blocked: {name} did not finish within the {budget:.0f} s budget"
        except Exception as e:                                      # noqa: BLE001 - fail closed
            steps_out.append({"check": name, "ok": False, "seconds": round(clock() - t0, 1)})
            return False, f"push blocked: {name} could not run ({type(e).__name__}: {e})"[:400]
        ok = r.returncode == 0 or (name == "tests" and r.returncode == 5)    # 5: no tests collected
        steps_out.append({"check": name, "ok": ok, "seconds": round(clock() - t0, 1)})
        if not ok:
            tail = " | ".join(l for l in (r.stdout + r.stderr).strip().splitlines()[-3:])[:400]
            return False, f"push blocked: {name} failed ({clock() - t0:.0f} s): {tail}"
    return True, ""


def hook(stdin: str, runner=subprocess.run, advisory=None, log: Path | None = None,
         clock=time.monotonic) -> tuple[int, str, str]:
    """Claude Code PreToolUse. Returns (exit code, stdout, stderr)."""
    if os.environ.get("BE_GATES_CHILD") == "1":                 # the model check's own child run: never recurse
        return 0, "", ""
    try:
        call = json.loads(stdin or "{}")
    except json.JSONDecodeError:
        return 0, "", ""
    if not isinstance(call, dict) or call.get("tool_name") != "Bash":
        return 0, "", ""
    command = (call.get("tool_input") or {}).get("command") or ""
    if skipped(command):
        return 0, "", ""
    if COMMIT.search(command):
        msg = commit_message(command)
        if msg is not None:
            ok, why = message_ok(msg)
            if not ok:
                return BLOCK, "", "BLOCKED: " + why + " (AGENTS.md, How to do a work item)"
        if not MOVES_TREE.search(command):                       # a merge in the same call would refuse a staged file
            flush_spool(runner)                                 # the commit carries the spooled push lines
    if PUSH.search(command):
        steps: list = []
        t0 = clock()
        ok, why = run_checks(None, runner, steps_out=steps, clock=clock)
        entry = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "session": session_id(),
                 "head": git_out("rev-parse", "HEAD", runner=runner), "upstream": git_out(
                     "rev-parse", "@{u}", runner=runner), "items": pushed_items(runner), "checks": steps,
                 "blocked": None if ok else why[:400], "gate_seconds": round(clock() - t0, 1)}
        if not ok:
            _log(entry, log)
            return BLOCK, "", why
        got = (advisory or _advisory)()
        note, results = got if isinstance(got, tuple) else (got, [])
        entry["doccheck"] = {"flows": [{"flow": r.get("flow"), "issues": len(r.get("issues") or []),
                                        "status": r.get("status")} for r in results],
                             "flags": sum(1 for r in results if r.get("status") == "ok" and r.get("match") is False)}
        _log(entry, log)
        if note:
            return 0, json.dumps({"systemMessage": note}), ""
    return 0, "", ""


def _log(entry: dict, log: Path | None) -> None:
    try:
        append_process(entry, log)
    except Exception:                                               # noqa: BLE001 - the log never blocks a push
        pass


def guarded_failure(stdin: str, exc: BaseException) -> tuple[int, str, str]:
    """The hook itself failed: block a git commit or push (fail closed), let every other command through."""
    try:
        command = ((json.loads(stdin or "{}").get("tool_input") or {}).get("command") or "")
    except Exception:                                               # noqa: BLE001
        command = stdin or ""
    if PUSH.search(command) or COMMIT.search(command) or re.search(r"\bgit\b.*\b(push|commit)\b", command):
        return BLOCK, "", f"blocked: the gate check failed ({type(exc).__name__}: {exc})"[:400]
    return 0, "", ""


def _advisory() -> tuple[str, list]:
    """(the note for Claude, the doc check's results); the results feed the process log."""
    if not (ROOT / "tools" / "doccheck.py").exists():
        return "", []
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        import doccheck
        results = doccheck.check(doccheck.push_range())
        return doccheck.summary(results), results
    except Exception as e:                                         # noqa: BLE001 - advisory: never blocks
        return f"doc check skipped ({type(e).__name__})", []


# --- CI warning: code changed but not the doc that names it ------------------------------------------------

def changed_files(rng: str) -> list[str]:
    r = subprocess.run(["git", "diff", "--name-only", rng], cwd=ROOT, capture_output=True, text=True)
    return [l for l in r.stdout.splitlines() if l.strip()]


def docs_naming(index: dict) -> dict[str, set[str]]:
    """Code file path -> docs whose text names it (index docs: `modules` paths and `refs` path:function)."""
    out: dict[str, set[str]] = {}
    for doc, d in index.get("docs", {}).items():
        if not doc.startswith("architecture/"):
            continue
        for path in set(d.get("modules", [])) | {r[0] for r in d.get("refs", [])}:
            out.setdefault(path, set()).add(doc)
    return out


def drift(files: list[str], index: dict) -> list[tuple[str, list[str]]]:
    """Changed code files whose docs (every architecture doc naming them) did not change. Files no doc names are
    not flagged (the index check already makes each one sit under a flow-map row)."""
    docs_changed = {f for f in files if f.startswith("architecture/")}
    naming = docs_naming(index)
    out = []
    for f in sorted(files):
        if not (f.startswith(DRIFT_DIRS) and f.endswith(".py")):
            continue
        docs = sorted(naming.get(f, set()))
        if docs and not set(docs) & docs_changed:
            out.append((f, docs))
    return out


def install(root: Path = ROOT) -> list[Path]:
    """Write git commit-msg and pre-push hooks that call these checks (clones outside Claude Code)."""
    hooks = root / ".git" / "hooks"
    hooks.mkdir(parents=True, exist_ok=True)
    out = []
    for name, arg in (("commit-msg", 'commit-msg "$1"'), ("pre-push", "pre-push")):
        p = hooks / name
        p.write_text(f'#!/bin/sh\nexec python3 "$(git rev-parse --show-toplevel)/tools/gates.py" {arg}\n')
        p.chmod(0o755)
        out.append(p)
    return out


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else ""
    if cmd == "hook":
        stdin = sys.stdin.read()
        try:
            code, out, err = hook(stdin)
        except Exception as e:                                      # noqa: BLE001 - fail closed for git only
            code, out, err = guarded_failure(stdin, e)
        if out:
            print(out)
        if err:
            print(err, file=sys.stderr)
        return code
    if cmd == "commit-msg" and len(argv) > 1:
        if skipped():
            return 0
        msg = "\n".join(l for l in Path(argv[1]).read_text().splitlines() if not l.startswith("#"))
        ok, why = message_ok(msg)
        if not ok:
            print(why, file=sys.stderr)
        return 0 if ok else 1
    if cmd == "pre-push":
        if skipped():
            return 0
        ok, why = run_checks()
        print("checks passed" if ok else why)
        return 0 if ok else 1
    if cmd == "drift":
        rng = argv[1] if len(argv) > 1 else "HEAD~1..HEAD"
        index = json.loads((ROOT / "architecture" / "index.json").read_text())
        found = drift(changed_files(rng), index)
        for f, docs in found:
            print(f"::warning::{f} changed but not its doc ({', '.join(docs)}): update the doc or say why")
        print(f"doc drift: {len(found)} code file(s) changed without their doc ({rng})")
        return 0
    if cmd == "install":
        for p in install():
            print(f"installed {p.relative_to(ROOT)}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
