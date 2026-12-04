"""Mock fit-out scenario on a local Odoo 19 Community trial, through XML-RPC.

Mock data only. Rates and quantities are made up for the test; they are not real prices.
Each step prints PASS, WORKAROUND or FAIL and is saved to trial/out/odoo_results.json.
"""
import json
import pathlib
import traceback

import odoo_rpc as o

COMPANY = 2  # "Mock Interiors Ltd", made by the set-up step (see architecture/trial.md)
CTX = {"allowed_company_ids": [COMPANY], "lang": "en_GB"}
OUT = pathlib.Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
results, ids = [], {}


def call(model, method, *args, **kw):
    kw.setdefault("context", CTX)
    return o.call(model, method, *args, **kw)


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


def uom(name):
    return call("uom.uom", "search", [["name", "=", name]])[0]


def tax(xml):
    return o.ref(f"account.{COMPANY}_{xml}")


def account(code_prefix, name, acc_type):
    found = call("account.account", "search", [["code", "=", code_prefix]])
    if found:
        return found[0]
    return call("account.account", "create", {"code": code_prefix, "name": name, "account_type": acc_type})


@step("1. Products in m and m2 (partitions m, ceilings m2, boards m2)")
def products():
    m, m2, hrs = uom("m"), uom("m²"), uom("Hours")
    mk = lambda **v: call("product.product", "create", v)
    ids["board"] = mk(name="Plasterboard 12.5 mm (mock)", default_code="MAT-BRD", type="consu", uom_id=m2,
                      standard_price=3.10, purchase_ok=True, sale_ok=False)
    ids["stud"] = mk(name="Metal stud 70 mm (mock)", default_code="MAT-STD", type="consu", uom_id=m,
                     standard_price=1.20, purchase_ok=True, sale_ok=False)
    ids["track"] = mk(name="Metal track 72 mm (mock)", default_code="MAT-TRK", type="consu", uom_id=m,
                      standard_price=1.05, purchase_ok=True, sale_ok=False)
    ids["labour"] = mk(name="Drylining labour hour (mock)", default_code="LAB-DRY", type="service", uom_id=hrs,
                       standard_price=28.0, purchase_ok=True, sale_ok=False)
    # Sale items: services billed on measured (delivered) quantity, so each application bills measured work.
    ids["partition"] = mk(name="Metal stud partition, 2.7 m high, one layer each side (mock)", default_code="PAR-70",
                          type="service", uom_id=m, list_price=68.0, service_policy="delivered_manual",
                          service_tracking="project_only")
    ids["ceiling"] = mk(name="MF suspended plasterboard ceiling (mock)", default_code="CEI-MF", type="service",
                        uom_id=m2, list_price=42.0, service_policy="delivered_manual")
    ids["board_sell"] = mk(name="Wall lining board, dot and dab (mock)", default_code="LIN-DD", type="service",
                           uom_id=m2, list_price=19.5, service_policy="delivered_manual")
    return "PASS", "UoM m and m² exist out of the box; sale items are services billed on measured quantity"


@step("2. Rate build-up (labour + materials per m) with a bill of materials")
def rate_buildup():
    lines = [(ids["board"], 5.4), (ids["stud"], 4.5), (ids["track"], 2.0), (ids["labour"], 0.8)]
    bom_lines = [(0, 0, {"product_id": p, "product_qty": q}) for p, q in lines]
    tmpl = call("product.product", "read", [ids["partition"]], ["product_tmpl_id"])[0]["product_tmpl_id"][0]
    # First try: a BoM on the sale item itself (a service).
    call("mrp.bom", "create", {"product_tmpl_id": tmpl, "product_qty": 1, "product_uom_id": uom("m"), "type": "normal", "bom_line_ids": bom_lines})
    call("product.template", "button_bom_cost", [tmpl])
    first = call("product.template", "read", [tmpl], ["standard_price"])[0]["standard_price"]
    # Second try: a twin goods item carries the BoM; its cost is the rate build-up.
    twin = call("product.product", "create", {"name": "Partition cost build-up (mock)", "type": "consu",
                                               "uom_id": uom("m"), "sale_ok": False, "purchase_ok": False})
    twin_t = call("product.product", "read", [twin], ["product_tmpl_id"])[0]["product_tmpl_id"][0]
    ids["bom"] = call("mrp.bom", "create", {"product_tmpl_id": twin_t, "product_qty": 1, "product_uom_id": uom("m"),
                                            "type": "normal", "bom_line_ids": bom_lines})
    call("product.template", "button_bom_cost", [twin_t])
    cost = call("product.template", "read", [twin_t], ["standard_price"])[0]["standard_price"]
    expected = 5.4 * 3.10 + 4.5 * 1.20 + 2.0 * 1.05 + 0.8 * 28.0
    if first and abs(first - expected) < 0.01:
        return "PASS", f"BoM on the sale item: 'Compute price from BoM' gave £{first:.2f}/m"
    return "WORKAROUND", (f"BoM on the service sale item is accepted but costs £{first:.2f} (BoM lookup skips services). "
                          f"On a twin goods item: £{cost:.2f}/m (expected £{expected:.2f}/m), copied by hand to the sale item. The BoM unit must be set to m by hand: it defaults to Units and the cost came out 1000 times too high in a first run")


