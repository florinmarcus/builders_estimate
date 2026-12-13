"""Adversarial cases for golden/judge.py (W1.18 step 3c): drafts as our tool will write them, not copies of the
firm's quote. Made-up keys and drafts only (mock data). Every expected score is worked out by hand in the comments,
not by calling the judge's matcher. A case the judge fails because of a matching or scoring rule (not a plain bug)
is xfail with the parking-lot proposal it waits on (requirements/parking-lot.md)."""
import copy
import json
import random
import sys
from decimal import Decimal
from pathlib import Path

import pytest

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
sys.path.insert(0, str(GOLDEN))
import calibrate  # noqa: E402
import judge  # noqa: E402
import key  # noqa: E402
import storeys  # noqa: E402

# Proposals (parking lot). The xfail reason names the one a case waits on.
P28 = "P28: takeoff's storey enum has no mezzanine, 5th floor and up or second basement; such key lines get no id"
P22 = "P22: synonyms and trade abbreviations need a word list; deferred until a real draft (containment and number words are in)"
P25 = "P25: negative money (a credit line) as a coverage weight is a rule question"


def kline(n, desc, unit, qty, rate, *, code=None, storey="Ground", **kw):
    amount = None if qty is None or rate is None else format(Decimal(qty) * Decimal(rate), "f")
    ln = {"line_id": f"R{n}", "source": {"file": "quote.xlsx", "sheet": "Q", "row": n}, "section": "Fit-out",
          "storey": storey, "type_code": code, "type_sheet": None, "type_revision": None, "description": desc,
          "layer": None, "unit": unit, "qty": qty, "rate": rate, "amount": amount, "fit": "a", "kind": "measured",
          "position": "in_total", "note": None}
    ln.update(kw)
    return ln


def mkkey(*lines) -> dict:
    lines = [copy.deepcopy(ln) for ln in lines]  # tests may change a key: never the shared lines below
    total = sum(Decimal(ln["amount"]) for ln in lines if ln["position"] == "in_total" and ln["amount"])
    k = {"schema": "answer_key.v0", "job": "mock-adv", "version": 1,
         "quote": {"file": "quote/mock.xlsx", "sha256": "0" * 64, "sheet_total_cell": "Summary!F9"},
         "sweet_spot": {"drawing_state": "2026-01-15", "input_view": []},
         "totals": {"total": format(total, "f")}, "built": {"commit": "abc1234"}, "lines": list(lines)}
    assert key.check(k) == [], key.check(k)
    return k


def dline(i, desc, unit, qty, *, storey=None, code=None, amount=None, kind="measured", section="Our section"):
    return {"line_id": i, "section": section, "storey": storey, "type_code": code, "description": desc,
            "unit": unit, "qty": qty, "rate": None, "amount": amount, "kind": kind}


def mkdraft(*lines) -> dict:
    return {"schema": "draft.v0", "job": "mock-adv", "lines": list(lines)}


def scores(k, d) -> dict:
    return calibrate.flat(judge.judge(k, d))


# Key lines used across cases. Money: R1 3600, R2 2400, R3 2000, R4 2100, R5 920, R6 700, R7 400, R8 800.
R1 = kline(1, "Partition, metal stud, one board each side", "m2", "120", "30", code="WT-01")
R2 = kline(2, "Partition, metal stud, one board each side", "m2", "80", "30", code="WT-01", storey="First")
R3 = kline(3, "Partition, metal stud, two boards each side, acoustic", "m2", "50", "40", code="WT-02")
R4 = kline(4, "Ceiling, metal furring, one layer board", "m2", "60", "35", code="CT-01")
R5 = kline(5, "Bulkhead, 2 face", "m", "23", "40")
R6 = kline(6, "Bulkhead, 3 face", "m", "14", "50")
R7 = kline(7, "Head track to partitions", "m", "40", "10", code="WT-01")
R8 = kline(8, "Skirting, softwood, painted", "m", "100", "8", storey=None)


def nocode(ln):
    return {**ln, "type_code": None}


def is_perfect(s):
    return all(s[f] == 1.0 for f in ("coverage.money", "coverage.count", "qty_right.money", "qty_right.count",
                                     "qty_close.money", "qty_close.count"))


# ---- 1. Line split and merge ------------------------------------------------------------------------------------

