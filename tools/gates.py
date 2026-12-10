"""Hard gates for every work item: plain code, deterministic, fast to read. Ported from the sibling repo
planning-harvest, adapted (no database, no cards).

  python3 tools/gates.py hook               # Claude Code PreToolUse hook (.claude/settings.json): reads the tool call
  python3 tools/gates.py commit-msg FILE    # git commit-msg hook (install puts it in .git/hooks)
  python3 tools/gates.py pre-push           # the push checks by hand (also the git pre-push hook)
  python3 tools/gates.py drift [A..B]       # CI warning: code changed, the doc that names it did not (never fails)
  python3 tools/gates.py install            # git commit-msg and pre-push hooks for clones outside Claude Code

On `git commit` the hook checks the message starts with an item ID ("W1.2: ...", "P7: ...", "ADR 0003: ...", or
several: "P7, W1.1: ...") or is a merge, a revert or "Work plan: ...". The message is read from -m, a message
here-document, -F file, -F - <<'EOF', or -C rev; a commit with no message it can read (an editor, a template) is
blocked with a plain reason (W2.19).

A git push or commit is found anywhere in the command (git_calls): after ; && || | & or a newline, inside { } ( ),
$( ) and backticks, in sh/bash -c '...' and eval, after wrappers (env, command, sudo...), as /usr/bin/git, and after
git's own options (git --no-pager -C dir push). Backslash-newline is joined first. Here-document bodies are text,
not commands, unless their line names a shell (cat <<EOF | bash). A command it cannot read counts as a push or commit
if it names git and the word (fails closed); so does one where a word naming git and the word are left after the git
calls it understood (_backstop: git -c alias.p=push p).

On `git push` it checks, in this order: a clean tree (no uncommitted change to a tracked file, no untracked file the
checks read: the code folders, architecture/, decisions/, requirements/, evals/, root .py and .toml); changed threads
files (in upstream..HEAD, or origin's default branch..HEAD for a new branch) pass sessions/schema.v1.json; then
pytest -q (no tests collected fails too), the diagram check (tools/render_diagrams.py --check) and the index check
(tools/index.py --check), within 600 s in all. The first failure blocks the push with a short reason. A timeout or an
error blocks too (fails closed). Then the advisory model check (tools/doccheck.py), which never blocks. The checks
run on the working tree, not on the refs being pushed (P-row in the parking lot).

Each push attempt adds one JSON line: time, items, each check with pass/fail and seconds, the blocked reason, gate
seconds, the doc check's flags. It goes first to an untracked spool (process/.spool/<session id>.jsonl, ignored by
git, so a push leaves the tree clean); the next `git commit` moves the spooled lines into the tracked
process/<session id>.jsonl and stages it, so the commit carries them (one file per session: no merge conflicts).
tools/process_stats.py sums them.

Emergency bypass (the manager only, say so in the report): put BE_GATES_SKIP=1 in front of the command
(`BE_GATES_SKIP=1 git push ...`) or in the environment. Exit code 2 blocks the tool call (Claude Code hooks); any
other code lets it through, so the hook exits 2 when it breaks."""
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
GIT_SUBS_MOVING = {"merge", "pull", "rebase", "cherry-pick", "checkout", "switch", "stash", "reset"}
GIT_OPTS_WITH_ARG = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--super-prefix"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
RUNS_TEXT = {"source", ".", "eval", "exec", "xargs", "parallel", "su", "sudo", "ssh", "script"}  # may run stdin
SEPARATORS = {";", "&", "&&", "|", "||", "|&", ";;", "(", ")", "{", "}", "!", "\n"}
HEREDOC = re.compile(r"(?<!<)<<-?(?!<)[ \t]*(['\"]?)([\w.-]+)\1")
MSG_HEREDOC = re.compile(r"""(-[a-zA-Z]*m|--message)(=|[ \t]*)"\$\(\s*cat\s*<<(-?)[ \t]*(['"]?)([\w.-]+)\4[ \t]*\n"""
                         r"""(.*?)\n[ \t]*\5[ \t]*\n\s*\)"(?=[\s;&|)]|$)""", re.S)