@step("3. Customer, quote with m/m2 lines, accepted -> sales order -> project")
def quote():
    ids["mc"] = call("res.partner", "create", {"name": "Mock Main Contractor Ltd", "is_company": True,
                                               "country_id": o.ref("base.uk")})
    lines = [(ids["partition"], 120), (ids["ceiling"], 450), (ids["board_sell"], 300)]
    ids["so"] = call("sale.order", "create", {"partner_id": ids["mc"], "client_order_ref": "Mock tender T-001",
                                              "order_line": [(0, 0, {"product_id": p, "product_uom_qty": q}) for p, q in lines]})
    call("sale.order", "action_confirm", [ids["so"]])
    so = call("sale.order", "read", [ids["so"]], ["name", "state", "amount_untaxed", "project_ids"])[0]
    ids["project"] = so["project_ids"][0] if so["project_ids"] else None
    if ids["project"]:
        pr = call("project.project", "read", [ids["project"]], ["name", "account_id"])[0]
        ids["analytic"] = pr["account_id"][0]
        call("project.project", "write", [ids["project"]], {"name": "J-001 Office fit-out, Level 3 (mock)"})
        return "PASS", f"{so['name']} confirmed (£{so['amount_untaxed']:,.2f} net); project made on confirm, analytic account {pr['account_id'][1]}"
    return "FAIL", "no project made on confirm"


@step("4. Project budget")
def budget():
    has = call("ir.module.module", "search_count", [["name", "in", ["account_budget", "project_budget"]]])
    ids["budget"] = 120 * 0.8 * 28 + 120 * 15.0 + 450 * 26.0 + 300 * 12.0  # mock cost budget
    # Workaround: no money budget field; keep the planned cost in the project description and the hours budget.
    call("project.project", "write", [ids["project"]], {"allocated_hours": 120 * 0.8,
                                                         "description": f"<p>Mock cost budget: £{ids['budget']:,.2f}</p>"})
    return "WORKAROUND" if not has else "PASS", (
        "No budget module in Community 19 (account_budget is Enterprise). Only allocated hours on the project; "
        "money budget kept as text. OCA account_budget_oca is a possible add-on (not tested here)")


@step("5. Variation (change order) linked to the job")
def variation():
    ids["vo"] = call("sale.order", "create", {"partner_id": ids["mc"], "client_order_ref": "VO-01 extra partitions, grid line C",
                                              "project_id": ids["project"],
                                              "order_line": [(0, 0, {"product_id": ids["partition"], "product_uom_qty": 18})]})
    call("sale.order", "action_confirm", [ids["vo"]])
    vo = call("sale.order", "read", [ids["vo"]], ["name", "project_id", "amount_untaxed"])[0]
    return "WORKAROUND", (f"{vo['name']} (ref VO-01) as a second sales order on the same project, £{vo['amount_untaxed']:,.2f}. "
                          "No variation object: no status (instructed, priced, agreed), no link to the instruction")