def test_split_in_halves_same_code_sums_to_the_key_line():
    # WT-01 Ground 120 priced as 60 + 60: both go to R1, sum 120. WT-02 50 as one line. All 1.
    k = mkkey(R1, R3)
    d = mkdraft(dline("a", "Partition one board each side", "m2", "60", storey="Ground", code="WT-01"),
                dline("b", "Partition one board each side", "m2", "60", storey="Ground", code="WT-01"),
                dline("c", "Acoustic partition", "m2", "50", storey="Ground", code="WT-02"))
    s = judge.judge(k, d)
    assert s["pairs"] == {"a": "R1", "b": "R1", "c": "R3"}
    assert is_perfect(calibrate.flat(s))


def test_split_by_room_in_other_words_no_codes():
    # Key words R1: {partition, metal, stud, one, board, each, side} (7); R3 adds two, acoustic, drops one (8).
    # a: R1 words + office -> 7/8 with R1; with R3 6/10. b: + corridor, same. c: R3's words in another order -> 1.
    k = mkkey(nocode(R1), nocode(R3))
    d = mkdraft(dline("a", "Partition metal stud one board each side, to offices", "m2", "70", storey="Ground"),
                dline("b", "Partition metal stud one board each side, to corridor", "m2", "50", storey="Ground"),
                dline("c", "Acoustic partition, metal stud, two boards each side", "m2", "50", storey="Ground"))
    s = judge.judge(k, d)
    assert s["pairs"] == {"a": "R1", "b": "R1", "c": "R3"}
    assert is_perfect(calibrate.flat(s))


def test_key_has_no_storey_draft_splits_by_storey():
    # R8 skirting has no storey: Ground 60 + First 40 both fit it, sum 100. All 1.
    d = mkdraft(dline("g", "Painted softwood skirting", "m", "60", storey="Ground"),
                dline("f", "Painted softwood skirting", "m", "40", storey="First"))
    assert is_perfect(scores(mkkey(R8), d))


def test_draft_ten_times_more_lines_than_key():
    # R1 120 as ten lines of 12, R8 100 as ten lines of 10: all 1, no extras.
    d = mkdraft(*[dline(f"w{n}", "Partition, metal stud, one board each side", "m2", "12", storey="Ground",
                        code="WT-01") for n in range(10)],
                *[dline(f"s{n}", "Skirting softwood painted", "m", "10") for n in range(10)])
    s = scores(mkkey(R1, R8), d)
    assert is_perfect(s) and s["extras"] == 0


# P21 (Florin yes, 13 Dec 2026): a draft line with no storey means the whole building (builders-takeoff ADR 0059).
# When its best key line has a storey, it covers every storeyed key line with the same fit (same type code; no
# codes: the same description score) and is compared with their sum as one unit.

def test_merge_two_storeys_into_one_draft_line():
    # Firm: WT-01 Ground 120 + First 80. Draft: one WT-01 line, no storey, 200. It covers R1 and R2 as one unit:
    # 200 vs 120 + 80 = 200. Coverage money 6000/6000, count 2/2; qty_right and qty_close 1 (one unit, 1/1).
    d = mkdraft(dline("a", "Partition one board each side", "m2", "200", code="WT-01"))
    s = judge.judge(mkkey(R1, R2), d)
    assert s["groups"] == {"a": ["R1", "R2"]}
    f = calibrate.flat(s)
    assert is_perfect(f)
    assert s["coverage"]["count"]["right"] == 2 and s["qty_right"]["count"]["total"] == 1


def test_no_storey_lines_do_not_pile_onto_one_storeyed_key_line():
    # Draft: two WT-01 lines, no storey, 100 each. Both cover R1 + R2: summed 200 vs 200. All 1, one unit.
    d = mkdraft(dline("a", "Partition one board each side", "m2", "100", code="WT-01"),
                dline("b", "Partition one board each side", "m2", "100", code="WT-01"))
    s = judge.judge(mkkey(R1, R2), d)
    assert s["groups"] == {"a": ["R1", "R2"], "b": ["R1", "R2"]}
    assert is_perfect(calibrate.flat(s)) and s["qty_right"]["count"]["total"] == 1


def test_no_storey_line_30_percent_over_the_group_sum():
    # 260 vs 200: 60/200 = 30% off. qty_right 0; qty_close (0.5 - 0.3)/0.4 = 0.5, by money (0.5 x 6000/6000)
    # and by count (0.5 of 1 unit). Coverage still 1 (both key lines).
    s = scores(mkkey(R1, R2), mkdraft(dline("a", "Partition", "m2", "260", code="WT-01")))
    assert s["coverage.money"] == 1.0 and s["coverage.count"] == 1.0
    assert s["qty_right.money"] == 0.0 and s["qty_right.count"] == 0.0
    assert s["qty_close.money"] == pytest.approx(0.5, abs=1e-12)
    assert s["qty_close.count"] == pytest.approx(0.5, abs=1e-12)


