"""Build the sample fit-out estimate on the ERPNext v16 AWS trial site, then the won-bid path (W1.8).

  python3 trial/erpnext_estimate.py          # build or find every record; result in trial/out/erpnext_estimate.json
  python3 trial/erpnext_estimate.py --plan   # print the estimate from estimate_model.py; no network

Mock data and made-up rates only (trial/estimate_model.py). Logs in as the learning agent; its password is read
from Parameter Store and never printed. Re-runnable: each step finds its record first (by a fixed name, title or
reference) and only creates what is missing. Nothing is emailed: RFQ suppliers have send_email = 0, and the
Quotation and Purchase Order are drafts for an estimator or buyer to check (rule 5).

Order: preflight -> units -> item group, tax category -> accounts and VAT -> items -> BOM rate build-ups
-> customer, suppliers -> buying prices -> quotation -> project, tasks and sales order -> budget per cost head -> RFQ, supplier quotation, purchase order.
"""
from __future__ import annotations

import json
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

import estimate_model as em

USER = "learning.agent@example.com"
USERS_PARAM = "/builders-lab/erpnext-trial/users"
COMPANY = "Mock Interiors Ltd"
OUT = pathlib.Path(__file__).parent / "out"
NR_PART = "nr_part"

# Our unit names -> UOM record names to try on the site, in order. The first that exists is used.
UOM_CANDIDATES = {
    em.M: ["Meter", "Metre", "m"], em.M2: ["Square Meter", "Square Metre", "m2", "m²"],
    em.NR: ["Nos", "Unit", "nr"], em.HOUR: ["Hour", "Hr", "hour"], "litre": ["Litre", "Liter", "litre"],
    # Counted resources used in fractions per unit of work (0.12 bags per m2). Nos, Unit, Set and Box are
    # whole-number UOMs in v16 and a BOM line refuses 1.26 Nos, so these get their own fractional UOM.
    NR_PART: ["Nr (part)"],
}
DRC_TEMPLATE = "UK VAT domestic reverse charge (mock)"
DRC_CATEGORY = "Domestic Reverse Charge (mock)"
DRC_NOTE = ("Domestic reverse charge: customer to account to HMRC for the VAT (VAT Act 1994, s55A). "
            "Mock trial record; draft for an estimator to check, not sent.")
ITEM_GROUP = "Fit-out (mock)"
COST_GROUP = "Job costs (mock)"


class NotReady(Exception):
    """The site is missing something this script does not make (company, fiscal year, chart)."""


class Site:
    """REST session as the learning agent. Thin wrapper over /api/resource and /api/method."""

    def __init__(self, url: str, user: str, password: str):
        self.url = url
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        self.call("POST", "/api/method/login", {"usr": user, "pwd": password})

    def call(self, method: str, path: str, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(self.url + path, body, {"Content-Type": "application/json",
                                                             "Accept": "application/json"}, method=method)
        try:
            with self.op.open(req, timeout=300) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path.split('?')[0]}: {e.code} {_server_message(e.read())}") from None

    def find(self, doctype: str, filters: list, fields=("name",)):
        q = urllib.parse.urlencode({"filters": json.dumps(filters), "fields": json.dumps(list(fields)),
                                    "limit_page_length": 100, "order_by": "creation asc"})
        return self.call("GET", f"/api/resource/{urllib.parse.quote(doctype)}?{q}")["data"]

    def first(self, doctype: str, filters: list):
        rows = self.find(doctype, filters)
        return rows[0]["name"] if rows else None

    def get(self, doctype: str, name: str) -> dict:
        return self.call("GET", f"/api/resource/{urllib.parse.quote(doctype)}/{urllib.parse.quote(name)}")["data"]

    def insert(self, doctype: str, doc: dict) -> dict:
        doc = {k: v for k, v in doc.items() if k != "doctype"}
        return self.call("POST", f"/api/resource/{urllib.parse.quote(doctype)}", doc)["data"]

    def update(self, doctype: str, name: str, doc: dict) -> dict:
        return self.call("PUT", f"/api/resource/{urllib.parse.quote(doctype)}/{urllib.parse.quote(name)}", doc)["data"]

    def method(self, name: str, **kw):
        return self.call("POST", f"/api/method/{name}", kw).get("message")


