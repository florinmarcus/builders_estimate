# be_estimating

A small Frappe app for ERPNext v16: Rate Library Item, Build-up, Estimate and Estimate Line (W2.34,
[ADR 0024](../decisions/0024-build-our-own-small-estimating-app-inside-erpnext.md)). Design:
[estimating app](../architecture/design/estimating-app.md). Drafts only; no model, no outbound calls.

Install on a bench (local test site only, mock data only):

```
bench get-app /path/to/builders_estimate/erpnext_app   # or copy this folder to apps/be_estimating
bench --site SITE install-app be_estimating
bench --site SITE import-doc apps/be_estimating/be_estimating/mock/mock_job.json   # made-up job, test sites only
```
