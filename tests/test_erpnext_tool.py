"""Tests for the direction 2 blind tool (W2.22, trial/erpnext_tool.py): the offline parts only, no network. Made-up
mock jobs; the reader's lines here are written by the test, not the blind reader's."""
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

from builders_estimate.erpnext_read import choices, quotation_to_estimate, schedule_request, terms_notes

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "trial"))
import erpnext_tool as tool  # noqa: E402


@pytest.fixture(scope="module")
def rates():
    return tool.job_input("J-005")["rates"]


@pytest.fixture(scope="module")
def items(rates):
    return tool.offline_items(rates)


def bill_lines(job):
    """Every bill item unmapped with a note: a valid lines file to edit."""
    return {"job": job["id"], "lines": [{"ref": it["ref"], "status": "unmapped", "note": "test"}
                                        for it in job["request"]["items"]]}


def test_items_list_has_every_system_with_a_sell_rate_and_no_cost(items, rates):
    listed = tool.item_list(items, tool.uplift(rates))
    assert [i["item_code"] for i in listed] == sorted("W28-" + s["code"] for s in rates["systems"])
    par70 = next(i for i in listed if i["item_code"] == "W28-EST-PAR70")
    assert (par70["uom"], par70["unit"], par70["sell_rate"]) == ("Square Meter", "m2", "32.08")  # = ERPNext's
    assert all("cost" not in i for i in listed) and par70["build_up"]


def test_bill_lines_are_checked_against_the_bill_and_the_items(items):
    job = tool.job_input("J-005")["job"]
    doc = bill_lines(job)
    assert tool.check_lines(job, doc, items) == []
    doc["lines"][0] = {"ref": "F/01", "item_code": "W28-EST-LINDD", "qty": 999}
    doc["lines"][4] = {"ref": "F/05", "item_code": "W28-EST-BLKHD", "qty": job["request"]["items"][4]["qty"]}
    doc["lines"][5] = {"ref": "F/06", "item_code": "W28-EST-NOPE", "qty": 1}
    doc["lines"][6] = {"ref": "F/07", "status": "excluded", "item_code": "W28-EST-SKMDEC", "note": "x"}
    doc["lines"].pop()
    doc["lines"].append({"ref": "F/99", "status": "unmapped", "note": "x"})
    got = "\n".join(tool.check_lines(job, doc, items))
    assert "qty 999 is not the bill's 210" in got
    assert "item W28-EST-BLKHD is per m" in got and "no unit conversion" in got
    assert "W28-EST-NOPE is not a system item" in got
    assert "excluded, so it should have no item_code" in got
    assert "F/99): not an item in the bill" in got and "bill item F/08: no line" in got


def test_schedule_lines_need_the_clause_words_for_a_qty(items):
    job = tool.job_input("J-008")["job"]
    doc = {"job": "J-008", "lines": [{"ref": c["ref"], "status": "note", "note": "read"}
                                     for c in job["schedule"]["clauses"]]}
    assert tool.check_lines(job, doc, items) == []
    doc["lines"][1] = {"ref": "2.1", "item_code": "W28-EST-PAR70", "qty": 96, "unit": "m2", "qty_text": "96 m2"}
    doc["lines"][2] = {"ref": "2.2", "item_code": "W28-EST-PAR92D", "qty": 120, "unit": "m2",
                       "qty_text": "one hundred and twelve square metres"}
    doc["lines"][5] = {"ref": "3.2", "item_code": "W28-EST-BLKHD", "qty": 22, "unit": "m", "qty_text": "22 m2"}
    doc["lines"][3] = {"ref": "2.3", "status": "to measure", "item_code": "W28-EST-LINDD", "unit": "m",
                       "note": "take off"}
    doc["lines"].append({"ref": "9.9", "status": "note", "note": "x"})
    got = "\n".join(tool.check_lines(job, doc, items))
    assert "2.1)" not in got
    assert "reads as 112, qty is 120" in got
    assert "'22 m2' is in m2, the item is per m" in got
    assert "to measure in m, item W28-EST-LINDD is per m2" in got
    assert "clause 9.9 is not in the schedule" in got