def _server_message(raw: bytes) -> str:
    text = raw.decode(errors="replace")
    try:
        msgs = json.loads(json.loads(text).get("_server_messages", "[]"))
        return " | ".join(json.loads(m).get("message", m) for m in msgs)[:400] or text[:400]
    except (ValueError, AttributeError):
        return text[:400]


def ensure(site, doctype: str, filters: list, doc: dict) -> tuple:
    """Find a record by filters (cancelled ones ignored); create it from doc if none. Returns (name, created)."""
    flt = list(filters)
    if _submittable(doctype):
        flt.append(["docstatus", "<", 2])
    name = site.first(doctype, flt)
    if name:
        return name, False
    return site.insert(doctype, doc)["name"], True


SUBMITTABLE = {"BOM", "Quotation", "Sales Order", "Budget", "Request for Quotation", "Supplier Quotation",
               "Purchase Order"}


def _submittable(doctype: str) -> bool:
    return doctype in SUBMITTABLE


# ---------------------------------------------------------------- steps

def preflight(site) -> dict:
    """Company, abbreviation, fiscal year and a VAT account must exist (made by the set-up wizard)."""
    rows = site.find("Company", [["name", "=", COMPANY]], ("name", "abbr", "default_currency"))
    if not rows:
        raise NotReady(f"company '{COMPANY}' not found: the set-up wizard has not completed "
                       "(run trial/erpnext_users.py as Administrator)")
    fy = site.find("Fiscal Year", [["year_start_date", "<=", "2026-12-04"], ["year_end_date", ">=", "2026-12-04"]])
    if not fy:
        raise NotReady("no fiscal year covering 4 Dec 2026")
    vat = site.find("Account", [["company", "=", COMPANY], ["account_type", "=", "Tax"], ["is_group", "=", 0],
                                ["account_name", "like", "VAT%"]])
    if not vat:
        raise NotReady("no VAT account in the chart")
    return {"company": COMPANY, "abbr": rows[0]["abbr"], "currency": rows[0]["default_currency"],
            "fiscal_year": fy[0]["name"], "vat_account": vat[0]["name"]}


def resolve_uoms(site) -> dict:
    """Map m, m2, nr, hour, litre to the site's UOM records; make a UOM only if none of the candidates exists."""
    found = {}
    for unit, names in UOM_CANDIDATES.items():
        hit = next((n for n in names if site.first("UOM", [["name", "=", n]])), None)
        if not hit:
            hit = site.insert("UOM", {"uom_name": names[-1], "must_be_whole_number": int(unit == em.NR)})["name"]
        found[unit] = hit
    return found


def res_uom(uoms: dict, resource_code: str) -> str:
    """Site UOM for a resource: counted resources use the fractional UOM so build-ups can hold 0.12 of a bag."""
    unit = em.RESOURCES[resource_code].uom
    return uoms[NR_PART] if unit == em.NR else uoms[unit]


def masters(site) -> dict:
    """Item group and the DRC tax category. Needs Item Manager and System or Accounts Manager."""
    ensure(site, "Item Group", [["name", "=", ITEM_GROUP]],
           {"item_group_name": ITEM_GROUP, "parent_item_group": "All Item Groups", "is_group": 0})
    ensure(site, "Tax Category", [["name", "=", DRC_CATEGORY]], {"title": DRC_CATEGORY})
    return {"item_group": ITEM_GROUP, "tax_category": DRC_CATEGORY}