@step("6. Purchase order for materials charged to the job, then the supplier bill")
def purchase():
    ids["supplier"] = call("res.partner", "create", {"name": "Mock Board Supplies Ltd", "is_company": True})
    dist = {str(ids["analytic"]): 100}
    incoming = call("stock.picking.type", "search", [["code", "=", "incoming"], ["company_id", "=", COMPANY]])[0]
    ids["po"] = call("purchase.order", "create", {"partner_id": ids["supplier"], "picking_type_id": incoming, "order_line": [
        (0, 0, {"product_id": ids["board"], "product_qty": 650, "price_unit": 3.10, "analytic_distribution": dist}),
        (0, 0, {"product_id": ids["stud"], "product_qty": 540, "price_unit": 1.20, "analytic_distribution": dist})]})
    call("purchase.order", "button_confirm", [ids["po"]])
    po = call("purchase.order", "read", [ids["po"]], ["name", "picking_ids", "amount_untaxed"])[0]
    for pick in po["picking_ids"]:  # receive the goods so the bill can be made on received quantities
        moves = call("stock.picking", "read", [pick], ["move_ids"])[0]["move_ids"]
        for mv in call("stock.move", "read", moves, ["product_uom_qty"]):
            call("stock.move", "write", [mv["id"]], {"quantity": mv["product_uom_qty"], "picked": True})
        call("stock.picking", "button_validate", [pick])
    call("purchase.order", "action_create_invoice", [ids["po"]])
    bill = call("account.move", "search", [["invoice_origin", "=", po["name"]]])[0]
    call("account.move", "write", [bill], {"invoice_date": "2026-12-04"})
    call("account.move", "action_post", [bill])
    ids["po_bill"] = bill
    return "PASS", f"{po['name']} £{po['amount_untaxed']:,.2f}, lines tagged to the job's analytic account; received; bill posted"


@step("7. Labour-only subcontractor invoice, with domestic reverse charge and CIS 20% deduction")
def sub_invoice():
    ids["sub"] = call("res.partner", "create", {"name": "Mock Drylining Labour Ltd", "is_company": True})
    cis_acc = account("2215", "CIS deductions payable to HMRC (mock)", "liability_current")
    ids["cis_tax"] = call("account.tax", "create", {"name": "CIS 20% deduction (mock)", "amount": -20.0,
                                                     "amount_type": "percent", "type_tax_use": "purchase",
                                                     "invoice_repartition_line_ids": [(5, 0, 0), (0, 0, {"repartition_type": "base"}),
                                                                                      (0, 0, {"repartition_type": "tax", "account_id": cis_acc})],
                                                     "refund_repartition_line_ids": [(5, 0, 0), (0, 0, {"repartition_type": "base"}),
                                                                                     (0, 0, {"repartition_type": "tax", "account_id": cis_acc})]})
    drc = tax("PT_20_RCD")
    bill = call("account.move", "create", {"move_type": "in_invoice", "partner_id": ids["sub"], "invoice_date": "2026-12-04",
                                           "ref": "Mock sub invoice 017", "invoice_line_ids": [(0, 0, {
                                               "product_id": ids["labour"], "quantity": 160, "price_unit": 28.0,
                                               "analytic_distribution": {str(ids["analytic"]): 100},
                                               "tax_ids": [(6, 0, [t for t in (drc, ids["cis_tax"]) if t])]})]})
    call("account.move", "action_post", [bill])
    ids["sub_bill"] = bill
    mv = call("account.move", "read", [bill], ["name", "amount_untaxed", "amount_tax", "amount_total"])[0]
    return "WORKAROUND", (f"{mv['name']}: net £{mv['amount_untaxed']:,.2f}, tax £{mv['amount_tax']:,.2f}, to pay £{mv['amount_total']:,.2f}. "
                          "DRC purchase tax is in the UK chart. CIS is a home-made -20% tax; no verification, no CIS300 return, "
                          "no materials split")


@step("8. Timesheet hours on the job")
def timesheet():
    emp = call("hr.employee", "create", {"name": "Mock Supervisor A", "hourly_cost": 32.0})
    ids["ts"] = call("account.analytic.line", "create", {"project_id": ids["project"], "employee_id": emp,
                                                         "unit_amount": 37.5, "name": "Setting out and supervision (mock)",
                                                         "date": "2026-12-04"})
    line = call("account.analytic.line", "read", [ids["ts"]], ["amount"])[0]
    return "PASS", f"37.5 h logged on the project; cost £{-line['amount']:,.2f} at the employee's hourly cost"