STDIN_COMMIT = re.compile(r"\bgit\b.*\bcommit\b.*(?:\s-[a-zA-Z]*F[ \t]*-|\s--file[= ]-)(?=[\s;&|)<]|$)")
GIT_SUBS_KNOWN = {"add", "blame", "branch", "checkout", "cherry-pick", "clean", "clone", "describe", "diff", "fetch",
                  "grep", "init", "log", "ls-files", "ls-remote", "ls-tree", "merge", "merge-base", "mv", "pull",
                  "rebase", "reflog", "remote", "reset", "restore", "rev-list", "rev-parse", "rm", "shortlog", "show",
                  "show-ref", "stash", "status", "switch", "tag", "worktree", "cat-file", "check-ignore"}
BLOCK = 2
BUDGET = 600              # seconds for all push checks; below the hook's own 900 s limit (.claude/settings.json)
CODE_DIRS = ("src/", "tests/", "tools/", "trial/", "deploy/")
CHECKED = CODE_DIRS + ("architecture/", "decisions/", "requirements/", "evals/")   # untracked files the checks read
DRIFT_DIRS = ("src/", "tools/", "trial/")                        # code whose doc should move with it
LOGS = ("process/", "evals/results/doccheck.jsonl")   # written by the gate itself: never "uncommitted changes"


def message_ok(msg: str) -> tuple[bool, str]:
    """(ok, why not): the first line starts with an item ID, or is a merge, a revert or a work-plan edit."""
    first = (msg or "").strip().splitlines()[0] if (msg or "").strip() else ""
    if ITEM.match(first) or ALLOWED.match(first):
        return True, ""
    return False, ("commit message must start with the work item ID, e.g. \"W1.2: ...\", \"P7: ...\" or "
                   f"\"ADR 0003: ...\" (or \"Merge ...\", \"Work plan: ...\"); got: {first[:60]!r}")


class Unsure(Exception):
    """The command could not be read (unbalanced quotes, too deep): callers fail closed."""


def _tokens(text: str) -> list[str]:
    lex = shlex.shlex(text, posix=True, punctuation_chars=";&|()<>`\n")
    lex.whitespace, lex.whitespace_split, lex.commenters = " \t\r", True, ""
    try:
        return list(lex)
    except ValueError as e:
        raise Unsure(str(e)) from e


