"""Draft writer (W1.20): a job's measured house -> a draft estimate (draft.v0) for an estimator to check.

    python3 -m estimate.draft KEYSET HOUSE --job ID [--out FILE]

Reads the house only through the House port (tools/house.py). One line per measured entry, building, storey and
layer (rooms summed into their storey; a whole-building row stays storey None). Rules mirror builders-takeoff's
draft stage 4 (keyed.v13_lines); its code is not imported. Plain code, no model. Money is off: rate and amount are
null until pricing plugs in (architecture/design/draft-writer.md).
"""
from __future__ import annotations

import argparse
import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from house import Entry, House, Row, open_house  # noqa: E402

SCHEMA = "draft.v0"
# House unit -> draft unit (golden/key.py UNITS). Fixed on purpose (P24): a unit not here is refused, never guessed.
UNITS = {"m2": "m2", "m": "m", "nr": "nr", "item": "item", "sum": "sum", "week": "week", "hr": "hr"}
KINDS = {"measured": None, "assumed": "assumed", "check": "check", "question": None}  # row kind -> line flag
WHOLE_LAYER = (None, "whole")
TOL = Decimal("0.0001")   # house totals are rounded to 4 places
CENT = Decimal("0.01")


class DraftError(ValueError):
    """The house cannot be written as a draft: an unknown unit or row kind, mixed levels, or sums that disagree."""


def draft_unit(entry: Entry, unit: str | None) -> str:
    """The draft unit for a house unit, from the fixed table. Unknown: DraftError naming the entry."""
    if unit not in UNITS:
        raise DraftError(f"{entry.id} ({entry.node}): unit {unit!r} has no draft unit; known: {sorted(UNITS)}")
    return UNITS[unit]


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


def _words(node: str) -> tuple[str, str]:
    """Section and description stem from the node name: 'wall_finish.board' -> ('Wall finish', 'Wall finish, board')."""
    group, _, part = node.partition(".")
    section = group.replace("_", " ").strip().capitalize() or node
    return section, f"{section}, {part.replace('_', ' ').strip()}" if part else section


def describe(entry: Entry, layer: str | None, many_layers: bool, building: str | None, storey: str | None,
             many_buildings: bool) -> str:
    """Plain words from the node name and type codes, then the layer (only when the entry has several, and the
    node does not already say it) and the
    place (storey; building only when the job has more than one), as takeoff's _place_words does."""
    d = _words(entry.node)[1]
    if many_layers and layer not in WHOLE_LAYER and layer not in entry.node.replace(".", "_").split("_"):
        d += f", {layer}"
    if entry.type_codes:
        d += f", type {'/'.join(entry.type_codes)}"
    place = ([str(building)] if many_buildings and building else []) + ([str(storey).upper()] if storey else [])
    return d + (", " + " ".join(place) if place else "")


def _excluded(entry: Entry, rows: list[Row]) -> list[Row]:
    """Rows that give no line: every row of an entry the house did not measure, and every question row."""
    return list(rows) if entry.result != "measured" else [r for r in rows if r.kind == "question"]