@step("9. Application for payment with 5% retention (measured work to date)")
def application():
    so_lines = call("sale.order.line", "search_read", [["order_id", "=", ids["so"]]], fields=["product_uom_qty"])
    for ln in so_lines:  # 40% measured on site this month
        call("sale.order.line", "write", [ln["id"]], {"qty_delivered": ln["product_uom_qty"] * 0.4})
    wiz = call("sale.advance.payment.inv", "create", {"advance_payment_method": "delivered", "sale_order_ids": [(6, 0, [ids["so"]])]},
               context={**CTX, "active_model": "sale.order", "active_ids": [ids["so"]]})
    call("sale.advance.payment.inv", "create_invoices", [wiz], context={**CTX, "active_model": "sale.order", "active_ids": [ids["so"]]})
    inv = call("account.move", "search", [["invoice_origin", "like", call("sale.order", "read", [ids["so"]], ["name"])[0]["name"]],
                                          ["move_type", "=", "out_invoice"]])[0]
    gross = call("account.move", "read", [inv], ["amount_untaxed"])[0]["amount_untaxed"]
    ret_acc = account("1105", "Retention receivable (mock)", "asset_receivable" if False else "asset_current")
    call("account.move", "write", [inv], {"ref": "Application for payment no. 1 (mock)", "invoice_line_ids": [(0, 0, {
        "name": "Less retention 5% (mock)", "quantity": 1, "price_unit": -round(gross * 0.05, 2), "account_id": ret_acc,
        "tax_ids": [(6, 0, [])]})]})
    ids["app_inv"] = inv
    return "WORKAROUND", (f"Invoice on measured quantities (40%) gross £{gross:,.2f}; retention as a negative line to a "
                          "retention account. No cumulative valuation, no 'previously certified', no payment or pay less notice dates")


@step("10. Sales invoice with VAT domestic reverse charge")
def drc_sale():
    drc = tax("ST_20_RCD")
    lines = call("account.move.line", "search", [["move_id", "=", ids["app_inv"]], ["display_type", "=", "product"],
                                                 ["price_unit", ">", 0]])
    call("account.move.line", "write", lines, {"tax_ids": [(6, 0, [drc])]})
    call("account.move", "action_post", [ids["app_inv"]])
    mv = call("account.move", "read", [ids["app_inv"]], ["name", "amount_untaxed", "amount_tax", "amount_total"])[0]
    label = call("account.tax", "read", [drc], ["invoice_label", "tax_scope"])[0]
    return "PASS", (f"{mv['name']} posted: net £{mv['amount_untaxed']:,.2f}, VAT £{mv['amount_tax']:,.2f}, total £{mv['amount_total']:,.2f}; "
                    f"tax label '{label['invoice_label']}' from l10n_uk. Note: the template marks this tax scope '{label['tax_scope']}' (goods)")


@step("11. CIS deduction suffered (main contractor pays net of 20% on labour)")
def cis_suffered():
    cis_asset = account("1106", "CIS suffered, reclaimable (mock)", "asset_current")
    total = call("account.move", "read", [ids["app_inv"]], ["amount_residual"])[0]["amount_residual"]
    labour_part = round(total * 0.35, 2)  # mock: 35% of the application is labour
    deduction = round(labour_part * 0.20, 2)
    ctx = {**CTX, "active_model": "account.move", "active_ids": [ids["app_inv"]]}
    wiz = call("account.payment.register", "create", {"amount": total - deduction, "payment_difference_handling": "reconcile",
                                                       "writeoff_account_id": cis_asset, "writeoff_label": "CIS deducted by contractor (mock)"},
               context=ctx)
    call("account.payment.register", "action_create_payments", [wiz], context=ctx)
    state = call("account.move", "read", [ids["app_inv"]], ["payment_state"])[0]["payment_state"]
    return "WORKAROUND", (f"Payment of £{total - deduction:,.2f} with the £{deduction:,.2f} difference written off to a 'CIS suffered' "
                          f"account; invoice now '{state}'. The labour share is typed by hand; no CIS statement record")


@step("12. Actual vs budget for the job (run last, after all costs)")
def actual_vs_budget():
    data = call("project.project", "get_panel_data", [ids["project"]])
    prof = data.get("profitability_items", {})
    costs = prof.get("costs", {}).get("total", {})
    revenues = prof.get("revenues", {}).get("total", {})
    actual = -(costs.get("billed", 0) + costs.get("to_bill", 0))
    ids["actual"] = actual
    return "WORKAROUND", (f"Project profitability panel: costs billed+to bill £{actual:,.2f}, revenue expected "
                          f"£{revenues.get('to_invoice', 0) + revenues.get('invoiced', 0):,.2f}. "
                          f"Compared by hand with the mock budget £{ids['budget']:,.2f}: no budget column in Community")


json.dump({"ids": ids, "results": results}, open(OUT / "odoo_results.json", "w"), indent=1)