def test_no_storey_line_where_the_key_has_the_work_on_one_storey_only():
    # Key: WT-01 Ground 120 + First 80, CT-01 ceiling on Ground only (60). Draft, no storeys: WT-01 200, CT-01 60.
    # WT-01 covers R1 + R2 (200 vs 200); CT-01's group is R4 alone, so it is a plain pair (60 vs 60). All 1;
    # qty checks 2 (the WT-01 unit and R4); coverage count 3/3.
    d = mkdraft(dline("a", "Partition", "m2", "200", code="WT-01"), dline("c", "Ceiling", "m2", "60", code="CT-01"))
    s = judge.judge(mkkey(R1, R2, R4), d)
    assert s["groups"] == {"a": ["R1", "R2"]} and s["pairs"]["c"] == "R4"
    assert is_perfect(calibrate.flat(s)) and s["qty_right"]["count"]["total"] == 2


def test_no_storey_line_never_pulls_in_a_look_alike():
    # Key: R1, R2 (WT-01 m2), R3 (WT-02 m2, same words + acoustic), R7 (WT-01 head track, m). Draft: WT-01 m2,
    # no storey, 200. Group R1 + R2 only: R3 has another code, R7 another unit. Coverage money 6000 of
    # 3600 + 2400 + 2000 + 400 = 8400 -> 5/7, count 2/4. qty over the one matched unit: 200 vs 200 -> 1.
    d = mkdraft(dline("a", "Partition, metal stud, one board each side", "m2", "200", code="WT-01"))
    s = judge.judge(mkkey(R1, R2, R3, R7), d)
    assert s["groups"] == {"a": ["R1", "R2"]}
    f = calibrate.flat(s)
    assert f["coverage.money"] == pytest.approx(5 / 7, abs=1e-12) and f["coverage.count"] == 0.5
    assert f["qty_right.money"] == 1.0 and f["qty_right.count"] == 1.0


def test_no_storey_line_without_codes_groups_by_description_score_numbers_kept():
    # No codes. R5 "Bulkhead, 2 face" Ground 23 (920), R6 "Bulkhead, 3 face" Ground 14 (700), R5f "Bulkhead,
    # 2 face" First 10 (400). Draft "Bulkhead 2 face", no storey, 33. Base words tie all three (containment 1);
    # with numbers, R5 and R5f score 1 (Jaccard), R6 2/4. Group R5 + R5f: 33 vs 33. Coverage money
    # 1320/2020, count 2/3; qty 1.
    r5f = kline(15, "Bulkhead, 2 face", "m", "10", "40", storey="First")
    s = judge.judge(mkkey(R5, R6, r5f), mkdraft(dline("a", "Bulkhead 2 face", "m", "33")))
    assert s["groups"] == {"a": ["R5", "R15"]}
    f = calibrate.flat(s)
    assert f["coverage.money"] == pytest.approx(1320 / 2020, abs=1e-12)
    assert f["coverage.count"] == pytest.approx(2 / 3, abs=1e-12)
    assert f["qty_right.money"] == 1.0 and f["qty_close.count"] == 1.0


@pytest.mark.parametrize("whole,right,close", [
    ("200", 0.0, 0.0),   # Ground 120 + whole 200 = 320 vs 200: 60% off -> 0 (the Ground qty counted twice)
    ("80", 1.0, 1.0),    # Ground 120 + whole 80 = 200 vs 200: right (the whole line read as "the rest")
])
def test_storey_line_and_whole_building_line_for_the_same_group_are_summed(whole, right, close):
    # Mixed case: draft g (Ground, 120) pairs with R1; draft w (no storey) covers R1 + R2. R1 is in both, so
    # R1 and R2 become one unit and every draft line on it is summed. Coverage 1 either way; one qty check.
    d = mkdraft(dline("g", "Partition", "m2", "120", storey="Ground", code="WT-01"),
                dline("w", "Partition", "m2", whole, code="WT-01"))
    s = judge.judge(mkkey(R1, R2), d)
    assert s["pairs"]["g"] == "R1" and s["groups"] == {"w": ["R1", "R2"]}
    f = calibrate.flat(s)
    assert f["coverage.money"] == 1.0 and s["qty_right"]["count"]["total"] == 1
    assert f["qty_right.money"] == right and f["qty_close.money"] == close


