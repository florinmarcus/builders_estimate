"""Tests for the sample estimate model, the ERPNext build steps (fake site, no network) and the knowledge files."""
import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "trial"))
import erpnext_estimate as ee  # noqa: E402
import estimate_model as em  # noqa: E402

KNOW = ROOT / "knowledge" / "erpnext"


def test_build_up_partition_by_hand():
    up = em.build_up(em.ITEMS[0])
    # board 2.0 x 1.10 x 3.20 + stud 2.0 x 1.05 x 1.30 + track 0.7 x 1.05 x 1.15 + sundries 0.90
    mat = 2.0 * 1.10 * 3.20 + 2.0 * 1.05 * 1.30 + 0.7 * 1.05 * 1.15 + 0.90
    assert up["materials"] == pytest.approx(mat)
    assert up["labour"] == pytest.approx(0.55 * 30.00)
    assert up["sell_rate"] == em.r2((mat + 16.5) * 1.08 * 1.06) == 32.07


def test_estimate_totals_add_up_and_drc_charges_no_vat():
    e = em.estimate()
    assert e["net_total"] == pytest.approx(sum(ln["amount"] for ln in e["quote_lines"]))
    assert e["net_total"] == 36437.54
    assert e["vat"]["vat_charged"] == 0.0 and e["grand_total"] == e["net_total"]
    assert e["vat"]["vat_customer_accounts_for"] == 7287.51
    assert sum(e["budget_by_cost_head"].values()) == pytest.approx(e["cost"]["total"])
    assert e["margin"] == pytest.approx(e["net_total"] - e["cost"]["total"])


def test_material_orders_sum_first_then_round_up_to_packs():
    orders = {o["resource"]: o for o in em.material_orders()}
    brd = orders["MAT-BRD125"]
    need = 2.0 * 1.10 * 240 + 1.0 * 1.12 * 180 + 1.0 * 1.10 * 150
    assert brd["need"] == pytest.approx(need)
    assert brd["packs"] == 311 and brd["order_qty"] >= brd["need"]
    assert orders["MAT-SUNDRY"]["packs"] is None


def test_r2_rounds_half_up():
    assert em.r2(2.675) == 2.68 and em.r2(1.005) == 1.01


def test_payloads_use_site_uoms_and_fold_waste_into_bom_qty():
    uoms = {em.M: "Meter", em.M2: "Square Meter", em.NR: "Nos", em.HOUR: "Hour", "litre": "Litre",
            ee.NR_PART: "Nr (part)"}
    bom = ee.bom_payload(em.ITEMS[0], uoms)
    assert bom["uom"] == "Square Meter" and bom["rm_cost_as_per"] == "Valuation Rate"
    assert bom["items"][0]["qty"] == pytest.approx(2.2)
    # counted resources in fractions per unit use the fractional UOM (Nos is whole-number in v16)
    ceiling = ee.bom_payload(em.ITEMS[1], uoms)
    assert {i["item_code"]: i["uom"] for i in ceiling["items"]}["MAT-MFHNG"] == "Nr (part)"
    assert ee.bom_payload(em.ITEMS[4], uoms)["uom"] == "Nos"
    q = ee.quotation_payload({"drc_template": "T", "vat_account": "VAT - MIL"}, uoms)
    assert [i["rate"] for i in q["items"]] == [ln["rate"] for ln in em.estimate()["quote_lines"]]
    assert q["taxes"][0]["rate"] == 0 and "reverse charge" in q["terms"]


class FakeSite:
    """In-memory stand-in for ee.Site: equality filters only."""

    def __init__(self, records=None):
        self.records = records or {}
        self.inserts = 0

    def find(self, doctype, filters, fields=("name",)):
        rows = self.records.get(doctype, [])
        ok = [r for r in rows if all(_match(r, f) for f in filters)]
        return [{k: r.get(k) for k in fields} for r in ok]

    def first(self, doctype, filters):
        rows = self.find(doctype, filters)
        return rows[0]["name"] if rows else None

    def insert(self, doctype, doc):
        self.inserts += 1
        row = {"name": doc.get("name") or f"{doctype}-{self.inserts}", "docstatus": doc.get("docstatus", 0), **doc}
        self.records.setdefault(doctype, []).append(row)
        return row


def _match(row, f):
    field, op, value = f
    if op == "=":
        return row.get(field) == value
    if op == "<":
        return row.get(field, 0) < value
    raise AssertionError(op)


def test_ensure_is_idempotent_and_ignores_cancelled():
    site = FakeSite({"Quotation": [{"name": "Q-old", "title": "x", "docstatus": 2}]})
    name, created = ee.ensure(site, "Quotation", [["title", "=", "x"]], {"title": "x", "docstatus": 1})
    assert created and name != "Q-old"
    again, created2 = ee.ensure(site, "Quotation", [["title", "=", "x"]], {"title": "x", "docstatus": 1})
    assert again == name and not created2 and site.inserts == 1


def test_run_stops_at_preflight_without_company():
    res = ee.run(FakeSite())
    assert [s["status"] for s in res["steps"]] == ["failed"]
    assert "set-up wizard" in res["steps"][0]["error"]


# ---------------------------------------------------------------- knowledge files

EVIDENCE = {"live-call", "schema", "source", "v15-trial", "not-tested"}


def _defs(path: Path) -> set:
    return {n.name for n in ast.walk(ast.parse(path.read_text())) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def test_knowledge_files_load_and_have_a_date():
    yaml = pytest.importorskip("yaml")
    files = sorted(KNOW.rglob("*.yaml"))
    assert len(files) >= 10
    for f in files:
        data = yaml.safe_load(f.read_text())
        assert str(data["seen"]) == "2026-12-04", f


def test_gaps_have_unique_ids_severity_and_evidence():
    yaml = pytest.importorskip("yaml")
    gaps = yaml.safe_load((KNOW / "gaps.yaml").read_text())["gaps"]
    ids = [g["id"] for g in gaps]
    assert len(ids) == len(set(ids))
    for g in gaps:
        assert g["severity"] in {"high", "medium", "low"}, g["id"]
        assert g["evidence"] in EVIDENCE, g["id"]
        assert g["gap"] and g["workaround"] and g["fill"], g["id"]


def test_module_files_name_real_code():
    yaml = pytest.importorskip("yaml")
    for f in sorted((KNOW / "modules").glob("*.yaml")):
        data = yaml.safe_load(f.read_text())
        assert data["module"] and data["doctypes"], f
        for ref in data["code"]:
            path, func = ref.split()
            assert func in _defs(ROOT / path), f"{f.name}: {ref}"
