"""Shared pricing cases (W2.35, P88): tests/cases/pricing_cases.json runs on src/builders_estimate/engine.py and on
the be_estimating app's pricing module (erpnext_app/be_estimating/pricing.py); they must agree to the penny. Also the
app's own rules (line status, provisional sums, forged rates) and its controllers' shape. No Frappe needed."""

import ast
import importlib.util
import json
from decimal import Decimal
from pathlib import Path

import pytest

from builders_estimate import engine as en

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "erpnext_app" / "be_estimating"
CASES = Path(__file__).resolve().parent / "cases" / "pricing_cases.json"
MOCK = APP / "mock" / "mock_job.json"

_spec = importlib.util.spec_from_file_location("be_pricing", APP / "pricing.py")
pm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pm)


def load_cases(parse_float=Decimal):
    return json.loads(CASES.read_text(), parse_float=parse_float)["cases"]


CASE_LIST = load_cases()


def app_price(case, rate_places):
    m = case["markups"]
    return pm.price_estimate(case["lines"], {b["code"]: b for b in case["build_ups"]},
                             {i["code"]: i for i in case["items"]}, m["overheads_pct"], m["profit_pct"], m["show"],
                             rate_places)


def as_expect(res):
    """A price_estimate result in the cases file's form: numbers as text."""
    return {"lines": [[str(ln["rate"]), str(ln["amount"])] for ln in res["lines"]],
            **{k: str(res[k]) for k in ("lines_total", "overheads", "profit", "grand_total")},
            "materials": {m["item"]: [str(m["order_qty"]), str(m["total"])] for m in res["materials"]}}


def engine_library(case):
    """The case's items and build-ups as an engine.py rates.v1 library."""
    return {"schema": "rates.v1", "name": f"case {case['id']}", "version": 1, "priced_on": "2026-12-10",
            "note": "made up (tests/cases/pricing_cases.json)", "markups": case["markups"], "prelims_default_pct": 0,
            "resources": [{"code": i["code"], "name": f"{i['code']} (test)", "kind": i["kind"], "unit": i["unit"],
                           "price": i["rate"], **({"pack": i["pack_size"]} if i.get("pack_size") else {}),
                           **({"pack_name": i["pack_name"]} if i.get("pack_name") else {})} for i in case["items"]],
            "systems": [{"code": b["code"], "name": b["code"], "unit": b["unit"], "version": 1,
                         "lines": [{"resource": r["item"], "qty_per_unit": r["qty_per_unit"],
                                    "waste_pct": r["waste_pct"]} for r in b["rows"]]} for b in case["build_ups"]]}


def engine_request(case, lines, qty_one=False):
    """Some of the case's lines (index, line) as an engine.py request.v1, each mapped to its build-up."""
    units = {b["code"]: b["unit"] for b in case["build_ups"]}
    items = [{"ref": str(n), "source": "bill", "description": ln.get("line_ref") or str(n),
              "qty": 1 if qty_one else ln["qty"], "unit": ln.get("unit") or units[ln["build_up"]]} for n, ln in lines]
    return {"schema": "request.v1",
            "request": {"id": "J-990", "case": "B", "return_by": "2026-12-10", "vat_treatment": "standard"},
            "documents": [], "items": items, "unpriced": [],
            "mapping": [{"item": it["ref"], "system": ln["build_up"], "confidence": "sure"}
                        for it, (_, ln) in zip(items, lines)]}


NO_PRELIMS = {"schema": "prelims.v1", "jobs": {"J-990": []}}  # the app's prelims are priced lines, not lump sums


@pytest.mark.parametrize("case", CASE_LIST, ids=[c["id"] for c in CASE_LIST])
def test_app_matches_the_expected_numbers(case):
    assert as_expect(app_price(case, 3)) == case["expect"]["app"]
    assert as_expect(app_price(case, 2)) == case["expect"]["engine"]


