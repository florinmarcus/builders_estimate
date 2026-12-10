"""Estimate: one job revision, Draft, Approved or Issued; holds its Estimate Lines (W2.34). validate recomputes every
line and total in plain code on each save (W2.35); the maths is in be_estimating/pricing.py, this only reads and
writes records. A rate or amount sent by the client is never kept: each is overwritten.

W2.36: validate first asks be_estimating/states.py whether the save may go ahead (Estimator role, frozen states);
make_quotation turns an Approved Estimate into a draft ERPNext Quotation with be_estimating/quoting.py (docstatus 0,
never submitted, never emailed); new_revision copies an Issued Estimate to the next revision as Draft.

W2.40 (ADR 0026): a user with the Estimate Assistant role (Claude's API user) also meets states.check_assistant on
every save, cannot delete, and is refused by both whitelisted methods, which check the Estimator role themselves."""
import frappe
from frappe.model.document import Document
from frappe.utils import escape_html, nowdate

from be_estimating.pricing import PricingError, materials_text, price_estimate, round_to
from be_estimating.quoting import ITEM_CODE, STOCK_UOM, UOM, QuotingError, quotation_doc
from be_estimating.states import (ASSISTANT, FROZEN, ROLE, can_delete, check_assistant, check_change, next_revision,
                                  rights, snapshot)

CURRENCY = "GBP"  # the rate library holds GBP rates only (P92)


class Estimate(Document):
    """validate: states.check_change (role and freeze), then currency GBP and every line's unit, cost rate, rate and
    amount and the totals from the Build-ups. An Approved or Issued Estimate is never repriced."""

    def validate(self):
        old = None if self.is_new() else self.get_doc_before_save()
        is_estimator, is_assistant = user_rights()
        problems = check_change(old.status if old else None, self.status, snap(old) if old else None, snap(self),
                                is_estimator)
        if is_assistant:
            problems += check_assistant(old.status if old else None, self.status, old.as_dict() if old else None,
                                        self.as_dict(), [ln.as_dict() for ln in old.lines] if old else None,
                                        [ln.as_dict() for ln in self.lines])
        if problems:
            frappe.throw("<br>".join(escape_html(p) for p in problems), title="Not allowed")
        if old and old.status in FROZEN:
            if self.status != "Draft":
                return  # frozen: stored numbers kept, even if the rate library changed
            self.quotation = None  # back to Draft: the draft Quotation must be made again after approval
        self.currency = CURRENCY
        self.recompute()

    def on_trash(self):
        if user_rights()[1]:
            frappe.throw(f"The {ASSISTANT} role cannot delete an Estimate", frappe.PermissionError)
        if not can_delete(self.status):
            frappe.throw(f"An {self.status} Estimate cannot be deleted", title="Not allowed")

    def recompute(self):
        """Price the lines with pricing.price_estimate and write every computed field; frappe.throw on a problem."""
        build_ups = load_build_ups({ln.build_up for ln in self.lines if ln.build_up})
        items = load_items({r["item"] for b in build_ups.values() for r in b["rows"]})
        lines = [{"ref": ln.line_ref, "line_status": ln.line_status, "qty": ln.qty, "unit": ln.unit,
                  "build_up": ln.build_up, "provisional_sum": ln.provisional_sum,
                  "provisional_amount": ln.provisional_amount} for ln in self.lines]
        try:
            res = price_estimate(lines, build_ups, items, self.overheads_pct, self.profit_pct,
                                 self.markups_shown or "in rates")
        except PricingError as e:
            frappe.throw("<br>".join(escape_html(p) for p in e.problems), title="Cannot price")
        for ln, r in zip(self.lines, res["lines"]):
            ln.unit = r["unit"]
            ln.cost_rate, ln.rate, ln.amount = float(r["cost_rate"]), float(r["rate"]), float(r["amount"])
        self.lines_total = float(res["lines_total"])
        self.overheads_amount = float(res["overheads"])
        self.profit_amount = float(res["profit"])
        self.grand_total = float(res["grand_total"])
        self.materials_to_order = materials_text(res["materials"])


def load_build_ups(codes: set) -> dict:
    """The Build-ups a set of codes names, as pricing.price_estimate takes them; a missing one is left out."""
    out = {}
    for code in sorted(codes):
        if frappe.db.exists("Build-up", code):
            bu = frappe.get_doc("Build-up", code)
            out[code] = {"unit": bu.unit, "rows": [{"item": r.rate_library_item, "qty_per_unit": r.qty_per_unit,
                                                    "waste_pct": r.waste_pct} for r in bu.items]}
    return out


def load_items(codes: set) -> dict:
    """The Rate Library Items a set of codes names: kind, unit, rate, pack size and name, read from the item itself."""
    if not codes:
        return {}
    rows = frappe.get_all("Rate Library Item", filters={"name": ["in", sorted(codes)]},
                          fields=["name", "kind", "unit", "rate", "pack_size", "pack_name"])
    return {r.name: dict(r) for r in rows}


def user_rights() -> tuple[bool, bool]:
    """(is_estimator, is_assistant) for the session user, from states.rights."""
    return rights(frappe.get_roles(), frappe.session.user)


def require_estimator(what: str):
    """frappe.PermissionError unless the session user is an Estimator (and not the assistant)."""
    if not user_rights()[0]:
        frappe.throw(f"Only the {ROLE} role can {what}", frappe.PermissionError)


