"""Tests for golden/storeys.py (P20): the firm's storey words -> takeoff storey ids, made by code. Mock data only:
made-up keys and the mock house of tests/test_house_contract.py."""
import copy
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "golden"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibrate  # noqa: E402
import judge  # noqa: E402
import key as K  # noqa: E402
import storeys as S  # noqa: E402
from test_estimate_draft import _key, _kline, make  # noqa: E402,F401  (make: the draft-writer fixture)

WORDS = {
    "lg": ["Lower ground", "Lower Ground Floor", "LG", "lgf", "L.G.", "lower-ground level"],
    "gf": ["Ground", "Ground floor", "GROUND FLOOR", "Ground level", "GF", "G", "G/F", "00", "0", "Level 0",
           "Level 00", "L0", "L00"],
    "ff": ["First", "First floor", "1st floor", "1st", "FF", "L1", "L01", "Level 1", "level 01", "01", "1F"],
    "sf": ["Second floor", "2nd", "SF", "L2", "Level 02", "02"],
    "tf": ["Third floor", "3rd floor", "TF", "L3", "Level 3", "03"],
    "4f": ["Fourth floor", "4th floor", "4F", "L4", "Level 04", "04"],
    "roof": ["Roof", "ROOF", "Roof level"],
    # builders-takeoff's own meaning, kept (doubtful for fit-out: reported, P28)
    "lg ": ["Basement", "B"], "sf ": ["Loft", "Attic"],
    "all": ["All", "All floors", "Whole building"],
}
NO_ID = ["B1", "Lower basement", "Mezzanine", "M1", "Mezz", "5th floor", "Level 5", "L05", "L10",
         "Level -1", "L-1", "Upper ground", "Ground and first", "Plant room", "", "  ", None]


@pytest.mark.parametrize("sid,text", [(s.strip(), t) for s, ts in WORDS.items() for t in ts])
def test_firm_words_to_ids(sid, text):
    assert S.storey_id(text) == sid


@pytest.mark.parametrize("sid", S.STOREY_IDS)
def test_every_id_maps_to_itself(sid):
    # the other way: every takeoff id, in any case, is a word the table knows
    assert S.storey_id(sid) == sid and S.storey_id(sid.upper()) == sid


def test_every_id_has_words():
    assert {w.strip() for w in WORDS} == set(S.STOREY_IDS)


def _takeoff_keyed():
    """builders-takeoff's extract/keyed.py at the pinned commit (snapshot in .deps), read as text: importing it
    needs their dictionary file, which the snapshot does not hold."""
    import ast
    sys.path.insert(0, str(ROOT / "tools"))
    import takeoff_lib
    tree = ast.parse((takeoff_lib.ensure() / "extract" / "keyed.py").read_text(encoding="utf-8"))
    words = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n, ast.Assign)
                 and any(getattr(t, "id", None) == "STOREY_WORDS" for t in n.targets))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "storey_word")
    ns = {"re": __import__("re"), "STOREY_WORDS": words}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "keyed.py", "exec"), ns)  # their function, their table
    return words, ns["storey_word"]


def test_our_copy_is_builders_takeoffs_table():
    words, _ = _takeoff_keyed()
    assert S.TAKEOFF_WORDS == words


def test_our_storey_ids_are_the_house_apis():
    """Our storey enum is the one builders-takeoff's public house API names (takeoff.quantities.STOREYS, tag
    takeoff-house-api-v1.0.0), in the same order, with the same whole-building id."""
    sys.path.insert(0, str(ROOT / "tools"))
    import takeoff_lib
    q = takeoff_lib.use("takeoff.quantities")
    assert S.STOREY_IDS == q.STOREYS and S.WHOLE == q.WHOLE_BUILDING


@pytest.mark.parametrize("text", [t for ts in WORDS.values() for t in ts] + NO_ID)
def test_we_agree_with_takeoff_wherever_their_table_knows_the_word(text):
    # Their storey_word gives "all" for a word it does not know; ours gives None or our own addition. Wherever
    # their table knows the word, we give the same id: our additions never change their meaning.
    words, storey_word = _takeoff_keyed()
    if S.compact(text or "") in words:
        assert S.storey_id(text) == storey_word(text)
    else:
        assert storey_word(text) == "all"


@pytest.mark.parametrize("text", NO_ID)
def test_words_with_no_id_stay_none(text):
    assert S.storey_id(text) is None


def kline(n, storey, **kw):
    ln = _kline(n, "WT-01", "Partition", storey, "m2", "10")
    ln.update(kw)
    return ln


