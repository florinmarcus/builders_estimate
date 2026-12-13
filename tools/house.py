"""The house client (W1.19): estimate code reads a job's measured house only through the `House` port.

    from house import open_house
    h = open_house("keyset.json", "house.json")        # ADAPTER picks files (today) or api (the api-v1 tag)
    h.total("floor_finish.screed")                      # whole building = sum over storeys
    h.total("floor_finish.screed", storey="gf")

The port follows the contract builders-takeoff accepted on 13 Dec 2026 (architecture/design/house-client.md).
`FilesHouse` reads the frozen keyset.json + house.json pair today, with `extract.query` from the pinned snapshot.
`ApiHouse` will call their public `takeoff.api` once the tag lands; until then it refuses. Plain code, no model.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

SCHEMA = "house-results.v1"          # the only house file version we read (contract 5)
KEYSET_SCHEMAS = ("keyset.v2",)      # key set versions we read
WHOLE = ("all", None)                # storey on a line for the whole building (their file says "all"; contract 6)
ADAPTER = "files"                    # the one switch: "files" until the api-v1 tag lands, then "api" (P18)
TOL = 1e-6


class HouseError(ValueError):
    """The pair is refused: hash mismatch, unknown version, a number not evaluated, storeys not adding up."""


class NotReleased(RuntimeError):
    """builders-takeoff has not released the public house API yet."""


@dataclass(frozen=True)
class Entry:
    """One key set entry (contract 2)."""
    id: str
    node: str
    unit: str | None
    outcome: str                      # listed / question / not_on_job (key set); see `result` for measured
    result: str | None                # measured / question / None (house; only for listed entries)
    measured_at: str | None           # room / storey / building; None when nothing says
    type_codes: tuple[str, ...]       # as printed on the drawings
    page: str | None                  # takeoff's page id the type was read from
    drawing_no: str | None            # from the title block; None = "not read" (never the page id in its place)
    revision: str | None              # from the title block; None = "not read"
    buildings: tuple[str, ...] = ()


@dataclass(frozen=True)
class Storey:
    """A storey as used in quantities (contract 3)."""
    id: str
    name: str | None                  # None where not read


@dataclass(frozen=True)
class Row:
    """One measured quantity, its number evaluated (contract 4). storey None = the whole building (contract 6)."""
    id: str
    entry: str
    node: str
    type_codes: tuple[str, ...]
    unit: str
    value: float
    building: str | None
    storey: str | None
    room: str | None
    layer: str | None
    kind: str                         # the row's outcome: measured / assumed (a flagged guess) / check / question
    sources: tuple[str, ...]
    basis: str | None
    questions: tuple[str, ...] = field(default=())


class House(Protocol):
    """The port. Estimate code depends on this and nothing else from builders-takeoff."""

    def load(self, keyset_path: Path | str, house_path: Path | str) -> "House": ...

    def list_entries(self) -> list[Entry]: ...

    def storeys(self) -> list[Storey]: ...

    def rows(self, node: str | None = None, type_code: str | None = None, storey: str | None = None,
             building: str | None = None, kind: str | None = None,
             layer: str | None = None) -> list[Row]: ...

    def total(self, key: str, storey: str | None = None, building: str | None = None) -> float | None: ...


# ---------- shared by every adapter: filters and totals over rows ----------

def _keys(entries: list[Entry], key: str) -> list[Entry]:
    """Entries whose node is `key`; else entries whose type codes hold `key`."""
    by_node = [e for e in entries if e.node == key]
    return by_node or [e for e in entries if key in e.type_codes]


def _filter(rows: list[Row], node, type_code, storey, building, kind, layer=None) -> list[Row]:
    return [r for r in rows if (node is None or r.node == node)
            and (type_code is None or type_code in r.type_codes)
            and (storey is None or r.storey == storey)
            and (building is None or r.building == building)
            and (kind is None or r.kind == kind) and (layer is None or r.layer == layer)]


def _total(entries: list[Entry], rows: list[Row], key: str, storey, building) -> float | None:
    ents = [e for e in _keys(entries, key) if e.outcome == "listed"
            and (building is None or building in e.buildings)]
    if not ents:
        raise HouseError(f"{key!r}: no listed entry has this node or type code")
    if not any(e.result == "measured" for e in ents):
        return None                                   # listed but asked, not measured: no number
    ids = {e.id for e in ents}
    got = [r for r in rows if r.entry in ids and (storey is None or r.storey == storey)
           and (building is None or r.building == building)]
    units = {r.unit for r in got} or {e.unit for e in ents}
    if len(units) > 1:
        raise HouseError(f"{key!r}: rows in more than one unit {sorted(map(str, units))}; ask by node")
    return round(sum(r.value for r in got), 4)


# ---------- interim adapter: the frozen files + extract.query (until api-v1) ----------

def keyset_hash(ks: dict) -> str:
    """The key set's output hash, as output_hash in builders-takeoff's extract.keyset computes it."""
    k = json.loads(json.dumps(ks))
    k.setdefault("hashes", {})["output"] = None
    return hashlib.sha256(json.dumps(k, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_pair(ks: dict, house: dict) -> list[str]:
    """Contract 1, 4, 5 and 6 on the files. Empty = the pair is good."""
    if ks.get("schema") not in KEYSET_SCHEMAS:
        return [f"key set version {ks.get('schema')!r} is not one we read {KEYSET_SCHEMAS}"]
    if house.get("schema") != SCHEMA:
        return [f"house version {house.get('schema')!r} is not {SCHEMA!r}"]
    out = []
    want = (ks.get("hashes") or {}).get("output")
    if not want or keyset_hash(ks) != want:
        out.append("the key set's output hash does not match: not a frozen key set")
    if (house.get("keyset") or {}).get("output") != want:
        out.append("the house was not measured from this key set (its key set hash differs)")
    entries = {e.get("id"): e for e in ks.get("entries") or []}
    whole, split, seen = set(), set(), set()
    for q in house.get("quantities") or []:
        qid, e = q.get("id"), entries.get(q.get("entry"))
        if e is None or e.get("outcome") != "listed":
            out.append(f"{qid}: on {q.get('entry')!r}, not a listed entry")
            continue
        if not _num(q.get("value")):
            out.append(f"{qid}: value {q.get('value')!r} is not a number (expression not evaluated)")
        if q.get("unit") != e.get("unit"):
            out.append(f"{qid}: unit {q.get('unit')!r} is not the entry's {e.get('unit')!r}")
        s = q.get("storey")
        if s in WHOLE and q.get("room"):
            out.append(f"{qid}: a room with no storey")
        (whole if s in WHOLE else split).add((q.get("entry"), q.get("building")))
        k = (q.get("entry"), q.get("building"), None if s in WHOLE else s, q.get("room"), q.get("layer"))
        if k in seen:
            out.append(f"{qid}: two quantities on one key {k[1:]} (counted twice)")
        seen.add(k)
    for entry, b in sorted(whole & split, key=str):
        out.append(f"{entry} in {b}: a whole-building line beside per-storey lines: storeys would not add up "
                   "to the building")
    return out


class FilesHouse:
    """Reads keyset.json + house.json (house-results.v1). Totals by node come from builders-takeoff's own
    extract.query, and load() checks that its storeys add up to its building total."""

    def __init__(self):
        self._ks: dict = {}
        self._house: dict = {}
        self._entries: list[Entry] = []
        self._rows: list[Row] = []

    def load(self, keyset_path, house_path) -> "FilesHouse":
        ks = json.loads(Path(keyset_path).read_text(encoding="utf-8"))
        house = json.loads(Path(house_path).read_text(encoding="utf-8"))
        problems = check_pair(ks, house)
        if problems:
            raise HouseError(f"{house_path}: refused: " + "; ".join(problems))
        self._ks, self._house = ks, house
        self._entries = self._read_entries()
        self._rows = self._read_rows()
        self._check_adds_up()
        return self

    # contract 2
    def _read_entries(self) -> list[Entry]:
        res = {r.get("entry"): r.get("outcome") for r in self._house.get("results") or []}
        qs_by: dict[str, list[dict]] = {}
        for q in self._house.get("quantities") or []:
            qs_by.setdefault(q.get("entry"), []).append(q)
        out = []
        for e in self._ks.get("entries") or []:
            t = e.get("type") or {}
            qs = qs_by.get(e["id"], [])
            at = (e.get("measured_at") or ("room" if any(q.get("room") for q in qs) else
                                           "building" if qs and all(q.get("storey") in WHOLE for q in qs) else
                                           "storey" if qs else None))
            out.append(Entry(id=e["id"], node=e.get("node"), unit=e.get("unit"), outcome=e.get("outcome"),
                             result=res.get(e["id"]) if e.get("outcome") == "listed" else None,
                             measured_at=at, type_codes=tuple(str(c) for c in t.get("codes") or []),
                             page=t.get("page") or (e.get("locator") or {}).get("page"),
                             drawing_no=t.get("drawing_no"), revision=t.get("revision"), buildings=tuple(e.get("buildings") or [])))
        return out

    # contract 4
    def _read_rows(self) -> list[Row]:
        ents = {e.id: e for e in self._entries}
        qtext: dict[str, list[str]] = {}
        for q in (self._ks.get("questions") or []) + (self._house.get("questions") or []):
            if q.get("entry"):
                qtext.setdefault(q["entry"], []).append(q.get("text") or "")
        rows = []
        for q in self._house.get("quantities") or []:
            e = ents[q["entry"]]
            rows.append(Row(id=q.get("id"), entry=e.id, node=e.node, type_codes=e.type_codes, unit=q.get("unit"),
                            value=float(q["value"]), building=q.get("building"),
                            storey=None if q.get("storey") in WHOLE else q.get("storey"), room=q.get("room"),
                            layer=q.get("layer"), kind=q.get("kind") or q.get("outcome") or "measured",
                            sources=tuple(q.get("refs") or []), basis=q.get("basis"),
                            questions=tuple(qtext.get(e.id, []))))
        return rows

    # contract 5: their query's per-storey values add up to its building total, and to ours
    def _check_adds_up(self) -> None:
        from takeoff_lib import use
        query = use("extract.query").query
        problems = []
        for node in sorted({e.node for e in self._entries if e.result == "measured"}):
            r = query(self._ks, self._house, node)
            mine = _total(self._entries, self._rows, node, None, None)
            for name, part in (("storeys", r.get("by_storey") or {}), ("buildings", r.get("by_building") or {})):
                if abs(sum(part.values()) - (r.get("total") or 0)) > TOL * max(1.0, abs(r.get("total") or 0)):
                    problems.append(f"{node}: {name} add to {sum(part.values()):g}, not {r.get('total')}")
            if r.get("total") is None or abs(r["total"] - mine) > TOL * max(1.0, abs(mine)):
                problems.append(f"{node}: query total {r.get('total')} is not the rows' sum {mine}")
        if problems:
            raise HouseError("refused: " + "; ".join(problems))

    def list_entries(self) -> list[Entry]:
        return list(self._entries)

    # contract 3
    def storeys(self) -> list[Storey]:
        seen: dict[str, None] = {}
        for e in self._ks.get("entries") or []:
            for s in e.get("storeys") or []:
                if s not in WHOLE:
                    seen.setdefault(s)
        for r in self._rows:
            if r.storey is not None:
                seen.setdefault(r.storey)
        names = {s.get("id"): s.get("name") for s in self._house.get("storeys") or [] if isinstance(s, dict)}
        return [Storey(id=s, name=names.get(s)) for s in seen]   # None where not read

    def rows(self, node=None, type_code=None, storey=None, building=None, kind=None, layer=None) -> list[Row]:
        return _filter(self._rows, node, type_code, storey, building, kind, layer)

    def total(self, key, storey=None, building=None) -> float | None:
        return _total(self._entries, self._rows, key, storey, building)


# ---------- released adapter: builders-takeoff's public house API (tag api-v1.x) ----------

class ApiHouse:
    """Calls `takeoff.api` from the api-v1 release tag. Not released yet: every call refuses."""

    WHY = ("builders-takeoff has not released the public house API (tag api-v1.x) yet: use ADAPTER = 'files' "
           "(architecture/design/house-client.md, P18)")

    def load(self, keyset_path, house_path) -> "ApiHouse":
        raise NotReleased(self.WHY)

    def list_entries(self):
        raise NotReleased(self.WHY)

    def storeys(self):
        raise NotReleased(self.WHY)

    def rows(self, node=None, type_code=None, storey=None, building=None, kind=None, layer=None):
        raise NotReleased(self.WHY)

    def total(self, key, storey=None, building=None):
        raise NotReleased(self.WHY)


ADAPTERS = {"files": FilesHouse, "api": ApiHouse}


def open_house(keyset_path, house_path, adapter: str | None = None) -> House:
    """The job's house through the chosen adapter (default: ADAPTER)."""
    return ADAPTERS[adapter or ADAPTER]().load(keyset_path, house_path)
