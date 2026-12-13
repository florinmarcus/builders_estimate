"""Tests for the draft writer (estimate/draft.py, W1.20) on the mock house pair of tests/test_house_contract.py.

Mock data only: a made-up two-storey house; the answer keys below are made up from the same house (rate 1, so
amount = qty: not prices). Each rule in architecture/design/draft-writer.md names its test here."""
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "golden"))
import house as H  # noqa: E402
import judge  # noqa: E402
import key as K  # noqa: E402
from estimate import draft as D  # noqa: E402
from test_house_contract import _house, _keyset, _q, keyset_hash  # noqa: E402  (the contract suite's mock pair)


def _rehash(ks, h):
    ks["hashes"]["output"] = keyset_hash(ks)
    h["keyset"]["output"] = ks["hashes"]["output"]


@pytest.fixture
def make(tmp_path):
    """Write a (keyset, house) pair, open it through the port, return the draft."""
    def m(ks=None, h=None, job="F-900"):
        ks = ks or _keyset()
        h = h or _house(ks)
        _rehash(ks, h)
        (tmp_path / "keyset.json").write_text(json.dumps(ks), encoding="utf-8")
        (tmp_path / "house.json").write_text(json.dumps(h), encoding="utf-8")
        return D.write_draft(H.open_house(tmp_path / "keyset.json", tmp_path / "house.json", adapter="api"), job)
    return m


def _by(draft, entry):
    return [ln for ln in draft["lines"] if ln["entry"] == entry]


def test_passes_check_draft(make):
    d = make()
    assert judge.check_draft(d) == []
    assert all(ln["kind"] == "measured" and ln["rate"] is None and ln["amount"] is None for ln in d["lines"])


def test_one_line_per_entry_per_storey(make):
    d = make()
    assert sorted((ln["entry"], ln["storey"]) for ln in d["lines"]) == [
        ("e1", "gf"), ("e3", "ff"), ("e3", "gf"), ("e4", None), ("e7", "ff"), ("e7", "gf"), ("e8", "gf"),
        ("e9", "gf")]
    assert {ln["type_code"] for ln in _by(d, "e7")} == {"D01"} and _by(d, "e7")[0]["unit"] == "nr"


def test_rooms_summed_into_their_storey(make):
    [ln] = _by(make(), "e8")                              # gf.bath 20.0 + gf.hall 32.5
    assert (ln["storey"], ln["qty"], sorted(ln["rows"])) == ("gf", "52.50", ["e8.q1", "e8.q2"])


def test_whole_building_row_stays_storey_none(make):
    [ln] = _by(make(), "e4")
    assert (ln["storey"], ln["qty"]) == (None, "111.28") and not ln["description"].endswith("ALL")


def test_layers_split_into_lines(make):
    ks = _keyset()
    h = _house(ks)
    h["quantities"].append(_q("e8.q3", "e8", "wall_finish.board", "m2", "B1", "gf", 8.0, "gf.bath", "tile"))
    lines = _by(make(ks, h), "e8")
    assert sorted((ln["layer"], ln["qty"]) for ln in lines) == [("board", "52.50"), ("tile", "8.00")]
    assert {ln["description"] for ln in lines} == {"Wall finish, board, type W1, GF",
                                                  "Wall finish, board, tile, type W1, GF"}


def test_one_layer_gives_no_layer_words(make):
    ln = next(x for x in _by(make(), "e3") if x["storey"] == "ff")
    assert ln["description"] == "Floor finish, screed, type SC1, FF"


def _question_row(rid, entry, node, unit):
    """A question row as builders-takeoff's API gives one: kind question, value None."""
    return H.Row(id=rid, entry=entry, node=node, type_codes=("W1",), unit=unit, value=None, building="B1",
                 storey=None, room=None, layer=None, kind="question", sources=(), basis=None)


