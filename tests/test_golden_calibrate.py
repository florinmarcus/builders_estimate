"""Tests for golden/calibrate.py: the whole ladder on a made-up key (mock data only), and that it catches a broken
judge."""
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
sys.path.insert(0, str(GOLDEN))
import calibrate  # noqa: E402
import judge  # noqa: E402
import key  # noqa: E402

# (description, unit, qty, rate, type_code, storey, extras). Made up; enough lines to exercise every recipe.
ROWS = [
    ("Mock partition, metal stud, one board each side", "m2", "120", "32", "WT-01", "Ground", {}),
    ("Mock partition, metal stud, one board each side", "m2", "95", "32", "WT-01", "First", {}),
    ("Mock partition head deflection track", "m", "60", "9", "WT-01", "Ground", {}),  # same code, other unit
    ("Mock partition, two boards each side, acoustic", "m2", "48", "45", "WT-02", "Ground", {}),
    ("Mock partition, two boards each side, acoustic", "m2", "30", "45", "WT-02", "First", {}),
    ("Mock shaft wall to riser", "m2", "22.5", "58", "SW-01", "First", {}),
    ("Mock MF ceiling, one layer board, corridor", "m2", "22.2", "38", "CT-01", "Ground", {}),
    ("Mock MF ceiling, one layer board, reception", "m2", "32.04", "38", "CT-01", "Ground", {"fit": "c"}),
    ("Mock suspended grid ceiling, 600 tiles", "m2", "140", "24", None, "First", {}),
    ("Mock bulkhead, 2 face", "m", "23", "41", None, "Ground", {}),
    ("Mock bulkhead, 3 face", "m", "14", "52", None, "Ground", {}),
    ("Mock skirting, softwood, painted", "m", "210", "7.5", None, "First", {}),
    ("Install mock door type D-01", "nr", "3", "180", "D-01", "Ground", {"score": "no_type"}),
    ("Install mock door type D-02", "nr", "2", "180", "D-02", "Ground", {"score": "no_type"}),
    ("Install mock door type D-03", "nr", "1", "220", "D-03", "Ground", {"score": "no_type"}),
    ("Install mock door type D-01", "nr", "4", "180", "D-01", "First", {"score": "no_type"}),
    ("Mock access panels, allowance", "item", "1", "650", None, "First", {"kind": "allowance", "score": "no_qty"}),
    ("Mock fire stopping to service penetrations", "item", "1", "900", None, None, {"kind": "package"}),
    ("Mock site manager", "week", "6", "950", None, None, {"kind": "running"}),
    ("Mock feature timber slats", "m2", "12", "160", "FT-01", "Ground", {"fit": "c", "position": "below_line"}),
    ("Mock bulkhead to lift lobby", "m", "9", "41", None, "First", {"fit": "d", "position": "excluded"}),
    ("Mock glazed screen", "m2", "16", "300", "GS-01", "Ground", {"fit": "d", "position": "excluded"}),
]


def mock_key() -> dict:
    lines = []
    for n, (desc, unit, qty, rate, code, storey, extra) in enumerate(ROWS):
        amount = format(Decimal(qty) * Decimal(rate), "f")
        ln = {"line_id": f"Q!R{n + 10}", "source": {"file": "quote.xlsx", "sheet": "Q", "row": n + 10},
              "section": "Fit-out", "storey": storey, "type_code": code, "type_sheet": None, "type_revision": None,
              "description": desc, "layer": None, "unit": unit, "qty": qty, "rate": rate, "amount": amount,
              "fit": "a", "kind": "measured", "position": "in_total", "note": None}
        ln.update(extra)
        lines.append(ln)
    total = sum(Decimal(ln["amount"]) for ln in lines if ln["position"] == "in_total")
    return {"schema": "answer_key.v0", "job": "mock-cal", "version": 1,
            "quote": {"file": "quote/mock.xlsx", "sha256": "0" * 64, "sheet_total_cell": "Summary!F30"},
            "sweet_spot": {"drawing_state": "2026-01-15", "input_view": []},
            "totals": {"total": format(total, "f")}, "built": {"commit": "abc1234"}, "lines": lines}


