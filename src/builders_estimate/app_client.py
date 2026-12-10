"""Client tool for the be_estimating app (W2.37): the small functions Claude calls, on the estimator's machine, to
fill Draft Estimate Lines in ERPNext. The server prices every line; this tool never sends a rate, a cost rate, an
amount or a provisional sum (rules 5, 6).

  python3 -m builders_estimate.app_client build-ups [--via rest|mcp]
  python3 -m builders_estimate.app_client estimate NAME [--via ...]
  python3 -m builders_estimate.app_client new JOB_REF --title T [--revision N] [--via ...]
  python3 -m builders_estimate.app_client lines NAME CHANGES.json [--via ...]

CHANGES.json: {"lines": [{"section": "Partitions", "line_ref": "1.1", "description": "...", "qty": 42.5, "unit": "m2",
"build_up": "EST-PAR70", "line_status": "priced", "source_ref": "tender p2 item 1"}, {"row": "<row name>", "qty": 40}]}
A change with "row" (the child row name `estimate` prints) updates that line; one without is added at the end.
Lines not named are kept as they are. Only LINE_FIELDS may be sent; a money field or an unknown field is refused here,
and the server overwrites any rate or amount anyway (W2.35).

Two ways in, same rules on the server: --via rest (default; /api/resource, Frappe REST v1) or --via mcp (Frappe's
built-in MCP server, /api/v2/mcp, tools/call). Login (W2.40, ADR 0026): Claude's own API user, which has only the
Estimate Assistant role, never the estimator's login. The server then refuses delete, approve, header changes
(overheads, profit, status), Quotations and every other doctype. Its API key and secret are read from the environment
(BE_APP_URL, BE_APP_API_KEY, BE_APP_API_SECRET), never printed, never written to a file (rule 7).
Design: architecture/design/estimating-app.md#claude-fills-draft-lines-w237."""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from numbers import Real

# What Claude may write on a line (Estimate Line fields, erpnext_app/.../estimate_line/estimate_line.json)
LINE_FIELDS = ("section", "line_ref", "description", "qty", "unit", "build_up", "line_status", "source_ref",
               "confidence", "note")
# Never sent: the server computes the first three; a provisional sum is the estimator's money, not Claude's
MONEY_FIELDS = ("rate", "cost_rate", "amount", "provisional_sum", "provisional_amount")
# Kept as the server holds them when a line list is sent back (so an estimator's provisional sum is not lost)
KEEP_FIELDS = ("name", "provisional_sum", "provisional_amount")
UNITS = ("m", "m2", "m3", "nr", "item", "hour", "week", "kg", "t")
STATUSES = ("priced", "rate only", "excluded", "TBC", "included")
CONFIDENCE = ("sure", "likely", "guess")
SHOW_LINE = ("name", "idx", "section", "line_ref", "description", "qty", "unit", "build_up", "line_status",
             "provisional_sum", "source_ref", "confidence", "rate", "amount")
SHOW_EST = ("name", "job_ref", "job_title", "revision", "status", "currency", "overheads_pct", "profit_pct",
            "markups_shown", "lines_total", "overheads_amount", "profit_amount", "grand_total", "materials_to_order")
ENV = ("BE_APP_URL", "BE_APP_API_KEY", "BE_APP_API_SECRET")
MCP_PATH = "/api/v2/mcp"


class ClientError(Exception):
    """A change refused before anything is sent, or a refusal from the server (its message, no secrets)."""


# ---------------------------------------------------------------- pure: what may be sent

def clean_line(change: dict, new: bool) -> dict:
    """The fields of one line change that may be sent; ClientError on a money field, an unknown field or a bad
    value. A new line needs a description and a line status."""
    bad = sorted(set(change) & set(MONEY_FIELDS))
    if bad:
        raise ClientError(f"never sent by Claude, the server prices lines: {', '.join(bad)}")
    unknown = sorted(set(change) - set(LINE_FIELDS) - {"row"})
    if unknown:
        raise ClientError(f"unknown line field: {', '.join(unknown)}")
    out = {k: change[k] for k in LINE_FIELDS if k in change}
    if new:
        for k in ("description", "line_status"):
            if not out.get(k):
                raise ClientError(f"a new line needs {k}")
    if "qty" in out and (isinstance(out["qty"], bool) or not isinstance(out["qty"], Real) or out["qty"] < 0):
        raise ClientError(f"qty must be a number, 0 or more: {out['qty']!r}")
    for k, allowed in (("unit", UNITS), ("line_status", STATUSES), ("confidence", CONFIDENCE)):
        if out.get(k) and out[k] not in allowed:
            raise ClientError(f"{k} must be one of {', '.join(allowed)}: {out[k]!r}")
    return out