def test_whole_building_lines_shuffle_invariant():
    # A mix of whole-building, storeyed and look-alike lines: any order gives the same scores and groups.
    k = mkkey(R1, R2, R3, R4, R5, R6, R7, R8, kline(15, "Bulkhead, 2 face", "m", "10", "40", storey="First"))
    lines = [dline("a", "Partition", "m2", "110", code="WT-01"), dline("b", "Partition", "m2", "95", code="WT-01"),
             dline("c", "Acoustic partition", "m2", "50", code="WT-02"), dline("e", "Bulkhead 2 face", "m", "30"),
             dline("f", "Bulkhead 3 face", "m", "14", storey="Ground"), dline("h", "Head track", "m", "40",
                                                                               code="WT-01"),
             dline("s", "Skirting softwood painted", "m", "100")]
    base = judge.judge(k, mkdraft(*lines))
    assert base["groups"] == {"a": ["R1", "R2"], "b": ["R1", "R2"], "e": ["R5", "R15"]}
    for seed in range(10):
        shuffled = list(lines)
        random.Random(seed).shuffle(shuffled)
        again = judge.judge(k, mkdraft(*shuffled))
        assert calibrate.flat(again) == calibrate.flat(base) and again["groups"] == base["groups"], seed


# ---- 2. Wording ---------------------------------------------------------------------------------------------------

def test_word_order_case_and_plurals_do_not_matter():
    # Same word set after lower case and plural s dropped (boards -> board, studs -> stud): Jaccard 1.
    d = mkdraft(dline("a", "SIDE EACH BOARDS ONE; STUDS METAL - PARTITIONS", "m2", "120", storey="Ground"))
    assert is_perfect(scores(mkkey(nocode(R1)), d))


def test_numbers_in_description_pick_the_right_look_alike():
    # "Bulkhead 2 face", 17 m: base words tie (bulkhead, face) for R5 and R6; with numbers kept, R5 {bulkhead, 2,
    # face} = 1 beats R6 2/4. So R5 even though 17 is nearer R6's 14. R5: 6/23 off -> close (0.5 - 6/23) / 0.4.
    k = mkkey(R5, R6)
    s = judge.judge(k, mkdraft(dline("a", "Bulkhead 2 face", "m", "17", storey="Ground")))
    assert s["pairs"] == {"a": "R5"}
    f = calibrate.flat(s)
    assert f["coverage.money"] == pytest.approx(920 / 1620, abs=1e-12)
    assert f["qty_close.count"] == pytest.approx((0.5 - 6 / 23) / 0.4, abs=1e-12)


def test_long_spec_text_dilutes_the_overlap():
    # Draft words (22): partition, type, mm, stud, centre, one, layer, standard, wallboard, each, side, mineral,
    # wool, quilt, cavity, taped, jointed, deflection, head, underside, slab, height. Shared with R1 (7): partition,
    # stud, one, each, side = 5. Jaccard 5/24 = 0.21 < 0.3: no match today. Containment 5/7 = 0.71.
    d = mkdraft(dline("a", "Partition type A: 70 mm C stud at 600 mm centres, one layer 12.5 mm standard wallboard "
                           "each side, 25 mm mineral wool quilt in cavity, taped and jointed, deflection head, to "
                           "underside of slab, height 3.2 m", "m2", "120", storey="Ground"))
    assert scores(mkkey(nocode(R1)), d)["coverage.money"] == 1.0


@pytest.mark.xfail(reason=P22, strict=True)
@pytest.mark.parametrize("ln,desc", [
    (R1, "Drylined stud wall, single layer plasterboard both faces"),  # 1 shared of 15: stud
    (R4, "MF clg, 1 layer bd"),                                        # 1 shared of 9: layer
])
def test_same_work_in_other_words(ln, desc):
    d = mkdraft(dline("a", desc, ln["unit"], ln["qty"], storey="Ground"))
    assert scores(mkkey(nocode(ln)), d)["coverage.money"] == 1.0


def test_two_face_in_words_falls_to_qty_and_picks_the_neighbour():
    # "Bulkhead two face", 17 m (26% under R5's 23). No digits, so R5 and R6 tie on words; nearer qty picks R6
    # (3/14 = 0.21 < 6/23 = 0.26). The qty error moves the line to the look-alike: the bug calibration found,
    # back through wording. Wanted: R5.
    s = judge.judge(mkkey(R5, R6), mkdraft(dline("a", "Bulkhead two face", "m", "17", storey="Ground")))
    assert s["pairs"] == {"a": "R5"}


