"""Estimate: one job revision, Draft, Approved or Issued; holds its Estimate Lines (W2.34). validate recomputes every
line and total in plain code on each save (W2.35); the maths is in be_estimating/pricing.py, this only reads and
writes records. A rate or amount sent by the client is never kept: each is overwritten."""
import frappe
from frappe.model.document import Document
from frappe.utils import escape_html

from be_estimating.pricing import PricingError, materials_text, price_estimate

CURRENCY = "GBP"  # the rate library holds GBP rates only (P92)


class Estimate(Document):
    """validate: currency GBP, then every line's unit, cost rate, rate and amount and the totals from the Build-ups.
    W2.36 adds the Quotation and the freeze."""

    def validate(self):
        self.currency = CURRENCY
        self.recompute()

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