def parties(site) -> dict:
    """Customer and suppliers. v16 gives create on these only to Sales User or Sales Master Manager (Customer)
    and Purchase Master Manager (Supplier)."""
    ensure(site, "Customer", [["name", "=", em.CUSTOMER]],
           {"customer_name": em.CUSTOMER, "customer_type": "Company", "tax_category": DRC_CATEGORY})
    group = site.first("Supplier Group", [["is_group", "=", 0]])
    for s in em.SUPPLIERS:
        ensure(site, "Supplier", [["name", "=", s]],
               {"supplier_name": s, "supplier_type": "Company", "supplier_group": group})
    return {"customer": em.CUSTOMER, "suppliers": list(em.SUPPLIERS)}


def accounts(site, pre: dict) -> dict:
    """Cost-head expense accounts, a job cost centre, the DRC sales tax template and a tax rule that picks it."""
    abbr, out = pre["abbr"], {"cost_heads": {}}
    parent = site.first("Account", [["company", "=", COMPANY], ["account_name", "=", "Direct Expenses"],
                                    ["is_group", "=", 1]])
    if not parent:
        raise NotReady("no 'Direct Expenses' group in the chart")
    group, _ = ensure(site, "Account", [["name", "=", f"{COST_GROUP} - {abbr}"]],
                      {"account_name": COST_GROUP, "parent_account": parent, "is_group": 1, "company": COMPANY})
    for head in em.estimate()["budget_by_cost_head"]:
        out["cost_heads"][head], _ = ensure(site, "Account", [["name", "=", f"{head} - {abbr}"]],
                                            {"account_name": head, "parent_account": group, "company": COMPANY})
    root = site.first("Cost Center", [["company", "=", COMPANY], ["is_group", "=", 1],
                                      ["parent_cost_center", "in", ["", None]]]) or f"{COMPANY} - {abbr}"
    out["cost_center"], _ = ensure(site, "Cost Center", [["name", "=", f"{em.JOB} - {abbr}"]],
                                   {"cost_center_name": em.JOB, "parent_cost_center": root, "company": COMPANY})
    out["drc_template"], _ = ensure(
        site, "Sales Taxes and Charges Template", [["title", "=", DRC_TEMPLATE], ["company", "=", COMPANY]],
        {"title": DRC_TEMPLATE, "company": COMPANY, "tax_category": DRC_CATEGORY, "taxes": [
            {"charge_type": "On Net Total", "account_head": pre["vat_account"], "rate": 0,
             "description": "VAT 0%: domestic reverse charge, customer accounts for 20% (mock)"}]})
    out["standard_templates"] = [t["name"] for t in site.find(
        "Sales Taxes and Charges Template", [["company", "=", COMPANY], ["title", "!=", DRC_TEMPLATE]])]
    out["tax_rule"], _ = ensure(site, "Tax Rule", [["tax_category", "=", DRC_CATEGORY], ["company", "=", COMPANY]],
                                {"tax_type": "Sales", "tax_category": DRC_CATEGORY, "company": COMPANY,
                                 "sales_tax_template": out["drc_template"], "priority": 1})
    return out


def items(site, uoms: dict) -> dict:
    """Resources (materials, labour) as non-stock purchase items, with valuation_rate = the mock price so the BOM
    can cost them; measured items and prelims as non-stock sales items. Non-stock: materials go straight to
    site and to the job, as in the v15 trial."""
    made = []
    for r in em.RESOURCES.values():
        want = res_uom(uoms, r.code)
        _, new = ensure(site, "Item", [["name", "=", r.code]], {
            "item_code": r.code, "item_name": r.name, "item_group": ITEM_GROUP, "stock_uom": want,
            "is_stock_item": 0, "is_purchase_item": 1, "is_sales_item": 0, "include_item_in_manufacturing": 1,
            "valuation_rate": r.price})
        made += [r.code] if new else []
        if not new:  # bring an older record in line (allowed while the item has no transactions)
            row = site.find("Item", [["name", "=", r.code]], ("name", "stock_uom", "valuation_rate"))[0]
            if row["stock_uom"] != want or abs((row["valuation_rate"] or 0) - r.price) > 0.001:
                site.update("Item", r.code, {"stock_uom": want, "valuation_rate": r.price})
    sale_items = [(i.code, i.name, i.uom) for i in em.ITEMS] + [("EST-PRELIMS", "Preliminaries (mock)", em.NR)]
    for code, name, uom in sale_items:
        _, new = ensure(site, "Item", [["name", "=", code]], {
            "item_code": code, "item_name": name, "item_group": ITEM_GROUP, "stock_uom": uoms[uom],
            "is_stock_item": 0, "is_purchase_item": 0, "is_sales_item": 1})
        made += [code] if new else []
    return {"items_created": made}