def test_short_line_prefers_its_own_words_over_a_longer_line_that_contains_them():
    # Found on a real key once containment came in: "Paint ceiling" is contained in both key lines (1.0 each), so
    # qty alone picked the longer c line. Jaccard breaks the tie: 2/2 for its own line vs 2/9 for the long one.
    own = kline(30, "Paint ceiling", "m2", "64", "5")
    long_c = kline(31, "Paint exposed slab in rooms with raft ceilings, including protection", "m2", "70", "6",
                   fit="c")
    s = judge.judge(mkkey(own, long_c), mkdraft(dline("a", "Paint ceiling", "m2", "70", storey="Ground")))
    assert s["pairs"] == {"a": "R30"}


# ---- 3. Storeys -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("storey", ["Ground", "ground", "  GROUND  ", None])
def test_storey_case_spaces_and_none_match(storey):
    d = mkdraft(dline("a", "Partition", "m2", "120", storey=storey, code="WT-01"))
    assert is_perfect(scores(mkkey(R1), d))


@pytest.mark.parametrize("storey", ["GF", "Ground floor", "00", "Level 0", "L00"])
def test_storey_written_another_way(storey):
    # P20: the key keeps the firm's words and gains a code-made storey_id (golden/storeys.py:map_key); our drafts
    # carry takeoff ids, so "gf" (any case) meets every way the firm writes the ground floor.
    k, unmapped = storeys.map_key(mkkey(dict(R1, storey=storey)))
    assert unmapped == [] and k["lines"][0]["storey_id"] == "gf" and k["lines"][0]["storey"] == storey
    for ours in ("gf", "GF"):
        assert is_perfect(scores(k, mkdraft(dline("a", "Partition", "m2", "120", storey=ours, code="WT-01"))))


@pytest.mark.parametrize("storey", ["Ground floor", "Level 0", "00"])
def test_storey_without_ids_is_still_compared_as_text(storey):
    # A key with no storey_id keeps today's rule: "Ground floor" is not "gf".
    d = mkdraft(dline("a", "Partition", "m2", "120", storey="gf", code="WT-01"))
    assert scores(mkkey(dict(R1, storey=storey)), d)["coverage.money"] == 0.0


@pytest.mark.xfail(reason=P28, strict=True)
@pytest.mark.parametrize("storey", ["B1", "Mezzanine", "5th floor"])
def test_storey_with_no_takeoff_id(storey):
    # takeoff's enum has no mezzanine or 5th floor and up (a plain "Basement" is lg in their word table; "B1" is
    # not): the key line gets no id (never a guess), so a draft that puts the work on some nearest id cannot match.
    k, unmapped = storeys.map_key(mkkey(dict(R1, storey=storey)))
    assert unmapped == [storey]
    nearest = {"B1": "lg", "Mezzanine": "gf", "5th floor": "4f"}[storey]
    d = mkdraft(dline("a", "Partition", "m2", "120", storey=nearest, code="WT-01"))
    assert scores(k, d)["coverage.money"] == 1.0


# ---- 4. Units ---------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("unit", ["m²", "M2", "sqm", " m2", "No", "lm", "Item", "LS"])
def test_unit_not_in_the_key_list_is_refused_plainly(unit):
    # The draft.v0 contract: unit is a key unit or null. Today any other spelling stops the judge with a plain
    # message (P24 decided: the judge stays strict; our draft writer maps units with a fixed table and refuses unknown ones).
    d = mkdraft(dline("a", "Partition", unit, "120", storey="Ground", code="WT-01"))
    with pytest.raises(ValueError, match="not in"):
        judge.judge(mkkey(R1), d)


def test_lump_sum_units_are_one_family():
    # Key item; draft sum, or no unit: the same family (lump sum).
    k = mkkey(kline(9, "Fire stopping to service penetrations", "item", "1", "500", storey=None, kind="package"))
    for unit in ("sum", None, "item"):
        assert is_perfect(scores(k, mkdraft(dline("a", "Fire stopping to service penetrations", unit, "1"))))


# ---- 5. Type codes ----------------------------------------------------------------------------------------------

def test_type_code_case_and_draft_code_when_key_has_none():
    # "wt-01" = "WT-01" (case). R5 has no code: the draft's own code is ignored, words decide.
    k = mkkey(R1, R5)
    d = mkdraft(dline("a", "Partition", "m2", "120", storey="Ground", code="wt-01"),
                dline("b", "Bulkhead 2 face", "m", "23", storey="Ground", code="BH-2"))
    assert is_perfect(scores(k, d))


def test_same_code_in_m2_and_m_kept_apart_by_unit():
    k = mkkey(R1, R7)
    s = judge.judge(k, mkdraft(dline("a", "Head track", "m", "40", storey="Ground", code="WT-01"),
                               dline("b", "Partition", "m2", "120", storey="Ground", code="WT-01")))
    assert s["pairs"] == {"a": "R7", "b": "R1"} and is_perfect(calibrate.flat(s))


