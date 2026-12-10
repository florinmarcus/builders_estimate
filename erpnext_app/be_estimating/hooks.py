"""Frappe hooks for be_estimating (W2.34). No fixtures hook on purpose: the mock job in mock/ loads only by hand
(bench import-doc), so a real site never gets mock data. No scheduler, no model, no outbound calls (rules 5, 6)."""

app_name = "be_estimating"
app_title = "BE Estimating"
app_publisher = "builders_estimate"
app_description = "Small estimating app inside ERPNext: rate library, build-ups, draft estimates (ADR 0024)"
app_email = "noreply@example.com"
app_license = "UNLICENSED"  # not chosen yet: the repo has no licence file (P90)
required_apps = ["erpnext"]
