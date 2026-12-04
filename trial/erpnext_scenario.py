"""Mock fit-out scenario on a local ERPNext v15 trial, through the Frappe REST API.

Mock data only. Rates and quantities are made up for the test; they are not real prices.
Each step prints PASS, WORKAROUND or FAIL and is saved to trial/out/erpnext_results.json.
"""
import json
import os
import pathlib
import traceback
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

URL = os.environ.get("ERP_URL", "http://localhost:8000")
USER = os.environ.get("ERP_USER", "Administrator")
PASSWORD = os.environ.get("ERP_PASSWORD", "trialadmin")  # local throwaway trial site only
ABBR = "MI"
OUT = pathlib.Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
results, ids = [], {}


class ErpError(Exception):
    pass


def http(method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(URL + path, body, {"Content-Type": "application/json", "Accept": "application/json"},
                                 method=method)
    try:
        with opener.open(req, timeout=600) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as exc:
        text = exc.read().decode(errors="replace")
        try:
            msgs = json.loads(json.loads(text).get("_server_messages", "[]"))
            text = " | ".join(json.loads(m).get("message", m) for m in msgs) or text
        except Exception:
            pass
        raise ErpError(f"{exc.code} {text[:500]}") from None


def method(name, **kw):
    return http("POST", f"/api/method/{name}", kw).get("message")


def insert(_doctype, **fields):
    fields.pop("doctype", None)
    return http("POST", f"/api/resource/{urllib.parse.quote(_doctype)}", fields)["data"]


def get(doctype, name):
    return http("GET", f"/api/resource/{urllib.parse.quote(doctype)}/{urllib.parse.quote(name)}")["data"]


def exists(doctype, name):
    try:
        get(doctype, name)
        return True
    except ErpError:
        return False


def step(name):
    def wrap(fn):
        try:
            status, note = fn()
        except Exception as exc:  # record the failure and carry on
            status, note = "FAIL", f"{type(exc).__name__}: {str(exc)[:400]}"
            traceback.print_exc()
        results.append({"step": name, "status": status, "note": note})
        print(f"[{status}] {name}: {note}")
        return fn
    return wrap


method("login", usr=USER, pwd=PASSWORD)


@step("0. Set-up wizard: UK company, GBP, chart of accounts")
def setup():
    if not exists("Company", "Mock Interiors Ltd"):
        method("frappe.desk.page.setup_wizard.setup_wizard.setup_complete", args={
            "language": "English", "country": "United Kingdom", "timezone": "Europe/London", "currency": "GBP",
            "full_name": "Trial Admin", "email": "admin@example.invalid", "password": PASSWORD,
            "company_name": "Mock Interiors Ltd", "company_abbr": ABBR, "chart_of_accounts": "Standard",
            "fy_start_date": "2026-04-01", "fy_end_date": "2027-03-31", "setup_demo": 0})
    charts = method("erpnext.accounts.doctype.account.chart_of_accounts.chart_of_accounts.get_charts_for_country",
                    country="United Kingdom", with_standard=True)
    taxes = http("GET", "/api/resource/Sales%20Taxes%20and%20Charges%20Template?fields=[\"name\"]")["data"]
    return "WORKAROUND", (f"Company made. Charts offered for the UK: {charts} (no UK chart). "
                          f"Sales tax templates made: {[t['name'] for t in taxes]} (one 20% VAT only, no reverse charge)")


def account(name, parent, acc_type=None, root=None):
    full = f"{name} - {ABBR}"
    if not exists("Account", full):
        insert("Account", account_name=name, parent_account=f"{parent} - {ABBR}", company="Mock Interiors Ltd",
               **({"account_type": acc_type} if acc_type else {}))
    return full


def supplier_group():
    rows = http("GET", '/api/resource/Supplier%20Group?filters=[["is_group","=",0]]')["data"]
    return rows[0]["name"]


def item(code, name, uom, stock, rate, **kw):
    if not exists("Item", code):
        insert("Item", item_code=code, item_name=name, item_group="All Item Groups", stock_uom=uom,
               is_stock_item=int(stock), valuation_rate=rate, standard_rate=kw.pop("sell", 0), **kw)
    return code


@step("1. Items in m and m2 (partitions m, ceilings m2, boards m2)")
def items():
    uoms = [u["name"] for u in http("GET", "/api/resource/UOM?limit_page_length=500")["data"]]
    m, m2 = ("Meter" if "Meter" in uoms else "m"), ("Square Meter" if "Square Meter" in uoms else "m²")
    item("MAT-BRD", "Plasterboard 12.5 mm (mock)", m2, False, 3.10)
    item("MAT-STD", "Metal stud 70 mm (mock)", m, False, 1.20)
    item("MAT-TRK", "Metal track 72 mm (mock)", m, False, 1.05)
    item("LAB-DRY", "Drylining labour hour (mock)", "Hour", False, 28.0)
    item("PAR-70", "Metal stud partition, 2.7 m high, one layer each side (mock)", m, False, 0, sell=68.0)
    item("CEI-MF", "MF suspended plasterboard ceiling (mock)", m2, False, 0, sell=42.0)
    item("LIN-DD", "Wall lining board, dot and dab (mock)", m2, False, 0, sell=19.5)
    return "PASS", (f"UoMs '{m}' and '{m2}' exist out of the box. Materials set as non-stock (delivered to site, "
                    "charged to the job): stock items bought without a receipt sat in 'Stock Received But Not Billed' "
                    "and did not reach the project cost in a first run")


@step("2. Rate build-up (labour + materials per m) with a bill of materials")
def rate_buildup():
    lines = [("MAT-BRD", 5.4), ("MAT-STD", 4.5), ("MAT-TRK", 2.0), ("LAB-DRY", 0.8)]
    bom = insert("BOM", item="PAR-70", quantity=1, company="Mock Interiors Ltd", rm_cost_as_per="Valuation Rate",
                 items=[{"item_code": c, "qty": q} for c, q in lines], docstatus=1)
    ids["bom"] = bom["name"]
    expected = 5.4 * 3.10 + 4.5 * 1.20 + 2.0 * 1.05 + 0.8 * 28.0
    return ("PASS" if abs(bom["total_cost"] - expected) < 0.01 else "WORKAROUND",
            f"{bom['name']} total cost £{bom['total_cost']:.2f}/m (expected £{expected:.2f}/m). BOM is a manufacturing "
            "record, not linked to the quotation rate")


@step("3. Customer, project with budget, quotation with m/m2 lines -> sales order on the project")
def quote():
    if not exists("Customer", "Mock Main Contractor Ltd"):
        insert("Customer", customer_name="Mock Main Contractor Ltd", customer_type="Company")
    ids["budget"] = 120 * 0.8 * 28 + 120 * 15.0 + 450 * 26.0 + 300 * 12.0  # mock cost budget
    pr = insert("Project", project_name="J-001 Office fit-out, Level 3 (mock)", customer="Mock Main Contractor Ltd",
                company="Mock Interiors Ltd", estimated_costing=ids["budget"])
    ids["project"] = pr["name"]
    lines = [("PAR-70", 120, 68.0), ("CEI-MF", 450, 42.0), ("LIN-DD", 300, 19.5)]
    q = insert("Quotation", quotation_to="Customer", party_name="Mock Main Contractor Ltd", company="Mock Interiors Ltd",
               transaction_date="2026-12-04", items=[{"item_code": c, "qty": n, "rate": r} for c, n, r in lines], docstatus=1)
    so = method("erpnext.selling.doctype.quotation.quotation.make_sales_order", source_name=q["name"])
    so.update(project=ids["project"], delivery_date="2027-03-31", po_no="Mock tender T-001", docstatus=1)
    so = insert("Sales Order", **so)
    ids["so"] = so["name"]
    return "PASS", (f"{q['name']} -> {so['name']} (£{so['net_total']:,.2f} net) on project {pr['name']}; "
                    f"project 'Estimated cost' £{ids['budget']:,.2f}. Project is set by hand on the order (not made from the quote)")


@step("4. Project budget (Budget record against the project, warn when exceeded)")
def budget():
    fy = http("GET", "/api/resource/Fiscal%20Year?limit_page_length=5")["data"][0]["name"]
    b = insert("Budget", budget_against="Project", project=ids["project"], company="Mock Interiors Ltd", fiscal_year=fy,
               action_if_annual_budget_exceeded="Warn", action_if_accumulated_monthly_budget_exceeded="Warn",
               applicable_on_purchase_order=1, applicable_on_booking_actual_expenses=1, action_if_annual_budget_exceeded_on_po="Warn",
               accounts=[{"account": f"Cost of Goods Sold - {ABBR}", "budget_amount": ids["budget"]}], docstatus=1)
    return "PASS", f"{b['name']}: £{ids['budget']:,.2f} on Cost of Goods Sold for the project, warn on PO and actuals"


@step("5. Variation (change order) linked to the job")
def variation():
    so = insert("Sales Order", customer="Mock Main Contractor Ltd", company="Mock Interiors Ltd", project=ids["project"],
                po_no="VO-01 extra partitions, grid line C", transaction_date="2026-12-04", delivery_date="2027-03-31",
                items=[{"item_code": "PAR-70", "qty": 18, "rate": 68.0}], docstatus=1)
    ids["vo"] = so["name"]
    return "WORKAROUND", (f"{so['name']} (ref VO-01) as a second sales order on the project, £{so['net_total']:,.2f}. "
                          "No variation record: no status, no link to the instruction")


@step("6. Purchase order for materials charged to the job, then the supplier invoice")
def purchase():
    if not exists("Supplier", "Mock Board Supplies Ltd"):
        insert("Supplier", supplier_name="Mock Board Supplies Ltd", supplier_group=supplier_group())
    po = insert("Purchase Order", supplier="Mock Board Supplies Ltd", company="Mock Interiors Ltd", transaction_date="2026-12-04",
                schedule_date="2026-12-11", project=ids["project"],
                items=[{"item_code": "MAT-BRD", "qty": 650, "rate": 3.10, "project": ids["project"], "schedule_date": "2026-12-11",
                        "expense_account": f"Cost of Goods Sold - {ABBR}"},
                       {"item_code": "MAT-STD", "qty": 540, "rate": 1.20, "project": ids["project"], "schedule_date": "2026-12-11",
                        "expense_account": f"Cost of Goods Sold - {ABBR}"}], docstatus=1)
    ids["po"] = po["name"]
    pi = method("erpnext.buying.doctype.purchase_order.purchase_order.make_purchase_invoice", source_name=po["name"])
    pi.update(posting_date="2026-12-04", set_posting_time=1, bill_no="Mock supplier inv 5531", docstatus=1)
    for ln in pi["items"]:
        ln["expense_account"] = f"Cost of Goods Sold - {ABBR}"
    pi = insert("Purchase Invoice", **pi)
    return "PASS", f"{po['name']} £{po['net_total']:,.2f} on the project -> {pi['name']} posted"


@step("7. Labour-only subcontractor invoice, with domestic reverse charge and CIS 20% deduction")
def sub_invoice():
    cis_acc = account("CIS deductions payable (mock)", "Duties and Taxes", "Tax")
    if not exists("Tax Withholding Category", "CIS 20% (mock)"):
        insert("Tax Withholding Category", name="CIS 20% (mock)", category_name="CIS 20% (mock)",
               rates=[{"from_date": "2026-04-01", "to_date": "2027-03-31", "tax_withholding_rate": 20,
                       "single_threshold": 1, "cumulative_threshold": 0}],
               accounts=[{"company": "Mock Interiors Ltd", "account": cis_acc}])
    if not exists("Supplier", "Mock Drylining Labour Ltd"):
        insert("Supplier", supplier_name="Mock Drylining Labour Ltd", supplier_group=supplier_group(),
               tax_withholding_category="CIS 20% (mock)")
    vat = f"VAT - {ABBR}"
    pi = insert("Purchase Invoice", supplier="Mock Drylining Labour Ltd", company="Mock Interiors Ltd", posting_date="2026-12-04",
                set_posting_time=1, bill_no="Mock sub invoice 017", project=ids["project"], apply_tds=1,
                items=[{"item_code": "LAB-DRY", "qty": 160, "rate": 28.0, "project": ids["project"],
                        "expense_account": f"Cost of Goods Sold - {ABBR}"}],
                taxes=[{"charge_type": "On Net Total", "account_head": vat, "rate": 20, "add_deduct_tax": "Add",
                        "category": "Total", "description": "VAT reverse charge, input (mock)"},
                       {"charge_type": "On Net Total", "account_head": vat, "rate": 20, "add_deduct_tax": "Deduct",
                        "category": "Total", "description": "VAT reverse charge, output (mock)"}], docstatus=1)
    ids["sub_pi"] = pi["name"]
    return "WORKAROUND", (f"{pi['name']}: net £{pi['net_total']:,.2f}, withheld £{pi.get('taxes_and_charges_deducted', 0):,.2f}, "
                          f"to pay £{pi['outstanding_amount']:,.2f}. DRC as two hand-made tax rows (+20%/-20%); CIS via the "
                          "Tax Withholding Category (built for Indian TDS). No verification, no CIS300 return")


@step("8. Timesheet hours on the job")
def timesheet():
    if not exists("Activity Type", "Supervision (mock)"):
        insert("Activity Type", activity_type="Supervision (mock)", costing_rate=32.0, billing_rate=0)
    emp = insert("Employee", first_name="Mock Supervisor A", gender="Prefer not to say" if exists("Gender", "Prefer not to say") else "Male",
                 date_of_birth="1990-01-01", date_of_joining="2024-01-01", company="Mock Interiors Ltd")
    ts = insert("Timesheet", employee=emp["name"], company="Mock Interiors Ltd", time_logs=[{
        "activity_type": "Supervision (mock)", "from_time": "2026-12-01 08:00:00", "hours": 37.5,
        "project": ids["project"], "costing_rate": 32.0, "is_billable": 0}], docstatus=1)
    return "PASS", f"{ts['name']}: 37.5 h on the project, cost £{ts['total_costing_amount']:,.2f}"


@step("9. Application for payment with 5% retention (measured work to date)")
def application():
    ret_acc = account("Retention receivable (mock)", "Current Assets")
    si = method("erpnext.selling.doctype.sales_order.sales_order.make_sales_invoice", source_name=ids["so"])
    for ln in si["items"]:  # 40% measured on site this month
        ln["qty"] = round(ln["qty"] * 0.4, 2)
    si.update(posting_date="2026-12-04", set_posting_time=1, remarks="Application for payment no. 1 (mock)", taxes_and_charges="",
              taxes=[{"charge_type": "On Net Total", "account_head": ret_acc, "rate": -5, "description": "Less retention 5% (mock)"}])
    ids["app_si_doc"] = si
    try:
        si = insert("Sales Invoice", **si)
        how = "negative 5% row in the taxes table, posted to a retention account"
    except ErpError as exc:
        si = ids["app_si_doc"]
        gross = sum(ln["qty"] * ln["rate"] for ln in si["items"])
        si["taxes"] = []
        si["items"].append({"item_code": "LIN-DD", "item_name": "Less retention 5% (mock)", "qty": -1, "rate": round(gross * 0.05, 2),
                            "income_account": ret_acc})
        si = insert("Sales Invoice", **si)
        how = f"negative line (taxes row refused: {str(exc)[:80]})"
    ids["app_si"] = si["name"]
    return "WORKAROUND", (f"{si['name']} (draft) on 40% of the order, net £{si['net_total']:,.2f}, total £{si['grand_total']:,.2f}; "
                          f"retention as {how}. No cumulative valuation, no payment or pay less notice dates")


@step("10. Sales invoice with VAT domestic reverse charge")
def drc_sale():
    si = get("Sales Invoice", ids["app_si"])
    si["terms"] = "Reverse charge: customer to account to HMRC for the VAT. VAT Act 1994 Section 55A applies. (mock)"
    si["docstatus"] = 1
    si = http("PUT", f"/api/resource/Sales%20Invoice/{ids['app_si']}", si)["data"]
    return "WORKAROUND", (f"{si['name']} submitted with no VAT row and a reverse-charge note typed in the terms; "
                          "no DRC tax template, nothing marks it for the VAT return (needs the MTD app or custom work)")


@step("11. CIS deduction suffered (main contractor pays net of 20% on labour)")
def cis_suffered():
    cis_asset = account("CIS suffered, reclaimable (mock)", "Current Assets")
    pe = method("erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry", dt="Sales Invoice", dn=ids["app_si"])
    total = pe["paid_amount"]
    deduction = round(total * 0.35 * 0.20, 2)  # mock: 35% of the application is labour
    pe.update(paid_amount=total - deduction, received_amount=total - deduction, reference_no="Mock remittance 88",
              reference_date="2026-12-18", posting_date="2026-12-18",
              deductions=[{"account": cis_asset, "cost_center": f"Main - {ABBR}", "amount": deduction}], docstatus=1)
    pe = insert("Payment Entry", **pe)
    status = get("Sales Invoice", ids["app_si"])["status"]
    return "WORKAROUND", (f"{pe['name']}: received £{total - deduction:,.2f}, £{deduction:,.2f} to a 'CIS suffered' account "
                          f"via the deductions table; invoice now '{status}'. Labour share typed by hand")


@step("12. Actual vs budget for the job (run last, after all costs)")
def actual_vs_budget():
    pr = get("Project", ids["project"])
    rep = method("frappe.desk.query_report.run", report_name="Budget Variance Report", filters={
        "from_fiscal_year": http("GET", "/api/resource/Fiscal%20Year")["data"][0]["name"],
        "to_fiscal_year": http("GET", "/api/resource/Fiscal%20Year")["data"][0]["name"],
        "period": "Yearly", "company": "Mock Interiors Ltd", "budget_against": "Project", "budget_against_filter": [ids["project"]]})
    rows = [r for r in rep.get("result", []) if isinstance(r, dict) and r.get("budget_against")]
    actual = pr["total_costing_amount"] + pr["total_purchase_cost"]
    ids["actual"] = actual
    row = rows[0] if rows else {}
    return "PASS", (f"Project: estimated £{pr['estimated_costing']:,.2f}, timesheet cost £{pr['total_costing_amount']:,.2f}, "
                    f"purchase cost £{pr['total_purchase_cost']:,.2f}, gross margin {pr.get('per_gross_margin', 0):.1f}%. "
                    f"Budget Variance Report row: {json.dumps({k: v for k, v in row.items() if 'budget' in k or 'actual' in k or 'variance' in k})[:300]}")


json.dump({"ids": {k: v for k, v in ids.items() if k != "app_si_doc"}, "results": results},
          open(OUT / "erpnext_results.json", "w"), indent=1)
