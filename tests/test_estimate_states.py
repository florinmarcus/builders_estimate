"""Estimate states and the draft Quotation of the be_estimating app (W2.36): who may move an Estimate out of Draft,
what is frozen, the next revision, and the Quotation dict and terms made from the mock job. No Frappe needed: the
pure modules (states.py, quoting.py) are imported straight from erpnext_app/."""

import ast
import datetime as dt
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "erpnext_app"))

from be_estimating import pricing, quoting, states  # noqa: E402

APP = ROOT / "erpnext_app" / "be_estimating"
EST = APP / "be_estimating" / "doctype" / "estimate"
MOCK = APP / "mock" / "mock_job.json"
LAYOUT = ("Section Break", "Column Break", "Table")


def doctype_fields(folder):
    d = json.loads((APP / "be_estimating" / "doctype" / folder / f"{folder}.json").read_text())
    return {f["fieldname"] for f in d["fields"] if f["fieldtype"] not in LAYOUT}


def test_snapshot_covers_every_field():
    assert set(states.ESTIMATE_FIELDS) == doctype_fields("estimate") - {"status"}
    assert set(states.LINE_FIELDS) == doctype_fields("estimate_line")


# ---------------------------------------------------------------- states

def mock_estimate(status="Draft", **over):
    """The mock Estimate as saved: inputs from mock_job.json, numbers from pricing.price_estimate."""
    docs = json.loads(MOCK.read_text())
    est = dict(next(d for d in docs if d["doctype"] == "Estimate"))
    items = {d["code"]: d for d in docs if d["doctype"] == "Rate Library Item"}
    bus = {d["code"]: {"unit": d["unit"], "rows": [{"item": r["rate_library_item"], "qty_per_unit": r["qty_per_unit"],
                                                    "waste_pct": r["waste_pct"]} for r in d["items"]]}
           for d in docs if d["doctype"] == "Build-up"}
    lines = [dict(ln) for ln in est.pop("lines")]
    est.update(over)
    res = pricing.price_estimate([{**ln, "ref": ln["line_ref"]} for ln in lines], bus, items, est["overheads_pct"],
                                 est["profit_pct"], est["markups_shown"])
    for ln, r in zip(lines, res["lines"]):
        ln.update({k: float(r[k]) for k in ("cost_rate", "rate", "amount")}, unit=r["unit"])
    est.update(status=status, customer="Mock Customer Ltd (mock)", lines_total=float(res["lines_total"]),
               overheads_amount=float(res["overheads"]), profit_amount=float(res["profit"]),
               grand_total=float(res["grand_total"]), materials_to_order=pricing.materials_text(res["materials"]))
    return est, lines


def snap(est, lines):
    return states.snapshot(est, lines)


def change(old_status, new_status, est_change=None, line_change=None, estimator=True, quotation="SAL-QTN-0001"):
    est, lines = mock_estimate(quotation=quotation)
    old = snap(est, lines)
    est2, lines2 = dict(est), [dict(ln) for ln in lines]
    est2.update(est_change or {})
    if line_change:
        lines2[0].update(line_change)
    return states.check_change(old_status, new_status, old, snap(est2, lines2), estimator)


def test_new_estimate_is_draft_without_quotation():
    est, lines = mock_estimate()
    assert states.check_change(None, "Draft", None, snap(est, lines), False) == []
    assert states.check_change(None, "Approved", None, snap(est, lines), True) == ["a new Estimate starts as Draft"]
    est["quotation"] = "SAL-QTN-0001"
    assert states.check_change(None, "Draft", None, snap(est, lines), True) == ["a new Estimate has no Quotation yet"]


def test_anyone_with_write_edits_a_draft():
    assert change("Draft", "Draft", {"overheads_pct": 10}, {"qty": 200}, estimator=False) == []


