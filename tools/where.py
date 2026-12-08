"""Where is <topic>? Run it before reading code.

  python3 tools/where.py trial              # flow docs, doc sections, code lines, tests, ADRs, doc lines
  python3 tools/where.py "item id"          # every word must match
  python3 tools/where.py --file gates.py    # function map of one file, with line ranges

Builds the map fresh each time (tools/index.py). Plain code, no model.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import index  # noqa: E402

CAP = 12


def hit(words: list[str], *texts: str) -> bool:
    t = " ".join(texts).lower()
    return all(w in t for w in words)


def find(idx: dict, topic: str, root: Path = index.ROOT) -> dict[str, list[str]]:
    """Matches by section: flow docs, doc sections, code, tests (by name or by the code they import), ADRs (by
    title or linked from a flow doc found), doc lines with the whole phrase."""
    words = topic.lower().split()
    out: dict[str, list[str]] = {k: [] for k in ("Flow docs", "Doc sections", "Code", "Tests", "ADRs", "Doc lines")}
    code_hits = []
    for p, m in sorted(idx["modules"].items()):
        if hit(words, p, m["doc"]):
            code_hits.append(p)
            out["Code"].append(f"{p}  {m['doc']}".rstrip())
        for d in m["defs"]:
            if hit(words, d["name"], d["doc"]):
                code_hits.append(p)
                out["Code"].append(f"{p}:{d['line']}-{d['end']}  {d['kind']} {d['name']}  {d['doc']}".rstrip())
    rows = idx["flows"]
    docs = {r["doc"] for r in rows if hit(words, r["code"], r["doc"])}
    docs |= {r["doc"] for p in code_hits for r in rows if index.covered(p, [r])}
    out["Flow docs"] = [f"{d}  {idx['docs'].get(d, {}).get('title', '(missing)')}" for d in sorted(docs)]
    for p, d in sorted(idx["docs"].items()):
        if p.startswith("decisions/"):
            continue
        hs = [h for h in d["headings"] if hit(words, h["text"])]
        if hit(words, p) and not hs:
            out["Doc sections"].append(f"{p}:1  {d['title']}")
        out["Doc sections"] += [f"{p}:{h['line']}  {'#' * h['level']} {h['text']}" for h in hs]
    for p, t in sorted(idx["tests"].items()):
        names = [x["name"] for x in t["tests"] if hit(words, x["name"])]
        if hit(words, p) or names or set(t.get("uses", [])) & set(code_hits):
            out["Tests"].append(f"{p}  ({len(t['tests'])} tests)")
            out["Tests"] += [f"  {p}::{n}" for n in names]
    linked = {n for d in docs for n in idx["docs"].get(d, {}).get("adrs", [])}
    for p, a in sorted(idx["adrs"].items()):
        if hit(words, p, a["title"]) or Path(p).name[:4] in linked:
            out["ADRs"].append(f"{p}  ({a['status'] or 'no status'}) {a['title']}")
    out["Doc lines"] = phrase(topic, root)
    return out


def phrase(topic: str, root: Path = index.ROOT, most: int = 5) -> list[str]:
    """Doc lines with the whole phrase (first hit per file), architecture docs first, newest ADRs next."""
    want = topic.lower().strip()
    if len(want) < 4:
        return []
    files = sorted((root / "architecture").rglob("*.md")) + sorted((root / "decisions").glob("0*.md"), reverse=True)
    hits = []
    for f in files:
        for i, line in enumerate(f.read_text().splitlines(), 1):
            k = line.lower().find(want)
            if k >= 0:
                hits.append(f"{f.relative_to(root)}:{i}: {line[max(0, k - 40):k + 70].strip()}")
                break
        if len(hits) >= most:
            break
    return hits


def file_map(idx: dict, name: str) -> list[str]:
    """One file's functions and classes with line ranges, wrapped at about 110 characters."""
    hits = [m for m in list(idx["modules"]) + list(idx["tests"])
            if m == name or m.endswith("/" + name) or Path(m).stem == Path(name).stem]
    if not hits:
        return [f"no code file {name} in the map"]
    m = hits[0]
    info = idx["modules"].get(m) or {"doc": "test file", "defs": idx["tests"][m]["tests"], "lines": "?"}
    out = [f"{m} ({info.get('lines', '?')} lines): {info['doc']}"]
    line = ""
    for d in info["defs"]:
        part = f"{d['name']} {d['line']}-{d['end']}"
        if line and len(line) + len(part) > 110:
            out.append(line.rstrip(", "))
            line = ""
        line += part + ", "
    if line:
        out.append(line.rstrip(", "))
    return out


def render(found: dict[str, list[str]], cap: int = CAP) -> str:
    lines = []
    for sec, items in found.items():
        if items:
            lines.append(f"## {sec}")
            lines += items[:cap]
            if len(items) > cap:
                lines.append(f"  ... and {len(items) - cap} more (narrow the topic)")
    return "\n".join(lines) if lines else "nothing found: try a shorter or different word"


def main(argv: list[str]) -> int:
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 1
    if argv[0] == "--file" and len(argv) > 1:
        print("\n".join(file_map(index.build(), argv[1])))
        return 0
    print(render(find(index.build(), " ".join(argv))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
