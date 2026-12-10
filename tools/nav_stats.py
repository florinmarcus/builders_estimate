"""How sessions find their way: counts from Claude Code transcripts, for Florin's own PC sessions. Ported from
planning-harvest.

  python3 tools/nav_stats.py [FOLDER ...] [--out stats.csv] [--tasks]

FOLDER: transcript folders or .jsonl files (default: ~/.claude/projects/*builders*estimate*, Windows paths work).
Per session (or per task with --tasks: from one typed request to the next): tool calls, reads (Read, or cat/sed -n/
head/tail in Bash) and searches (Grep, Glob, grep/rg/find/ls, where.py, git log) before
the first edit, files read by kind (doc, code, other), seconds to the first edit, model calls and tokens per call
(input, output, cache read, cache write). Writes CSV and prints a short summary.

Counts only: never message text, file names or contents, commands, keys or links. Sessions are named by a short
hash of the file name. Plain code, no model."""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import hashlib
import io
import json
import re
import statistics
import sys
from pathlib import Path, PureWindowsPath

PROJECT_GLOB = "*builders*estimate*"           # Claude Code names a project folder after its path
READS = {"Read", "NotebookRead"}
SEARCHES = {"Grep", "Glob", "LS", "WebSearch", "ToolSearch"}
EDITS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
READ_CMDS = ("cat ", "sed -n", "head ", "tail ", "less ", "type ", "Get-Content ")    # Bash or PowerShell reads
SEARCH_CMDS = ("grep ", "rg ", "find ", "ls ", "dir ", "Select-String ", "python tools/where.py", "python3 tools/where.py", "git log",
               "git show", "git diff", "git grep")
DOC_EXT = {".md", ".dsl", ".csv"}
CODE_EXT = {".py", ".js", ".html", ".sql", ".sh", ".yaml", ".yml", ".json", ".toml"}
FIELDS = ["session", "task", "started", "tool_calls", "reads", "searches", "edits", "bash", "before_first_edit",
          "reads_doc", "reads_code", "reads_other", "seconds_to_first_edit", "model_calls", "input_tokens",
          "output_tokens", "cache_read_tokens", "cache_write_tokens", "tokens_per_call"]


def default_folders() -> list[Path]:
    """This repo's transcript folders under ~/.claude/projects."""
    return [Path(p) for p in sorted(glob.glob(str(Path.home() / ".claude" / "projects" / PROJECT_GLOB)))]


def transcript_files(paths: list[Path]) -> list[Path]:
    out: list[Path] = []
    for p in paths:
        p = Path(p)
        if p.is_file() and p.suffix == ".jsonl":
            out.append(p)
        elif p.is_dir():
            out += sorted(p.rglob("*.jsonl"))
    return out


def file_kind(path: str) -> str:
    """doc, code or other, from the extension only (the name itself is never kept)."""
    name = PureWindowsPath(path).name if "\\" in path else Path(path).name
    ext = Path(name).suffix.lower()
    return "doc" if ext in DOC_EXT else ("code" if ext in CODE_EXT else "other")


def _time(s: str | None) -> dt.datetime | None:
    if not s:
        return None
    try:
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None


def _typed_request(rec: dict) -> bool:
    """A request typed by a person (not a tool result, not a system or meta line)."""
    if rec.get("type") != "user" or rec.get("isMeta") or rec.get("isSidechain"):
        return False
    content = (rec.get("message") or {}).get("content")
    if isinstance(content, str):
        return bool(content.strip()) and not content.lstrip().startswith("<")
    if isinstance(content, list):
        return any(isinstance(c, dict) and c.get("type") == "text" for c in content) and \
            not any(isinstance(c, dict) and c.get("type") == "tool_result" for c in content)
    return False


def _new(session: str, task: int, started) -> dict:
    row = {k: 0 for k in FIELDS}
    row.update(session=session, task=task, started=started.isoformat(timespec="minutes") if started else "",
               seconds_to_first_edit="", _first=started, _edited=False)
    return row