def prices(site, uoms: dict) -> dict:
    """The rate library: one Item Price per resource in Standard Buying, dated. Buying documents pick it up.
    v16 gives create only to Sales or Purchase Master Manager."""
    made = []
    for r in em.RESOURCES.values():
        price = site.find("Item Price", [["item_code", "=", r.code], ["price_list", "=", "Standard Buying"]],
                          ("name", "price_list_rate"))
        if not price:
            site.insert("Item Price", {"item_code": r.code, "price_list": "Standard Buying", "uom": res_uom(uoms, r.code),
                                       "price_list_rate": r.price, "valid_from": "2026-12-01",
                                       "note": "Mock rate, made up for the trial"})
            made.append(r.code)
        elif abs(price[0]["price_list_rate"] - r.price) > 0.001:
            site.update("Item Price", price[0]["name"], {"price_list_rate": r.price})
            made.append(r.code)
    return {"prices_set": made}


def bom_payload(item: em.MeasuredItem, uoms: dict) -> dict:
    """A BOM as a rate build-up for one unit. Waste is folded into each line's qty (BOM Item has no waste field)."""
    up = em.build_up(item)
    return {"item": item.code, "company": COMPANY, "quantity": 1, "uom": uoms[item.uom], "currency": "GBP",
            "conversion_rate": 1, "is_active": 1, "is_default": 1, "with_operations": 0,
            "rm_cost_as_per": "Valuation Rate",
            "items": [{"item_code": ln["resource"], "qty": ln["gross_qty_per_unit"], "uom": res_uom(uoms, ln["resource"]),
                       "rate": ln["price"]} for ln in up["lines"]],
            "docstatus": 1}


def boms(site, uoms: dict) -> dict:
    out = {}
    for item in em.ITEMS:
        name, created = ensure(site, "BOM", [["item", "=", item.code], ["is_active", "=", 1], ["docstatus", "=", 1]],
                               bom_payload(item, uoms))
        bom = site.get("BOM", name)
        want = em.build_up(item)["cost_rate"]
        out[item.code] = {"bom": name, "created": created, "erpnext_cost": bom.get("total_cost"),
                          "model_cost": round(want, 2), "match": abs((bom.get("total_cost") or 0) - want) < 0.01}
    return out


def quotation_payload(acc: dict, uoms: dict) -> dict:
    est = em.estimate()
    return {"quotation_to": "Customer", "party_name": em.CUSTOMER, "company": COMPANY, "order_type": "Sales",
            "title": f"{em.JOB} estimate", "transaction_date": "2026-12-04", "valid_till": "2027-01-31",
            "currency": "GBP", "selling_price_list": "Standard Selling", "tax_category": DRC_CATEGORY,
            "taxes_and_charges": acc["drc_template"], "terms": DRC_NOTE,
            "items": [{"item_code": ln["item"], "qty": ln["qty"], "uom": uoms[ln["uom"]], "rate": ln["rate"]}
                      for ln in est["quote_lines"]],
            "taxes": [{"charge_type": "On Net Total", "account_head": acc["vat_account"], "rate": 0,
                       "description": "VAT 0%: domestic reverse charge, customer accounts for 20% (mock)"}]}