def snap(doc) -> dict:
    """states.snapshot of a saved or unsaved Estimate document."""
    return snapshot(doc.as_dict(), [ln.as_dict() for ln in doc.lines])


@frappe.whitelist()
def make_quotation(name: str) -> str:
    """Approved Estimate -> draft ERPNext Quotation (docstatus 0; never submitted, never emailed). Estimator only,
    checked before the Estimate is read (W2.40).
    A draft Quotation already made from this Estimate is updated in place, not duplicated. Returns its name."""
    require_estimator("make a Quotation from an Estimate")
    est = frappe.get_doc("Estimate", name)
    est.check_permission("write")
    company = frappe.defaults.get_user_default("Company") or frappe.db.get_single_value("Global Defaults",
                                                                                        "default_company")
    if not company:
        frappe.throw("Set a default company first")
    if frappe.get_cached_value("Company", company, "default_currency") != CURRENCY:
        frappe.throw(f"Company {company} is not in {CURRENCY}: the app's rates are {CURRENCY} only")
    try:
        res = quotation_doc(est.as_dict(), [ln.as_dict() for ln in est.lines], company, site_rounding())
    except QuotingError as e:
        frappe.throw("<br>".join(escape_html(p) for p in e.problems), title="Cannot make the Quotation")
    ensure_line_item()
    doc = res["doc"]
    draft = [q for q in [est.quotation] if q and frappe.db.get_value("Quotation", q, "docstatus") == 0] or \
        frappe.get_all("Quotation", filters={"be_estimate": name, "docstatus": 0}, pluck="name", limit=1)
    if draft:
        q = frappe.get_doc("Quotation", draft[0])
        q.update({k: v for k, v in doc.items() if k not in ("doctype", "docstatus")})
        q.save()
    else:
        q = frappe.get_doc(doc).insert()
    if q.docstatus != 0 or round_to(q.total, 2) != res["erpnext_total"]:
        frappe.throw(f"Quotation total {q.total} is not the expected {res['erpnext_total']}; nothing saved",
                     title="Cannot make the Quotation")
    if res["erpnext_total"] != res["total"]:
        frappe.msgprint(f"The Quotation adds up to {res['erpnext_total']}, the Estimate to {res['total']}: this site "
                        "rounds half pennies to even (System Settings, Rounding Method; the app installs "
                        "Commercial Rounding). The Quotation's terms say so.", title="Pennies differ")
    est.db_set("quotation", q.name)
    return q.name


def site_rounding() -> str:
    """The site's rounding method (System Settings) as quoting.row_amount names it."""
    method = frappe.db.get_single_value("System Settings", "rounding_method") or "Banker's Rounding (legacy)"
    return "half-up" if method == "Commercial Rounding" else "half-even"


@frappe.whitelist()
def new_revision(name: str) -> str:
    """Issued Estimate -> a new Draft: the next revision of the job, lines copied, no Quotation, priced on insert.
    Estimator only (W2.40)."""
    require_estimator("make a new revision")
    src = frappe.get_doc("Estimate", name)
    src.check_permission("read")
    frappe.has_permission("Estimate", "create", throw=True)
    if src.status != "Issued":
        frappe.throw("Only an Issued Estimate gets a new revision; edit a Draft, or move an Approved one back")
    new = frappe.copy_doc(src)
    new.update({"revision": next_revision(frappe.get_all("Estimate", filters={"job_ref": src.job_ref},
                                                         pluck="revision")),
                "status": "Draft", "quotation": None, "revised_from": src.name, "estimate_date": nowdate()})
    new.insert()
    return new.name


def ensure_line_item():
    """The one non-stock ERPNext Item every Quotation row uses (quoting.ITEM_CODE), with each unit the app uses at a
    conversion of 1; missing UOMs are made. App master data, so made without the user's Item permission."""
    for uom in sorted(set(UOM.values())):
        if not frappe.db.exists("UOM", uom):
            frappe.get_doc({"doctype": "UOM", "uom_name": uom}).insert(ignore_permissions=True)
    if not frappe.db.exists("UOM", STOCK_UOM):
        frappe.get_doc({"doctype": "UOM", "uom_name": STOCK_UOM, "must_be_whole_number": 0}).insert(
            ignore_permissions=True)
    if frappe.db.exists("Item", ITEM_CODE):
        item = frappe.get_doc("Item", ITEM_CODE)
    else:
        group = "Services" if frappe.db.exists("Item Group", {"name": "Services", "is_group": 0}) else \
            frappe.db.get_value("Item Group", {"is_group": 0}, "name")
        if not group:
            frappe.throw("No Item Group to put the estimate line item in")
        item = frappe.get_doc({"doctype": "Item", "item_code": ITEM_CODE, "item_name": "Estimate line (be_estimating)",
                               "item_group": group, "stock_uom": STOCK_UOM, "is_stock_item": 0,
                               "is_sales_item": 1, "is_purchase_item": 0, "include_item_in_manufacturing": 0,
                               "description": "One line of a be_estimating Estimate: the work is in each row's "
                                              "description, qty and unit (W2.36)"})
    have = {r.uom for r in item.uoms}
    for uom in sorted(set(UOM.values()) - have):
        item.append("uoms", {"uom": uom, "conversion_factor": 1})
    if item.is_new():
        item.insert(ignore_permissions=True)
    elif set(UOM.values()) - have:
        item.save(ignore_permissions=True)
