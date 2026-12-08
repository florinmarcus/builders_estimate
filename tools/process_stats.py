"""Process summary across sessions: push attempts, blocks by reason, median gate time, retries after the remote
moved, doc-check flags fixed in the same item or left. Reads process/*.jsonl (one file per session, written by
tools/gates.py). Ported from planning-harvest.

  python3 tools/process_stats.py [--since 2026-12-08] [--json]

"Fixed": a later push attempt for the same item checked the same flow and found no issue. Retries: a passed attempt
followed by another attempt in the same session whose upstream does not contain the first one's head (its push was
rejected because the remote had moved). Plain code; no secrets (the log holds none)."""
from __future__ import annotations

import argparse
import json
import statistics
import subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = (("uncommitted", "uncommitted changes"), ("threads", "threads"), ("tests", "tests"),
              ("diagrams", "diagrams"), ("index", "index"), ("did not finish", "time budget"),
              ("longer than", "time budget"))


def category(blocked: str) -> str:
    for needle, name in CATEGORIES:
        if needle in blocked:
            return name
    return "other"


def load(folder: Path, since: str = "") -> dict[str, list[dict]]:
    """Session file stem -> its push attempts since `since` (ISO time prefix), oldest first."""
    out = {}
    for f in sorted(folder.glob("*.jsonl")):
        rows = []
        for line in f.read_text().splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(r, dict) and r.get("time", "") >= since:
                rows.append(r)
        if rows:
            out[f.stem] = sorted(rows, key=lambda r: r.get("time", ""))
    return out


def contains(upstream: str, head: str, runner=subprocess.run) -> bool | None:
    if not upstream or not head:
        return None
    r = runner(["git", "merge-base", "--is-ancestor", head, upstream], cwd=ROOT, capture_output=True)
    return {0: True, 1: False}.get(r.returncode)


def summary(sessions: dict[str, list[dict]], ancestor=contains) -> dict:
    attempts = [r for rows in sessions.values() for r in rows]
    passed = [r for r in attempts if not r.get("blocked")]
    blocks = Counter(category(r["blocked"]) for r in attempts if r.get("blocked"))
    retries = 0
    for rows in sessions.values():
        for a, b in zip(rows, rows[1:]):
            if not a.get("blocked") and a.get("head") != b.get("head") and ancestor(b.get("upstream"), a.get("head")) \
                    is False:
                retries += 1
    flagged, fixed = set(), set()
    for rows in sessions.values():
        for i, r in enumerate(rows):
            for f in (r.get("doccheck") or {}).get("flows", []):
                if f.get("status") == "ok" and f.get("issues"):
                    for item in r.get("items") or ["-"]:
                        key = (item, f["flow"])
                        flagged.add(key)
                        later = [x for x in rows[i + 1:] if item in (x.get("items") or [])]
                        if any(g.get("flow") == f["flow"] and g.get("status") == "ok" and not g.get("issues")
                               for x in later for g in (x.get("doccheck") or {}).get("flows", [])):
                            fixed.add(key)
    gate = [r["gate_seconds"] for r in passed if isinstance(r.get("gate_seconds"), (int, float))]
    return {"sessions": len(sessions), "push_attempts": len(attempts), "passed": len(passed),
            "blocked": dict(blocks.most_common()), "median_gate_seconds": round(statistics.median(gate), 1) if gate
            else None, "retries_remote_moved": retries,
            "doccheck_flags": {"flagged": len(flagged), "fixed_in_item": len(fixed), "left": len(flagged - fixed)}}


def text(s: dict) -> str:
    blocked = ", ".join(f"{k} {v}" for k, v in s["blocked"].items()) or "none"
    d = s["doccheck_flags"]
    return (f"Process: {s['push_attempts']} push attempts in {s['sessions']} sessions, {s['passed']} passed; blocked: "
            f"{blocked}; median gate {s['median_gate_seconds']} s; retries after the remote moved "
            f"{s['retries_remote_moved']}; doc-check flags {d['flagged']} (fixed in the same item {d['fixed_in_item']}, "
            f"left {d['left']}).")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", default="")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--folder", default=str(ROOT / "process"))
    a = ap.parse_args(argv)
    s = summary(load(Path(a.folder), a.since))
    print(json.dumps(s, indent=1) if a.json else text(s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