@pytest.mark.parametrize("code", ["WT01", "wt_01", "WT-1", "WT 01", "wt.001"])
def test_type_code_written_another_way_still_matches(code):
    # P23 accepted: punctuation, case, spaces and leading zeros are ignored in codes.
    d = mkdraft(dline("a", R1["description"], "m2", "120", storey="Ground", code=code))
    assert scores(mkkey(R1), d)["coverage.money"] == 1.0


@pytest.mark.parametrize("code", ["P1", "WT-02", "WT-010", "WT-0-1"])
def test_a_different_code_stays_strict_even_with_the_same_words(code):
    # Codes still differ after normalising: no fall back to words (WT-01 must never pair with WT-02).
    d = mkdraft(dline("a", R1["description"], "m2", "120", storey="Ground", code=code))
    assert scores(mkkey(R1), d)["coverage.money"] == 0.0


def test_code_normal_form():
    assert judge.code("WT-01") == judge.code("wt_1") == judge.code(" WT 001 ") == "wt-1"
    assert judge.code("ID.00.07") == "id-0-7" != judge.code("ID-07")
    assert judge.code(None) is None and judge.code("--") is None


# ---- 6. Numbers -------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("qty", ["1,234.5", "", "12 m2", "abc", "NaN", "Infinity", "-Infinity", "sNaN",
                                 float("nan"), float("inf")])
def test_bad_numbers_are_refused_plainly(qty):
    # Bug found in step 3c: NaN and Infinity passed check_draft, then crashed the judge with a Decimal error
    # (InvalidOperation) instead of the plain "inputs not valid".
    d = mkdraft(dline("a", "Partition", "m2", qty, storey="Ground", code="WT-01"))
    with pytest.raises(ValueError, match="inputs not valid"):
        judge.judge(mkkey(R1), d)


def test_bad_number_in_a_key_is_a_problem_not_a_crash():
    k = mkkey(R1)
    k["lines"][0]["amount"] = "NaN"
    assert any("finite" in p for p in key.check(k))


def test_very_large_numbers_do_not_crash():
    # Bug found in step 3c: an amount of 1e30 crashed the report's rounding (Decimal context overflow).
    # R1 matched, qty 1e28 vs 120: way off -> qty_right 0, qty_close 0, coverage 1.
    d = mkdraft(dline("a", "Partition", "m2", "1e28", storey="Ground", code="WT-01", amount="1e30"),
                dline("x", "Zqx extra", "nr", "1", storey="Ground", amount="1e30"))
    s = scores(mkkey(R1), d)
    assert s["coverage.money"] == 1.0 and s["qty_right.money"] == 0.0 and s["qty_close.money"] == 0.0
    assert s["extras"] == 1
    judge.report(judge.judge(mkkey(R1), d, money=True))


@pytest.mark.parametrize("qty,right,close", [
    ("0", 0.0, 0.0), ("-120", 0.0, 0.0), (None, 0.0, 0.0), (120, 1.0, 1.0), (120.0, 1.0, 1.0),
    ("120.000", 1.0, 1.0), ("1.2e2", 1.0, 1.0), ("84", 0.0, 0.5)])  # 84: 36/120 = 30% under -> (0.5-0.3)/0.4
def test_qty_forms(qty, right, close):
    d = mkdraft(dline("a", "Partition", "m2", qty, storey="Ground", code="WT-01"))
    s = scores(mkkey(R1), d)
    assert s["coverage.money"] == 1.0
    assert s["qty_right.money"] == right and s["qty_close.money"] == pytest.approx(close, abs=1e-12)


def test_draft_amounts_all_null_do_not_change_scores():
    # Coverage and qty use the key's money as weights; the draft's amounts are not read (money off).
    d = mkdraft(dline("a", "Partition", "m2", "120", storey="Ground", code="WT-01"),
                dline("b", "Bulkhead 2 face", "m", "23", storey="Ground"))
    assert is_perfect(scores(mkkey(R1, R5), d))


def test_line_that_is_not_an_object_is_a_problem_not_a_crash():
    # Bug found in step 3c: a null in draft.lines crashed check_draft (AttributeError).
    d = mkdraft(None, "line")
    out = judge.check_draft(d)
    assert out == ["line 0: not an object", "line 1: not an object"]


# ---- 7. Order and size ------------------------------------------------------------------------------------------