def quotation(site, acc: dict, uoms: dict) -> dict:
    """Submitted so it can become a sales order; submitting sends nothing."""
    name, created = ensure(site, "Quotation", [["title", "=", f"{em.JOB} estimate"], ["party_name", "=", em.CUSTOMER]],
                           {**quotation_payload(acc, uoms), "docstatus": 1})
    q = site.get("Quotation", name)
    want = em.estimate()["net_total"]
    return {"quotation": name, "created": created, "net_total": q["net_total"], "grand_total": q["grand_total"],
            "model_net_total": want, "match": abs(q["net_total"] - want) < 0.01, "status": q["status"]}


def won_bid(site, quote: str, acc: dict) -> dict:
    """Project first (so the order carries it), then Sales Order from the quotation, then one Task per line."""
    est = em.estimate()
    project, p_new = ensure(site, "Project", [["project_name", "=", em.JOB_TITLE]], {
        "project_name": em.JOB_TITLE, "company": COMPANY, "customer": em.CUSTOMER, "status": "Open",
        "expected_start_date": "2027-01-11", "expected_end_date": "2027-03-26", "cost_center": acc["cost_center"],
        "estimated_costing": est["cost"]["total"], "notes": "Mock job for the W1.8 trial"})
    so = site.first("Sales Order", [["po_no", "=", em.JOB], ["customer", "=", em.CUSTOMER], ["docstatus", "<", 2]])
    so_new = not so
    if so_new:
        doc = site.method("erpnext.selling.doctype.quotation.quotation.make_sales_order", source_name=quote)
        doc.update(project=project, cost_center=acc["cost_center"], delivery_date="2027-03-26", po_no=em.JOB,
                   po_date="2026-12-18", docstatus=1)
        for ln in doc["items"]:
            ln["delivery_date"] = "2027-03-26"
        so = site.insert("Sales Order", doc)["name"]
    site.update("Project", project, {"sales_order": so})
    tasks = []
    for ln in est["quote_lines"]:
        t, _ = ensure(site, "Task", [["project", "=", project], ["subject", "=", ln["item"]]],
                      {"subject": ln["item"], "project": project, "status": "Open", "company": COMPANY,
                       "exp_start_date": "2027-01-11", "exp_end_date": "2027-03-26"})
        tasks.append(t)
    return {"project": project, "project_created": p_new, "sales_order": so, "sales_order_created": so_new,
            "tasks": tasks}


def budgets(site, project: str, acc: dict) -> dict:
    """One Budget per cost head, through the v16 project costing API. Warn from purchase order onwards."""
    api = "erpnext.projects.doctype.project.costing.project_budgets"
    have = {b["account"]: b["name"] for b in site.call(
        "GET", f"/api/method/{api}.get_project_budgets?project={urllib.parse.quote(project)}")["message"]["budgets"]
        if b["status"] != "Cancelled"}
    out = {}
    for head, amount in em.estimate()["budget_by_cost_head"].items():
        account = acc["cost_heads"][head]
        out[head] = have.get(account) or site.method(
            f"{api}.create_project_budget", project=project, account=account, amount=amount, action="Warn",
            check_from="Purchase Order", split="Yearly")
    return out


