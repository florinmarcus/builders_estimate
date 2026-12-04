"""Small JSON-RPC helper for the local Odoo 19 Community trial (mock data only).

JSON-RPC, not XML-RPC: XML-RPC cannot return None or Odoo's lazy translated strings,
which several button methods and the project panel return.
"""
import itertools
import json
import os
import urllib.request

URL = os.environ.get("ODOO_URL", "http://localhost:8069")
DB = os.environ.get("ODOO_DB", "trial")
USER = os.environ.get("ODOO_USER", "admin")
PASSWORD = os.environ.get("ODOO_PASSWORD", "admin")  # local throwaway trial database only
_ids = itertools.count(1)


class OdooError(Exception):
    pass


def _rpc(service, method, *args):
    body = json.dumps({"jsonrpc": "2.0", "method": "call", "id": next(_ids),
                       "params": {"service": service, "method": method, "args": list(args)}}).encode()
    req = urllib.request.Request(f"{URL}/jsonrpc", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        out = json.load(resp)
    if "error" in out:
        data = out["error"].get("data", {})
        raise OdooError(data.get("message") or out["error"].get("message"))
    return out.get("result")


uid = _rpc("common", "login", DB, USER, PASSWORD)


def call(model, method, *args, **kw):
    return _rpc("object", "execute_kw", DB, uid, PASSWORD, model, method, list(args), kw)


def ref(xmlid):
    module, name = xmlid.split(".")
    rec = call("ir.model.data", "search_read", [["module", "=", module], ["name", "=", name]], fields=["res_id"])
    return rec[0]["res_id"] if rec else None
