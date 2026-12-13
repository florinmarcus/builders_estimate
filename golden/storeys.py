"""House storey ids for answer keys (P20): the firm's storey words -> builders-takeoff's fixed storey enum, by code.

The key keeps the firm's raw storey words (`storey`, raw facts). `map_key` adds a code-made `storey_id` per line:
builders-takeoff's own word table (copied), then our additions for firm wording; a job's odd names go in an
override map. A word with no id (mezzanine, 5th floor and up, B1, a minus level, anything not known) gets none,
never a guess, and is listed. The judge compares ids
(architecture/design/golden.md, "Storey ids").

    python3 golden/storeys.py KEY.json [OVERRIDES.json]   # counts of storey words mapped / unmapped; writes nothing
"""
from __future__ import annotations

import copy
import json
import re
import sys
from pathlib import Path

# builders-takeoff's storey enum (their levels.md; takeoff.quantities.STOREYS in the house API, a test pins it):
# all = not split by storey (the whole building).
STOREY_IDS = ("lg", "gf", "ff", "sf", "tf", "4f", "roof", "all")
WHOLE = "all"

# builders-takeoff's own storey word table, copied exactly from extract/keyed.py STOREY_WORDS at the pinned commit
# (tools/takeoff_lib.py PIN). It is internal there (not in ALLOWED), so we copy it; a test pins the copy to the
# snapshot. Their meaning is kept as is, doubtful ones included (basement and b -> lg, loft and attic -> sf).
TAKEOFF_WORDS = {"lg": "lg", "lgf": "lg", "basement": "lg", "b": "lg", "gf": "gf", "g": "gf", "ground": "gf",
                 "ff": "ff", "1f": "ff", "first": "ff", "sf": "sf", "2f": "sf", "second": "sf", "loft": "sf",
                 "attic": "sf", "tf": "tf", "3f": "tf", "third": "tf", "4f": "4f"}

# Our additions, for firm wording their table lacks. Patterns on the compact form (as theirs: lower case, every
# character but a-z and 0-9 removed, so "Level 00" -> "level00"). Tried only when their table has no entry.
_FLOOR = r"(floor|flr|fl|level|lvl|storey)?"   # ours: "Ground floor", "1st floor", "Roof level"
_LEVEL = r"(level|lvl|l|floor)?"                # ours: "Level 00", "L1", "01"
OUR_PATTERNS = [
    ("lg", rf"lowerground{_FLOOR}|lgl"),                      # ours: "Lower ground floor"
    ("gf", rf"ground{_FLOOR}|gl|gfl|{_LEVEL}0+"),               # ours: "Ground floor", "00", "Level 0", "L00"
    ("ff", rf"(first|1st){_FLOOR}|{_LEVEL}0*1"),                # ours: "First floor", "1st", "L1", "Level 01"
    ("sf", rf"(second|2nd){_FLOOR}|{_LEVEL}0*2"),               # ours
    ("tf", rf"(third|3rd){_FLOOR}|{_LEVEL}0*3"),                # ours
    ("4f", rf"(fourth|4th){_FLOOR}|{_LEVEL}0*4"),               # ours: "4th floor", "Level 04"
    ("roof", r"roof(level)?"),                                # ours: their table has no "roof" (they give "all")
    ("all", r"all|allfloors|alllevels|wholebuilding"),        # ours: the id "all" and plain "not split" words
]
_RX = [(sid, re.compile(p)) for sid, p in OUR_PATTERNS]
_MINUS = re.compile(r"(-|\u2212|\u2013|minus)\s*\d")  # ours: "Level -1", "L-1": below ground, never a guess


def compact(text: str) -> str:
    """As their storey_word: lower case, every character but a-z and 0-9 removed."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def storey_id(text) -> str | None:
    """The takeoff storey id for a firm's storey word: their table first (exact, on the compact form), then our
    additions. None where theirs says "all" for an unknown word: no id in the enum, or not recognised, is never a
    guess. A minus level is None."""
    if not isinstance(text, str) or _MINUS.search(text.lower()):
        return None
    c = compact(text)
    if c in TAKEOFF_WORDS:
        return TAKEOFF_WORDS[c]
    return next((sid for sid, rx in _RX if rx.fullmatch(c)), None)


def map_key(key: dict, overrides: dict | None = None) -> tuple[dict, list[str]]:
    """(a copy of key with `storey_id` set on every line, the raw storey words that stayed unmapped, sorted).
    overrides: {raw storey text: id or None}, for a job's odd names; it wins over the table (matched on the compact
    form, so case and spaces do not matter). None in an override means no id. A line with no storey gets None and
    is not listed. The raw `storey` is never changed."""
    ov = {}
    for raw, sid in (overrides or {}).items():
        if sid is not None and sid not in STOREY_IDS:
            raise ValueError(f"override {raw!r}: {sid!r} not in {list(STOREY_IDS)}")
        ov[compact(raw)] = sid
    out, unmapped = copy.deepcopy(key), set()
    for ln in out["lines"]:
        raw = ln.get("storey")
        if not isinstance(raw, str) or not raw.strip():
            ln["storey_id"] = None
            continue
        sid = ov[compact(raw)] if compact(raw) in ov else storey_id(raw)
        ln["storey_id"] = sid
        if sid is None:
            unmapped.add(raw)
    return out, sorted(unmapped)


def key_storey(line: dict) -> str | None:
    """The storey a key line is compared on: its storey_id when it has one (the id 'all', not split by storey, is
    None), else its raw words as today (case and spaces ignored; no storey is None)."""
    sid = line.get("storey_id")
    if sid is not None:
        return None if sid == WHOLE else sid
    return _norm(line.get("storey"))


def draft_storey(line: dict) -> str | None:
    """A draft line's storey as compared: case and spaces ignored; 'all' and no storey are None (whole building)."""
    s = _norm(line.get("storey"))
    return None if s == WHOLE else s


def _norm(s) -> str | None:
    return " ".join(s.split()).lower() if isinstance(s, str) and s.strip() else None


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    key = json.loads(Path(argv[1]).read_text())
    ov = json.loads(Path(argv[2]).read_text()) if len(argv) == 3 else None
    mapped, unmapped = map_key(key, ov)
    words = [ln["storey"] for ln in mapped["lines"] if isinstance(ln.get("storey"), str) and ln["storey"].strip()]
    ok = {w for w in words if w not in unmapped}
    print(f"storey words: {len(set(words))} distinct ({len(words)} lines); mapped {len(ok)}, "
          f"unmapped {len(unmapped)}" + (": " + ", ".join(unmapped) if unmapped else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
