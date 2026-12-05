"""Mock users and a mock fit-out job on the OpenConstructionERP (OCE) trial site (W1.11). Mock data only; no real names.

  python3 trial/oce_users.py     # admin (first sign-up), one user per commercial role, then the mock job

OCE has four real access levels: viewer < editor < manager < admin ("estimator", "qs", "surveyor" are other
names for editor). The first account to sign up on a fresh install becomes admin. Passwords are made here and
stored as one SecureString JSON in Parameter Store (USERS_PARAM, email -> password); never printed.
Assemblies are private to the user who makes them, so the recipe made here (as admin) is not visible to the
estimator (seen 5 Dec 2026).
"""
import json
import secrets
import string
import urllib.error
import urllib.request

import erpnext_aws

USERS_PARAM = "/builders-lab/oce-trial/users"
ADMIN = "trial.admin"

# key -> (display name, OCE role, role on the mock project). Emails use a reserved domain.
USERS = {
    ADMIN: ("Trial Admin (mock)", "admin", "owner"),
    "commercial.manager": ("Commercial Manager (mock)", "manager", "project_manager"),
    "qs": ("Quantity Surveyor (mock)", "editor", "member"),
    "estimator": ("Estimator (mock)", "editor", "estimator"),
    # viewer: may add and edit bill lines, but not rates in the library, recipes or markups
    "assistant.estimator1": ("Assistant Estimator 1 (mock)", "viewer", "estimator"),
    "assistant.estimator2": ("Assistant Estimator 2 (mock)", "viewer", "estimator"),
    "buyer": ("Buyer (mock)", "editor", "member"),
    "procurement.manager": ("Procurement Manager (mock)", "manager", "member"),
}
OCE_ROLES = {"admin", "manager", "editor", "viewer"}
PROJECT_ROLES = {"member", "lead", "owner", "estimator", "viewer", "project_manager"}

PROJECT = "J-002 Mock office fit-out"
BOQ = "Tender bill (mock)"
# (ordinal, description, unit, quantity, unit rate GBP). Made-up quantities and rates, for the trial only.
SECTIONS = [
    ("1", "Partitions", [
        ("1.1", "Metal stud partition, 2 layers 12.5 mm plasterboard each side, 2.7 m high (mock)", "m2", 180, "48.50"),
        ("1.2", "Deflection head track to partitions (mock)", "m", 65, "9.20"),
        ("1.3", "Form door opening in partition, timber lining (mock)", "nr", 6, "85.00"),
    ]),
    ("2", "Ceilings", [
        ("2.1", "Suspended grid ceiling, 600 x 600 mm mineral fibre tiles (mock)", "m2", 240, "32.00"),
        ("2.2", "Plasterboard ceiling on metal furring (MF) system (mock)", "m2", 40, "41.00"),
        ("2.3", "Plasterboard bulkhead, 300 x 300 mm (mock)", "m", 22, "38.00"),
    ]),
    ("3", "Finishes", [
        ("3.1", "Mist coat and 2 coats emulsion to new walls (mock)", "m2", 360, "6.80"),
        ("3.2", "MDF skirting 18 x 119 mm, primed and painted (mock)", "m", 120, "14.50"),
    ]),
]
# (name, category, percent, base). Made-up percentages, for the trial only.
MARKUPS = [
    ("Preliminaries (mock)", "overhead", 10, "direct_cost"),
    ("Overheads (mock)", "overhead", 5, "direct_cost"),
    ("Profit (mock)", "profit", 5, "direct_cost"),
]
# A rate build-up for line 1.1: (name, resource type, unit, quantity per m2, unit cost GBP). Made up.
ASSEMBLY = ("MOCK-PART-01", "Metal stud partition, 2 x 12.5 mm board each side (mock)", "m2")
COMPONENTS = [
    ("Plasterboard 12.5 mm (4 layers per m2 of wall)", "material", "m2", 4, "3.20"),
    ("C stud 70 mm at 600 mm centres", "material", "m", 2, "1.10"),
    ("U track 72 mm, head and base", "material", "m", 0.8, "1.05"),
    ("Drywall screws", "material", "nr", 30, "0.02"),
    ("Dryliner labour", "labor", "h", 0.75, "28.00"),
]


def email(key: str) -> str:
    return f"{key}@example.com"


def new_password() -> str:
    """24 characters; OCE wants at least 12 with a letter and a digit."""
    while True:
        pw = secrets.token_urlsafe(18)
        if any(c in string.ascii_letters for c in pw) and any(c in string.digits for c in pw):
            return pw


def site_url() -> str:
    found = erpnext_aws._find(erpnext_aws._ec2())
    if not found["eip"]:
        raise SystemExit("no trial server")
    return "https://" + erpnext_aws.hostname(found["eip"]["PublicIp"], "oce")


class Api:
    """JSON calls to the OCE REST API with a bearer token."""

    def __init__(self, url: str):
        self.url, self.token = url, None

    def call(self, method: str, path: str, data=None):
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        body = json.dumps(data).encode() if data is not None else None
        req = urllib.request.Request(self.url + path, body, headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path}: {e.code} {e.read()[:300]!r}") from None

    def login(self, mail: str, password: str) -> None:
        self.token = None
        self.token = self.call("POST", "/api/v1/users/auth/login/", {"email": mail, "password": password})["access_token"]


