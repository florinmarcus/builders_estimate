"""Screenshots of the mock trial records (Playwright, device scale factor 1).

Reads record ids from trial/out/*_results.json and saves PNGs to architecture/img/trial/.
Needs both local trial servers running, and Playwright with a Chrome binary (CHROME env var).
"""
import json
import os
import pathlib

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent
IMG = ROOT / "architecture" / "img" / "trial"
OUT = ROOT / "trial" / "out"
ODOO = os.environ.get("ODOO_URL", "http://localhost:8069")
ERP = os.environ.get("ERP_URL", "http://localhost:8000")
CHROME = os.environ.get("CHROME", "/usr/bin/google-chrome")


def odoo_shots(page, ids):
    page.goto(f"{ODOO}/web/login")
    page.fill("input[name=login]", "admin")
    page.fill("input[name=password]", os.environ.get("ODOO_PASSWORD", "admin"))  # local trial only
    page.click("button[type=submit]")
    page.wait_for_selector(".o_main_navbar", timeout=60000)
    shots = {
        "odoo-01-quote-m-m2.png": f"/odoo/sale.order/{ids['so']}",
        "odoo-02-bom-rate-buildup.png": f"/odoo/mrp.bom/{ids['bom']}",
        "odoo-03-variation-order.png": f"/odoo/sale.order/{ids['vo']}",
        "odoo-04-purchase-order.png": f"/odoo/purchase.order/{ids['po']}",
        "odoo-05-sub-bill-drc-cis.png": f"/odoo/account.move/{ids['sub_bill']}",
        "odoo-06-application-retention-drc.png": f"/odoo/account.move/{ids['app_inv']}",
        "odoo-07-project-profitability.png": f"/odoo/action-project.project_update_all_action?active_id={ids['project']}",
    }
    for name, path in shots.items():
        page.goto(ODOO + path)
        page.wait_for_selector(".o_action_manager .o_view_controller, .o_form_view", timeout=60000)
        page.wait_for_timeout(2500)  # the bus keeps a long poll open, so no "network idle"
        page.screenshot(path=str(IMG / name))
        print("saved", name)


def erpnext_shots(page, ids):
    # The desk UI needs built JS assets, which could not be built here (see trial results), so these are
    # the server-rendered print views of the same records.
    page.goto(f"{ERP}/login")
    page.request.post(f"{ERP}/api/method/login",
                      data={"usr": "Administrator", "pwd": os.environ.get("ERP_PASSWORD", "trialadmin")})
    shots = {
        "erpnext-01-sales-order.png": ("Sales Order", ids["so"]),
        "erpnext-02-bom-rate-buildup.png": ("BOM", ids["bom"]),
        "erpnext-03-sub-invoice-drc-cis.png": ("Purchase Invoice", ids["sub_pi"]),
        "erpnext-04-application-retention.png": ("Sales Invoice", ids["app_si"]),
        "erpnext-05-project.png": ("Project", ids["project"]),
    }
    for name, (doctype, docname) in shots.items():
        resp = page.request.get(f"{ERP}/api/method/frappe.www.printview.get_html_and_style",
                                params={"doc": doctype, "name": docname, "print_format": "Standard", "no_letterhead": 1})
        msg = resp.json()["message"]
        page.set_content(f"<html><head><style>{msg.get('style', '')}</style></head>"
                         f"<body style='padding:24px;font-family:sans-serif'>{msg['html']}</body></html>")
        page.screenshot(path=str(IMG / name), full_page=True)
        print("saved", name)


def main():
    IMG.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"])
        for product, fn in (("odoo", odoo_shots), ("erpnext", erpnext_shots)):
            ids = json.load(open(OUT / f"{product}_results.json"))["ids"]
            page = browser.new_page(viewport={"width": 1280, "height": 860}, device_scale_factor=1)
            try:
                fn(page, ids)
            except Exception as exc:
                print(product, "screenshots failed:", exc)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
