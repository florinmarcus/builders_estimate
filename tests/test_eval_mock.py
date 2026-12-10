"""Mock eval jobs (evals/mock.v1.json, src/builders_estimate/evals.py): every file checks; each job's sent estimate
scores perfectly against itself and by known numbers against a perturbed copy. Made-up data only."""
import copy
import sys
from decimal import Decimal as D
from pathlib import Path

import pytest

from builders_estimate import evals as ev
from builders_estimate import score as sc
from builders_estimate.schema import check_estimate, check_estimate_against_request

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def mock():
    return ev.load_mock()


def job(data, job_id):
    return copy.deepcopy(next(j for j in data["jobs"] if j["id"] == job_id))


def retotal(est):
    """Line totals and totals again after a change (prelims, overheads and profit kept)."""
    for ln in est["lines"]:
        ln["total"] = D(ln["qty"]) * D(ln["unit_rate"])
    t = est["totals"]
    t["lines"] = sum((ln["total"] for ln in est["lines"]), D(0))
    t["net_total"] = t["lines"] + t["prelims"] + t["overheads"] + t["profit"]
    return est


def priced_from_request(j):
    """A candidate for case A or C: one line per mapped request item, at the sent rate of its matched line."""
    sent = {ln["ref"]: ln for ln in j["sent"]["lines"]}
    items = {it["ref"]: it for it in j["request"]["items"]}
    est = copy.deepcopy(j["sent"])
    est["estimate"].update(option="from request", made_by="test")
    est["lines"] = []
    for m in j["request"]["mapping"]:
        it, s = items[m["item"]], sent[j["matches"].get(m["item"], m["item"])]
        est["lines"].append({"ref": it["ref"], "description": it["description"], "qty": it["qty"],
                             "unit": it["unit"], "unit_rate": s["unit_rate"], "total": D(0)})
    return retotal(est)


def test_file_checks_and_one_job_per_case(mock):
    assert ev.check_mock(mock) == []
    assert ev.main([]) == 0
    assert {j["case"] for j in mock["jobs"]} == {"A", "B", "C"}
    assert next(j for j in mock["jobs"] if j["id"] == "J-002")["case"] == "B"
    assert "made-up" in mock["note"]
    for j in mock["jobs"]:
        assert "made-up" in j["request"]["request"]["note"]
        assert any(a.get("kind") == "mock" for a in j["sent"]["assumptions"])


def test_ids_do_not_clash_with_fixtures_or_trials(mock):
    ids = [j["id"] for j in mock["jobs"]]
    assert len(ids) == len(set(ids))
    assert not set(ids) & {"J-001", "J-901", "J-902"}   # trial J-001, test fixtures J-901 and J-902


def test_j002_is_the_erp_trial_job(mock):
    sys.path.insert(0, str(ROOT / "trial"))
    import estimate_model as em
    e = em.estimate()
    sent = job(mock, "J-002")["sent"]
    assert sent["totals"]["net_total"] == D(str(e["net_total"])) == D("36437.54")
    assert sorted(ln["unit_rate"] for ln in sent["lines"]) == sorted(D(str(q["rate"])) for q in e["quote_lines"][:-1])
    assert sent["totals"]["prelims"] == D(str(e["quote_lines"][-1]["amount"]))


@pytest.mark.parametrize("job_id", ["J-002", "J-003", "J-004"])
def test_sent_against_itself_is_perfect(mock, job_id):
    sent = job(mock, job_id)["sent"]
    s = sc.score(sent, sent)
    assert s.price_delta_pct == 0 and s.rate_delta_pct == 0
    assert (s.matched, s.missed, s.extra) == (len(sent["lines"]), 0, 0)
    assert s.missed_value_pct == 0 and s.extra_value_pct == 0
    assert s.qty_delta_pct == (None if s.case == "B" else 0)