@pytest.mark.parametrize("old,new", sorted(states.MOVES))
def test_only_an_estimator_moves_out_of_draft(old, new):
    out = change(old, new, estimator=False)
    assert any("only the Estimator role" in p for p in out)
    assert change(old, new, estimator=True) == []


def test_issued_needs_a_quotation():
    assert change("Approved", "Issued", quotation=None) == ["make the draft Quotation before Issued"]


def test_approve_may_carry_edits_but_leaving_approved_is_status_only():
    assert change("Draft", "Approved", {"profit_pct": 9}, {"qty": 130}) == []
    out = change("Approved", "Draft", None, {"qty": 130})
    assert out == ["Approved Estimate: only the status may change, not line 1 qty"]
    assert change("Approved", "Issued", {"notes": "edited"}) == [
        "Approved Estimate: only the status may change, not notes"]


@pytest.mark.parametrize("status", states.FROZEN)
def test_frozen_states_refuse_any_change(status):
    assert change(status, status) == []  # a save with nothing changed is fine
    forged = change(status, status, {"grand_total": 1.0}, {"rate": 999.0})
    assert len(forged) == 1 and "frozen" in forged[0] and "grand_total" in forged[0] and "line 1 rate" in forged[0]
    assert "line 1 description" in change(status, status, None, {"description": "other"})[0]
    est, lines = mock_estimate(quotation="SAL-QTN-0001")
    fewer = states.check_change(status, status, snap(est, lines), snap(est, lines[1:]), True)
    assert "lines" in fewer[0]


def test_issued_never_moves():
    for new in ("Draft", "Approved"):
        out = change("Issued", new, estimator=True)
        assert out and "make a new revision" in out[0]
    assert change("Draft", "Issued") == ["cannot move an Estimate from Draft to Issued"]
    assert change("Draft", "Sent") == ["status should be one of Draft, Approved, Issued"]


def test_values_from_the_database_and_a_client_compare_the_same():
    a = states.snapshot({"revision": 0, "overheads_pct": 8, "estimate_date": dt.date(2026, 12, 10), "notes": None},
                        [{"qty": 120, "provisional_sum": 0, "rate": Decimal("32.215"), "note": "x "}])
    b = states.snapshot({"revision": "", "overheads_pct": 8.0, "estimate_date": "2026-12-10", "notes": ""},
                        [{"qty": 120.0, "provisional_sum": None, "rate": 32.215, "note": "x"}])
    assert states.changed(a, b) == []


def test_delete_and_next_revision():
    assert states.can_delete("Draft") and not states.can_delete("Approved") and not states.can_delete("Issued")
    assert states.next_revision([]) == 0
    assert states.next_revision([0]) == 1
    assert states.next_revision([0, 3, 1]) == 4  # the job's highest + 1, so a name is never taken twice


# ---------------------------------------------------------------- quotation

def test_mock_quotation_items_and_total():
    est, lines = mock_estimate("Approved", name="MOCK-J01-R0")
    res = quoting.quotation_doc(est, lines, "Mock Company (mock)")
    doc = res["doc"]
    assert doc["docstatus"] == 0 and doc["doctype"] == "Quotation" and doc["be_estimate"] == "MOCK-J01-R0"
    assert doc["currency"] == "GBP" and doc["party_name"] == est["customer"]
    refs = [r["description"].split(":")[0] for r in doc["items"]]
    assert refs == ["1.1", "2.1", "P1", "P2"]  # priced lines and the provisional sum, in the Estimate's order
    assert {r["item_code"] for r in doc["items"]} == {quoting.ITEM_CODE}
    assert [r["uom"] for r in doc["items"]] == ["Square Meter", "Square Meter", "Week", "Unit"]
    p11 = doc["items"][0]
    assert (p11["qty"], p11["rate"]) == (120.0, 32.215)  # the app's 3-decimal rate, overheads and profit in it
    total = sum(pricing.round_to(Decimal(repr(r["qty"])) * Decimal(repr(r["rate"])), 2) for r in doc["items"])
    assert total == res["total"] == Decimal("15954.78") == pricing.round_to(est["grand_total"], 2)