def buying(site, project: str, uoms: dict) -> dict:
    """RFQ for the job's materials (rounded to packs) to two mock suppliers, no emails; one supplier quotation;
    a draft purchase order on the project for the buyer to check."""
    orders = [o for o in em.material_orders() if o["resource"] != "MAT-SUNDRY"]
    subject = f"{em.JOB} drylining and finishes materials"
    rfq, rfq_new = ensure(site, "Request for Quotation", [["subject", "=", subject]], {
        "company": COMPANY, "transaction_date": "2026-12-04", "schedule_date": "2027-01-08", "subject": subject,
        "status": "Draft",  # v16: required and not defaulted on insert by REST
        "message_for_supplier": "Please quote for the attached quantities (mock trial).",
        "suppliers": [{"supplier": s, "send_email": 0} for s in em.SUPPLIERS],
        "items": [{"item_code": o["resource"], "qty": o["order_qty"], "uom": res_uom(uoms, o["resource"]),
                   "stock_uom": res_uom(uoms, o["resource"]), "conversion_factor": 1,
                   "schedule_date": "2027-01-08", "project_name": project} for o in orders],
        "docstatus": 1})
    ref = f"{em.JOB}-SQ1"
    sq = site.first("Supplier Quotation", [["quotation_number", "=", ref], ["docstatus", "<", 2]])
    if not sq:
        doc = site.method("erpnext.buying.doctype.request_for_quotation.request_for_quotation."
                          "make_supplier_quotation_from_rfq", source_name=rfq, for_supplier=em.SUPPLIERS[0])
        for ln in doc["items"]:
            ln["rate"] = round(em.RESOURCES[ln["item_code"]].price * 0.97, 2)  # mock 3% off list
            ln["project"] = project
        doc.update(quotation_number=ref, valid_till="2027-01-31", project=project, docstatus=1)
        sq = site.insert("Supplier Quotation", doc)["name"]
    po = site.first("Purchase Order", [["ref_sq", "=", sq], ["docstatus", "<", 2]])
    if not po:
        doc = site.method("erpnext.buying.doctype.supplier_quotation.supplier_quotation.make_purchase_order",
                          source_name=sq)
        doc.update(project=project, schedule_date="2027-01-08", transaction_date="2026-12-04")
        for ln in doc["items"]:
            ln.update(project=project, schedule_date="2027-01-08")
        po = site.insert("Purchase Order", doc)["name"]  # draft: buyer checks and submits
    return {"rfq": rfq, "rfq_created": rfq_new, "supplier_quotation": sq, "purchase_order_draft": po}


# ---------------------------------------------------------------- run

def run(site) -> dict:
    """All steps in order; stops at the first failure and records it."""
    res = {"job": em.JOB, "steps": []}

    def step(name, fn, *a):
        try:
            val = fn(*a)
            res["steps"].append({"step": name, "status": "ok", "result": val})
            return val
        except Exception as e:  # record and stop: later steps depend on earlier ones
            res["steps"].append({"step": name, "status": "failed", "error": f"{type(e).__name__}: {e}"[:600]})
            raise StopRun from None

    try:
        pre = step("preflight", preflight, site)
        uoms = step("units", resolve_uoms, site)
        step("item group and tax category", masters, site)
        acc = step("accounts and VAT", accounts, site, pre)
        acc = {**acc, "vat_account": pre["vat_account"]}
        step("items", items, site, uoms)
        step("BOM rate build-ups", boms, site, uoms)
        step("customer and suppliers", parties, site)
        step("buying prices", prices, site, uoms)
        q = step("quotation", quotation, site, acc, uoms)
        wb = step("won bid: project, sales order, tasks", won_bid, site, q["quotation"], acc)
        step("budget by cost head", budgets, site, wb["project"], acc)
        step("buying: RFQ, supplier quotation, draft PO", buying, site, wb["project"], uoms)
    except StopRun:
        pass
    return res


class StopRun(Exception):
    pass


def main() -> None:
    if "--plan" in sys.argv:
        print(json.dumps(em.estimate(), indent=1))
        return
    import erpnext_aws
    pw = json.loads(erpnext_aws._ssm().get_parameter(Name=USERS_PARAM, WithDecryption=True)
                    ["Parameter"]["Value"])[USER]
    res = run(Site(erpnext_aws._site(), USER, pw))
    OUT.mkdir(exist_ok=True)
    (OUT / "erpnext_estimate.json").write_text(json.dumps(res, indent=1))
    for s in res["steps"]:
        print(f"[{s['status']}] {s['step']}" + (f": {s['error']}" if s["status"] == "failed" else ""))


if __name__ == "__main__":
    main()