def merge_lines(existing: list[dict], changes: list[dict]) -> list[dict]:
    """The whole lines list to save (Estimate Line is a child table, so a save sends every row). Existing rows keep
    their row name, their input fields and any provisional sum; rates and amounts are left out, the server refills
    them. A change with "row" updates that row; one without is appended."""
    rows = [{k: r[k] for k in (*KEEP_FIELDS, *LINE_FIELDS) if k in r} for r in existing]
    by_name = {r["name"]: r for r in rows if r.get("name")}
    for ch in changes:
        if not isinstance(ch, dict):
            raise ClientError(f"a line change must be an object: {ch!r}")
        if "row" in ch:
            if ch["row"] not in by_name:
                raise ClientError(f"no line row {ch['row']!r} on this Estimate")
            by_name[ch["row"]].update(clean_line(ch, new=False))
        else:
            rows.append(clean_line(ch, new=True))
    return rows


def new_estimate(job_ref: str, title: str, revision: int = 0) -> dict:
    """A new Draft Estimate with no lines. Markups and customer are the estimator's, set in the form."""
    if not job_ref or not title:
        raise ClientError("a new Estimate needs a job ref and a title")
    return {"job_ref": job_ref, "job_title": title, "revision": int(revision), "status": "Draft", "lines": []}


def summary(doc: dict) -> dict:
    """An Estimate as Claude reads it back: status, the server's totals, and each line with its row name."""
    out = {k: doc.get(k) for k in SHOW_EST}
    out["lines"] = [{k: ln.get(k) for k in SHOW_LINE} for ln in doc.get("lines") or []]
    return out


# ---------------------------------------------------------------- pure: the requests

def rest_request(op: str, **a) -> tuple[str, str, dict | None]:
    """(HTTP method, path with query, JSON body) for one operation over Frappe REST v1."""
    est = "/api/resource/Estimate"
    if op == "build_ups":
        q = urllib.parse.urlencode({"fields": json.dumps(["name", "title", "unit", "version"]),
                                    "filters": json.dumps([["disabled", "=", 0]]), "limit_page_length": 0,
                                    "order_by": "name asc"})
        return "GET", f"/api/resource/Build-up?{q}", None
    if op == "get":
        return "GET", f"{est}/{urllib.parse.quote(a['name'])}", None
    if op == "create":
        return "POST", est, a["data"]
    if op == "update":
        return "PUT", f"{est}/{urllib.parse.quote(a['name'])}", a["data"]
    raise ValueError(op)


def mcp_request(op: str, rid: int = 1, **a) -> dict:
    """The JSON-RPC body for one operation over Frappe's built-in MCP server (tools/call)."""
    if op == "build_ups":
        tool, args = "list_documents", {"doctype": "Build-up", "fields": ["name", "title", "unit", "version"],
                                        "filters": {"disabled": 0}, "order_by": "name asc", "limit": 500}
    elif op == "get":
        tool, args = "get_document", {"doctype": "Estimate", "name": a["name"]}
    elif op == "create":
        tool, args = "create_document", {"doctype": "Estimate", "data": a["data"]}
    elif op == "update":
        tool, args = "update_document", {"doctype": "Estimate", "name": a["name"], "data": a["data"]}
    else:
        raise ValueError(op)
    return {"jsonrpc": "2.0", "id": rid, "method": "tools/call", "params": {"name": tool, "arguments": args}}


def mcp_result(resp: dict):
    """The tool's value from a tools/call answer; ClientError with the server's message on a refusal."""
    if "error" in resp:
        raise ClientError(resp["error"].get("message", "MCP error"))
    res = resp.get("result") or {}
    if res.get("isError"):
        raise ClientError(" ".join(c.get("text", "") for c in res.get("content", [])).strip() or "tool failed")
    val = res.get("structuredContent")
    if isinstance(val, dict) and "documents" in val:
        return val["documents"]
    return val