def _state(text: str, end: int) -> str:
    """Where position `end` of the command is: "" (plain shell), "'" or '"' (inside quotes), "#" (in a comment) or
    "<" (inside a here-document body). A rough reader, used only to decide whether a here-document is a commit
    message; when it is wrong the body stays visible (fails closed)."""
    q, i, ends = "", 0, []
    while i < end:
        ch = text[i]
        if q == "<":                                                # a here-document body: skip whole lines
            j = text.find("\n", i)
            j = len(text) if j < 0 else j
            if text[i:j].strip() == ends[0]:
                ends.pop(0)
                q = "<" if ends else ""
            i = j + 1
            continue
        if q == "#":
            if ch == "\n":
                q = ""
                continue
        elif q == "'":
            q = "" if ch == "'" else q
        elif q == '"':
            if ch == "\\":
                i += 1
            elif ch == '"':
                q = ""
        elif ch == "\\":
            i += 1
        elif ch in "'\"":
            q = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t\n;&|("):
            q = "#"
        elif ch == "<" and (h := HEREDOC.match(text, i)) and not text.startswith("<<<", i):
            ends.append(h.group(2))
            i = h.end()
            continue
        elif ch == "\n" and ends:
            q = "<"
        i += 1
    return q


def _prepare(command: str) -> tuple[str, dict[str, str]]:
    """The command as the gate reads it, and the commit messages taken out of it. A message here-document,
    -m "$(cat <<'EOF' ... EOF)", or the here-document fed to `git commit -F -`, becomes one word, __BE_MSG_n__; its
    body goes in the dict. Any other here-document body is text fed to a program and is dropped, unless its line
    names a shell or a program that may run it (SHELLS, RUNS_TEXT: cat <<EOF | bash, sudo bash <<EOF): then it is
    read as commands. A <<WORD in quotes or a comment, or with no closing word, is not a here-document (W2.19). Then
    backslash-newline is joined, as bash does (`git \\<newline>push`)."""
    bodies: dict[str, str] = {}
    text, pos = command, 0
    while m := MSG_HEREDOC.search(text, pos):
        if _state(text, m.start()) == "" and (m.start() == 0 or text[m.start() - 1] in " \t\n"):
            ph = f"__BE_MSG_{len(bodies)}__"
            bodies[ph] = m.group(6)
            text = text[:m.start()] + m.group(1) + ("=" if m.group(2) == "=" else " ") + ph + text[m.end():]
            pos = m.start() + len(m.group(1)) + 1 + len(ph)
        else:
            pos = m.start() + 1
    lines, out, i = text.split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        i += 1
        to_shell = any(w.rsplit("/", 1)[-1] in SHELLS | RUNS_TEXT for w in re.split(r"[\s;&|()]+", line))
        tail = []                                                   # closing words, after this line
        for h in HEREDOC.finditer(line):
            before = "\n".join(out + [line[:h.start()]])
            if _state(before, len(before)) != "" or line.startswith("<<<", h.start()):
                continue                                            # in quotes or a comment: not a here-document
            end = next((k for k in range(i, len(lines)) if lines[k].strip() == h.group(2)), None)
            if end is None:
                continue                                            # no closing word: not a here-document
            if STDIN_COMMIT.search(line):                           # git commit -F - <<'EOF': the message
                ph = f"__BE_MSG_{len(bodies)}__"
                bodies[ph] = "\n".join(lines[i:end])
                line, i = line[:h.start()] + ph + line[h.end():], end + 1
            elif not to_shell:                                      # text fed to a program: not commands
                tail, i = [lines[end]], end + 1
            break                                                   # one here-document per line is read
        out += [line, *tail]
    return "\n".join(out).replace("\\\n", ""), bodies


def _inner(tok: str) -> list[str]:
    """Command text a word runs as it is expanded: each $( ... ) (balanced) and each `...`."""
    out = re.findall(r"`([^`]*)`", tok)
    i = 0
    while True:
        i = tok.find("$(", i)
        if i < 0:
            return out
        depth, j = 0, i + 1
        while j < len(tok):
            depth += {"(": 1, ")": -1}.get(tok[j], 0)
            if depth == 0:
                break
            j += 1
        out.append(tok[i + 2:j])
        i = j


def git_calls(command: str, depth: int = 0) -> list[tuple[str, list[str], list[str]]]:
    """Every git subcommand the command can run: (subcommand, the words after it, the words from git up to it, so
    `git -C dir` is known). Found anywhere in a list (; && || | & newline, { }, ( )), after VAR=value, wrappers
    (command, env, sudo, xargs...) or a path (/usr/bin/git), after git's own options (-C dir, -c k=v, --no-pager),
    inside $( ) and backticks, in sh/bash -c '...' and eval. Commit message here-documents are one word
    (_prepare); every other here-document body is read as commands. Raises Unsure when it cannot read the
    command."""
    if depth > 4:
        raise Unsure("nested too deep")
    text = _prepare(command)[0] if depth == 0 else command
    toks = _tokens(text)
    calls: list[tuple[str, list[str], list[str]]] = []
    cmds, cur = [], []
    for t in toks:
        if t in SEPARATORS or (t and set(t) <= set(";&|()`\n")):   # punctuation (and bare backticks) ends a command
            cmds.append(cur)
            cur = []
        else:
            cur.append(t)
    cmds.append(cur)
    for words in cmds:
        for i, w in enumerate(words):
            for inner in _inner(w):
                calls += git_calls(inner, depth + 1)
            name = w.rsplit("/", 1)[-1]
            if name in SHELLS:
                k = next((k for k in range(i + 1, len(words)) if re.fullmatch(r"-[a-zA-Z]*c[a-zA-Z]*", words[k])),
                         None)
                if k is not None and k + 1 < len(words):
                    calls += git_calls(words[k + 1], depth + 1)
            elif name == "eval" and i == 0:
                calls += git_calls(" ".join(words[1:]), depth + 1)
            elif name == "git":
                j = i + 1
                while j < len(words) and words[j].startswith("-"):
                    j += 2 if words[j] in GIT_OPTS_WITH_ARG else 1
                if j < len(words):
                    calls.append((words[j], words[j + 1:], words[i:j]))
    return calls


def _backstop(text: str, calls: list, word: str) -> bool:
    """Fail closed when the careful reader missed one: a word naming git (git, /usr/bin/git, g=git) and a word
    naming `word` (push, alias.p=push) are both left after taking out every git call the reader did understand
    (a known subcommand such as log or status, with its words). A quoted phrase with a space in it is text for a
    program (grep "git push"), except where the reader runs it (bash -c, eval, $( )). A false alarm only runs
    the push checks, or asks for a plain git commit -m (P63)."""
    left = [w for w in _tokens(text) if w and not re.search(r"\s", w)]
    for sub, args, head in calls:
        if sub in GIT_SUBS_KNOWN:
            for w in [*head, sub, *args]:
                if w in left:
                    left.remove(w)
    return (any(re.search(r"(?:^|[^\w.-])git$", w) for w in left)
            and any(re.search(rf"(?<![\w.-]){word}(?![\w-])", w) for w in left))


def _runs(command: str, subs: set[str], word: str, backstop: bool = True) -> bool:
    """Does the command run git <one of subs>? When the command cannot be read, yes if git and the word both
    appear (fails closed); with backstop, also yes when _backstop finds them left over."""
    text = _prepare(command)[0]
    try:
        calls = git_calls(text)
        if any(sub in subs for sub, _, _ in calls):
            return True
        return backstop and _backstop(text, calls, word)
    except Unsure:
        return bool(re.search(rf"\bgit\b[\s\S]*\b{word}\b", text))


def is_push(command: str) -> bool:
    return _runs(command, {"push"}, "push")


def is_commit(command: str) -> bool:
    return _runs(command, {"commit"}, "commit")


def moves_tree(command: str) -> bool:
    return _runs(command, GIT_SUBS_MOVING, "(?:" + "|".join(GIT_SUBS_MOVING) + ")", backstop=False)


def _commit_opts(args: list[str]) -> dict:
    """The message options of one `git commit`: -m (each one), -F file, -C/-c rev, -t template, --fixup/--squash,
    --no-edit, short options joined (-qm, -am"x")."""
    o: dict = {"m": [], "F": None, "C": None, "t": None, "fixup": None, "no_edit": False}
    longs = {"message": "m", "file": "F", "reuse-message": "C", "reedit-message": "C", "template": "t",
             "fixup": "fixup", "squash": "fixup"}
    i = 0
    while i < len(args):
        w = args[i]
        i += 1
        key = val = None
        if w == "--":
            break
        if w.startswith("--"):
            name, eq, val = w[2:].partition("=")
            o["no_edit"] |= name == "no-edit"
            key = longs.get(name)
            if key and not eq:
                val, i = (args[i], i + 1) if i < len(args) else (None, i)
        elif w.startswith("-") and len(w) > 1:
            for k, ch in enumerate(w[1:], 1):
                if ch in "mFCct":
                    key = {"c": "C"}.get(ch, ch)
                    val = w[k + 1:]
                    if not val:
                        val, i = (args[i], i + 1) if i < len(args) else (None, i)
                    break
                if ch in "uS":                                      # an optional value joined to the letter
                    break
        if key == "m":
            o["m"].append(val or "")
        elif key and val is not None:
            o[key] = val
    return o


def _message_of(args: list[str], head: list[str], bodies: dict[str, str], cwd: str | None,
                runner=subprocess.run) -> tuple[str | None, str]:
    """(message, why it cannot be read) for one `git commit`. Message None and why "" means there is nothing to
    check (--no-edit: the message is already there, as in --amend --no-edit or a merge)."""
    o = _commit_opts(args)
    base = Path(cwd or os.getcwd())
    for k, w in enumerate(head[:-1]):
        if w == "-C":
            base = base / head[k + 1]
    if o["fixup"] is not None:
        return None, "a --fixup or --squash commit has no item ID in its subject; give the message with -m"
    if o["m"]:
        return "\n\n".join(bodies.get(v, v) for v in o["m"]), ""   # git joins -m values as paragraphs
    if o["F"] is not None:
        if o["F"] == "-":
            ph = next((a for a in args if a in bodies), None)
            if ph:
                return bodies[ph], ""
            return None, "the message comes on stdin, which the gate cannot read; give it with -m or -F - <<'EOF'"
        try:
            return (base / Path(o["F"]).expanduser()).read_text(), ""
        except (OSError, ValueError):
            return None, f"the gate cannot read the message file {o['F']!r}; give the message with -m"
    if o["C"] is not None:
        try:
            r = runner(["git", "log", "-1", "--format=%B", o["C"]], cwd=base, capture_output=True, text=True,
                       timeout=30)
            if r.returncode == 0:
                return r.stdout, ""
        except Exception:                                           # noqa: BLE001 - blocked below
            pass
        return None, f"the gate cannot read the message of {o['C']!r}; give the message with -m"
    if o["no_edit"]:
        return None, ""
    return None, "give the message with -m so the gate can check it (an editor or a template cannot be checked)"


def commit_problem(command: str, cwd: str | None = None, runner=subprocess.run) -> str:
    """Why this command's git commit(s) must be blocked, or "": each commit's message (-m, a message
    here-document, -F file or -F - <<'EOF', -C rev) must pass message_ok. A commit the gate cannot read is
    blocked with a plain reason (fails closed, W2.19)."""
    text, bodies = _prepare(command)
    try:
        calls = [(args, head) for sub, args, head in git_calls(text) if sub == "commit"]
    except Unsure as e:
        return f"the gate cannot read this command ({e}); write the commit as git commit -m \"W1.2: ...\""
    if not calls:
        return ("the command names git and commit, but the gate cannot find the commit (an alias, a variable?); "
                "write it as git commit -m \"W1.2: ...\"")
    for args, head in calls:
        msg, why = _message_of(args, head, bodies, cwd, runner)
        if msg is None:
            if why:
                return why
            continue
        ok, why = message_ok(msg)
        if not ok:
            return why
    return ""


def commit_message(command: str, cwd: str | None = None, runner=subprocess.run) -> str | None:
    """The message of the command's first git commit (-m, a message here-document, -F, -C), or None when there is
    none to read."""
    text, bodies = _prepare(command)
    try:
        calls = [(args, head) for sub, args, head in git_calls(text) if sub == "commit"]
    except Unsure:
        return None
    return _message_of(*calls[0], bodies, cwd, runner)[0] if calls else None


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


def push_range(runner=subprocess.run) -> str:
    """The commits this push sends: upstream..HEAD; with no upstream (a new branch), origin's default branch..HEAD;
    with neither, the whole branch (HEAD)."""
    for base in ("@{u}", "origin/HEAD", "origin/main"):
        if git_out("rev-parse", "--verify", "-q", base, runner=runner):
            return f"{base}..HEAD"
    return "HEAD"


def pushed_items(runner=subprocess.run) -> list[str]:
    """Item IDs at the start of the commits this push sends (push_range), merges left out."""
    subjects = git_out("log", "--no-merges", "--format=%s", push_range(runner), runner=runner).splitlines()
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
    files = sorted({f for f in git_out("log", "--no-merges", "--name-only", "--format=", push_range(runner),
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
    no uncommitted change to a tracked file, no untracked file the checks read (CHECKED: the code folders, the docs
    and work plan, root .py and .toml files). Reads `git status --porcelain -z`, so odd file names are exact."""
    r = runner(["git", "status", "--porcelain", "-z"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        return "git status failed"
    entries, tracked, loose = r.stdout.split("\0"), [], []
    i = 0
    while i < len(entries):
        e = entries[i]
        i += 1
        if len(e) < 4:
            continue
        code, path = e[:2], e[3:]
        if "R" in code or "C" in code:                              # a rename: the old name follows
            i += 1
        if path.startswith(LOGS):
            continue
        if code != "??":
            tracked.append(path)
        elif path.startswith(CHECKED) or ("/" not in path and path.endswith((".py", ".toml"))):
            loose.append(path)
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
        ok = r.returncode == 0                       # pytest 5 (no tests collected) fails too: there are tests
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
    if is_commit(command):
        why = commit_problem(command, call.get("cwd") or None, runner)
        if why:
            return BLOCK, "", "BLOCKED: " + why + " (AGENTS.md, How to do a work item)"
        if not moves_tree(command):                       # a merge in the same call would refuse a staged file
            flush_spool(runner)                                 # the commit carries the spooled push lines
    if is_push(command):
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
    if not isinstance(command, str):                                # a list or a number: read its text
        command = repr(command)
    if re.search(r"\bgit\b[\s\S]*\b(push|commit)\b", command):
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
        try:
            stdin = sys.stdin.read()
            try:
                code, out, err = hook(stdin)
            except Exception as e:                                  # noqa: BLE001 - fail closed for git only
                code, out, err = guarded_failure(stdin, e)
            if out:
                print(out)
            if err:
                print(err, file=sys.stderr)
            return code
        except Exception as e:                                      # noqa: BLE001 - the gate itself broke: block
            print(f"blocked: the gate check failed ({type(e).__name__})", file=sys.stderr)
            return BLOCK            # exit 1 would let the call through (Claude Code: only 2 blocks), so 2 (W2.19)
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