def test_empty_draft():
    s = scores(mkkey(R1, R5), mkdraft())
    assert s["coverage.money"] == 0.0 and s["coverage.count"] == 0.0
    assert s["qty_right.money"] is None and s["qty_close.money"] is None and s["extras"] == 0


def test_draft_with_only_extras_and_prelims():
    # Extras use units no key line has (nr): unmatched. A running line is never matched and never an extra.
    d = mkdraft(*[dline(f"x{n}", f"Zqx extra {n}", "nr", "1", storey="Ground") for n in range(3)],
                dline("p", "Site manager", "week", "4", kind="running"))
    s = judge.judge(mkkey(R1, R5), d)
    assert s["coverage"]["money"]["score"] == 0.0 and s["extras"]["count"] == 3
    assert s["unmatched"]["draft"] == ["x0", "x1", "x2"]


def test_shuffling_the_draft_never_changes_scores_twin_key_lines():
    # Bug found in step 3c. Twin key lines: same words, unit, storey, section, qty 100; rates 30 and 50.
    # Draft 100 and 40: equal nearness to both twins, so the 'not yet taken' tie-break gave the first draft line
    # in the file the first twin. Order 1: qty_right money 3000/8000; order 2: 5000/8000.
    # Now lines are taken in content order: "100" < "40" as text, so 100 -> R21 (key order), 40 -> R22.
    t1 = kline(21, "Wall lining, plasterboard on dabs", "m2", "100", "30")
    t2 = kline(22, "Wall lining, plasterboard on dabs", "m2", "100", "50")
    k = mkkey(t1, t2)
    a = dline("a", "Wall lining plasterboard on dabs", "m2", "100", storey="Ground")
    b = dline("b", "Wall lining plasterboard on dabs", "m2", "40", storey="Ground")
    s1, s2 = scores(k, mkdraft(a, b)), scores(k, mkdraft(b, a))
    assert s1 == s2
    assert s1["coverage.money"] == 1.0
    assert s1["qty_right.money"] == pytest.approx(3000 / 8000, abs=1e-12)


# ---- 8. Look-alikes ---------------------------------------------------------------------------------------------

def test_same_description_two_storeys_stays_on_its_storey_when_qty_is_off():
    # Draft Ground 80, First 120 (qtys swapped). Storeys given: each stays. R1: 40/120 off -> close (0.5-1/3)/0.4;
    # R2: 40/80 = 50% -> 0. qty_right 0. close money (3600 x 0.41667) / 6000.
    d = mkdraft(dline("g", "Partition", "m2", "80", storey="Ground", code="WT-01"),
                dline("f", "Partition", "m2", "120", storey="First", code="WT-01"))
    s = judge.judge(mkkey(R1, R2), d)
    assert s["pairs"] == {"g": "R1", "f": "R2"}
    f = calibrate.flat(s)
    assert f["qty_right.money"] == 0.0
    assert f["qty_close.money"] == pytest.approx(3600 * (0.5 - 1 / 3) / 0.4 / 6000, abs=1e-12)


# ---- 9. Combos --------------------------------------------------------------------------------------------------

def test_combo_drop_qty_off_and_extras_exact():
    # Eight lines, qty 100, rates 10..80: money 1000..8000, total 36000. Drop A (1000) and H (8000): coverage
    # money 27000/36000 = 0.75, count 6/8. Qty +30% on B (2000) and G (7000): err 0.3 -> close 0.5.
    # qty_right money (27000 - 9000)/27000 = 2/3, count 4/6. qty_close money (18000 + 4500)/27000 = 5/6, count
    # (4 + 1)/6. Three extras (unit nr): extras 3.
    names = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]
    k = mkkey(*[kline(30 + n, f"Zone {w} lining", "m2", "100", str(10 * (n + 1))) for n, w in enumerate(names)])
    lines = []
    for n, w in enumerate(names):
        if w in ("alpha", "hotel"):
            continue
        lines.append(dline(w, f"Lining zone {w}", "m2", "130" if w in ("bravo", "golf") else "100", storey="Ground"))
    lines += [dline(f"x{n}", f"Zqx extra {n}", "nr", "1") for n in range(3)]
    s = scores(k, mkdraft(*lines))
    exp = {"coverage.money": 0.75, "coverage.count": 0.75, "qty_right.money": 2 / 3, "qty_right.count": 4 / 6,
           "qty_close.money": 5 / 6, "qty_close.count": 5 / 6, "extras": 3}
    assert {f: s[f] for f in exp} == pytest.approx(exp, abs=1e-12)