def rest_error(body: str) -> str:
    """The server's message from a Frappe REST error body (exception and _server_messages), no traceback."""
    try:
        data = json.loads(body)
    except ValueError:
        return body[:300]
    msgs = []
    for m in json.loads(data.get("_server_messages") or "[]"):
        try:
            msgs.append(json.loads(m).get("message", m))
        except (ValueError, AttributeError):
            msgs.append(str(m))
    return "; ".join(msgs) or str(data.get("exception") or data.get("exc_type") or body[:300])


# ---------------------------------------------------------------- network (the estimator's machine only)

class Site:
    """One ERPNext site and the assistant user's API key (Claude's own user, W2.40). The secret is held, never printed
    or logged."""

    def __init__(self, url: str, key: str, secret: str, via: str = "rest"):
        if via not in ("rest", "mcp"):
            raise ClientError("via must be rest or mcp")
        self.url, self._auth, self.via, self._id = url.rstrip("/"), f"token {key}:{secret}", via, 0

    def __repr__(self):
        return f"Site({self.url!r}, via={self.via!r})"

    @classmethod
    def from_env(cls, via: str = "rest") -> "Site":
        missing = [k for k in ENV if not os.environ.get(k)]
        if missing:
            raise ClientError(f"set {', '.join(missing)} (Claude's own assistant user's API key, not the "
                              "estimator's; never in git or chat)")
        return cls(*(os.environ[k] for k in ENV), via=via)

    def _http(self, method: str, path: str, body) -> dict:
        req = urllib.request.Request(self.url + path, method=method,
                                     data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": self._auth, "Accept": "application/json",
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            raise ClientError(f"HTTP {e.code}: {rest_error(e.read().decode(errors='replace'))}") from None

    def call(self, op: str, **a):
        if self.via == "mcp":
            self._id += 1
            return mcp_result(self._http("POST", MCP_PATH, mcp_request(op, self._id, **a)))
        return self._http(*rest_request(op, **a)).get("data")


def list_build_ups(site: Site) -> list[dict]:
    """The Build-ups Claude may put on a line: code, title, output unit, version (disabled ones left out)."""
    return site.call("build_ups")


def get_estimate(site: Site, name: str) -> dict:
    """An Estimate as the server holds it, trimmed by `summary`."""
    return summary(site.call("get", name=name))


def create_estimate(site: Site, job_ref: str, title: str, revision: int = 0) -> dict:
    """A new, empty Draft Estimate; returns its summary (its name is job_ref-Rrevision)."""
    return summary(site.call("create", data=new_estimate(job_ref, title, revision)))


def put_lines(site: Site, name: str, changes: list[dict]) -> dict:
    """Add or update Draft lines and save; the server prices them. Refused here if the Estimate is not Draft."""
    doc = site.call("get", name=name)
    if doc.get("status") != "Draft":
        raise ClientError(f"{name} is {doc.get('status')}: Claude writes Draft lines only")
    lines = merge_lines(doc.get("lines") or [], changes)
    return summary(site.call("update", name=name, data={"lines": lines}))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="app_client", description=__doc__.split("\n\n")[0])
    p.add_argument("--via", choices=("rest", "mcp"), default="rest")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build-ups")
    sub.add_parser("estimate").add_argument("name")
    n = sub.add_parser("new")
    n.add_argument("job_ref")
    n.add_argument("--title", required=True)
    n.add_argument("--revision", type=int, default=0)
    ln = sub.add_parser("lines")
    ln.add_argument("name")
    ln.add_argument("changes", help="JSON file: {\"lines\": [...]}")
    args = p.parse_args(argv)
    try:
        if args.cmd == "lines":
            try:
                with open(args.changes, encoding="utf-8") as f:
                    changes = json.load(f)
            except (OSError, ValueError) as e:
                raise ClientError(f"cannot read {args.changes}: {e}") from None
            if not isinstance(changes, dict) or not isinstance(changes.get("lines"), list):
                raise ClientError(f"{args.changes} must be {{\"lines\": [...]}}")
        site = Site.from_env(args.via)
        if args.cmd == "build-ups":
            out = list_build_ups(site)
        elif args.cmd == "estimate":
            out = get_estimate(site, args.name)
        elif args.cmd == "new":
            out = create_estimate(site, args.job_ref, args.title, args.revision)
        else:
            out = put_lines(site, args.name, changes["lines"])
    except ClientError as e:
        print(f"refused: {e}", file=sys.stderr)
        return 1
    print(json.dumps(out, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
