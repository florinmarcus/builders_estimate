"""Tests for golden/judge.py with a made-up key and drafts (mock data only)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
sys.path.insert(0, str(GOLDEN))
import judge  # noqa: E402
import key  # noqa: E402


def _line(i, desc, unit, qty, rate, amount, *, type_code=None, storey="Ground", fit="a", kind="measured",
          position="in_total", **kw):
    ln = {"line_id": f"Q!R{i}", "source": {"file": "quote.xlsx", "sheet": "Q", "row": i}, "section": "Drylining",
          "storey": storey, "type_code": type_code, "type_sheet": None, "type_revision": None, "description": desc,
          "layer": None, "unit": unit, "qty": qty, "rate": rate, "amount": amount, "fit": fit, "kind": kind,
          "position": position, "note": None}
    ln.update(kw)
    return ln


def _key():
    return {"schema": "answer_key.v0", "job": "mock-a", "version": 1,
            "quote": {"file": "quote/mock.xlsx", "sha256": "0" * 64, "sheet_total_cell": "Summary!F20"},
            "sweet_spot": {"drawing_state": "2026-01-15", "input_view": []},
            "totals": {"total": "11700"}, "built": {"commit": "abc1234"},
            "lines": [
                _line(10, "Mock partition, metal stud, one board each side", "m2", "100", "30", "3000",
                      type_code="WT-01"),
                _line(11, "Mock partition, metal stud, two boards each side", "m2", "50", "40", "2000",
                      type_code="WT-02"),
                _line(12, "Mock suspended ceiling, mineral tile grid", "m2", "80", "25", "2000"),
                _line(13, "Mock door set, single leaf", "nr", "3", "500", "1500", type_code="D01", score="no_type"),
                _line(14, "Mock door set, single leaf, glazed", "nr", "2", "500", "1000", type_code="D02",
                      score="no_type"),
                _line(15, "Mock access panel allowance", "item", "1", "200", "200", kind="allowance",
                      score="no_qty"),
                _line(16, "Mock preliminaries, site manager", "week", "4", "500", "2000", kind="running",
                      storey=None),
                _line(17, "Mock feature wall panelling", "m2", "10", "100", "1000", fit="c",
                      position="below_line"),
                _line(18, "Mock bulkhead to corridor", "m", "20", "30", "600", fit="d", position="excluded"),
            ]}


def _draft(k, fits=("a",), **change):
    lines = []
    for ln in k["lines"]:
        if ln["fit"] in fits:
            d = {f: ln[f] for f in ("line_id", "section", "storey", "type_code", "description", "unit", "qty",
                                    "rate", "amount", "kind")}
            d["line_id"] = "D-" + ln["line_id"]
            d.update(change.get(ln["line_id"], {}))
            lines.append(d)
    return {"schema": "draft.v0", "job": "mock-a", "lines": lines}


def test_mock_key_is_valid():
    assert key.check(_key()) == []


def test_draft_from_its_own_a_lines_scores_one_everywhere():
    s = judge.judge(_key(), _draft(_key()), money=True)
    for part in (s["coverage"]["money"], s["coverage"]["count"], s["qty_right"]["money"], s["qty_right"]["count"],
                 s["qty_close"]["money"], s["qty_close"]["count"]):
        assert part["score"] == 1.0
    assert s["money_right"]["score"] == 1.0 and s["prelims"]["score"] == 1.0
    assert s["extras"]["count"] == 0 and s["unmatched"]["scored_key"] == []
    assert s["qty_right"]["skipped_no_qty"] == 1


def test_check_draft_finds_problems():
    d = _draft(_key())
    d["lines"][0]["unit"] = "yards"
    d["lines"][1]["line_id"] = d["lines"][0]["line_id"]
    d["lines"][2]["qty"] = "lots"
    out = judge.check_draft(d)
    assert any("unit 'yards'" in p for p in out) and any("duplicate" in p for p in out)
    assert any("not a number" in p for p in out)
    with pytest.raises(ValueError):
        judge.judge(_key(), d)


def test_qty_off_by_20_percent_fails_that_line_only():
    s = judge.judge(_key(), _draft(_key(), **{"Q!R10": {"qty": "120", "amount": "3600"}}), money=True)
    assert s["qty_right"]["count"] == {"score": 0.75, "right": 3, "total": 4}  # R10, R11, R12, door group
    assert s["qty_right"]["money"]["right"] == 2000 + 2000 + 2500
    assert s["coverage"]["money"]["score"] == 1.0
    assert s["money_right"]["abs_diff"] == 600


def test_missing_line_lowers_coverage_by_its_money_share():
    k = _key()
    d = _draft(k)
    d["lines"] = [x for x in d["lines"] if x["line_id"] != "D-Q!R12"]
    s = judge.judge(k, d)
    assert s["coverage"]["money"]["total"] == 9700  # drawn fit a work in the total
    assert s["coverage"]["money"]["score"] == pytest.approx(7700 / 9700, abs=1e-12)
    assert s["coverage"]["count"]["right"] == 5
    assert s["unmatched"]["scored_key"] == ["Q!R12"]


def test_c_and_d_matches_are_neutral():
    k = _key()
    s = judge.judge(k, _draft(k, fits=("a", "c", "d")), money=True)
    assert s["neutral"] == {"b": 0, "c": 1, "d": 1}
    assert s["extras"]["count"] == 0
    assert s["coverage"]["money"]["score"] == 1.0 and s["money_right"]["score"] == 1.0


def test_no_type_lines_scored_as_count_per_storey():
    k = _key()
    d = _draft(k)
    d["lines"] = [x for x in d["lines"] if x["line_id"] != "D-Q!R14"]
    door = next(x for x in d["lines"] if x["line_id"] == "D-Q!R13")
    door.update(type_code="DX-9", qty="5", amount="2500")  # our own type code, right count for the storey
    s = judge.judge(k, d)
    assert s["qty_right"]["count"]["score"] == 1.0
    assert s["coverage"]["count"]["score"] == 1.0
    door["qty"] = "3"  # count short: the group fails
    assert judge.judge(k, d)["qty_right"]["count"]["right"] == 3


def test_no_qty_line_is_skipped_for_qty():
    s = judge.judge(_key(), _draft(_key(), **{"Q!R15": {"qty": "7"}}))
    assert s["qty_right"]["count"]["score"] == 1.0 and s["qty_right"]["skipped_no_qty"] == 1


def test_prelims_scored_apart():
    s = judge.judge(_key(), _draft(_key(), **{"Q!R16": {"qty": "6", "amount": "3000"}}), money=True)
    assert s["prelims"] == {"score": 0.5, "key": 2000, "draft": 3000}
    assert s["coverage"]["money"]["score"] == 1.0 and s["money_right"]["score"] == 1.0


def test_extras_reported_not_scored():
    k = _key()
    d = _draft(k)
    d["lines"].append({"line_id": "X1", "section": "Extras", "storey": "Ground", "type_code": None,
                       "description": "Mock acoustic quilt to riser", "unit": "m2", "qty": "10", "rate": "10",
                       "amount": "100", "kind": "measured"})
    s = judge.judge(k, d, money=True)
    assert s["extras"]["count"] == 1 and s["unmatched"]["draft"] == ["X1"]
    assert s["extras"]["share"] == pytest.approx(100 / 9800, abs=1e-12)
    assert s["coverage"]["money"]["score"] == 1.0 and s["money_right"]["score"] == 1.0


def test_money_off_by_default():
    s = judge.judge(_key(), _draft(_key()))
    assert s["params"]["money"] is False
    assert not {"money_right", "prelims", "totals"} & set(s)
    assert "Money and prelims: off" in judge.report(s)


@pytest.mark.parametrize("draft_qty,credit", [
    ("100", 1.0), ("110", 1.0), ("90", 1.0), ("120", 0.75), ("130", 0.5), ("70", 0.5), ("140", 0.25),
    ("150", 0.0), ("200", 0.0), ("0", 0.0), ("1000", 0.0), (None, 0.0)])
def test_qty_close_curve(draft_qty, credit):
    dq = None if draft_qty is None else judge.Decimal(draft_qty)
    assert judge.close_credit(dq, judge.Decimal("100")) == pytest.approx(credit, abs=1e-12)


def test_qty_close_gives_partial_credit():
    s = judge.judge(_key(), _draft(_key(), **{"Q!R10": {"qty": "130", "amount": "3900"}}))
    assert s["qty_right"]["count"]["right"] == 3
    assert s["qty_close"]["count"]["score"] == pytest.approx((3 + 0.5) / 4, abs=1e-12)
    assert s["qty_close"]["money"]["score"] == pytest.approx((6500 + 0.5 * 3000) / 9500, abs=1e-12)


def test_cli_prints_report_and_json(tmp_path):
    kp, dp = tmp_path / "key.json", tmp_path / "draft.json"
    kp.write_text(json.dumps(_key()))
    dp.write_text(json.dumps(_draft(_key())))
    run = [sys.executable, str(GOLDEN / "judge.py"), str(kp), str(dp)]
    out = subprocess.run(run, capture_output=True, text=True, check=True).stdout
    assert "Coverage: 100%" in out and "Qty close" in out and "Money right" not in out
    assert "Money right: 100%" in subprocess.run(run + ["--money"], capture_output=True, text=True,
                                                  check=True).stdout
    out = subprocess.run(run + ["--json"], capture_output=True, text=True, check=True).stdout
    assert json.loads(out)["coverage"]["money"]["score"] == 1.0