def write_draft(house: House, job: str) -> dict:
    """draft.v0 from the house. Deterministic: same house, same draft."""
    entries = sorted((e for e in house.list_entries() if e.outcome == "listed"), key=lambda e: e.id)
    order = {s.id: i for i, s in enumerate(house.storeys())}
    many_buildings = len({b for e in entries for b in e.buildings} - {"site"}) > 1
    by_entry: dict[str, list[Row]] = {}
    for r in house.rows():
        by_entry.setdefault(r.entry, []).append(r)

    lines, questions, sums, out_rows = [], [], {}, []
    for e in entries:
        rows = sorted(by_entry.get(e.id, []), key=lambda r: r.id)
        for r in rows:
            if r.kind not in KINDS:
                raise DraftError(f"{e.id} ({e.node}): row {r.id} kind {r.kind!r} not in {sorted(KINDS)}")
        out = _excluded(e, rows)
        out_rows += [(e, r) for r in out]
        texts = sorted({q for r in rows for q in r.questions if q})
        if e.result != "measured":
            questions.append({"entry": e.id, "node": e.node, "type_code": e.type_codes[0] if e.type_codes else None,
                              "rows": [r.id for r in out], "why": "not measured by the house", "text": texts})
            continue
        if out:
            questions.append({"entry": e.id, "node": e.node, "type_code": e.type_codes[0] if e.type_codes else None,
                              "rows": [r.id for r in out], "why": "question rows: no quantity drafted", "text": texts})
        drawn = [r for r in rows if r.kind != "question"]
        groups: dict[tuple, list[Row]] = {}
        for r in drawn:
            groups.setdefault((r.building, r.storey, r.layer), []).append(r)
        for b in {k[0] for k in groups}:
            levels = {k[1] is None for k in groups if k[0] == b}
            if len(levels) > 1:
                raise DraftError(f"{e.id} ({e.node}) in {b}: a whole-building row beside storey rows (never mixed)")
        many_layers = len({k[2] for k in groups}) > 1
        for (b, s, layer), gr in groups.items():
            unit = draft_unit(e, gr[0].unit)
            if any(draft_unit(e, r.unit) != unit for r in gr):
                raise DraftError(f"{e.id} ({e.node}): rows in more than one unit")
            total = sum((_dec(r.value) for r in gr), Decimal(0))
            lid = f"{e.id}/{b}/{s or 'all'}/{layer or 'whole'}"
            sums[lid] = total
            lines.append({
                "line_id": lid, "section": _words(e.node)[0], "storey": s,
                "type_code": e.type_codes[0] if e.type_codes else None,
                "description": describe(e, layer, many_layers, b, s, many_buildings), "unit": unit,
                "qty": str(total.quantize(CENT, rounding=ROUND_HALF_UP)), "rate": None, "amount": None,
                "kind": "measured",
                # fields below are ours; the judge ignores them
                "entry": e.id, "node": e.node, "building": b, "layer": layer, "type_codes": list(e.type_codes),
                "flags": sorted({KINDS[r.kind] for r in gr if KINDS[r.kind]}), "rows": [r.id for r in gr],
                "questions": texts, "_order": (e.node, e.id, b or "", -1 if s is None else order.get(s, len(order)),
                                               s or "", layer or ""),
            })
    check_sums(house, lines, sums, out_rows)
    lines.sort(key=lambda ln: ln.pop("_order"))
    questions.sort(key=lambda q: (q["node"], q["entry"]))
    return {"schema": SCHEMA, "job": job, "money": "off: rate and amount null until pricing plugs in",
            "lines": lines, "questions": questions}


def check_sums(house: House, lines: list[dict], sums: dict, out_rows: list[tuple]) -> None:
    """Every row in exactly one line or left out as a question; per node, building and storey (None = whole
    building), the lines' sum (before rounding) plus the rows left out equals house.total. DraftError otherwise."""
    used: dict[str, int] = {}
    for ln in lines:
        for rid in ln["rows"]:
            used[rid] = used.get(rid, 0) + 1
    for rid, n in used.items():
        if n > 1:
            raise DraftError(f"row {rid} in {n} lines")
    left = {r.id for _, r in out_rows}
    lost = sorted(r.id for r in house.rows() if r.id not in used and r.id not in left)
    if lost:
        raise DraftError(f"rows in no line and not a question: {lost}")
    scopes = {(ln["node"], ln["building"], s) for ln in lines for s in {None, ln["storey"]}}
    for node, b, s in sorted(scopes, key=str):
        want = house.total(node, storey=s, building=b)
        mine = sum((sums[ln["line_id"]] for ln in lines if ln["node"] == node and ln["building"] == b
                    and (s is None or ln["storey"] == s)), Decimal(0))
        mine += sum((_dec(r.value) for e, r in out_rows if e.node == node and r.building == b
                     and (s is None or r.storey == s) and r.value is not None), Decimal(0))
        if want is None or abs(mine - _dec(want)) > TOL:
            raise DraftError(f"{node} in {b}, storey {s or 'whole building'}: lines add to {mine}, "
                             f"the house total is {want}")


def to_json(draft: dict) -> str:
    """The draft as bytes we can compare: sorted keys, fixed indent, one newline at the end."""
    return json.dumps(draft, indent=1, sort_keys=True, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python3 -m estimate.draft", description=__doc__.split("\n")[0])
    p.add_argument("keyset")
    p.add_argument("house")
    p.add_argument("--job", required=True)
    p.add_argument("--out")
    a = p.parse_args(argv)
    try:
        text = to_json(write_draft(open_house(a.keyset, a.house), a.job))
    except ValueError as e:          # HouseError and DraftError
        print(f"refused: {e}", file=sys.stderr)
        return 1
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