def test_banker_rounding_site_is_said_in_the_terms():
    """85.5 m2 x 33.790 = 2,889.045: the app (half-up) says 2,889.05; an ERPNext site on banker's rounding says
    2,889.04 (seen on ERPNext v16.63.0, 10 Dec 2026). The Quotation keeps the app's rates and says so."""
    assert quoting.row_amount(85.5, 33.79, "half-up") == Decimal("2889.05")
    assert quoting.row_amount(85.5, 33.79, "half-even") == Decimal("2889.04")
    with pytest.raises(ValueError):
        quoting.row_amount(1, 1, "nearest")
    est, lines = mock_estimate("Approved", name="MOCK-J01-R0")
    up = quoting.quotation_doc(est, lines, "C", "half-up")
    even = quoting.quotation_doc(est, lines, "C", "half-even")
    assert up["erpnext_total"] == up["total"] == Decimal("15954.78") and "Rounding:" not in up["doc"]["terms"]
    assert even["erpnext_total"] == Decimal("15954.77") and even["total"] == Decimal("15954.78")
    assert "items add to £15,954.77; the estimate&#x27;s total is £15,954.78" in even["doc"]["terms"]
    assert even["doc"]["items"] == up["doc"]["items"]  # same rates and quantities either way
    assert up["doc"]["disable_rounded_total"] == 1  # no rounding to the pound


def test_mock_quotation_terms():
    est, lines = mock_estimate("Approved", name="MOCK-J01-R0")
    terms = quoting.quotation_doc(est, lines, "Mock Company (mock)")["doc"]["terms"]
    heads = [h.split("</h4>")[0] for h in terms.split("<h4>")[1:]]
    assert heads == ["Walls", "Ceilings", "Complementary works", "Prelims", "Provisional sums"]
    assert "Priced in this section: £3,865.80" in terms
    for text in ("Not priced: 1.2 (rate only, £32.215 per m2): Extra over for partitions above 3.0 m (mock)",
                 "Not priced: 2.2 (TBC): Access hatches in ceilings (mock) - size not shown: ask the main contractor",
                 "Not priced: 3.1 (excluded): Fire stopping to service penetrations (mock) - by others",
                 "Not priced: 3.2 (included): Making good to existing walls (mock)",
                 "Provisional sum: P2: Provisional sum: out-of-hours working (mock) £1,500.00, in the total",
                 "Draft from estimate MOCK-J01-R0 for an estimator to check. Not sent.",
                 "Overheads and profit are in the rates."):
        assert text in terms, text
    assert terms.count("Not priced: ") == 4


def test_markups_apart_become_two_items():
    est, lines = mock_estimate("Approved", name="MOCK-J01-R0", markups_shown="apart")
    res = quoting.quotation_doc(est, lines, "Mock Company (mock)")
    extra = [r for r in res["doc"]["items"] if r["description"].startswith(("Overheads", "Profit"))]
    assert [r["description"] for r in extra] == ["Overheads (8%)", "Profit (6%)"]
    assert [r["rate"] for r in extra] == [est["overheads_amount"], est["profit_amount"]]
    total = sum(pricing.round_to(Decimal(repr(r["qty"])) * Decimal(repr(r["rate"])), 2) for r in res["doc"]["items"])
    assert total == res["total"] == pricing.round_to(est["grand_total"], 2)
    assert "shown as their own lines" in res["doc"]["terms"]


def test_quotation_refusals():
    est, lines = mock_estimate("Draft", name="X")
    with pytest.raises(quoting.QuotingError, match="only an Approved Estimate"):
        quoting.quotation_doc(est, lines, "C")
    est, lines = mock_estimate("Approved", name="X", customer=None)
    est["customer"] = None
    with pytest.raises(quoting.QuotingError, match="customer"):
        quoting.quotation_doc(est, lines, "C")
    est, lines = mock_estimate("Approved", name="X")
    lines[0]["amount"] = 99999.0  # a stored number that does not hold together
    with pytest.raises(quoting.QuotingError) as e:
        quoting.quotation_doc(est, lines, "C")
    assert any("1.1: stored amount" in p for p in e.value.problems)
    assert any("lines total" in p for p in e.value.problems)


