"""Doc <-> code map (architecture/index.json) and its check. Plain code, no model.

  python3 tools/index.py           # rebuild architecture/index.json
  python3 tools/index.py --check   # fail if the map is stale or a link is broken

The map holds: Python files with their functions and classes, tests, docs with headings, ADRs, and the flow map
rows (architecture/flows.md). The check fails when a Python file has no flow-map row, a row's doc is missing, or a
doc names `path.py:name` that does not exist.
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
REF = re.compile(r"`([\w./-]+\.py):(\w+)`")


def selected(root: Path = ROOT) -> list[Path]:
    """Files the map is built from: Python and Markdown that git tracks or has staged (so another session's
    unstaged work does not change the map); every such file when the folder is not a git repo."""
    try:
        r = subprocess.run(["git", "ls-files", "--cached"], cwd=root, capture_output=True, text=True, timeout=30)
        names = r.stdout.split("\n") if r.returncode == 0 and (root / ".git").exists() else None
    except (OSError, subprocess.SubprocessError):
        names = None
    paths = [root / n for n in names if n] if names is not None else root.rglob("*")
    return sorted(p for p in paths if p.is_file() and p.suffix in (".py", ".md")
                  and not SKIP.intersection(p.relative_to(root).parts))


def fingerprint(root: Path, files: list[Path]) -> str:
    h = hashlib.sha256()
    for p in files:
        h.update(str(p.relative_to(root)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


def _module(path: Path) -> dict:
    try:
        tree = ast.parse(path.read_text())
    except SyntaxError:
        return {"doc": "(syntax error)", "defs": []}
    defs = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            doc = (ast.get_docstring(node) or "").strip().split("\n")[0][:100]
            defs.append({"name": node.name, "kind": "class" if isinstance(node, ast.ClassDef) else "def",
                         "line": node.lineno, "end": node.end_lineno, "doc": doc})
    doc = (ast.get_docstring(tree) or "").strip().split("\n")[0][:100]
    return {"doc": doc, "defs": sorted(defs, key=lambda d: d["line"])}


def _doc(path: Path) -> dict:
    text = path.read_text()
    heads = [{"level": len(m.group(1)), "text": m.group(2).strip(), "line": text[:m.start()].count("\n") + 1}
             for m in re.finditer(r"^(#{1,6})\s+(.+)$", text, re.M)]
    return {"title": heads[0]["text"] if heads else path.stem, "headings": heads, "refs": REF.findall(text)}


def flows(root: Path = ROOT) -> list[dict]:
    """Rows of the flow map table: code path -> doc."""
    p = root / "architecture/flows.md"
    if not p.exists():
        return []
    return [{"code": c.strip(), "doc": d.strip()} for c, d in
            re.findall(r"^\|\s*([^|`]+?)\s*\|\s*(architecture/[^|]+?\.md)\s*\|", p.read_text(), re.M)]


def build(root: Path = ROOT) -> dict:
    files = selected(root)
    idx = {"version": 1, "fingerprint": fingerprint(root, files), "modules": {}, "tests": {}, "docs": {},
           "adrs": {}, "flows": flows(root)}
    for p in files:
        rel = str(p.relative_to(root))
        if p.suffix == ".py":
            m = _module(p)
            if rel.startswith("tests/"):
                idx["tests"][rel] = {"tests": [d for d in m["defs"] if d["name"].startswith("test_")]}
            else:
                idx["modules"][rel] = m
        else:
            d = _doc(p)
            idx["docs"][rel] = d
            if rel.startswith("decisions/") and re.match(r"\d{4}-", p.name):
                st = re.search(r"^\*?\*?Status:?\*?\*?:?\s*(.+)$", p.read_text(), re.M | re.I)
                idx["adrs"][rel] = {"title": d["title"], "status": st.group(1).strip() if st else ""}
    return idx


def write(root: Path = ROOT) -> dict:
    idx = build(root)
    (root / INDEX).parent.mkdir(parents=True, exist_ok=True)
    (root / INDEX).write_text(json.dumps(idx, indent=1, sort_keys=True) + "\n")
    return idx


def covered(path: str, rows: list[dict]) -> bool:
    return any(path == r["code"] or (r["code"].endswith("/") and path.startswith(r["code"])) for r in rows)


def check(root: Path = ROOT) -> list[str]:
    """Problems, empty when all is well."""
    idx = build(root)
    out = []
    for r in idx["flows"]:
        if not (root / r["doc"]).exists():
            out.append(f"flow map: doc {r['doc']} for {r['code']} does not exist")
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
        saved = json.loads((root / INDEX).read_text())
        if saved.get("fingerprint") != idx["fingerprint"]:
            out.append(f"{INDEX} is out of date: run python3 tools/index.py")
    except (OSError, ValueError):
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
    print(f"wrote {INDEX}: {len(idx['modules'])} modules, {len(idx['docs'])} docs")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
