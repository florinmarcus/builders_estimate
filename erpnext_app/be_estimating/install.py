"""Install and migrate set-up for be_estimating (W2.36): the Estimator role, a link from Quotation back to its
Estimate, and 3-decimal rates on Quotation Items. Runs after install and after every migrate; each step is a no-op
when already done. Makes no mock data and no outbound calls. Design: architecture/design/estimating-app.md."""
import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.custom.doctype.property_setter.property_setter import make_property_setter

from be_estimating.states import ROLE

# Quotation Item rate fields set to 3 decimals, as the app's rates (W2.31: ERPNext's 2 moves the total by pennies)
RATE_FIELDS = ("rate", "price_list_rate", "base_rate", "base_price_list_rate", "net_rate", "base_net_rate")


def ensure_setup():
    """Estimator role, Quotation.be_estimate (read-only link to the Estimate revision) and the rate precision."""
    if not frappe.db.exists("Role", ROLE):
        frappe.get_doc({"doctype": "Role", "role_name": ROLE, "desk_access": 1}).insert(ignore_permissions=True)
    create_custom_fields({"Quotation": [{
        "fieldname": "be_estimate", "label": "Estimate (be_estimating)", "fieldtype": "Link", "options": "Estimate",
        "insert_after": "title", "read_only": 1, "no_copy": 1,
        "description": "The Estimate revision this draft was made from (W2.36)"}]}, update=True)
    for field in RATE_FIELDS:
        if frappe.get_meta("Quotation Item").get_field(field):
            make_property_setter("Quotation Item", field, "precision", "3", "Select", validate_fields_for_doctype=False)
    frappe.db.commit()