def test_html_in_lines_is_escaped():
    est, lines = mock_estimate("Approved", name="X")
    lines[1]["description"] = "<script>x</script> (mock)"
    doc = quoting.quotation_doc(est, lines, "C")["doc"]
    assert "<script>" not in doc["terms"] and "&lt;script&gt;" in doc["terms"]


def test_units_map_to_erpnext_uoms():
    from builders_estimate.engine import UNITS
    assert set(quoting.UOM) == set(UNITS)
    assert quoting.STOCK_UOM not in quoting.UOM.values()  # its own unit, made to allow fractions


# ---------------------------------------------------------------- shape: no frappe in the rules, thin glue

def test_pure_modules_have_no_frappe_and_never_send():
    for name in ("states.py", "quoting.py"):
        tree = ast.parse((APP / name).read_text())
        mods = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not any(m and m.split(".")[0] == "frappe" for m in mods), name
    for path in (EST / "estimate.py", APP / "quoting.py", APP / "install.py", EST / "estimate.js"):
        text = path.read_text()
        for word in ("submit(", "sendmail", "send_email", "make_email", "comm"):
            assert word not in text.replace("commit", ""), (path.name, word)


def test_controller_methods_and_hooks():
    tree = ast.parse((EST / "estimate.py").read_text())
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name in ("make_quotation", "new_revision"):
        decos = [ast.unparse(d) for d in funcs[name].decorator_list]
        assert decos == ["frappe.whitelist()"], name
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    assert {"validate", "on_trash", "recompute"} <= {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}
    js = (EST / "estimate.js").read_text()
    assert "make_quotation" in js and "new_revision" in js and 'has_role("Estimator")' in js
    hooks = {t.id: ast.literal_eval(n.value) for n in ast.parse((APP / "hooks.py").read_text()).body
             if isinstance(n, ast.Assign) for t in n.targets}
    assert hooks["after_install"] == "be_estimating.install.after_install"
    assert hooks["after_migrate"] == "be_estimating.install.ensure_setup"  # a later site choice is kept
    assert hooks["setup_wizard_complete"] == "be_estimating.install.after_setup_wizard"  # the wizard sets banker's
    install = ast.parse((APP / "install.py").read_text())
    funcs = {n.name: n for n in install.body if isinstance(n, ast.FunctionDef)}
    assert {"ensure_setup", "after_install", "after_setup_wizard", "set_half_up_rounding",
            "allow_assistant_mcp"} <= set(funcs)
    calls = {f: [ast.unparse(c.func) for c in ast.walk(funcs[f]) if isinstance(c, ast.Call)] for f in funcs}
    assert calls["after_install"] == ["ensure_setup", "set_half_up_rounding", "allow_assistant_mcp",
                                      "frappe.db.commit"]
    assert calls["after_setup_wizard"] == ["set_half_up_rounding"]  # no commit inside a wizard stage
    assert "frappe.db.commit" not in calls["set_half_up_rounding"]
    # W2.40, seen live on v16.65.0: the doctype sync makes the role with desk access first, so it is set, not only
    # created; and a System Settings save fails before the wizard, so the MCP row goes in directly
    assert "frappe.db.set_value" in calls["ensure_setup"]
    assert not {"settings.save", "frappe.get_single"} & set(calls["allow_assistant_mcp"])
    assert "db_insert" in " ".join(calls["allow_assistant_mcp"])
    consts = {t.id: n.value.value for n in install.body if isinstance(n, ast.Assign) for t in n.targets
              if isinstance(n.value, ast.Constant)}
    assert consts["ROUNDING_METHOD"] == "Commercial Rounding"  # quoting.row_amount's "half-up"


