"""Tests for the ERPNext quotation reader (W2.8) and the direction 2 plan: offline, on a recorded mock quotation."""
import copy
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from builders_estimate.erpnext_read import plain_text, quotation_to_estimate, split_ref
from builders_estimate.evals import load_mock
from builders_estimate.schema import check_estimate, load_json
from builders_estimate.score import score

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "erpnext_quotation.J-002.mock.json"
sys.path.insert(0, str(ROOT / "trial"))
import erpnext_direction2 as d2  # noqa: E402


@pytest.fixture(scope="module")
def jobs():
    return {j["id"]: j for j in load_mock()["jobs"]}


@pytest.fixture()
def quotation():
    return load_json(FIXTURE)


def read(q, job):
    return quotation_to_estimate(q, job["request"], prefix="W28-", prelims_items=("PRELIMS",))


def test_split_ref_and_html():
    assert split_ref("2/B/1: MF ceiling (mock)") == ("2/B/1", "MF ceiling (mock)")
    assert split_ref("<div><p>T-001: Partition &amp; board</p></div>") == ("T-001", "Partition & board")
    assert split_ref("Partition with no ref") == (None, "Partition with no ref")
    assert plain_text(None) == ""


def test_recorded_quotation_becomes_a_checked_estimate(quotation, jobs):
    est, problems = read(quotation, jobs["J-002"])
    assert problems == [] and check_estimate(est) == []
    assert [ln["ref"] for ln in est["lines"]] == ["2/B/1", "2/B/2", "2/B/3", "2/B/4", "2/B/5"]
    assert est["lines"][0]["system"] == "EST-CEIMF" and est["lines"][0]["unit"] == "m2"
    assert est["lines"][4]["unit"] == "nr" and est["lines"][0]["confidence"] == "sure"
    assert est["totals"]["prelims"] == Decimal("6868.8")
    assert est["totals"]["net_total"] == Decimal("36455.24")
    assert est["estimate"]["option"] == "d2 erpnext v1" and est["estimate"]["rates_as_at"] == "2026-12-08"
    assert "reverse charge" in est["totals"]["vat_note"]
    assert any(a.get("item") == "2/B/6" and a["kind"] == "not priced" for a in est["assumptions"])
    assert {t["ref"] for t in est["trace"]} >= {"2/B/1", "prelims", "totals"}


def test_recorded_quotation_scores_against_the_mock_sent(quotation, jobs):
    est, _ = read(quotation, jobs["J-002"])
    s = score(est, jobs["J-002"]["sent"])
    assert (s.matched, s.missed, s.extra) == (5, 0, 0)
    assert round(s.price_delta_pct, 2) == Decimal("0.05")   # BOM rows rounded to the penny (direction2.md)


def test_problems_not_guesses(quotation, jobs):
    q = copy.deepcopy(quotation)
    q["items"][0]["description"] = "MF ceiling, no ref"
    q["items"][1]["uom"] = "Box"
    _, problems = read(q, jobs["J-002"])
    assert any("does not start with" in p for p in problems) and any("'Box'" in p for p in problems)
    q = copy.deepcopy(quotation)
    q["net_total"] = 1
    assert any("net_total" in p for p in read(q, jobs["J-002"])[1])
    q = copy.deepcopy(quotation)
    q["discount_amount"] = 10
    assert any("discount" in p for p in read(q, jobs["J-002"])[1])
    q["discount_amount"], q["currency"] = 0, "USD"
    assert any("currency" in p for p in read(q, jobs["J-002"])[1])
    assert read({"doctype": "Sales Order"}, jobs["J-002"])[1][0].startswith("not a Quotation")


def test_wrong_job_fails_the_cross_check(quotation, jobs):
    est, problems = read(quotation, jobs["J-003"])
    assert est is None and any("not an item in the request" in p for p in problems)


def test_cli_writes_the_estimate(tmp_path, jobs):
    req = tmp_path / "req.json"
    req.write_text(json.dumps(jobs["J-002"]["request"], default=float))
    out = tmp_path / "est.json"
    r = subprocess.run([sys.executable, "-m", "builders_estimate.erpnext_read", str(FIXTURE), str(req), "-o", str(out),
                        "--prefix", "W28-", "--prelims-item", "PRELIMS"], capture_output=True, text=True,
                       cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"), "PATH": ""})
    assert r.returncode == 0, r.stderr
    assert check_estimate(load_json(out)) == []


def test_plan_folds_waste_and_maps_every_line():
    p = d2.plan(*d2.inputs())
    rows = {r["item_code"]: r for r in p["systems"]["EST-PAR70"]["rows"]}
    assert rows["W28-MAT-BRD125"]["qty"] == Decimal("2.2") and rows["W28-LAB-DRY"]["qty"] == Decimal("0.55")
    assert rows["W28-MAT-SUNDRY"]["uom"] == "Square Meter"
    assert {r["item_code"]: r["uom"] for r in p["systems"]["EST-CEIMF"]["rows"]}["W28-MAT-MFHNG"] == "Nr (part)"
    assert [ln["ref"] for ln in p["jobs"]["J-004"]["lines"]] == ["4.1", "4.3", "4.4", "4.5", "T-001"]
    assert p["jobs"]["J-004"]["lines"][3]["uom"] == "Unit" and p["jobs"]["J-002"]["prelims_cost"] == 6000
    assert d2.uplift(d2.inputs()[1]) == Decimal("1.1448")


def test_quotation_is_a_draft_with_refs_first():
    mock, rates, prelims = d2.inputs()
    p = d2.plan(mock, rates, prelims)
    boms = {c: {"total_cost": 10.0} for c in p["systems"]}
    doc = d2.quotation_doc("J-002", p["jobs"]["J-002"], boms, d2.uplift(rates), d2.CUSTOMER)
    assert doc["docstatus"] == 0 and doc["title"].startswith("W2.8 mock")
    assert doc["items"][0]["description"].startswith("2/B/1: ") and doc["items"][0]["rate"] == 11.45
    assert doc["items"][-1] == {"item_code": "W28-PRELIMS", "qty": 1, "uom": "Unit", "rate": 6868.8,
                                "description": "Preliminaries (mock)"}


def test_trial_script_never_submits_or_emails():
    src = (ROOT / "trial" / "erpnext_direction2.py").read_text()
    assert "smtplib" not in src and "send_email" not in src and '"docstatus": 1' not in src
    assert "submit" not in src.replace("never submitted", "").replace("Never submitted", "")


def test_made_by_holds_no_email(quotation, jobs):
    """W2.16: made_by took ERPNext's owner field, a user's email. It is never copied."""
    assert "@" in quotation["owner"]
    est, problems = read(quotation, jobs["J-002"])
    assert problems == [] and "@" not in est["estimate"]["made_by"]
    assert "@" not in json.dumps(est, default=str)


def test_cli_refuses_to_write_over_an_input(tmp_path, capsys):
    """W2.16: -o naming the quotation or the request would overwrite it."""
    from builders_estimate.erpnext_read import main
    q = tmp_path / "q.json"
    q.write_bytes(FIXTURE.read_bytes())
    before = q.read_bytes()
    assert main([str(q), str(q), "-o", str(q)]) == 2
    assert q.read_bytes() == before and "inputs are never written" in capsys.readouterr().err