def test_map_key_sets_ids_keeps_raw_words_and_lists_unmapped():
    k = _key([kline(1, "Ground floor"), kline(2, "B1"), kline(3, None), kline(4, "Mezzanine"),
              kline(5, "B1"), kline(6, "L1"), kline(7, "Basement")])
    before = copy.deepcopy(k)
    out, unmapped = S.map_key(k)
    assert k == before  # the input is not changed
    assert [ln["storey_id"] for ln in out["lines"]] == ["gf", None, None, None, None, "ff", "lg"]
    assert [ln["storey"] for ln in out["lines"]] == [ln["storey"] for ln in k["lines"]]
    assert unmapped == ["B1", "Mezzanine"]
    assert K.check(out) == []


def test_overrides_win():
    k = _key([kline(1, "Podium"), kline(2, "G"), kline(3, "Basement")])
    out, unmapped = S.map_key(k, {"podium": "gf", "G": None, "BASEMENT": None})
    assert [ln["storey_id"] for ln in out["lines"]] == ["gf", None, None]
    assert unmapped == ["Basement", "G"]  # an override to null is no id: listed


def test_override_to_an_unknown_id_is_refused():
    with pytest.raises(ValueError, match="not in"):
        S.map_key(_key([kline(1, "Basement")]), {"Basement": "b1"})


@pytest.mark.parametrize("bad", ["GF", "ground", "b1", "5f", 0, ["gf"]])
def test_key_check_refuses_a_bad_id(bad):
    k = _key([kline(1, "Ground floor")])
    k["lines"][0]["storey_id"] = bad
    assert any("storey_id" in p for p in K.check(k))


def test_key_check_refuses_an_id_with_no_storey_words():
    k = _key([kline(1, None)])
    k["lines"][0]["storey_id"] = "gf"
    assert any("without a storey" in p for p in K.check(k))
    k["lines"][0]["storey_id"] = None
    assert K.check(k) == []


def test_key_id_all_is_the_whole_building():
    # A key line the firm wrote "All floors" is not split by storey: a draft line on any storey may match it.
    k, _ = S.map_key(_key([kline(1, "All floors")]))
    d = {"schema": "draft.v0", "job": "F-900", "lines": [
        {"line_id": "a", "section": "s", "storey": "ff", "type_code": "WT-01", "description": "Partition",
         "unit": "m2", "qty": "10", "rate": None, "amount": None, "kind": "measured"}]}
    assert judge.judge(k, d)["coverage"]["money"]["score"] == 1.0


def test_end_to_end_draft_against_firm_words(make):
    # The mock house's draft carries ids gf / ff; the firm's key says "Ground floor" / "First floor".
    words = {"gf": "Ground floor", "ff": "First floor"}
    lines = [_kline(i, c, d, words.get(s, s), u, q) for i, (c, d, s, u, q) in enumerate([
        ("FL1", "Ground floor slab", "gf", "m2", "69.56"), ("SC1", "Screed", "gf", "m2", "69.56"),
        ("SC1", "Screed", "ff", "m2", "40"), ("RF1", "Roof tiles", None, "m2", "111.28"),
        ("D01", "Internal door", "gf", "nr", "3"), ("D01", "Internal door", "ff", "nr", "4"),
        ("W1", "Wall finish board", "gf", "m2", "52.5"), ("W1", "Wall finish tile", "gf", "m2", "25")])]
    raw = _key(lines)
    d = make()
    assert {ln["storey"] for ln in d["lines"]} >= {"gf", "ff"}
    assert judge.judge(raw, d)["coverage"]["money"]["score"] < 1.0  # text compare: "ground floor" is not "gf"
    k, unmapped = S.map_key(raw)
    assert unmapped == []
    s = judge.judge(k, d)
    assert s["coverage"]["money"]["score"] == 1.0 and s["coverage"]["count"]["score"] == 1.0
    assert s["qty_right"]["money"]["score"] == 1.0 and s["extras"]["count"] == 0


def test_calibration_follows_the_id_rule():
    # expected() and the judge agree on a key with ids, and a perfect draft carries the ids
    lines = [kline(1, "Ground floor"), kline(2, "First floor", qty="20", amount="20"),
             _kline(3, None, "Skirting", "Level 00", "m", "30"), _kline(4, None, "Skirting", "L1", "m", "12")]
    k, _ = S.map_key(_key(lines))
    assert [d["storey"] for d in calibrate.perfect(k)["lines"]] == ["gf", "ff", "gf", "ff"]
    cases = calibrate.ladder(k)  # four small lines cannot reach every target level: check judge == expected only
    assert not [c["case"] for c in cases if c["differ"] or c["pairs_differ"]], calibrate.table(cases)