def test_questions_give_no_line(make, monkeypatch):
    # the API gives a question row (value None) for an asked entry with no quantity (e6); a question row on a
    # measured entry it never gives today, so one is added here to keep the writer's rule tested
    real = H.ApiHouse.rows
    extra = _question_row("e8.q9", "e8", "wall_finish.board", "m2")
    monkeypatch.setattr(H.ApiHouse, "rows", lambda self, *a, **k: real(self, *a, **k) + [extra])
    d = make()
    assert "e6" not in {ln["entry"] for ln in d["lines"]}        # listed, asked, not measured
    assert all("e8.q9" not in ln["rows"] for ln in d["lines"]) and _by(d, "e8")[0]["qty"] == "52.50"
    qs = {(q["entry"], tuple(q["rows"])) for q in d["questions"]}
    assert qs == {("e6", ("e6.question",)), ("e8", ("e8.q9",))}
    assert next(q for q in d["questions"] if q["entry"] == "e6")["text"] == ["render system not named"]  # P27


def test_assumed_rows_give_a_flagged_line(make):
    ks = _keyset()
    h = _house(ks)
    h["assumptions"] = [{"id": "A1", "text": "made-up guess"}]
    h["quantities"][0]["refs"].append("A1")                     # e1.q1 cites an assumption: kind assumed (theirs)
    d = make(ks, h)
    [ln] = _by(d, "e1")
    assert ln["flags"] == ["assumed"] and ln["qty"] == "69.56"
    assert "assumed" not in ln["description"]                    # flag in its own field: the judge never sees it
    # e7 carries a code question (hq1): its rows are kind check (theirs), so its lines are flagged check
    assert {x["entry"]: x["flags"] for x in d["lines"] if x["flags"]} == {"e1": ["assumed"], "e7": ["check"]}


def test_row_questions_ride_on_the_line(make):
    assert all(ln["questions"] == ["3 doors drawn, schedule says 2"] for ln in _by(make(), "e7"))


def test_unknown_unit_refused_naming_the_entry(make):
    ks = _keyset()
    ks["entries"][0]["unit"] = "m3"
    h = _house(ks)
    h["quantities"][0]["unit"] = "m3"
    with pytest.raises(D.DraftError, match=r"e1 \(low_floor.slab\): unit 'm3'"):
        make(ks, h)


def test_unknown_row_kind_refused(make, monkeypatch):
    real = H.ApiHouse.rows

    def rows(self, *a, **k):
        return [dataclasses.replace(r, kind="maybe") if r.id == "e1.q1" else r for r in real(self, *a, **k)]
    monkeypatch.setattr(H.ApiHouse, "rows", rows)
    with pytest.raises(D.DraftError, match="kind 'maybe'"):
        make()


def test_sums_equal_house_totals(make, tmp_path):
    d = make()
    hs = H.open_house(tmp_path / "keyset.json", tmp_path / "house.json", adapter="api")
    for node in {ln["node"] for ln in d["lines"]}:
        mine = [ln for ln in d["lines"] if ln["node"] == node]
        assert sum(float(ln["qty"]) for ln in mine) == pytest.approx(hs.total(node))
        for ln in mine:
            if ln["storey"]:
                assert float(ln["qty"]) == pytest.approx(hs.total(node, storey=ln["storey"]))


def test_a_sum_that_disagrees_is_refused(make, monkeypatch):
    real = H.ApiHouse.total
    monkeypatch.setattr(H.ApiHouse, "total",
                        lambda self, k, storey=None, building=None: real(self, k, storey, building) + 1)
    with pytest.raises(D.DraftError, match="the house total is"):
        make()


def test_rounded_only_at_the_end(make):
    ks = _keyset()
    h = _house(ks)
    h["quantities"][6]["value"] = 20.004                       # e8.q1 gf.bath; with gf.hall 32.5 -> 52.504
    h["quantities"].append(_q("e8.q3", "e8", "wall_finish.board", "m2", "B1", "gf", 0.004, "gf.wc", "board"))
    assert _by(make(ks, h), "e8")[0]["qty"] == "52.51"         # 52.508 rounded once, not 20.00 + 32.50 + 0.00


def test_deterministic(make, tmp_path):
    a = D.to_json(make())
    ks = _keyset()
    h = _house(ks)
    h["quantities"].reverse()
    b = D.to_json(make(ks, h))
    assert a == b and a.endswith("\n")


