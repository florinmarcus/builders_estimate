"""Estimate Line: child row of an Estimate (section, qty, unit, Build-up, line status, provisional sum) (W2.34)."""
from frappe.model.document import Document


class EstimateLine(Document):
    """A child table row; its rate and amount are read-only and set by the Estimate's validate (W2.35)."""