@pytest.mark.xfail(reason=P25, strict=True)
def test_credit_line_keeps_coverage_within_0_and_1():
    # A fit a credit line (amount -500) next to a 1000 line: total money weight 500. Draft finds only the 1000
    # line: coverage money 1000/500 = 2.0 today. Wanted: never above 1 (with |amount| weights: 1000/1500).
    k = mkkey(kline(40, "Partition, new", "m2", "10", "100"),
              kline(41, "Credit, reuse existing doors", "nr", "-1", "500", kind="allowance"))
    s = scores(k, mkdraft(dline("a", "Partition new", "m2", "10", storey="Ground")))
    assert 0 <= s["coverage.money"] <= 1


# ---- 10. Properties (seeded random drafts) ----------------------------------------------------------------------

PROP_KEY = [R1, R2, R3, R4, R5, R6, R7, R8,
            kline(21, "Wall lining, plasterboard on dabs", "m2", "100", "30"),
            kline(22, "Wall lining, plasterboard on dabs", "m2", "100", "50"),
            kline(9, "Fire stopping to service penetrations", "item", "1", "500", storey=None, kind="package"),
            kline(10, "Install door type D-01", "nr", "4", "180", code="D-01", score="no_type"),
            kline(11, "Install door type D-02", "nr", "2", "180", code="D-02", score="no_type"),
            kline(12, "Access panels, allowance", "item", "1", "650", storey=None, kind="allowance",
                  score="no_qty"),
            kline(13, "Site manager", "week", "6", "950", storey=None, kind="running"),
            kline(14, "Feature slats", "m2", "12", "160", fit="c", position="below_line")]
SCORED = ("coverage.money", "coverage.count", "qty_right.money", "qty_right.count", "qty_close.money",
          "qty_close.count")


def random_draft(k, rng):
    """A messy draft: lines dropped, split, merged storeys away, qty scaled, words reordered, extras."""
    out = []
    for ln in k["lines"]:
        if ln["fit"] != "a" or rng.random() < 0.15:
            continue
        d = {"line_id": "D" + ln["line_id"], **{f: ln[f] for f in calibrate.DRAFT_FIELDS}}
        if rng.random() < 0.3:
            d["storey"] = None
        if rng.random() < 0.3:
            d["type_code"] = None
        if rng.random() < 0.3:
            d["description"] = " ".join(reversed(d["description"].split()))
        if d["qty"] is not None and rng.random() < 0.5:
            d["qty"] = format(Decimal(d["qty"]) * Decimal(rng.choice(["0", "0.5", "0.8", "1.05", "1.3", "3"])), "f")
        if d["qty"] is not None and rng.random() < 0.3:
            half = Decimal(d["qty"]) / 2
            out.append({**d, "line_id": d["line_id"] + "/b", "qty": format(half, "f")})
            d["qty"] = format(half, "f")
        out.append(d)
    return out


def extras(n):
    return [dline(f"X{i}", f"Zqx extra {i}", "nr", "1", storey="Nowhere") for i in range(n)]


def test_properties_on_random_drafts():
    k = mkkey(*PROP_KEY)
    for seed in range(60):
        rng = random.Random(seed)
        lines = random_draft(k, rng)
        s = scores(k, mkdraft(*lines))
        for f in SCORED:  # within 0..1
            assert s[f] is None or 0 <= s[f] <= 1, (seed, f, s[f])
        for w in ("money", "count"):  # graded never below right
            if s[f"qty_right.{w}"] is not None:
                assert s[f"qty_close.{w}"] >= s[f"qty_right.{w}"] - 1e-12, (seed, w)
        shuffled = list(lines)
        rng.shuffle(shuffled)
        assert scores(k, mkdraft(*shuffled)) == s, seed  # order never matters
        more = scores(k, mkdraft(*lines, *extras(4)))
        assert {f: more[f] for f in SCORED} == {f: s[f] for f in SCORED}, seed  # extras never move a score
        assert more["extras"] == s["extras"] + 4


def test_perfect_draft_is_one_in_any_order():
    k = mkkey(*PROP_KEY)
    base = calibrate.perfect(k)["lines"]
    for seed in range(20):
        lines = list(base)
        random.Random(seed).shuffle(lines)
        assert is_perfect(scores(k, mkdraft(*lines))), seed


def test_cases_are_json_safe():
    # A draft as our tool writes it goes through JSON: the property key and a messy draft survive a round trip.
    k = mkkey(*PROP_KEY)
    d = mkdraft(*random_draft(k, random.Random(1)))
    assert scores(json.loads(json.dumps(k)), json.loads(json.dumps(d))) == scores(k, d)
