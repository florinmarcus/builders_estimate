"""Estimate: one job revision, Draft, Approved or Issued; holds its Estimate Lines (W2.34)."""
from frappe.model.document import Document


class Estimate(Document):
    """No logic yet: W2.35 adds validate (recompute every line and total in plain code); W2.36 the Quotation and freeze."""