def _items(resp) -> list:
    return resp if isinstance(resp, list) else resp.get("items", [])


def load_passwords(ssm) -> dict:
    try:
        return json.loads(ssm.get_parameter(Name=USERS_PARAM, WithDecryption=True)["Parameter"]["Value"])
    except ssm.exceptions.ParameterNotFound:
        return {}


def save_passwords(ssm, stored: dict) -> None:
    ssm.put_parameter(Name=USERS_PARAM, Value=json.dumps(stored), Type="SecureString", Overwrite=True,
                      Description="OCE trial mock users: email -> password")


def admin_login(api: Api, ssm, stored: dict) -> None:
    """Log in as the trial admin; on a fresh install, sign up first (the first account becomes admin)."""
    mail = email(ADMIN)
    if mail not in stored:
        stored[mail] = new_password()
        save_passwords(ssm, stored)  # saved before sign-up, so it is never lost
        me = api.call("POST", "/api/v1/users/auth/register/", {"email": mail, "password": stored[mail],
                                                               "full_name": USERS[ADMIN][0]})
        if me.get("role") != "admin":
            raise RuntimeError("sign-up did not make an admin: someone signed up first")
    api.login(mail, stored[mail])


def make_users(api: Api, ssm, stored: dict) -> dict:
    """Create or update each mock user; returns email -> user id."""
    existing = {u["email"]: u for u in _items(api.call("GET", "/api/v1/users/"))}
    ids = {}
    for key, (name, role, _) in USERS.items():
        mail = email(key)
        if mail in existing:
            if mail not in stored:
                raise RuntimeError(f"{mail} exists on the site but has no password in {USERS_PARAM}")
            if key != ADMIN:
                api.call("PATCH", f"/api/v1/users/{existing[mail]['id']}", {"full_name": name, "role": role,
                                                                          "is_active": True})
            ids[mail] = existing[mail]["id"]
            continue
        stored[mail] = stored.get(mail) or new_password()
        save_passwords(ssm, stored)
        ids[mail] = api.call("POST", "/api/v1/users/", {"email": mail, "password": stored[mail], "full_name": name,
                                                        "role": role})["id"]
    return ids


def make_project(api: Api, ids: dict) -> str:
    """The mock fit-out job: project, bill with sections and lines, markups, one rate build-up, team."""
    for p in _items(api.call("GET", "/api/v1/projects/")):
        if p["name"] == PROJECT:
            return p["id"]
    pid = api.call("POST", "/api/v1/projects/", {
        "name": PROJECT, "project_code": "J-002", "currency": "GBP", "country_code": "GB", "locale": "en",
        "description": "Mock data only: an interior fit-out subcontractor's tender for an office floor."})["id"]
    boq = api.call("POST", "/api/v1/boq/boqs/", {"project_id": pid, "name": BOQ,
                                                 "description": "Mock data only. Made-up quantities and rates."})["id"]
    first = None
    for ordinal, title, lines in SECTIONS:
        sec = api.call("POST", f"/api/v1/boq/boqs/{boq}/sections/", {"ordinal": ordinal, "description": title})["id"]
        for o, desc, unit, qty, rate in lines:
            pos = api.call("POST", f"/api/v1/boq/boqs/{boq}/positions/", {
                "boq_id": boq, "parent_id": sec, "ordinal": o, "description": desc, "unit": unit,
                "quantity": qty, "unit_rate": rate})
            first = first or pos["id"]
    for i, (name, cat, pct, base) in enumerate(MARKUPS):
        api.call("POST", f"/api/v1/boq/boqs/{boq}/markups/", {"name": name, "category": cat, "percentage": pct,
                                                              "apply_to": base, "sort_order": i})
    code, name, unit = ASSEMBLY
    asm = api.call("POST", "/api/v1/assemblies/", {"code": code, "name": name, "unit": unit, "currency": "GBP",
                                                   "category": "Partitions", "project_id": pid,
                                                   "description": "Mock data only. Made-up quantities and costs."})["id"]
    for cname, rtype, cunit, qty, cost in COMPONENTS:
        api.call("POST", f"/api/v1/assemblies/{asm}/components/", {"name": cname, "description": cname,
                                                                   "resource_type": rtype, "unit": cunit,
                                                                   "quantity": qty, "unit_cost": cost})
    api.call("POST", f"/api/v1/assemblies/{asm}/apply-to-position/", {"position_id": first, "mode": "replace"})
    for key, (_, _, prole) in USERS.items():
        if key != ADMIN:
            api.call("POST", f"/api/v1/projects/{pid}/members/", {"user_id": ids[email(key)], "role": prole})
    return pid


def main() -> None:
    ssm = erpnext_aws._ssm()
    stored = load_passwords(ssm)
    api = Api(site_url())
    admin_login(api, ssm, stored)
    ids = make_users(api, ssm, stored)
    print(json.dumps({"users": sorted(ids), "project": make_project(api, ids)}))


if __name__ == "__main__":
    main()