def test_estimator_role_has_estimate_permissions():
    d = json.loads((EST / "estimate.json").read_text())
    perm = next(p for p in d["permissions"] if p["role"] == states.ROLE)
    assert perm["read"] == perm["write"] == perm["create"] == 1
    assert perm["email"] == 0
    f = {x["fieldname"]: x for x in d["fields"]}
    for name in ("quotation", "revised_from"):
        assert f[name]["read_only"] == 1 and f[name]["no_copy"] == 1


# ---------------------------------------------------------------- the assistant role (W2.40, ADR 0026)

def assistant(old_status="Draft", new_status="Draft", est_change=None, line_change=None, add_line=None, new=False):
    """check_assistant on the mock Estimate (rows named r1, r2, ...) with one change."""
    est, lines = mock_estimate(quotation=None)
    lines = [{**ln, "name": f"r{n}"} for n, ln in enumerate(lines, 1)]
    est2, lines2 = {**est, **(est_change or {})}, [dict(ln) for ln in lines]
    if line_change:
        lines2[0].update(line_change)
    if add_line:
        lines2.append(add_line)
    if new:
        return states.check_assistant(None, new_status, None, est2, None, lines2)
    return states.check_assistant(old_status, new_status, est, est2, lines, lines2)


def test_rights_assistant_narrows_and_administrator_is_estimator():
    assert states.rights(["Estimator", "All"], "e@example.com") == (True, False)
    assert states.rights([states.ASSISTANT, "All"], "c@example.com") == (False, True)
    assert states.rights(["Estimator", states.ASSISTANT], "c@example.com") == (False, True)  # both: the narrow one
    assert states.rights(["Sales User"], "s@example.com") == (False, False)
    assert states.rights(["Estimator", states.ASSISTANT], "Administrator") == (True, False)  # holds every role


def test_assistant_writes_draft_lines():
    assert assistant(line_change={"qty": 99, "build_up": "EST-CEIMF", "description": "x", "section": "S",
                                  "line_status": "TBC", "source_ref": "p3", "unit": "m2", "provisional_sum": 0}) == []
    assert assistant(add_line={"name": "new1", "description": "new", "line_status": "TBC", "qty": 1}) == []
    assert assistant(line_change={"rate": 1, "amount": 1, "cost_rate": 1}) == []  # overwritten by pricing anyway
    assert assistant(est_change={"grand_total": 1, "lines_total": 1, "currency": "USD"}) == []  # set by the server


@pytest.mark.parametrize("field,value", [("overheads_pct", 99), ("profit_pct", 0), ("markups_shown", "apart"),
                                         ("customer", "Other (mock)"), ("job_title", "x"), ("revision", 7),
                                         ("quotation", "SAL-QTN-1"), ("notes", "x")])
def test_assistant_cannot_change_the_header(field, value):
    out = assistant(est_change={field: value})
    assert out and field in out[0] and states.ASSISTANT in out[0]


@pytest.mark.parametrize("status", ["Approved", "Issued"])
def test_assistant_cannot_approve_or_touch_a_frozen_estimate(status):
    assert any("cannot set status" in p for p in assistant(new_status=status))
    assert "Draft Estimates only" in assistant(old_status=status, new_status=status)[0]
    assert "Draft Estimates only" in assistant(old_status=status)[0]


def test_assistant_never_sets_a_provisional_sum_amount():
    assert "provisional_amount" in assistant(line_change={"provisional_amount": 5})[0]
    assert "line 9 provisional_amount" in assistant(add_line={"name": "n", "provisional_amount": 5})[0]
    est, lines = mock_estimate(quotation=None)
    ps = next(n for n, ln in enumerate(lines) if ln.get("provisional_sum"))
    old = [{**ln, "name": f"r{n}"} for n, ln in enumerate(lines)]
    moved = [old[ps]] + [ln for n, ln in enumerate(old) if n != ps]  # rows matched by name, not by place
    assert states.check_assistant("Draft", "Draft", est, est, old, moved) == []