@pytest.mark.parametrize("case", CASE_LIST, ids=[c["id"] for c in CASE_LIST])
def test_engine_agrees_with_the_app_to_the_penny(case):
    """engine.py on the same case, rates to the penny, gives the same rates, amounts, totals and packs."""
    exp = case["expect"]["engine"]
    lib = engine_library(case)
    priced = [(n, ln) for n, ln in enumerate(case["lines"])
              if ln["line_status"] == "priced" and not ln.get("provisional_sum")]
    est = en.price(engine_request(case, priced), lib, NO_PRELIMS)
    for (n, _), eln in zip(priced, est["lines"]):
        assert [str(eln["unit_rate"]), str(eln["total"])] == exp["lines"][n]
    ps = sum((Decimal(exp["lines"][n][1]) for n, ln in enumerate(case["lines"]) if ln.get("provisional_sum")),
             Decimal(0))
    t = est["totals"]
    assert t["prelims"] == 0
    assert str(t["lines"] + ps) == exp["lines_total"]
    assert (str(t["overheads"]), str(t["profit"])) == (exp["overheads"], exp["profit"])
    assert str(t["net_total"] + ps) == exp["grand_total"]
    assert {m["resource"].split()[0]: [str(m["order_qty"]), str(m["total"])] for m in est["materials"]} \
        == exp["materials"]
    rate_only = [(n, ln) for n, ln in enumerate(case["lines"]) if ln["line_status"] == "rate only"]
    if rate_only:
        est = en.price(engine_request(case, rate_only, qty_one=True), lib, NO_PRELIMS)
        for (n, _), eln in zip(rate_only, est["lines"]):
            assert str(eln["unit_rate"]) == exp["lines"][n][0]


def test_floats_from_frappe_give_the_same_numbers():
    """Frappe hands the controller floats: 0.1 as a float must price as 0.1, as in engine.py D."""
    for case in load_cases(parse_float=float):
        assert as_expect(app_price(case, 3)) == case["expect"]["app"]


def test_three_decimal_rates_differ_from_the_engine_only_where_parked():
    """engine.py rounds rates to the penny, the app to 3 places (P91): the cases show where the totals move."""
    moved = {c["id"] for c in CASE_LIST if c["expect"]["app"]["grand_total"] != c["expect"]["engine"]["grand_total"]}
    assert moved == {"mock-job", "apart-packs-over-job", "three-decimal-rate", "half-up-rounding"}
    three = next(c for c in CASE_LIST if c["id"] == "three-decimal-rate")["expect"]
    assert (three["engine"]["lines"][0], three["app"]["lines"][0]) == (["0.33", "330.00"], ["0.333", "333.00"])


def test_mock_job_case_is_the_mock_file():
    """The mock-job case holds the same inputs as erpnext_app/be_estimating/mock/mock_job.json."""
    mock = json.loads(MOCK.read_text())
    case = next(c for c in load_cases(parse_float=float) if c["id"] == "mock-job")
    items = [{k: r[k] for k in ("code", "kind", "unit", "rate", "pack_size", "pack_name") if k in r}
             for r in mock if r["doctype"] == "Rate Library Item"]
    bus = [{"code": b["code"], "unit": b["unit"], "rows": [
        {"item": r["rate_library_item"], "qty_per_unit": r["qty_per_unit"], "waste_pct": r["waste_pct"]}
        for r in b["items"]]} for b in mock if b["doctype"] == "Build-up"]
    est = next(r for r in mock if r["doctype"] == "Estimate")
    keys = ("line_ref", "line_status", "qty", "unit", "build_up", "provisional_sum", "provisional_amount")
    assert case["items"] == items and case["build_ups"] == bus
    assert case["lines"] == [{k: ln[k] for k in keys if k in ln} for ln in est["lines"]]
    assert case["markups"] == {"overheads_pct": est["overheads_pct"], "profit_pct": est["profit_pct"],
                               "show": est["markups_shown"]}


def test_mock_job_by_hand():
    """MOCK-J01-R0 worked by hand: EST-PAR70 costs 7.04 + 2.73 + 0.84525 + 0.90 + 16.50 + 0.125 = 28.14025 a m2;
    x 1.08 x 1.06 = 32.2149...; to 3 places 32.215; 120 m2 = 3,865.80."""
    exp = next(c for c in CASE_LIST if c["id"] == "mock-job")["expect"]["app"]
    assert exp["lines"][0] == ["32.215", "3865.80"]
    assert exp["lines"][1] == ["32.215", "0.00"]  # rate only
    assert exp["lines"][3:6] == [["0.000", "0.00"]] * 3  # TBC, excluded, included
    assert exp["lines"][7] == ["0.000", "1500.00"]  # provisional sum, as set
    assert exp["grand_total"] == "15954.78"
    assert exp["materials"]["MAT-BRD125"] == ["360.000", "1152.00"]  # 359.76 m2 with waste -> 125 sheets


# ---- the app's own rules ---------------------------------------------------------------------------------------

