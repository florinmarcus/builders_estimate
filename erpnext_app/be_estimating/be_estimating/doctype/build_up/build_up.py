"""Build-up: how one unit of work is made up from rate library items, with waste % and pack size (W2.34).
validate (W2.35) fills each row's kind, unit and pack size from its Rate Library Item server-side (import-doc
and the REST API do not fetch them) and checks the rows with be_estimating/pricing.py."""
import frappe
from frappe.model.document import Document
from frappe.utils import escape_html

from be_estimating.pricing import check_build_up


class Buildup(Document):
    """validate: fetched fields from the item, never from the client; then pricing.check_build_up."""

    def validate(self):
        codes = sorted({r.rate_library_item for r in self.items if r.rate_library_item})
        items = {r.name: dict(r) for r in frappe.get_all(
            "Rate Library Item", filters={"name": ["in", codes]},
            fields=["name", "kind", "unit", "rate", "pack_size"])} if codes else {}
        for row in self.items:
            item = items.get(row.rate_library_item)
            if item:
                row.kind, row.unit, row.pack_size = item["kind"], item["unit"], item["pack_size"]
        problems = check_build_up(self.code or self.name, {"unit": self.unit, "rows": [
            {"item": r.rate_library_item, "qty_per_unit": r.qty_per_unit, "waste_pct": r.waste_pct}
            for r in self.items]}, items)
        if problems:
            frappe.throw("<br>".join(escape_html(p) for p in problems), title="Cannot save Build-up")