def test_mock_key_is_valid():
    assert key.check(mock_key()) == []


@pytest.fixture(scope="module")
def cases():
    return calibrate.ladder(mock_key())


def test_every_case_in_the_ladder_passes(cases):
    bad = [(c["case"], c["differ"], c["off_target"], c["pairs_differ"]) for c in cases if not c["ok"]]
    assert bad == []
    assert len(cases) == len(calibrate.LADDER)


def test_judge_pairs_every_line_as_the_recipe_says(cases):
    assert [c["case"] for c in cases if c["pairs_differ"]] == []


def test_every_damaging_recipe_touches_lines(cases):
    for c in cases:
        if c["recipe"] not in ("none", "shuffle") and not (c["recipe"] == "drop" and c["level"] == 1) \
                and not (c["recipe"] == "qty_share" and c["level"] == 1):
            assert c["touched"] > 0, c["case"]
    k = mock_key()  # shuffle changes no line, only the order
    assert [d["line_id"] for d in calibrate.damage(k, "shuffle", seed=5)[0]["lines"]] != \
        [d["line_id"] for d in calibrate.perfect(k)["lines"]]


def test_recipes_hit_their_levels(cases):
    by = {c["case"]: c for c in cases}
    assert by["drop lines: coverage 0%"]["expected"]["coverage.count"] == 0
    assert by["qty off +20% on all lines"]["expected"]["qty_close.count"] == pytest.approx(0.75)
    assert by["5 extras added"]["expected"]["extras"] == 5
    assert by["c/d key lines added (neutral)"]["expected"]["neutral.c"] == 2
    assert by["c/d key lines added (neutral)"]["expected"]["neutral.d"] == 2
    every = by["every quantity wrong"]["expected"]
    assert every["coverage.money"] == 1 and every["qty_right.count"] == 0 and every["qty_close.count"] == 0
    for lv in ("50%", "100%"):  # each of these recipes really moved coverage on the mock
        for r in ("wrong storey", "wrong type code", "unit m2 -> m"):
            assert by[f"{r} on {lv} of the lines it can hit"]["expected"]["coverage.money"] < 1


def test_unit_recipe_skips_a_line_that_would_match_another_key_line():
    # WT-01 Ground m2 changed to m would match the WT-01 Ground head track (m): never chosen
    draft, hits = calibrate.damage(mock_key(), "unit", 1, seed=3)
    assert hits["D-Q!R10"] == "Q!R10"
    assert hits["D-Q!R11"] is None  # WT-01 First has no m line: hit


def test_split_pieces_add_up_exactly():
    draft, hits = calibrate.damage(mock_key(), "split", 10, seed=2)
    parts = [d for d in draft["lines"] if d["line_id"].startswith("D-Q!R15/")]  # shaft wall, qty 22.5
    assert len(parts) == 10 and sum(Decimal(d["qty"]) for d in parts) == Decimal("22.5")
    assert {hits[d["line_id"]] for d in parts} == {"Q!R15"}


def test_no_storey_recipe_leaves_ambiguous_lines_alone():
    draft, _ = calibrate.damage(mock_key(), "no_storey", seed=2)
    by = {d["line_id"]: d for d in draft["lines"]}
    assert by["D-Q!R10"]["storey"] == "Ground"  # WT-01 is on two storeys: left alone
    assert by["D-Q!R15"]["storey"] is None      # SW-01 is on one: storey dropped


