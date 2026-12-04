"""Create the mock UK company (gets the l10n_uk chart) and move the admin user to it. Needs Odoo running."""
import time

for _ in range(30):
    try:
        import odoo_rpc as o
        break
    except Exception:
        time.sleep(2)

gbp = o.call("res.currency", "search", [["name", "=", "GBP"]], context={"active_test": False})[0]
o.call("res.currency", "write", [gbp], {"active": True})
gb = o.ref("base.uk")
cid = o.call("res.company", "create", {"name": "Mock Interiors Ltd", "country_id": gb, "currency_id": gbp, "city": "Mocktown"})
o.call("res.users", "write", [o.uid], {"company_ids": [(4, cid)]})
o.call("res.users", "write", [o.uid], {"company_id": cid}, context={"allowed_company_ids": [cid, 1]})
print(o.call("res.company", "read", [cid], ["name", "chart_template", "currency_id"]))
# A company made through the API gets no warehouse here; purchases need one (receipts).
if not o.call("stock.warehouse", "search", [["company_id", "=", cid]], context={"allowed_company_ids": [cid]}):
    o.call("stock.warehouse", "create", {"name": "Mock yard", "code": "MKY", "company_id": cid},
           context={"allowed_company_ids": [cid]})
