"""Checks the be_estimating Frappe app (W2.34) without Frappe: doctype JSON and the mock job."""

import ast
import json
import re
from pathlib import Path

import pytest

from builders_estimate.engine import KINDS, SHOW, UNITS

APP = Path(__file__).resolve().parent.parent / "erpnext_app" / "be_estimating"
DOCTYPES = APP / "be_estimating" / "doctype"
MOCK = APP / "mock" / "mock_job.json"
NAMES = ["Rate Library Item", "Build-up", "Build-up Item", "Estimate", "Estimate Line"]
CHILD = {"Build-up Item", "Estimate Line"}
ERPNEXT = {"Item", "Customer", "Currency", "Quotation"}  # links outside the app
STATUSES = ["priced", "rate only", "excluded", "TBC", "included"]


def scrub(name):
    return name.lower().replace(" ", "_").replace("-", "_")


def load(name):
    return json.loads((DOCTYPES / scrub(name) / f"{scrub(name)}.json").read_text())


def fields(name):
    return {f["fieldname"]: f for f in load(name)["fields"]}


@pytest.mark.parametrize("name", NAMES)
def test_doctype_header_and_controller(name):
    d = load(name)
    assert d["name"] == name and d["doctype"] == "DocType"
    assert d["module"] == "BE Estimating"
    assert bool(d.get("istable")) == (name in CHILD)
    folder = DOCTYPES / scrub(name)
    assert (folder / "__init__.py").exists()
    tree = ast.parse((folder / f"{scrub(name)}.py").read_text())
    classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
    assert classes == [name.replace(" ", "").replace("-", "")]  # Frappe's class name rule
    if name not in CHILD:
        assert d["permissions"], "a normal doctype needs permissions"


@pytest.mark.parametrize("name", NAMES)
def test_field_order_and_links(name):
    d = load(name)
    names = [f["fieldname"] for f in d["fields"]]
    assert len(names) == len(set(names))
    assert d["field_order"] == names
    for f in d["fields"]:
        if f["fieldtype"] in ("Link", "Table"):
            target = f["options"]
            assert target in NAMES or target in ERPNEXT, (name, f["fieldname"])
            if f["fieldtype"] == "Table":
                assert target in CHILD
        if f["fieldtype"] == "Select":
            assert f.get("options"), (name, f["fieldname"])
        if f["fieldtype"] in ("Currency", "Float", "Percent"):
            assert f.get("precision") in ("2", "3"), (name, f["fieldname"])
        if fetch := f.get("fetch_from"):
            link, _, src = fetch.partition(".")
            assert fields(name)[link]["fieldtype"] == "Link"
            assert src in fields(fields(name)[link]["options"])


def test_rates_three_decimals_amounts_two():
    for name, field in [("Rate Library Item", "rate"), ("Estimate Line", "rate"), ("Estimate Line", "cost_rate")]:
        f = fields(name)[field]
        assert (f["fieldtype"], f["precision"]) == ("Currency", "3")
    for field in ("qty_per_unit", "waste_pct", "pack_size"):
        assert fields("Build-up Item")[field]["precision"] == "3"
    assert fields("Estimate Line")["amount"]["precision"] == "2"
    for field in ("lines_total", "overheads_amount", "profit_amount", "grand_total"):
        assert fields("Estimate")[field]["precision"] == "2"


def test_price_fields_read_only():
    line = fields("Estimate Line")
    for field in ("cost_rate", "rate", "amount"):
        assert line[field].get("read_only") == 1
    est = fields("Estimate")
    for field in ("lines_total", "overheads_amount", "profit_amount", "grand_total"):
        assert est[field].get("read_only") == 1


def test_selects_match_engine_and_brief():
    opts = lambda name, field: fields(name)[field]["options"].split("\n")
    assert opts("Rate Library Item", "kind") == list(KINDS)
    assert opts("Rate Library Item", "unit") == list(UNITS)
    assert opts("Estimate", "markups_shown") == list(SHOW)
    assert opts("Estimate", "status") == ["Draft", "Approved", "Issued"]
    assert opts("Estimate Line", "line_status") == STATUSES
    assert fields("Estimate Line")["provisional_sum"]["fieldtype"] == "Check"
    assert fields("Estimate Line")["build_up"]["options"] == "Build-up"
    assert fields("Estimate")["lines"]["options"] == "Estimate Line"
    assert fields("Build-up")["items"]["options"] == "Build-up Item"


def test_app_files():
    assert (APP / "modules.txt").read_text().strip() == "BE Estimating"
    hooks = ast.parse((APP / "hooks.py").read_text())
    names = {t.id for n in hooks.body if isinstance(n, ast.Assign) for t in n.targets}
    assert {"app_name", "app_title", "required_apps"} <= names
    assert "fixtures" not in names, "mock data must never load on a real site"
    assert not (APP / "fixtures").exists()


def mock_docs():
    return json.loads(MOCK.read_text())


def test_mock_fields_exist_and_links_resolve():
    seen = {n: set() for n in NAMES}
    for doc in mock_docs():
        name = doc["doctype"]
        assert name in NAMES and name not in CHILD
        own = fields(name)
        for key, value in doc.items():
            if key in ("doctype", "name"):
                continue
            assert key in own, (name, key)
            if own[key]["fieldtype"] == "Table":
                for row in value:
                    assert row["doctype"] == own[key]["options"]
                    child = fields(row["doctype"])
                    for k, v in row.items():
                        if k == "doctype":
                            continue
                        assert k in child, (row["doctype"], k)
                        if child[k]["fieldtype"] == "Link" and child[k]["options"] in NAMES:
                            assert v in seen[child[k]["options"]], (k, v)  # defined earlier in the file
        seen[name].add(doc.get("name") or doc.get("code"))
    assert len(seen["Rate Library Item"]) == 10
    assert len(seen["Build-up"]) == 3
    assert seen["Estimate"] == {"MOCK-J01-R0"}


def test_mock_estimate():
    est = [d for d in mock_docs() if d["doctype"] == "Estimate"][0]
    assert est["name"] == f"{est['job_ref']}-R{est['revision']}"
    assert est["status"] == "Draft"
    assert "(mock)" in est["job_title"]
    statuses = [line["line_status"] for line in est["lines"]]
    assert set(statuses) == set(STATUSES)
    prov = [line for line in est["lines"] if line.get("provisional_sum")]
    assert prov and all(line["provisional_amount"] > 0 for line in prov)
    for line in est["lines"]:
        assert "rate" not in line and "amount" not in line  # set by the server (W2.35)


def test_mock_rates_three_decimals():
    items = [d for d in mock_docs() if d["doctype"] == "Rate Library Item"]
    assert any(round(i["rate"], 2) != i["rate"] for i in items), "one rate needs the third decimal"
    for i in items:
        assert i["rate"] >= 0 and re.fullmatch(r"[A-Z]{3}-[A-Z0-9]+", i["code"])
        assert i["kind"] in KINDS and i["unit"] in UNITS
