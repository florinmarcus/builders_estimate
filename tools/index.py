"""Doc <-> code map (architecture/index.json) and its check. Plain code (ast and regular expressions), no model.
Deterministic: sorted keys, no times, so CI can check it.

  python3 tools/index.py           # rebuild architecture/index.json
  python3 tools/index.py --check   # fail if the map is stale or a link is broken

The map holds: code files (Python: lines, first docstring line, functions and classes with start-end lines; shell
and JavaScript: lines), tests (test functions, the code modules they import), docs (headings with lines, the
`path.py:name` refs, the code files and ADRs they mention), ADRs (title, status) and the flow map rows
(architecture/flows.md). The check fails when a code file has no flow-map row of its own (folder rows only for
FOLDER_ROWS: tests/ and trial/), a row's doc is missing, a doc names `path.py:name` (in backticks) that does not
exist, or the saved map is out of date.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = "architecture/index.json"
SKIP = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache"}
CODE = (".py", ".sh", ".js")
REF = re.compile(r"`([\w./-]+\.py):(\w+)`")
MENTION = re.compile(r"(?<![\w/.-])((?:src|tools|tests|trial|deploy)/[\w./-]+\.(?:py|sh|js))\b")
ADR_LINK = re.compile(r"decisions/(\d{4})-")


def selected(root: Path = ROOT) -> list[Path]:
    """Files the map is built from: code and Markdown that git tracks or has staged (so another session's
    unstaged work does not change the map); every such file when the folder is not a git repo."""
    try:
        r = subprocess.run(["git", "ls-files", "--cached"], cwd=root, capture_output=True, text=True, timeout=30)
        names = r.stdout.split("\n") if r.returncode == 0 and (root / ".git").exists() else None
    except (OSError, subprocess.SubprocessError):
        names = None
    paths = [root / n for n in names if n] if names is not None else root.rglob("*")
    return sorted(p for p in paths if p.is_file() and p.suffix in CODE + (".md",)
                  and not SKIP.intersection(p.relative_to(root).parts))


def fingerprint(root: Path, files: list[Path]) -> str:
    h = hashlib.sha256()
    for p in files:
        h.update(str(p.relative_to(root)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def _module(path: Path) -> dict:
    text = path.read_text()
    lines = len(text.splitlines())
    if path.suffix != ".py":
        return {"doc": "", "defs": [], "lines": lines}
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return {"doc": "(syntax error)", "defs": [], "lines": lines}
    defs = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = (ast.get_docstring(node) or "").strip().split("\n")[0][:100]
            defs.append({"name": node.name, "kind": "class" if isinstance(node, ast.ClassDef) else "def",
                         "line": node.lineno, "end": node.end_lineno, "doc": doc})
    doc = (ast.get_docstring(tree) or "").strip().split("\n")[0][:100]
    return {"doc": doc, "defs": sorted(defs, key=lambda d: (d["line"], d["name"])), "lines": lines}


def _imports(path: Path) -> list[str]:
    """Top names a test imports (import x, from x import y, from x.y import z -> x)."""
    try:
        tree = ast.parse(path.read_text())
    except SyntaxError:
        return []
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[-1] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[-1])
            names |= {a.name for a in node.names}
    return sorted(names)


def _doc(path: Path) -> dict:
    text = path.read_text()
    heads = [{"level": len(m.group(1)), "text": m.group(2).strip(), "line": text[:m.start()].count("\n") + 1}
             for m in re.finditer(r"^(#{1,6})\s+(.+)$", text, re.M)]
    return {"title": heads[0]["text"] if heads else path.stem, "headings": heads, "refs": REF.findall(text),
            "modules": sorted(set(MENTION.findall(text))), "adrs": sorted(set(ADR_LINK.findall(text)))}


def flows(root: Path = ROOT) -> list[dict]:
    """Rows of the flow map table: code path -> doc."""
    p = root / "architecture/flows.md"
    if not p.exists():
        return []
    return [{"code": c.strip(), "doc": d.strip()} for c, d in
            re.findall(r"^\|\s*([^|`]+?)\s*\|\s*(architecture/[^|]+?\.md)\s*\|", p.read_text(), re.M)]


def build(root: Path = ROOT) -> dict:
    files = selected(root)
    idx = {"version": 2, "note": "Built by tools/index.py; do not edit. Ask it with tools/where.py.",
           "fingerprint": fingerprint(root, files), "modules": {}, "tests": {}, "docs": {}, "adrs": {},
           "flows": flows(root)}
    for p in files:
        rel = str(p.relative_to(root))
        if p.suffix in CODE:
            m = _module(p)
            if rel.startswith("tests/"):
                idx["tests"][rel] = {"tests": [d for d in m["defs"] if d["name"].startswith("test_")],
                                     "uses": _imports(p) if p.suffix == ".py" else []}
            else:
                idx["modules"][rel] = m
        else:
            d = _doc(p)
            idx["docs"][rel] = d
            if rel.startswith("decisions/") and re.match(r"\d{4}-", p.name):
                st = re.search(r"^\*?\*?Status:?\*?\*?:?\s*(.+)$", p.read_text(), re.M | re.I)
                idx["adrs"][rel] = {"title": d["title"], "status": st.group(1).strip() if st else ""}
    stems = {Path(m).stem: m for m in idx["modules"]}
    for t in idx["tests"].values():                        # imported names -> code paths (where.py uses them)
        t["uses"] = sorted({stems[n] for n in t["uses"] if n in stems})
    return idx


def dump(idx: dict) -> str:
    return json.dumps(idx, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def write(root: Path = ROOT) -> dict:
    idx = build(root)
    (root / INDEX).parent.mkdir(parents=True, exist_ok=True)
    (root / INDEX).write_text(dump(idx))
    return idx


# Folders that are one flow each, so one row covers every file in them: tests (each test file is tied to its code
# by what it imports) and the ERP trial scripts (architecture/design/trial.md). Every other code file needs its own
# row, so a new file with no row fails the check.
FOLDER_ROWS = ("tests/", "trial/")


def covered(path: str, rows: list[dict]) -> bool:
    return any(path == r["code"] or (r["code"] in FOLDER_ROWS and path.startswith(r["code"])) for r in rows)


def check(root: Path = ROOT) -> list[str]:
    """Problems, empty when all is well."""
    idx = build(root)
    out = []
    for r in idx["flows"]:
        if not (root / r["doc"]).exists():
            out.append(f"flow map: doc {r['doc']} for {r['code']} does not exist")
        if r["code"].endswith("/") and r["code"] not in FOLDER_ROWS:
            out.append(f"flow map: folder row {r['code']} is not allowed (only {', '.join(FOLDER_ROWS)}): "
                       f"give each code file its own row")
    for path in list(idx["modules"]) + list(idx["tests"]):
        if not covered(path, idx["flows"]):
            out.append(f"{path}: no row in architecture/flows.md")
    for doc, d in idx["docs"].items():
        for path, name in d["refs"]:
            m = idx["modules"].get(path)
            if m is None and path in idx["tests"]:
                m = {"defs": idx["tests"][path]["tests"]}
            if m is None:
                out.append(f"{doc}: names {path}, which does not exist")
            elif name not in {x["name"] for x in m["defs"]}:
                out.append(f"{doc}: names {path}:{name}, which does not exist")
    try:
        if (root / INDEX).read_text() != dump(idx):
            out.append(f"{INDEX} is out of date: run python3 tools/index.py")
    except OSError:
        out.append(f"{INDEX} missing: run python3 tools/index.py")
    return out


def main(argv: list[str]) -> int:
    if argv and argv[0] == "--check":
        problems = check()
        for p in problems:
            print(p)
        print("index check:", "ok" if not problems else f"{len(problems)} problem(s)")
        return 1 if problems else 0
    idx = write()
    print(f"wrote {INDEX}: {len(idx['modules'])} code files, {len(idx['tests'])} test files, {len(idx['docs'])} docs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