def test_quotation_doc_is_a_draft_with_refs_first_and_the_not_priced_in_the_terms(items, rates):
    ji = tool.job_input("J-005")
    job = ji["job"]
    doc = bill_lines(job)
    doc["lines"][0] = {"ref": "F/01", "item_code": "W28-EST-LINDD", "qty": 210, "unit": "m2"}
    doc["lines"][4]["to"] = "main contractor"
    q = tool.quotation_doc(job, doc, items, tool.uplift(rates), ji["prelims_cost"])
    assert q["docstatus"] == 0 and q["title"] == "W2.22 J-005" and q["party_name"] == "W2.8 mock main contractor"
    assert [r["item_code"] for r in q["items"]] == ["W28-EST-LINDD", "W28-PRELIMS"]
    assert q["items"][0]["description"].startswith("F/01: Dry lining") and q["items"][0]["rate"] == 18.31
    assert q["items"][1]["rate"] == float(tool.money(ji["prelims_cost"] * tool.uplift(rates)))
    vat, notes, problems = terms_notes(q["terms"], "W28-")
    assert problems == [] and vat.startswith("VAT: domestic reverse charge")
    assert [n["ref"] for n in notes] == [it["ref"] for it in job["request"]["items"][1:]]
    assert notes[3] == {"ref": "F/05", "status": "unmapped", "system": None, "to": "main contractor", "text": "test"}


def test_a_made_up_read_back_becomes_an_estimate_with_questions(items, rates):
    """A quotation shaped as ERPNext returns it (amounts, net total) from a tool doc, read back offline."""
    ji = tool.job_input("J-008")
    job = ji["job"]
    doc = {"job": "J-008", "lines": [{"ref": c["ref"], "status": "note", "note": "read"}
                                     for c in job["schedule"]["clauses"]]}
    doc["lines"][1] = {"ref": "2.1", "item_code": "W28-EST-PAR70", "qty": 96, "unit": "m2", "qty_text": "96 m2"}
    doc["lines"][3] = {"ref": "2.3", "status": "to measure", "item_code": "W28-EST-LINDD", "unit": "m2",
                       "note": "take off A-201", "to": "estimator"}
    doc["lines"][6] = {"ref": "3.3", "status": "excluded", "note": "client's own contractor"}
    assert tool.check_lines(job, doc, items) == []
    q = tool.quotation_doc(job, doc, items, tool.uplift(rates), ji["prelims_cost"])
    rows = [{**r, "idx": i, "amount": float(tool.money(Decimal(str(r["qty"])) * Decimal(str(r["rate"]))))}
            for i, r in enumerate(q["items"], 1)]
    q.update(name="SAL-QTN-TEST", doctype="Quotation", items=rows, discount_amount=0,
             net_total=float(sum(Decimal(str(r["amount"])) for r in rows)))
    req, problems = schedule_request(job["schedule"], q, "W28-", ("PRELIMS",))
    assert problems == [] and [it["ref"] for it in req["items"]] == ["2.1"]
    est, problems = quotation_to_estimate(q, req, prefix="W28-", prelims_items=("PRELIMS",))
    assert problems == [], problems
    assert est["questions"] == [{"item": "2.3", "text": "to measure: take off A-201", "to": "estimator"}]
    assert {"item": "3.3", "kind": "exclusion", "text": "excluded: client's own contractor"} in est["assumptions"]
    assert est["totals"]["vat_note"] == "VAT: not confirmed (mock). Draft for an estimator to check, not sent."
    got = choices(q, "W28-", ("PRELIMS",))
    assert got[0] == {"ref": "2.1", "status": "priced", "system": "EST-PAR70", "qty": Decimal("96.0")}
    assert {"ref": "2.3", "status": "to measure", "system": "EST-LINDD", "qty": None} in got
    assert all(c["status"] != "note" for c in got)


def test_command_line_plan_needs_no_network(tmp_path, capsys):
    job = tool.job_input("J-007")["job"]
    lines = tmp_path / "J-007.lines.json"
    lines.write_text(json.dumps(bill_lines(job)))
    assert tool.main(["quote", "J-007", "--lines", str(lines), "--plan"]) == 0
    assert json.loads(capsys.readouterr().out)["title"] == "W2.22 J-007"
    bad = bill_lines(job)
    bad["lines"].pop()
    lines.write_text(json.dumps(bad))
    assert tool.main(["quote", "J-007", "--lines", str(lines), "--plan"]) == 1
    assert "nothing sent" in capsys.readouterr().err
    assert tool.main(["quote", "J-002", "--lines", str(lines), "--plan"]) == 2
    assert tool.main(["delete", "J-007"]) == 2
    assert tool.main(["items", "--plan"]) == 0