def rows_for(lines: io.TextIOBase, session: str, per_task: bool) -> list[dict]:
    rows: list[dict] = []
    cur = None
    seen_msgs: set[str] = set()
    for line in lines:
        try:
            rec = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            continue
        if not isinstance(rec, dict):
            continue
        t = _time(rec.get("timestamp"))
        if cur is None or (per_task and _typed_request(rec)):
            cur = _new(session, len(rows) + 1, t)
            rows.append(cur)
        if cur["_first"] is None and t:
            cur["_first"] = t
            cur["started"] = t.isoformat(timespec="minutes")
        msg = rec.get("message") or {}
        if rec.get("type") != "assistant" or not isinstance(msg, dict):
            continue
        usage = msg.get("usage") or {}
        mid = msg.get("id") or ""
        if usage and mid not in seen_msgs:                        # one model call can span several lines
            seen_msgs.add(mid)
            cur["model_calls"] += 1
            cur["input_tokens"] += int(usage.get("input_tokens") or 0)
            cur["output_tokens"] += int(usage.get("output_tokens") or 0)
            cur["cache_read_tokens"] += int(usage.get("cache_read_input_tokens") or 0)
            cur["cache_write_tokens"] += int(usage.get("cache_creation_input_tokens") or 0)
        for c in msg.get("content") or []:
            if not isinstance(c, dict) or c.get("type") != "tool_use":
                continue
            name, inp = c.get("name") or "", c.get("input") or {}
            cur["tool_calls"] += 1
            kind = None
            if name in READS:
                kind = "read"
                cur["reads"] += 1
                cur["reads_" + file_kind(str(inp.get("file_path") or inp.get("notebook_path") or ""))] += 1
            elif name in SEARCHES:
                kind = "search"
                cur["searches"] += 1
            elif name in EDITS:
                kind = "edit"
                cur["edits"] += 1
            elif name == "Bash":
                cur["bash"] += 1
                cmd = str(inp.get("command") or "").lstrip()
                if cmd.startswith(READ_CMDS):
                    kind = "read"
                    cur["reads"] += 1
                    files = re.findall(r"[\w./\\:-]+\.[A-Za-z]{1,5}\b", cmd)
                    cur["reads_" + file_kind(files[0] if files else "")] += 1
                elif cmd.startswith(SEARCH_CMDS):
                    kind = "search"
                    cur["searches"] += 1
            if kind == "edit" and not cur["_edited"]:
                cur["_edited"] = True
                if t and cur["_first"]:
                    cur["seconds_to_first_edit"] = int((t - cur["_first"]).total_seconds())
            elif kind in ("read", "search") and not cur["_edited"]:
                cur["before_first_edit"] += 1
    for r in rows:
        r["tokens_per_call"] = round((r["input_tokens"] + r["output_tokens"] + r["cache_read_tokens"]
                                      + r["cache_write_tokens"]) / r["model_calls"]) if r["model_calls"] else 0
    return [{k: r[k] for k in FIELDS} for r in rows if r["tool_calls"] or r["model_calls"]]


def session_name(path: Path) -> str:
    return hashlib.sha1(path.name.encode()).hexdigest()[:8]


def collect(paths: list[Path], per_task: bool = False) -> list[dict]:
    out = []
    for f in transcript_files(paths):
        with open(f, encoding="utf-8", errors="ignore") as fh:
            out += rows_for(fh, session_name(f), per_task)
    return out


def summary(rows: list[dict]) -> str:
    if not rows:
        return "no transcripts found"

    def med(key):
        vals = [r[key] for r in rows if r[key] != ""]
        return statistics.median(vals) if vals else "-"
    reads = sum(r["reads"] for r in rows) or 1
    return "\n".join([
        f"{len(rows)} rows from {len({r['session'] for r in rows})} sessions",
        f"median reads and searches before the first edit: {med('before_first_edit')}",
        f"median seconds to the first edit: {med('seconds_to_first_edit')}",
        f"files read: {sum(r['reads_doc'] for r in rows) * 100 // reads}% docs, "
        f"{sum(r['reads_code'] for r in rows) * 100 // reads}% code",
        f"median tokens per model call: {med('tokens_per_call')} "
        f"(cache read {sum(r['cache_read_tokens'] for r in rows)}, cache write {sum(r['cache_write_tokens'] for r in rows)})"])


def write_csv(rows: list[dict], out) -> None:
    w = csv.DictWriter(out, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folders", nargs="*", type=Path)
    ap.add_argument("--out", type=Path, help="CSV file (default: nav_stats.csv here)")
    ap.add_argument("--tasks", action="store_true", help="one row per typed request instead of per session")
    a = ap.parse_args(argv)
    rows = collect(a.folders or default_folders(), a.tasks)
    out = a.out or Path("nav_stats.csv")
    with open(out, "w", newline="", encoding="utf-8") as fh:
        write_csv(rows, fh)
    print(summary(rows))
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