def test_cli_writes_the_same_bytes(make, tmp_path):
    want = D.to_json(make())
    out = tmp_path / "draft.json"
    r = subprocess.run([sys.executable, "-m", "estimate.draft", str(tmp_path / "keyset.json"),
                        str(tmp_path / "house.json"), "--job", "F-900", "--out", str(out)],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert out.read_text(encoding="utf-8") == want


# ---------- end to end: the judge against an answer key made by hand from the same mock house ----------

def _kline(i, code, desc, storey, unit, qty):
    return {"line_id": f"K!R{i}", "source": {"file": "mock.xlsx", "sheet": "K", "row": i}, "section": "Mock",
            "storey": storey, "type_code": code, "type_sheet": None, "type_revision": None, "description": desc,
            "layer": None, "unit": unit, "qty": qty, "rate": "1", "amount": qty, "fit": "a", "kind": "measured",
            "position": "in_total", "note": None}


def _key(lines):
    total = sum(K.money(ln["amount"]) for ln in lines)
    k = {"schema": "answer_key.v0", "job": "F-900", "version": 1,
         "quote": {"file": "mock.xlsx", "sha256": "0" * 64, "sheet_total_cell": "K!F9"},
         "sweet_spot": {"drawing_state": "mock", "input_view": []}, "totals": {"total": str(total)},
         "built": {"commit": "mock"}, "lines": lines}
    assert K.check(k) == []
    return k


KEY_LINES = [("FL1", "Ground floor slab", "gf", "m2", "69.56"), ("SC1", "Screed", "gf", "m2", "69.56"),
             ("SC1", "Screed", "ff", "m2", "40"), ("RF1", "Roof tiles", None, "m2", "111.28"),
             ("D01", "Internal door", "gf", "nr", "3"), ("D01", "Internal door", "ff", "nr", "4"),
             ("W1", "Wall finish board", "gf", "m2", "52.5"), ("W1", "Wall finish tile", "gf", "m2", "25")]


def test_end_to_end_judge_scores_one(make):
    s = judge.judge(_key([_kline(i, *x) for i, x in enumerate(KEY_LINES)]), make())
    assert s["coverage"]["money"]["score"] == 1.0 and s["coverage"]["count"]["score"] == 1.0
    assert s["qty_right"]["money"]["score"] == 1.0 and s["qty_right"]["count"]["score"] == 1.0
    assert s["extras"]["count"] == 0
    assert s["pairs"]["e8/B1/gf/board"] == "K!R6" and s["pairs"]["e9/B1/gf/tile"] == "K!R7"


def test_whole_building_row_against_storey_key_lines_p21(make):
    ks = _keyset()
    h = _house(ks)
    h["quantities"] = [q for q in h["quantities"] if q["entry"] != "e3"] + [
        _q("e3.q1", "e3", "floor_finish.screed", "m2", "B1", "all", 109.56, layer="screed")]
    d = make(ks, h)
    [ln] = _by(d, "e3")
    assert ln["storey"] is None and ln["qty"] == "109.56"
    s = judge.judge(_key([_kline(i, *x) for i, x in enumerate(KEY_LINES)]), d)
    assert s["groups"][ln["line_id"]] == ["K!R1", "K!R2"]
    assert s["coverage"]["money"]["score"] == 1.0 and s["qty_right"]["money"]["score"] == 1.0


def test_whole_building_row_beside_storey_rows_refused(make, monkeypatch):
    # builders-takeoff's load refuses this pair; the writer keeps its own guard all the same
    real = H.ApiHouse.rows
    extra = H.Row(id="e3.q9", entry="e3", node="floor_finish.screed", type_codes=("SC1",), unit="m2", value=1.0,
                  building="B1", storey=None, room=None, layer="screed", kind="measured", sources=(), basis=None)
    monkeypatch.setattr(H.ApiHouse, "rows", lambda self, *a, **k: real(self, *a, **k) + [extra])
    with pytest.raises(D.DraftError, match="never mixed"):
        make()


def test_a_row_in_two_lines_or_in_none_is_refused(make, tmp_path):
    d = make()
    hs = H.open_house(tmp_path / "keyset.json", tmp_path / "house.json", adapter="api")
    sums = {ln["line_id"]: D.Decimal(ln["qty"]) for ln in d["lines"]}
    twice = d["lines"] + [dict(d["lines"][0], line_id="copy")]
    with pytest.raises(D.DraftError, match="in 2 lines"):
        D.check_sums(hs, twice, dict(sums, copy=D.Decimal(0)), [])
    with pytest.raises(D.DraftError, match="in no line"):
        D.check_sums(hs, d["lines"][1:], sums, [])