def tiny(**line):
    items = {"B": {"kind": "material", "unit": "m2", "rate": 3.2, "pack_size": 2.88},
             "L": {"kind": "labour", "unit": "hour", "rate": 30}}
    bus = {"W": {"unit": "m2", "rows": [{"item": "B", "qty_per_unit": 1, "waste_pct": 10},
                                        {"item": "L", "qty_per_unit": 0.5, "waste_pct": 0}]}}
    return [{"line_status": "priced", "qty": 10, "unit": "m2", "build_up": "W"} | line], bus, items


def problems(**line):
    with pytest.raises(pm.PricingError) as e:
        pm.price_estimate(*tiny(**line))
    return e.value.problems


def test_a_forged_rate_or_amount_is_never_kept():
    clean = pm.price_estimate(*tiny())
    forged = pm.price_estimate(*tiny(rate=999, amount=99999, cost_rate=1))
    assert forged == clean and clean["lines"][0]["rate"] == Decimal("18.520")
    listed = pm.price_estimate(*tiny(line_status="excluded", rate=5, amount=50))["lines"][0]
    assert (listed["rate"], listed["amount"]) == (0, 0)


def test_line_status_rules():
    assert pm.price_estimate(*tiny(line_status="rate only"))["lines"][0]["amount"] == 0
    for status in ("excluded", "TBC", "included"):
        res = pm.price_estimate(*tiny(line_status=status, build_up=None))
        assert res["grand_total"] == 0 and res["materials"] == []
    assert pm.price_estimate(*tiny(unit=None))["lines"][0]["unit"] == "m2"  # unit from the Build-up


def test_provisional_sums():
    res = pm.price_estimate(*tiny(build_up=None, provisional_sum=1, provisional_amount=1500, unit="item"))
    assert (res["lines"][0]["amount"], res["grand_total"]) == (Decimal("1500.00"), Decimal("1500.00"))
    lines, bus, items = tiny()
    lines.append({"line_status": "priced", "qty": 1, "provisional_sum": 1, "provisional_amount": 1000})
    res = pm.price_estimate(lines, bus, items, 10, 5, "apart")
    assert res["overheads"] == Decimal("18.52")  # 10% of the measured 185.20, not of the provisional sum
    assert res["grand_total"] == Decimal("185.20") + 1000 + Decimal("18.52") + Decimal("10.19")
    assert "needs its amount, above 0" in problems(build_up=None, provisional_sum=1, provisional_amount=0)[0]
    assert "not a Build-up" in problems(provisional_sum=1, provisional_amount=10)[0]
    assert "not rate only" in problems(build_up=None, provisional_sum=1, provisional_amount=10,
                                       line_status="rate only")[0]


def test_problems_are_listed():
    assert "needs a Build-up" in problems(build_up=None)[0]
    assert "Build-up X not found" in problems(build_up="X")[0]
    assert "is per m2" in problems(unit="m")[0]
    assert "qty above 0" in problems(qty=0)[0]
    assert "line status" in problems(line_status="maybe")[0]
    lines, bus, items = tiny()
    bus["W"]["rows"][1]["waste_pct"] = 5
    bus["W"]["rows"].append({"item": "Z", "qty_per_unit": 1, "waste_pct": 0})
    with pytest.raises(pm.PricingError) as e:
        pm.price_estimate(lines, bus, items)
    assert ["waste only applies to materials" in p for p in e.value.problems] == [True, False]
    assert "'Z' not found" in e.value.problems[1]


def test_materials_text():
    res = pm.price_estimate(*tiny())
    assert pm.materials_text(res["materials"]) == \
        "B: need 10 m2 + 10% waste; 4 x pack (2.88 m2 each) = 11.52 m2, £36.86"


# ---- the app's code ----------------------------------------------------------------------------------------------

def test_pricing_module_has_no_frappe():
    tree = ast.parse((APP / "pricing.py").read_text())
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not any(str(n).startswith("frappe") for n in names), names


@pytest.mark.parametrize("path,cls,calls", [
    ("doctype/estimate/estimate.py", "Estimate", "price_estimate"),
    ("doctype/build_up/build_up.py", "Buildup", "check_build_up"),
])
def test_controllers_validate_with_the_pricing_module(path, cls, calls):
    src = (APP / "be_estimating" / path).read_text()
    tree = ast.parse(src)
    klass = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls)
    assert "validate" in {f.name for f in klass.body if isinstance(f, ast.FunctionDef)}
    assert f"from be_estimating.pricing import" in src and f"{calls}(" in src