def test_assistant_new_estimate_only_its_own_header_fields():
    est = {"job_ref": "J-1", "job_title": "T", "revision": 0, "status": "Draft", "estimate_date": "2026-12-10",
           "currency": "GBP", "markups_shown": "in rates", "lines": []}
    assert states.check_assistant(None, "Draft", None, est, None, []) == []
    assert "overheads_pct" in states.check_assistant(None, "Draft", None, {**est, "overheads_pct": 10}, None, [])[0]
    assert "markups_shown" in states.check_assistant(None, "Draft", None, {**est, "markups_shown": "apart"},
                                                     None, [])[0]
    assert any("cannot set status" in p for p in states.check_assistant(None, "Approved", None, est, None, []))


def test_assistant_field_lists_match_the_doctypes_and_the_client():
    assert set(states.HEADER_INPUTS) | set(states.COMPUTED) == set(states.ESTIMATE_FIELDS)
    assert set(states.ASSISTANT_NEW_FIELDS) <= set(states.HEADER_INPUTS)
    assert set(states.ASSISTANT_LINE_FIELDS) == set(states.LINE_FIELDS) - {"provisional_amount", "cost_rate", "rate",
                                                                           "amount"}
    from builders_estimate import app_client
    assert set(app_client.LINE_FIELDS) <= set(states.ASSISTANT_LINE_FIELDS)  # the client sends less, never more
    assert set(app_client.new_estimate("J", "T")) - {"status", "lines"} <= set(states.ASSISTANT_NEW_FIELDS)


def doctype_perms(folder):
    d = json.loads((APP / "be_estimating" / "doctype" / folder / f"{folder}.json").read_text())
    return {p["role"]: p for p in d["permissions"]}


def test_role_permissions():
    est = doctype_perms("estimate")[states.ASSISTANT]
    assert est["read"] == est["write"] == est["create"] == 1
    assert not any(est[k] for k in ("delete", "share", "email", "export", "print", "report"))
    assert not est.get("submit") and not est.get("amend") and not est.get("cancel")
    for folder in ("build_up", "rate_library_item"):
        perms = doctype_perms(folder)
        a = perms[states.ASSISTANT]
        assert a["read"] == 1 and not any(a[k] for k in ("write", "create", "delete", "share", "email", "export"))
        e = perms[states.ROLE]  # P96: an estimator lists Build-ups and rates without Sales User
        assert e["read"] == 1 and not any(e[k] for k in ("write", "create", "delete"))
    for folder in ("build_up_item", "estimate_line"):  # child tables: read with their parent
        assert json.loads((APP / "be_estimating" / "doctype" / folder / f"{folder}.json").read_text())["istable"] == 1
    for folder in ("rate_library_item", "build_up", "build_up_item", "estimate", "estimate_line"):
        roles = set(doctype_perms(folder)) if folder not in ("build_up_item", "estimate_line") else set()
        assert roles <= {"System Manager", "Sales Manager", "Sales User", states.ROLE, states.ASSISTANT}


def test_whitelisted_methods_check_the_estimator_first():
    tree = ast.parse((EST / "estimate.py").read_text())
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    for name in ("make_quotation", "new_revision"):
        first = funcs[name].body[1] if isinstance(funcs[name].body[0].value, ast.Constant) else funcs[name].body[0]
        assert ast.unparse(first).startswith("require_estimator("), name
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
    body = {n.name: ast.unparse(n) for n in cls.body if isinstance(n, ast.FunctionDef)}
    assert "check_assistant(" in body["validate"] and "user_rights()" in body["on_trash"]
    install = (APP / "install.py").read_text()
    assert '(ASSISTANT, 0)' in install  # no desk access: not a System User, so no MCP method tools