def test_j002_perturbed_known_numbers(mock):
    sent = job(mock, "J-002")["sent"]
    ours = copy.deepcopy(sent)
    ours["estimate"]["option"] = "perturbed"
    rates = {ln["ref"]: ln for ln in ours["lines"]}
    rates["2/B/4"]["unit_rate"] = D("32.07") * D("1.1")         # partition rate +10%
    rates["2/B/3"]["unit_rate"] = D("17.42") * D("1.2")         # decoration rate +20%
    ours["lines"] = [ln for ln in ours["lines"] if ln["ref"] != "2/B/5"]   # doors missed
    ours["lines"].append({"ref": "X-1", "description": "extra (test)", "qty": D(1), "unit": "item",
                          "unit_rate": D("500.00"), "total": D(0)})
    retotal(ours)
    assert check_estimate(ours) == []
    s = sc.score(ours, sent)
    sent_lines = D("29568.74")
    # lines: 29568.74 - 3113.84 doors + 240 x 3.207 + 570 x 3.484 + 500 = 29710.46; net + prelims 6868.80
    assert ours["totals"]["net_total"] == D("36579.26")
    assert s.price_delta_pct == (D("36579.26") - D("36437.54")) / D("36437.54") * 100
    assert (s.matched, s.missed, s.extra) == (4, 1, 1)
    assert s.missed_value_pct == D("3113.84") / sent_lines * 100
    assert s.extra_value_pct == D("500.00") / sent_lines * 100
    assert s.rate_delta_pct == D(5)                               # median of 0, 0, 10, 20
    assert s.qty_delta_pct is None


def test_j003_case_a_needs_the_matching_table(mock):
    j = job(mock, "J-003")
    ours = priced_from_request(j)
    assert check_estimate(ours) == [] and check_estimate_against_request(ours, j["request"]) == []
    s = sc.score(ours, j["sent"], j["matches"])
    assert (s.matched, s.missed, s.extra) == (5, 0, 0)
    assert s.rate_delta_pct == 0
    assert s.qty_delta_pct == 0                                   # median of 3.0%, 0, 2.4%, 0, 0
    # take-off 128 vs 132 m2 partition, 205 vs 210 m2 ceiling, at the sent rates
    assert s.price_delta_pct == (D(-4) * D("32.07") + D(-5) * D("33.79")) / D("20979.32") * 100
    blind = sc.score(ours, j["sent"])                             # no table: no ref is the same
    assert (blind.matched, blind.missed, blind.extra) == (0, 5, 5)
    assert blind.missed_value_pct == 100


def test_j004_case_c_table_and_same_ref(mock):
    j = job(mock, "J-004")
    ours = priced_from_request(j)
    assert check_estimate_against_request(ours, j["request"]) == []
    assert sc.match_lines(ours, j["sent"], j["matches"])[0] == ("T-001", "4.2")
    s = sc.score(ours, j["sent"], j["matches"])
    assert (s.matched, s.missed, s.extra) == (5, 0, 0)
    assert s.price_delta_pct == D(-2) * D("18.31") / D("9589.53") * 100   # 54 vs 56 m2 lining
    assert s.qty_delta_pct == 0 and s.rate_delta_pct == 0


def test_check_mock_finds_problems(mock):
    bad = copy.deepcopy(mock)
    bad["jobs"][1]["id"] = bad["jobs"][0]["id"]
    bad["jobs"][2]["matches"]["T-009"] = "9.9"
    bad["jobs"][0]["matches"] = {"2/B/1": "2/B/1"}
    problems = ev.check_mock(bad)
    assert "jobs: id J-002 is used more than once" in problems
    assert any("T-009 is not a request item" in p for p in problems)
    assert any("9.9 is not a sent line" in p for p in problems)
    assert any("case B matches by bill item number" in p for p in problems)
    assert any("request says J-003" in p for p in problems)
    assert ev.check_mock({"schema": "other"}) == ["schema field should be mock.vN"]
