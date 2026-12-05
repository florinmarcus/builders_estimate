"""First admin, organisation and mock users on the Bidwright trial site (W1.12). Mock data only; no real names.

  python3 trial/bidwright_users.py     # first-run set-up (if not done), then one user per commercial role

Bidwright has three user roles: admin, estimator, viewer. The first run (`/api/setup/init`) makes a super admin
and an organisation admin with the same email and password. Further users are made by an admin with
`POST /users` and a password set directly, so no email is needed or sent. Passwords are made here and stored as
one SecureString JSON in Parameter Store (USERS_PARAM); never printed.
"""
import json
import secrets
import urllib.error
import urllib.request

import erpnext_aws

USERS_PARAM = "/builders-lab/bidwright-trial/users"
ORG_NAME, ORG_SLUG = "Mock Interiors Ltd", "mock-interiors"
ADMIN = "admin"

# key -> (name, Bidwright role). Bidwright has no QS, buyer or assistant roles; these are the closest.
USERS = {
    ADMIN: ("Trial Admin (mock)", "admin"),
    "commercial.manager": ("Commercial Manager (mock)", "admin"),
    "qs": ("Quantity Surveyor (mock)", "estimator"),
    "estimator": ("Estimator (mock)", "estimator"),
    "assistant.estimator1": ("Assistant Estimator 1 (mock)", "estimator"),
    "assistant.estimator2": ("Assistant Estimator 2 (mock)", "estimator"),
    "buyer": ("Buyer (mock)", "viewer"),
    "procurement.manager": ("Procurement Manager (mock)", "estimator"),
}


def email(key: str) -> str:
    return f"{key}@example.com"


def api_url() -> str:
    eip = erpnext_aws._find(erpnext_aws._ec2())["eip"]
    if not eip:
        raise RuntimeError("no trial server IP found")
    return "https://" + erpnext_aws.hostname(eip["PublicIp"], "bidwright-api")


class Api:
    """JSON calls to the Bidwright API, with a bearer token once logged in."""

    def __init__(self, url: str):
        self.url, self.token = url, ""

    def call(self, method: str, path: str, data=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(self.url + path, body, headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path}: {e.code} {e.read()[:300]!r}") from None

    def login(self, user_email: str, password: str) -> dict:
        out = self.call("POST", "/api/auth/login", {"email": user_email, "password": password})
        self.token = out["token"]
        return out


def plan(stored: dict, existing: list) -> list:
    """What to do per user: ("create" | "update", key, payload). Passwords come from `stored`."""
    by_email = {u["email"].lower(): u for u in existing}
    steps = []
    for key, (name, role) in USERS.items():
        if key == ADMIN:
            continue  # made by the first-run set-up
        payload = {"email": email(key), "name": name, "role": role, "password": stored[email(key)]}
        found = by_email.get(email(key))
        steps.append(("update", key, dict(payload, id=found["id"])) if found else ("create", key, payload))
    return steps


def load_passwords(ssm) -> dict:
    try:
        stored = json.loads(ssm.get_parameter(Name=USERS_PARAM, WithDecryption=True)["Parameter"]["Value"])
    except ssm.exceptions.ParameterNotFound:
        stored = {}
    for key in USERS:
        stored.setdefault(email(key), secrets.token_urlsafe(18))
    return stored


def save_passwords(ssm, stored: dict) -> None:
    ssm.put_parameter(Name=USERS_PARAM, Value=json.dumps(stored), Type="SecureString", Overwrite=True,
                      Description="Bidwright trial mock users: email -> password")


def setup(api: Api, stored: dict) -> None:
    """First run: super admin + organisation + its admin user, then the entity categories the app needs."""
    if api.call("GET", "/api/setup/status")["initialized"]:
        return
    name = USERS[ADMIN][0]
    out = api.call("POST", "/api/setup/init", {"email": email(ADMIN), "name": name, "password": stored[email(ADMIN)],
                                                "orgName": ORG_NAME, "orgSlug": ORG_SLUG})
    api.call("POST", "/api/setup/seed-essentials", {"organizationId": out["organization"]["id"]})


def make_users(api: Api, stored: dict) -> list:
    api.login(email(ADMIN), stored[email(ADMIN)])
    for action, key, payload in plan(stored, api.call("GET", "/users")):
        if action == "create":
            api.call("POST", "/users", payload)
        else:
            uid = payload.pop("id")
            api.call("PATCH", f"/users/{uid}", payload)
    return [email(k) for k in USERS]


def main() -> None:
    ssm = erpnext_aws._ssm()
    stored = load_passwords(ssm)
    save_passwords(ssm, stored)  # before set-up, so the admin password is never lost
    api = Api(api_url())
    setup(api, stored)
    print(json.dumps({"organisation": ORG_NAME, "users": make_users(api, stored)}))


if __name__ == "__main__":
    main()