def test_merge_storeys_recipe_makes_whole_building_lines():
    # P21. WT-01 m2 (Ground 120, First 95) and WT-02 (Ground 48, First 30) each become one line with no storey.
    # Left alone: WT-01 m (Ground only), SW-01 (First only), CT-01 (a fit c line has the same code), no_type
    # doors, lines with no code. Expected all 1: 215 vs 120 + 95, 78 vs 48 + 30.
    k = mock_key()
    draft, hits = calibrate.damage(k, "merge_storeys")
    whole = {d["line_id"]: d for d in draft["lines"] if d["line_id"].startswith("W-")}
    assert {i: hits[i] for i in whole} == {"W-Q!R10": ["Q!R10", "Q!R11"], "W-Q!R13": ["Q!R13", "Q!R14"]}
    assert Decimal(whole["W-Q!R10"]["qty"]) == 215 and whole["W-Q!R10"]["storey"] is None
    assert Decimal(whole["W-Q!R13"]["qty"]) == 78
    c = calibrate.run_case(k, "m", "merge_storeys", None, calibrate.ALL, 1)
    assert c["ok"] and c["touched"] == 6 and c["pairs_differ"] == {}
    exp = c["expected"]
    assert all(exp[f] == 1.0 for f in ("coverage.money", "coverage.count", "qty_right.money", "qty_right.count",
                                       "qty_close.money", "qty_close.count"))


def test_ladder_catches_a_judge_without_whole_building_lines(monkeypatch):
    monkeypatch.setattr(judge, "whole_building", lambda cands, best: [best[1]["line_id"]])
    bad = {c["case"] for c in calibrate.ladder(mock_key()) if not c["ok"]}
    assert bad == {"storeys merged into one whole-building line per type"}


def test_expected_handles_a_credit_line_with_negative_qty():
    # recipe bug found in step 3c: the tolerance was tol * qty, negative for a credit line, so a perfect draft
    # was expected to fail qty_right on it
    k = mock_key()
    k["lines"].append({**k["lines"][0], "line_id": "Q!R99", "source": {"file": "q", "sheet": "Q", "row": 99},
                       "description": "Credit, reuse existing doors", "type_code": None, "unit": "nr", "qty": "-2",
                       "rate": None, "amount": None, "position": "rate_only"})
    assert key.check(k) == []
    draft, hits = calibrate.damage(k, "none")
    assert calibrate.expected(k, draft, hits)["qty_right.count"] == 1.0
    assert calibrate.run_case(k, "perfect", "none", None, calibrate.ALL, 1)["ok"]


def test_damage_is_deterministic():
    k = mock_key()
    assert calibrate.damage(k, "drop", .5, seed=7) == calibrate.damage(k, "drop", .5, seed=7)
    assert calibrate.ladder(k) == calibrate.ladder(k)


def test_ladder_catches_a_broken_judge(monkeypatch):
    monkeypatch.setattr(judge, "close_credit", lambda dq, kq, tol=judge.QTY_TOL: 1.0)
    bad = {c["case"] for c in calibrate.ladder(mock_key()) if not c["ok"]}
    assert "qty off +30% on all lines" in bad and "every quantity wrong" in bad
    assert "perfect" not in bad


def test_ladder_catches_a_judge_that_ignores_storeys(monkeypatch):
    real = judge._fit_score
    monkeypatch.setattr(judge, "_fit_score", lambda d, k, s: real({**d, "storey": None}, k, s))
    bad = {c["case"] for c in calibrate.ladder(mock_key()) if not c["ok"]}
    assert "wrong storey on 100% of the lines it can hit" in bad


def test_cli_writes_table(tmp_path):
    kp, out = tmp_path / "key.json", tmp_path / "cal.md"
    kp.write_text(json.dumps(mock_key()))
    r = subprocess.run([sys.executable, str(GOLDEN / "calibrate.py"), str(kp), "--out", str(out)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    text = out.read_text()
    assert f"{len(calibrate.LADDER)} of {len(calibrate.LADDER)} cases pass" in text
    assert "| Case | Target | Expected | Got | Pass |" in text and "NO:" not in text
