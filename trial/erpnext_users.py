"""Company set-up and mock users on the ERPNext AWS trial site (W1.7). Mock data only; no real names.

  python3 trial/erpnext_users.py     # set-up wizard (if not done), then one user per commercial role

Passwords are made here and stored as one SecureString JSON in Parameter Store (USERS_PARAM); never printed.
Run after `trial/erpnext_aws.py rotate`.
"""
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from http.cookiejar import CookieJar

import erpnext_aws

USERS_PARAM = "/builders-lab/erpnext-trial/users"
COMPANY, ABBR = "Mock Interiors Ltd", "MIL"

# One mock user per role in the firm's commercial team, plus the learning agent. Emails use a reserved domain.
USERS = {
    "commercial.manager": ("Commercial Manager (mock)",
                           ["Sales Manager", "Purchase Manager", "Projects Manager", "Accounts User",
                            # W1.10: Budget needs Accounts Manager; Task needs Projects User in v16
                            "Accounts Manager", "Projects User"]),
    "qs": ("Quantity Surveyor (mock)", ["Projects User", "Accounts User", "Sales User",
                                        "Accounts Manager", "Stock User"]),  # W1.10: budget; read POs
    "estimator": ("Estimator (mock)", ["Sales User", "Manufacturing User", "Item Manager", "Projects User",
                                      # W1.10: Item Price (rate library) needs a Master Manager role in v16;
                                      # Stock User reads RFQs and supplier quotes
                                      "Purchase Master Manager", "Stock User"]),
    "assistant.estimator1": ("Assistant Estimator 1 (mock)", ["Sales User", "Manufacturing User"]),
    "assistant.estimator2": ("Assistant Estimator 2 (mock)", ["Sales User", "Manufacturing User"]),
    "buyer": ("Buyer (mock)", ["Purchase User", "Stock User"]),
    "procurement.manager": ("Procurement Manager (mock)", ["Purchase Manager", "Stock Manager", "Item Manager"]),
    "learning.agent": ("Learning Agent (Claude, mock)", ["System Manager", "Sales Manager", "Purchase Manager",
                                                         "Projects Manager", "Manufacturing Manager", "Item Manager",
                                                         "Stock Manager", "Accounts Manager",
                                                         # v16 splits master data and tasks into these roles
                                                         "Sales Master Manager", "Purchase Master Manager",
                                                         "Sales User", "Purchase User", "Projects User"]),
}


def email(key: str) -> str:
    return f"{key}@example.com"


class Site:
    """Logged-in REST session as Administrator."""

    def __init__(self, url: str, password: str):
        self.url, self.password = url, password
        self.login()

    def login(self) -> None:
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
        self.call("POST", "/api/method/login", {"usr": "Administrator", "pwd": self.password})

    def call(self, method: str, path: str, data=None):
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(self.url + path, body, {"Content-Type": "application/json",
                                                             "Accept": "application/json"}, method=method)
        try:
            with self.op.open(req, timeout=300) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path}: {e.code} {e.read()[:300]!r}") from None

    def exists(self, doctype: str, name: str) -> bool:
        try:
            self.call("GET", f"/api/resource/{urllib.parse.quote(doctype)}/{urllib.parse.quote(name)}")
            return True
        except RuntimeError:
            return False


def _reset_setup_flags(site: Site) -> None:
    """Mark set-up as not done, so the wizard runs its stages again."""
    site.call("POST", "/api/method/frappe.client.set_value", {"doctype": "System Settings", "name": "System Settings",
                                                              "fieldname": "setup_complete", "value": 0})
    for app in site.call("GET", "/api/resource/Installed%20Application")["data"]:
        site.call("POST", "/api/method/frappe.client.set_value", {"doctype": "Installed Application",
                                                                  "name": app["name"],
                                                                  "fieldname": "is_setup_complete", "value": 0})


def wait_for_erpnext(site: Site, minutes: int = 30) -> None:
    """The site is made first and ERPNext is installed on it minutes later. The set-up wizard run in that gap
    answers "ok", marks set-up done and makes no company (seen twice, Dec 2026)."""
    for _ in range(minutes):
        if "erpnext" in site.call("GET", "/api/method/frappe.utils.change_log.get_versions")["message"]:
            return
        time.sleep(60)
        site.login()
    raise RuntimeError(f"ERPNext not installed on the site after {minutes} minutes")


def setup_company(site: Site, admin_password: str) -> None:
    if site.exists("Company", COMPANY):
        return
    wait_for_erpnext(site)
    setup_done = site.call("GET", "/api/method/frappe.client.get_value?doctype=System%20Settings"
                                  "&fieldname=setup_complete")["message"]["setup_complete"]
    if int(setup_done or 0):  # an early run marked set-up done with no company: undo that first
        _reset_setup_flags(site)
    site.call("POST", "/api/method/frappe.desk.page.setup_wizard.setup_wizard.setup_complete", {"args": {
        "language": "English", "country": "United Kingdom", "timezone": "Europe/London", "currency": "GBP",
        "full_name": "Trial Admin", "email": "trial.admin@example.com", "password": admin_password,
        "company_name": COMPANY, "company_abbr": ABBR, "chart_of_accounts": "Standard",
        "fy_start_date": "2026-04-01", "fy_end_date": "2027-03-31", "setup_demo": 0}})
    site.login()  # the wizard switches the session to the new trial admin user
    if not site.exists("Company", COMPANY):
        raise RuntimeError("set-up wizard ran but no company exists; see the site's Error Log")


def make_users(site: Site, ssm) -> list:
    try:
        stored = json.loads(ssm.get_parameter(Name=USERS_PARAM, WithDecryption=True)["Parameter"]["Value"])
    except ssm.exceptions.ParameterNotFound:
        stored = {}
    made = []
    for key, (full_name, roles) in USERS.items():
        pw = stored.get(email(key)) or secrets.token_urlsafe(18)
        stored[email(key)] = pw
        doc = {"email": email(key), "first_name": full_name, "send_welcome_email": 0, "user_type": "System User",
               "new_password": pw, "roles": [{"role": r} for r in roles]}
        if site.exists("User", email(key)):
            site.call("PUT", f"/api/resource/User/{urllib.parse.quote(email(key))}", doc)
        else:
            site.call("POST", "/api/resource/User", doc)
        made.append(email(key))
    ssm.put_parameter(Name=USERS_PARAM, Value=json.dumps(stored), Type="SecureString", Overwrite=True,
                      Description="ERPNext trial mock users: email -> password")
    return made


def main() -> None:
    ssm = erpnext_aws._ssm()
    admin = ssm.get_parameter(Name=erpnext_aws.PARAM, WithDecryption=True)["Parameter"]["Value"]
    site = Site(erpnext_aws._site(), admin)
    setup_company(site, admin)
    print(json.dumps({"company": COMPANY, "users": make_users(site, ssm)}))


if __name__ == "__main__":
    main()
