"""The house client (W1.19): estimate code reads a job's measured house only through the `House` port.

    from house import open_house
    h = open_house("keyset.json", "house.json")        # takeoff.quantities, tag takeoff-house-api-v1.0.0
    h.total("floor_finish.screed")                      # whole building = sum over storeys
    h.total("floor_finish.screed", storey="gf")

The port follows the contract builders-takeoff accepted on 13 Dec 2026 (architecture/design/house-client.md).
`ApiHouse` calls their public `takeoff.quantities` (released as tag takeoff-house-api-v1.0.0, their ADR 0062) and
maps its names to ours. Their checks refuse a bad pair; ours add `total`. Plain code, no model.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol

ADAPTER = "api"                      # the one adapter: takeoff.quantities (tag takeoff-house-api-v1.0.0)
API_VERSION = "1.0.0"                # the API version we read; another one is refused (their ADR 0062: semantic)


class HouseError(ValueError):
    """The pair is refused: hash mismatch, unknown version, a number not evaluated, storeys not adding up.
    `problems` lists every reason, as builders-takeoff gives them."""

    def __init__(self, problems: list[str] | str):
        self.problems = [problems] if isinstance(problems, str) else list(problems)
        super().__init__("; ".join(self.problems))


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
    """One row of the house (contract 4). storey None = the whole building (contract 6). A measured row's value is a
    number; a question row (kind question: an entry with no quantity) has value None."""
    id: str
    entry: str
    node: str
    type_codes: tuple[str, ...]
    unit: str
    value: float | None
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

    def load(self, keyset_path: Path | str, house_path: Path | str, dictionary: Path | str | None = None,
             transcripts: Path | str | None = None) -> "House": ...

    def list_entries(self) -> list[Entry]: ...

    def storeys(self) -> list[Storey]: ...

    def rows(self, node: str | None = None, type_code: str | None = None, storey: str | None = None,
             building: str | None = None, kind: str | None = None,
             layer: str | None = None) -> list[Row]: ...

    def total(self, key: str, storey: str | None = None, building: str | None = None) -> float | None: ...


# ---------- ours, on top of the API: totals over rows ----------

def _keys(entries: list[Entry], key: str) -> list[Entry]:
    """Entries whose node is `key`; else entries whose type codes hold `key`."""
    by_node = [e for e in entries if e.node == key]
    return by_node or [e for e in entries if key in e.type_codes]


def _total(entries: list[Entry], rows: list[Row], key: str, storey, building) -> float | None:
    ents = [e for e in _keys(entries, key) if e.outcome == "listed"
            and (building is None or building in e.buildings)]
    if not ents:
        raise HouseError(f"{key!r}: no listed entry has this node or type code")
    if not any(e.result == "measured" for e in ents):
        return None                                   # listed but asked, not measured: no number
    ids = {e.id for e in ents}
    got = [r for r in rows if r.entry in ids and r.value is not None and (storey is None or r.storey == storey)
           and (building is None or r.building == building)]
    units = {r.unit for r in got} or {e.unit for e in ents}      # a question row (value None) adds nothing
    if len(units) > 1:
        raise HouseError(f"{key!r}: rows in more than one unit {sorted(map(str, units))}; ask by node")
    return round(sum(r.value for r in got), 4)


# ---------- the adapter: builders-takeoff's takeoff.quantities (tag takeoff-house-api-v1.0.0) ----------

def _api():
    import takeoff.quantities as q    # installed by uv from the release tag (ADR 0006), never from the snapshot
    if q.API_VERSION != API_VERSION:
        raise HouseError(f"builders-takeoff house API {q.API_VERSION} is not the one we read ({API_VERSION})")
    return q


def _entry(e: dict) -> Entry:
    t = e.get("type") or {}
    return Entry(id=e["id"], node=e.get("node"), unit=e.get("unit"), outcome=e.get("outcome"),
                 result=None if e.get("result") == "no_result" else e.get("result"),
                 measured_at=e.get("measured_at"), type_codes=tuple(str(c) for c in t.get("codes") or []),
                 page=t.get("page"), drawing_no=t.get("drawing_no"), revision=t.get("revision"),
                 buildings=tuple(e.get("buildings") or []))


class ApiHouse:
    """Calls builders-takeoff's `takeoff.quantities` and maps its names to ours (house-client.md, names table)."""

    def __init__(self):
        self._h = None
        self._entries: list[Entry] = []
        self._rows: list[Row] = []

    def load(self, keyset_path, house_path, dictionary=None, transcripts=None) -> "ApiHouse":
        q = _api()
        try:
            self._h = q.load(keyset_path, house_path, dictionary=dictionary, transcripts=transcripts)
        except q.HouseError as e:
            raise HouseError([f"{house_path}: refused: {p}" for p in e.problems]) from None
        self._entries = [_entry(e) for e in self._h.list_entries()]
        self._rows = self._read_rows()
        return self

    def _read_rows(self) -> list[Row]:
        got = self._h.rows()
        texts: dict[str, list[str]] = {}
        for q in got["questions"]:
            if q.get("entry"):
                texts.setdefault(q["entry"], []).append(q.get("text") or "")
        return [Row(id=r["id"], entry=r["entry"], node=r["node"], type_codes=tuple(r.get("type_codes") or []),
                    unit=r.get("unit"), value=None if r.get("value") is None else float(r["value"]),
                    building=r.get("building"), storey=r.get("storey"), room=r.get("room"), layer=r.get("layer"),
                    kind=r["kind"], sources=tuple(s["ref"] for s in r.get("sources") or []), basis=r.get("basis"),
                    questions=tuple(texts.get(r["entry"], [])))
                for r in got["rows"]]

    def list_entries(self) -> list[Entry]:
        return list(self._entries)

    def storeys(self) -> list[Storey]:
        return [Storey(id=s["id"], name=s.get("name")) for s in self._h.storeys()]

    def rows(self, node=None, type_code=None, storey=None, building=None, kind=None, layer=None) -> list[Row]:
        ids = {r["id"] for r in self._h.rows(node=node, type_code=type_code, storey=storey, building=building,
                                              kind=kind, layer=layer)["rows"]}
        return [r for r in self._rows if r.id in ids]

    def total(self, key, storey=None, building=None) -> float | None:
        return _total(self._entries, self._rows, key, storey, building)


ADAPTERS = {"api": ApiHouse}


def open_house(keyset_path, house_path, adapter: str | None = None, dictionary=None, transcripts=None) -> House:
    """The job's house through the chosen adapter (default: ADAPTER). `dictionary` (for measured_at) and
    `transcripts` (for each page's drawing number and revision) are optional, passed to builders-takeoff."""
    return ADAPTERS[adapter or ADAPTER]().load(keyset_path, house_path, dictionary=dictionary,
                                                 transcripts=transcripts)
