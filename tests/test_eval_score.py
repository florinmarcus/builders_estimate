"""Scorer and score sheet (src/builders_estimate/score.py, sheet.py): exact maths on made-up jobs; no pounds out."""
import json
import re
from decimal import Decimal as D

import pytest

from builders_estimate import score as sc
from builders_estimate import sheet
from eval_fixtures import as_case, candidate, line, sent


def test_case_b_scores_exact():
    s = sc.score(candidate(), sent())
    assert (s.job, s.case, s.option) == ("J-901", "B", "d3 v1")
    assert s.price_delta_pct == D(5)              # (6300 - 6000) / 6000
    assert s.price_delta_abs_pct == D(5)
    assert s.matched == 2
    assert (s.missed, s.missed_value_pct) == (1, D(20))   # 1/C: 1000 of 5000
    assert (s.extra, s.extra_value_pct) == (1, D(5))      # 1/D: 250 of 5000
    assert s.rate_delta_pct == D("7.5")           # median of 10% and 5%
    assert s.qty_delta_pct is None                # case B: quantities given
    assert s.unit_mismatch == ()


def test_price_delta_negative_and_qty_delta_case_a():
    c, s = as_case(candidate(), "A"), as_case(sent(), "A")
    c["lines"][0] = line("1/A", "110", "m2", "30.00", "3300.00")   # qty +10%, rate same
    c["lines"][1] = line("1/B", "40", "m2", "20.00", "800.00")     # qty -20%, rate same
    c["totals"].update(lines=D("4350.00"), net_total=D("5400.00"), prelims=D("400.00"), overheads=D("325.00"),
                       profit=D("325.00"))
    r = sc.score(c, s)
    assert r.price_delta_pct == D(-10)
    assert r.rate_delta_pct == D(0)
    assert r.qty_delta_pct == D(15)               # median of 10% and 20%


def test_matching_table_then_same_ref():
    c = candidate()
    assert sc.match_lines(c, sent()) == [("1/A", "1/A"), ("1/B", "1/B")]
    pairs = sc.match_lines(c, sent(), {"1/D": "1/C", "1/B": "1/A", "9/9": "1/B"})
    assert pairs == [("1/D", "1/C"), ("1/B", "1/A")]   # 1/A is taken, so our 1/A stays extra
    r = sc.score(c, sent(), {"1/D": "1/C"})
    assert (r.matched, r.missed, r.extra) == (3, 0, 0)
    assert r.unit_mismatch == ("1/C",)                 # nr vs m: left out of the rate median
    assert r.rate_delta_pct == D("7.5")


def test_odd_count_median_and_zero_sent_rate():
    assert sc.median([D(3), D(1), D(2)]) == D(2)
    assert sc.median([]) is None
    assert sc.pct_change(D(5), D(0)) is None
    c, s = candidate(), sent()
    s["lines"][1] = line("1/B", "50", "m2", "0", "0")
    s["totals"].update(lines=D("4000.00"), net_total=D("5000.00"))
    r = sc.score(c, s)
    assert r.rate_delta_pct == D(10)                   # 1/B has no base rate: left out


def test_refuses_different_jobs_and_zero_totals():
    other = sent()
    other["estimate"]["request"] = "J-902"
    with pytest.raises(ValueError, match="not the same job"):
        sc.score(candidate(), other)
    zero = sent()
    for ln in zero["lines"]:
        ln.update(unit_rate=D(0), total=D(0))
    zero["totals"] = {"lines": D(0), "net_total": D(0)}
    with pytest.raises(ValueError, match="totals 0"):
        sc.score(candidate(), zero)


def dump(doc, path):
    path.write_text(json.dumps(doc, default=float))
    return str(path)


def test_cli(tmp_path, capsys):
    c, s = dump(candidate(), tmp_path / "c.json"), dump(sent(), tmp_path / "s.json")
    assert sc.main([c, s]) == 0
    out = capsys.readouterr().out
    assert "| d3 v1 | J-901 | B | mock | +5.0% | 1, 20.0% | 1, 5.0% | 7.5% | n/a |  |" in out
    m = dump({"1/D": "1/C"}, tmp_path / "m.json")
    assert sc.main([c, s, "--matches", m, "--split", "held-out", "--csv"]) == 0
    out = capsys.readouterr().out
    assert out.splitlines()[1] == "d3 v1,J-901,B,held-out,+5.0%,\"0, 0.0%\",\"0, 0.0%\",7.5%,n/a,unit differs on 1 matched line(s)"
    bad = candidate()
    bad["totals"]["net_total"] = D("1")
    assert sc.main([dump(bad, tmp_path / "bad.json"), s]) == 1
    assert "candidate: totals.net_total" in capsys.readouterr().err
    assert sc.main([c, s, "--matches", dump(["1/D"], tmp_path / "list.json")]) == 1


MONEY = ("6300", "6000", "5000", "3300", "1000", "950", "250", "33.00", "30.00")


def rows():
    s1 = sc.score(candidate(), sent())
    c2, s2 = as_case(candidate(), "A"), as_case(sent(), "A")
    s2_score = sc.score(c2, s2)
    c3 = candidate()
    c3["totals"].update(profit=D("150.00"), net_total=D("6000.00"))
    s3 = sc.score(c3, sent())
    return [sheet.Row(s1, "held-out"), sheet.Row(s2_score, "held-out"), sheet.Row(s3, "held-out"),
            sheet.Row(s1, "mock")]


def test_sheet_has_no_pounds_and_no_money():
    for text in (sheet.markdown(rows()), sheet.csv_text(rows())):
        assert "£" not in text
        for amount in MONEY:
            assert amount not in text, amount
    for row in sheet.table(rows())[1:]:
        for cell in row[4:9]:
            assert re.fullmatch(r"(median abs )?([+-]?\d+\.\d%|n/a)|\d+, (\d+\.\d%|n/a)", cell), cell


def test_sheet_summary_held_out_only_and_cases_apart():
    t = sheet.table(rows())
    assert t[0] == list(sheet.HEADER)
    summary = [r for r in t if r[1].startswith("all")]
    assert [r[:4] for r in summary] == [["d3 v1", "all (1 job)", "A", "held-out"],
                                        ["d3 v1", "all (2 jobs)", "B", "held-out"]]
    b = summary[1]
    assert b[4] == "median abs 2.5%"           # |+5%| and |0%|
    assert b[5:9] == ["2, n/a", "2, n/a", "7.5%", "n/a"]


def test_sheet_refuses_pounds():
    s = sc.score(candidate(), sent())
    bad = sheet.Row(sc.JobScore(**{**s.__dict__, "option": "£ option"}), "mock")
    with pytest.raises(ValueError, match="pounds"):
        sheet.markdown([bad])


def test_pct_format():
    assert sheet.pct(None) == "n/a"
    assert sheet.pct(D("-0.04"), signed=True) == "0.0%"
    assert sheet.pct(D("2.05"), signed=True) == "+2.1%"
    assert sheet.pct(D("-9.333")) == "-9.3%"
