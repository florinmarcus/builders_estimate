"""The next free number, so no one counts by hand. IDs are never reused.

  python3 tools/next_id.py adr      # next decisions/NNNN
  python3 tools/next_id.py p        # next parking-lot P number (header line, the file, and git history)
  python3 tools/next_id.py w [N]    # next work-plan item in area N (or the next of each area, and a new area)"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _history(path: str, pattern: str, root: Path = ROOT) -> set[str]:
    """Matches of pattern in every added or removed line of path's git history (removed rows count too)."""
    try:
        log = subprocess.run(["git", "log", "-p", "--", path], cwd=root, capture_output=True, text=True,
                             timeout=60).stdout
    except (OSError, subprocess.SubprocessError):
        return set()
    return set(re.findall(pattern, log, re.M))


def next_adr(root: Path = ROOT) -> str:
    nums = [int(p.name[:4]) for p in (root / "decisions").glob("[0-9][0-9][0-9][0-9]-*.md")]
    return f"{max(nums, default=0) + 1:04d}"


def next_p(history: bool = True, root: Path = ROOT) -> str:
    text = (root / "requirements" / "parking-lot.md").read_text()
    head = re.search(r"Next free: P(\d+)", text)
    seen = {int(n) for n in re.findall(r"^\| P(\d+) \|", text, re.M)}
    if history:                                  # removed rows too (a shallow clone may miss old ones; the header
        seen |= {int(n) for n in _history("requirements/parking-lot.md", r"^[-+]\| P(\d+) \|", root)}  # keeps it)
    return f"P{max([int(head.group(1)) if head else 1] + [n + 1 for n in seen])}"


def next_w(area: str | None = None, history: bool = True, root: Path = ROOT) -> str:
    text = (root / "requirements" / "workplan.md").read_text()
    pairs = {(int(a), int(n)) for a, n in re.findall(r"\bW(\d+)\.(\d+)", text)}
    if history:
        pairs |= {tuple(int(x) for x in m.split(".")) for m in
                  _history("requirements/workplan.md", r"^[-+].*?\bW(\d+\.\d+)", root)}
    if area is not None:
        a = int(area)
        return f"W{a}.{max([n for b, n in pairs if b == a], default=0) + 1}"
    areas = sorted({a for a, _ in pairs})
    return (" ".join(f"W{a}.{max(n for b, n in pairs if b == a) + 1}" for a in areas)
            + f" (new area: W{max(areas, default=0) + 1}.1)").strip()


def main(argv: list[str]) -> int:
    kind = argv[0].lower() if argv else ""
    if kind == "adr":
        print(next_adr())
    elif kind == "p":
        print(next_p() + "  (also set 'Next free' in the parking-lot header)")
    elif kind == "w":
        print(next_w(argv[1] if len(argv) > 1 else None))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
