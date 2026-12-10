"""Frappe hooks for be_estimating (W2.34). No fixtures hook on purpose: the mock job in mock/ loads only by hand
(bench import-doc), so a real site never gets mock data. No scheduler, no model, no outbound calls (rules 5, 6)."""

app_name = "be_estimating"
app_title = "BE Estimating"
app_publisher = "builders_estimate"
app_description = "Small estimating app inside ERPNext: rate library, build-ups, draft estimates (ADR 0024)"
app_email = "noreply@example.com"
app_license = "Proprietary"  # all rights reserved, see LICENSE and ADR 0025
required_apps = ["erpnext"]

# W2.36: the Estimator role, Quotation.be_estimate and 3-decimal Quotation Item rates (be_estimating/install.py);
# W2.39: on install and after the setup wizard only (it sets Banker's Rounding), the site's rounding set to
# Commercial Rounding (half up, as the app)
after_install = "be_estimating.install.after_install"
setup_wizard_complete = "be_estimating.install.after_setup_wizard"
after_migrate = "be_estimating.install.ensure_setup"
