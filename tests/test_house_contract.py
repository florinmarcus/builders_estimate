"""Contract tests for the House port (tools/house.py, W1.19). Every test runs against every adapter in
`house.ADAPTERS`: today one, builders-takeoff's takeoff.quantities at tag takeoff-house-api-v1.0.0.

Mock data only: a made-up two-storey house, shaped like builders-takeoff's tests/test_house8.py fixtures
(key set "keyset.v2", house "house-results.v1"). No firm, no prices."""
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import house as H  # noqa: E402


def keyset_hash(ks: dict) -> str:
    """A key set's output hash, to stamp mock key sets as frozen (builders-takeoff: the file with hashes.output None,
    keys sorted, sha256). A wrong stamp would make every good-pair test below refuse."""
    k = json.loads(json.dumps(ks))
    k.setdefault("hashes", {})["output"] = None
    return hashlib.sha256(json.dumps(k, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _entry(i, node, unit, storeys, codes=(), outcome="listed", page="P001"):
    return {"id": i, "node": node, "group": node.split(".")[0], "element": None,
            "type": {"status": "confirmed", "codes": list(codes), "axes": {}, "rung": "plan_label", "page": page,
                     "label": "x"},
            "locator": {"page": page, "what": "label", "label": "x"}, "buildings": ["B1"], "storeys": list(storeys),
            "rooms": [], "rows": [], "expect_count": None, "outcome": outcome, "flags": [], "unit": unit,
            "reason": None}


def _keyset():
    ks = {"schema": "keyset.v2", "job": "F-900", "version": 1,
          "hashes": {"scan": "s", "dictionary": "d", "prompt": "p", "model": "m", "changelog": None, "output": None},
          "buildings": [{"id": "B1", "aliases": ["House"], "uses": []}], "schedules": [],
          "entries": [_entry("e1", "low_floor.slab", "m2", ["gf"], ["FL1"]),
                      _entry("e3", "floor_finish.screed", "m2", ["gf", "ff"], ["SC1"], page="P002"),
                      _entry("e4", "roof_cover.tile", "m2", ["roof"], ["RF1"]),
                      _entry("e6", "ext_wall.render", "m2", ["gf"], ["R1"]),
                      _entry("e7", "int_door.room_none", "nr", ["gf", "ff"], ["D01"]),
                      _entry("e8", "wall_finish.board", "m2", ["gf"], ["W1"]),
                      _entry("e9", "wall_finish.tile", "m2", ["gf"], ["W1"]),
                      _entry("e11", "roof_cover.flat", "m2", ["roof"], outcome="not_on_job")],
          "questions": [{"id": "q1", "entry": "e6", "node": "ext_wall.render", "page": "P003", "kind": "type",
                         "text": "render system not named"}]}
    ks["hashes"]["output"] = keyset_hash(ks)
    return ks


def _q(i, entry, node, unit, b, s, value, room=None, layer="whole"):
    return {"id": i, "entry": entry, "node": node, "building": b, "storey": s, "room": room, "layer": layer,
            "unit": unit, "expr_in": str(value), "expr": str(value), "value": value, "refs": ["P001:d1"],
            "basis": "made-up"}


def _house(ks):
    return {"schema": "house-results.v1", "job": "F-900",
            "keyset": {"path": "keyset.json", "version": 1, "output": ks["hashes"]["output"]},
            "frame": [],
            "results": [{"entry": e, "outcome": "measured", "question": None, "call": "x"}
                        for e in ("e1", "e3", "e4", "e7", "e8", "e9")]
            + [{"entry": "e6", "outcome": "question", "question": "which render?", "call": "env"}],
            "quantities": [_q("e1.q1", "e1", "low_floor.slab", "m2", "B1", "gf", 69.56),
                           _q("e3.q1", "e3", "floor_finish.screed", "m2", "B1", "gf", 69.56, layer="screed"),
                           _q("e3.q2", "e3", "floor_finish.screed", "m2", "B1", "ff", 40.0, layer="screed"),
                           _q("e4.q1", "e4", "roof_cover.tile", "m2", "B1", "all", 111.28),
                           _q("e7.q1", "e7", "int_door.room_none", "nr", "B1", "gf", 3),
                           _q("e7.q2", "e7", "int_door.room_none", "nr", "B1", "ff", 4),
                           _q("e8.q1", "e8", "wall_finish.board", "m2", "B1", "gf", 20.0, "gf.bath", "board"),
                           _q("e8.q2", "e8", "wall_finish.board", "m2", "B1", "gf", 32.5, "gf.hall", "board"),
                           _q("e9.q1", "e9", "wall_finish.tile", "m2", "B1", "gf", 25.0, "gf.bath", "tile")],
            "tags": [], "changelog": [], "assumptions": [],
            "questions": [{"id": "hq1", "entry": "e7", "kind": "count", "text": "3 doors drawn, schedule says 2",
                           "by": "code"}]}


@pytest.fixture(params=sorted(H.ADAPTERS))
def adapter(request):
    return request.param


@pytest.fixture
def write(tmp_path):
    def w(ks, house):
        (tmp_path / "keyset.json").write_text(json.dumps(ks), encoding="utf-8")
        (tmp_path / "house.json").write_text(json.dumps(house), encoding="utf-8")
        return tmp_path / "keyset.json", tmp_path / "house.json"
    return w


@pytest.fixture
def house(adapter, write):
    ks = _keyset()
    return H.open_house(*write(ks, _house(ks)), adapter=adapter)


def _refused(adapter, paths, match):
    try:
        H.open_house(*paths, adapter=adapter)
    except H.HouseError as e:
        assert e.problems
        assert match in str(e)
        return
    pytest.fail("the pair was not refused")


# contract 1: one loader, hash-checked
def test_refuses_an_edited_key_set(adapter, write):
    ks = _keyset()
    h = _house(ks)
    ks["entries"][0]["unit"] = "m"                        # a hand edit after freeze
    _refused(adapter, write(ks, h), "hash")


def test_refuses_a_house_measured_from_another_key_set(adapter, write):
    ks = _keyset()
    h = _house(ks)
    h["keyset"]["output"] = "0" * 64
    _refused(adapter, write(ks, h), "mismatched pair")        # their words (takeoff-house-api-v1.0.0)


# contract 5: the version
@pytest.mark.parametrize("which", ["house", "keyset"])
def test_refuses_an_unknown_version(adapter, write, which):
    ks = _keyset()
    h = _house(ks)
    if which == "house":
        h["schema"] = "house-results.v2"
    else:
        ks["schema"] = "keyset.v9"
        ks["hashes"]["output"] = keyset_hash(ks)
        h["keyset"]["output"] = ks["hashes"]["output"]
    _refused(adapter, write(ks, h), "schema")                 # their words: "house schema ... is not one ..."


# contract 2
def test_list_entries_fields(house):
    es = {e.id: e for e in house.list_entries()}
    assert set(es) == {"e1", "e3", "e4", "e6", "e7", "e8", "e9", "e11"}
    e = es["e3"]
    assert (e.node, e.unit, e.outcome, e.result) == ("floor_finish.screed", "m2", "listed", "measured")
    assert e.type_codes == ("SC1",) and e.page == "P002"
    assert e.drawing_no is None and e.revision is None  # not read: null, never the page id in its place
    assert hasattr(e, "revision")
    assert es["e6"].result == "question" and es["e11"].outcome == "not_on_job" and es["e11"].result is None
    assert {k: es[k].measured_at for k in ("e1", "e4", "e8")} == {"e1": "storey", "e4": "building", "e8": "room"}


# contract 3
def test_storeys_as_used_in_quantities(house):
    ids = [s.id for s in house.storeys()]
    assert {"gf", "ff"} <= set(ids) and "all" not in ids
    assert all(s.name is None or isinstance(s.name, str) for s in house.storeys())  # None where not read


# contract 4
def test_rows_filters(house):
    assert {r.id for r in house.rows(node="floor_finish.screed")} == {"e3.q1", "e3.q2"}
    assert {r.id for r in house.rows(type_code="W1")} == {"e8.q1", "e8.q2", "e9.q1"}
    assert {r.id for r in house.rows(type_code="W1", layer="tile")} == {"e9.q1"}
    assert {r.id for r in house.rows(storey="ff")} == {"e3.q2", "e7.q2"}
    assert house.rows(building="B2") == []
    r = house.rows(node="wall_finish.board", storey="gf")[0]
    assert (r.unit, r.building, r.storey, r.layer) == ("m2", "B1", "gf", "board") and r.room == "gf.bath"
    assert r.sources and r.basis
    assert house.rows(node="int_door.room_none")[0].questions == ("3 doors drawn, schedule says 2",)


def test_every_number_is_a_number(house):
    # a measured row's value is a number; a question row (an entry with no quantity) has none (their kind question)
    assert all(isinstance(r.value, float) for r in house.rows() if r.kind != "question")
    assert [(r.entry, r.value) for r in house.rows(kind="question")] == [("e6", None)]


def test_refuses_a_number_not_evaluated(adapter, write):
    ks = _keyset()
    h = _house(ks)
    h["quantities"][0]["value"] = None
    h["quantities"][0]["expr"] = "L x W"                      # their rule: value, else a plain sum in expr
    _refused(adapter, write(ks, h), "not a number")


def test_a_plain_sum_in_expr_gives_the_value(adapter, write):
    ks = _keyset()
    h = _house(ks)
    h["quantities"][0]["value"] = None
    h["quantities"][0]["expr"] = "(8.4 * 8.0) + 2.36"         # 69.56
    assert H.open_house(*write(ks, h), adapter=adapter).total("low_floor.slab") == pytest.approx(69.56)


# contract 5: storeys add up to the building
def test_storeys_add_up_to_the_building(house):
    for key in ("floor_finish.screed", "int_door.room_none", "W1"):
        per = sum(house.total(key, storey=s.id) for s in house.storeys())
        assert house.total(key) == pytest.approx(per)
    assert house.total("floor_finish.screed") == pytest.approx(109.56)


def test_refuses_a_whole_building_line_beside_storey_lines(adapter, write):
    ks = _keyset()
    h = _house(ks)
    h["quantities"].append(_q("e3.q3", "e3", "floor_finish.screed", "m2", "B1", "all", 109.56, layer="screed"))
    _refused(adapter, write(ks, h), "whole-building quantity")  # their words; equal here: "counted twice"


def test_two_quantities_on_one_key_are_two_measured_pieces(adapter, write):
    # builders-takeoff, 13 Dec 2026: on purpose, one quantity per measured piece (e.g. two walls of one type in one
    # room), each with its own id eN.qM (stable for a given house file); sums add them; a draft line cites each id.
    ks = _keyset()
    h = _house(ks)
    first = h["quantities"][1]
    h["quantities"].append(dict(copy.deepcopy(first), id=first["entry"] + ".q9"))
    house = H.open_house(*write(ks, h), adapter=adapter)
    ids = {r.id for r in house.rows(node=first["node"])}
    assert {first["id"], first["entry"] + ".q9"} <= ids
    one = H.open_house(*write(ks, _house(ks)), adapter=adapter)
    assert house.total(first["node"]) == pytest.approx(one.total(first["node"]) + float(first["value"]))


# contract 6: no storey = the whole building
def test_no_storey_is_the_whole_building(house):
    roof = house.rows(node="roof_cover.tile")
    assert [r.storey for r in roof] == [None]
    assert house.total("roof_cover.tile") == pytest.approx(111.28)
    assert house.total("int_door.room_none") == 7 == house.total("D01")


def test_totals_for_asked_and_unlisted(house):
    assert house.total("ext_wall.render") is None                   # listed, asked, not measured
    with pytest.raises(H.HouseError):
        house.total("roof_cover.flat")                              # not on the job
    with pytest.raises(H.HouseError):
        house.total("no.such_node")


def test_rows_kind_is_the_outcome_and_layer_has_its_own_filter(house):
    # takeoff 13 Dec: kind = measured / assumed / check / question; layer= filters layers
    assert {r.kind for r in house.rows()} <= {"measured", "assumed", "check", "question"}
    assert house.rows(kind="measured")
    with pytest.raises(ValueError):
        house.rows(kind="no-such-kind")                             # their API refuses an unknown kind
    assert all(r.layer == "tile" for r in house.rows(layer="tile"))
