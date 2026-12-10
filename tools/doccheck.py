"""Advisory model check on push: does the changed code still match its flow diagram? Ported from planning-harvest.
A local development tool only: it runs in the developer's own Claude Code session, never on a server (rule 6).

Called by tools/gates.py after the push checks pass. Only when the push changes code an architecture doc names (from
architecture/index.json): for up to MAX_FLOWS docs, a headless `claude -p` with a small fast model reads the diff of
those files and the doc's first Mermaid block, and answers {"match": true|false, "issues": [max 3]}.
Never blocks. Each result is appended to evals/results/doccheck.jsonl (date, item ID, flow, match, issues, model,
seconds, status, prompt): no code, no secrets. The file is git-ignored: local to each clone, so a push leaves the tree
clean; the result is also shown to the session, which notes it in its report. The child run has hooks off (settings
disableAllHooks, BE_GATES_CHILD=1), no tools, runs outside the repo, and stops at TIMEOUT; on timeout or when
`claude` is missing it logs "timeout" or "skipped". The prompt is a versioned file (PROMPT).

  python3 tools/doccheck.py [A..B]      # by hand: check this range (default: the upstream's range)"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "tools" / "doccheck_prompt.v1.md"
LOG = ROOT / "evals" / "results" / "doccheck.jsonl"
MODEL = "haiku"
TIMEOUT = 60
MAX_FLOWS = 2
MAX_DIFF = 12000
CODE_DIRS = ("src/", "tools/", "trial/", "deploy/")
NO_TOOLS = ["Bash", "Edit", "Write", "Read", "Glob", "Grep", "WebFetch", "WebSearch", "Task", "NotebookEdit"]


def git(*args: str) -> str:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def push_range() -> str:
    up = git("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}").strip()
    return f"{up}..HEAD" if up else "HEAD~1..HEAD"


def item_id(rng: str = "HEAD") -> str:
    """The item ID of the range's last commit."""
    m = re.match(r"(W\d+\.\d+[a-z]?|P\d+|ADR \d{4})",
                 git("log", "-1", "--format=%s", rng.split("..")[-1] or "HEAD").strip())
    return m.group(1) if m else ""


def flows_for(files: list[str], index: dict) -> list[tuple[str, list[str]]]:
    """Architecture docs naming the changed code files, most named first (a `path.py:function` ref counts double,
    a plain mention once); at most MAX_FLOWS."""
    code = [f for f in files if f.startswith(CODE_DIRS) and f.endswith(".py")]
    scored = []
    for doc, d in index.get("docs", {}).items():
        if not doc.startswith("architecture/"):
            continue
        refs = {r[0] for r in d.get("refs", [])}
        names = set(d.get("modules", []))
        hit = [f for f in code if f in refs | names]
        if hit:
            score = sum(2 if f in refs else 1 for f in hit)
            scored.append((-score, doc, hit))
    return [(doc, hit) for _, doc, hit in sorted(scored)[:MAX_FLOWS]]


def first_mermaid(doc: str) -> str:
    m = re.search(r"```mermaid\n(.*?)```", (ROOT / doc).read_text(), re.S)
    return m.group(1).strip() if m else ""


def parse(text: str) -> tuple[bool | None, list[str]]:
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None, []
    try:
        got = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None, []
    issues = [re.sub(r"\s+", " ", str(i)).strip()[:200] for i in (got.get("issues") or [])][:3]
    match = got.get("match")
    return (match if isinstance(match, bool) else None), issues


def ask(prompt: str, runner=subprocess.run, which=shutil.which) -> tuple[str, str]:
    """(status, output): ok, timeout, skipped (no claude) or error."""
    exe = which("claude")
    if not exe:
        return "skipped", "claude not installed"
    env = {**os.environ, "BE_GATES_CHILD": "1"}
    cmd = [exe, "-p", prompt, "--model", MODEL, "--output-format", "text",
           "--settings", json.dumps({"disableAllHooks": True}), "--disallowedTools", *NO_TOOLS]
    try:
        r = runner(cmd, cwd=tempfile.gettempdir(), env=env, capture_output=True, text=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return "timeout", ""
    return ("ok" if r.returncode == 0 else "error"), r.stdout


def log_path() -> Path:
    """BE_DOCCHECK_LOG if set (tests point it at a temp file), else the local log. Under pytest the local log is
    never written: only real pushes append to it."""
    env = os.environ.get("BE_DOCCHECK_LOG")
    if env:
        return Path(env)
    if "PYTEST_CURRENT_TEST" in os.environ:
        return Path(tempfile.gettempdir()) / "doccheck-test.jsonl"
    return LOG


def record(entry: dict, log: Path | None = None) -> None:
    log = log or log_path()
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def check(rng: str, runner=subprocess.run, which=shutil.which, log: Path | None = None, now=None,
          index: dict | None = None) -> list[dict]:
    """Ask the model about each flow the range touches; log and return one entry per flow."""
    if index is None:
        index = json.loads((ROOT / "architecture" / "index.json").read_text())
    files = [l for l in git("diff", "--name-only", rng).splitlines() if l.strip()]
    out = []
    template = PROMPT.read_text()
    for doc, mods in flows_for(files, index):
        diff = git("diff", rng, "--", *mods)[:MAX_DIFF]
        prompt = template.format(flow=doc, diagram=first_mermaid(doc), diff=diff)
        t0 = time.monotonic()
        status, text = ask(prompt, runner, which)
        match, issues = parse(text) if status == "ok" else (None, [])
        if status == "ok" and match is None:
            status = "unparsed"
        entry = {"date": (now or dt.datetime.now(dt.timezone.utc)).isoformat(timespec="seconds"), "item": item_id(rng),
                 "flow": doc, "match": match, "issues": issues, "model": MODEL,
                 "seconds": round(time.monotonic() - t0, 1), "status": status, "prompt": PROMPT.name}
        record(entry, log)
        out.append(entry)
    return out


def summary(results: list[dict]) -> str:
    if not results:
        return ""
    parts = []
    for r in results:
        name = Path(r["flow"]).name
        if r["status"] != "ok":
            parts.append(f"{name}: {r['status']}")
        elif r["match"]:
            parts.append(f"{name}: matches")
        else:
            parts.append(f"{name}: may not match: " + "; ".join(r["issues"]))
    return "doc check (advisory, logged in evals/results/doccheck.jsonl): " + " | ".join(parts)


if __name__ == "__main__":
    print(summary(check(sys.argv[1] if len(sys.argv) > 1 else push_range())) or "no flow code changed")
