"""Where is <topic>? Run it before reading code.

  python3 tools/where.py trial        # flow docs, doc sections, code lines, tests, ADRs
  python3 tools/where.py "item id"    # every word must match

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


def find(idx: dict, topic: str) -> dict[str, list[str]]:
    """Matches by section: flow docs, doc sections, code, tests, ADRs."""
    words = topic.lower().split()
    out: dict[str, list[str]] = {k: [] for k in ("Flow docs", "Doc sections", "Code", "Tests", "ADRs")}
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
        if hit(words, p) or names:
            out["Tests"].append(f"{p}  ({len(t['tests'])} tests)")
            out["Tests"] += [f"  {p}::{n}" for n in names]
    for p, a in sorted(idx["adrs"].items()):
        if hit(words, p, a["title"]):
            out["ADRs"].append(f"{p}  ({a['status'] or 'no status'}) {a['title']}")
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
    print(render(find(index.build(), " ".join(argv))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
