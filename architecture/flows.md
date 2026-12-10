# Flow map

Which doc covers which code. One row per code file. A folder row (ending in `/`) is allowed only for `tests/` (each
test file is tied to its code by its imports) and `trial/` (the ERP trial scripts, one flow): `tools/index.py --check`
fails when a code file (`.py`, `.sh`, `.js`) has no row, a row's doc is missing, or any other folder row is used.

| Code | Doc |
|---|---|
| tools/doccheck.py | architecture/design/loop.md |
| tools/gates.py | architecture/design/loop.md |
| tools/index.py | architecture/design/loop.md |
| tools/nav_stats.py | architecture/design/loop.md |
| tools/next_id.py | architecture/design/loop.md |
| tools/process_stats.py | architecture/design/loop.md |
| tools/render_diagrams.py | architecture/design/loop.md |
| tools/threads.py | architecture/design/loop.md |
| tools/where.py | architecture/design/loop.md |
| tests/ | architecture/design/loop.md |
| trial/ | architecture/design/trial.md |
| deploy/realdata_aws.py | architecture/design/realdata-server.md |
| src/builders_estimate/schema.py | architecture/design/evals.md |
| src/builders_estimate/score.py | architecture/design/evals.md |
| src/builders_estimate/sheet.py | architecture/design/evals.md |
| src/builders_estimate/evals.py | architecture/design/evals.md |
| src/builders_estimate/engine.py | architecture/design/engine.md |
| src/builders_estimate/xlsx.py | architecture/design/engine.md |
| src/builders_estimate/bill.py | architecture/design/priced-bill.md |
| src/builders_estimate/bill_xlsx.py | architecture/design/bill-workbook.md |
| src/builders_estimate/app_client.py | architecture/design/estimating-app.md |
| src/builders_estimate/schedule.py | architecture/design/schedule.md |
| src/builders_estimate/transcribe.py | architecture/design/schedule.md |
| src/builders_estimate/takeoff.py | architecture/design/takeoff-bridge.md |
| src/builders_estimate/pack.py | architecture/design/draft-pack.md |
| src/builders_estimate/erpnext_read.py | architecture/design/direction2.md |
| src/builders_estimate/intake.py | architecture/design/intake.md |
| src/builders_estimate/run.py | architecture/design/evals.md |
| trial/erpnext_direction2.py | architecture/design/direction2.md |
| trial/erpnext_tool.py | architecture/design/direction2.md |
| src/builders_estimate/__init__.py | architecture/ARCHITECTURE.md |
| erpnext_app/be_estimating/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/build_up/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/build_up/build_up.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/build_up_item/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/build_up_item/build_up_item.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/estimate/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.js | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/estimate/estimate.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/estimate_line/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/estimate_line/estimate_line.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/rate_library_item/__init__.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/be_estimating/doctype/rate_library_item/rate_library_item.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/hooks.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/install.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/pricing.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/quoting.py | architecture/design/estimating-app.md |
| erpnext_app/be_estimating/states.py | architecture/design/estimating-app.md |
