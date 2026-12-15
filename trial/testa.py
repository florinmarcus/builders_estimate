"""Test A pilot (W1.21, ADR 0007): one AI take-off run per tool on one job's drawings, through the tools' web APIs.

  python3 trial/testa.py meter                                  # Bidwright meter totals (tokens, dollars)
  python3 trial/testa.py bidwright --files DIR --out OUT        # key + model, upload, agent run, export
  python3 trial/testa.py oce --files DIR --out OUT [--sheets a.pdf,b.pdf]   # key + model, upload, plan-read, export

The job's drawings and the outputs stay outside git (OUT is a folder on the laptop or in a scratch folder): only
job ids and counts go into the repo. The Claude key comes from Parameter Store (KEY_PARAM) and goes straight into
each tool's settings API; it is never printed or written to a file. Both tools use MODEL.

Each run writes OUT/<tool>/run.json (ids, start and end, status, counts, meter totals before and after) and
OUT/<tool>/takeoff.csv in the judge's input shape (section, description, quantity, unit).
"""
import argparse
import csv
import json
import mimetypes
import secrets
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import erpnext_aws

KEY_PARAM = "/builders-lab/estimate/anthropic-key"
MODEL = "claude-sonnet-5-5"
STOP_USD = 25.0     # about £20: stop a Bidwright run that runs away; the £10 check is made after the run (ADR 0007)
ANSWER = ("No more information is available. Use your best judgement from the documents, note the assumption, "
          "and carry on with the take-off.")


def _key() -> str:
    return erpnext_aws._ssm().get_parameter(Name=KEY_PARAM, WithDecryption=True)["Parameter"]["Value"]


def multipart(fields: dict, files: list) -> tuple:
    """Body and content type for a multipart form: plain fields, then (field, path) files."""
    boundary = "testa" + secrets.token_hex(12)
    out = []
    for name, value in fields.items():
        out += [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n".encode(),
                str(value).encode(), b"\r\n"]
    for name, path in files:
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        out += [f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{path.name}\"\r\n"
                f"Content-Type: {ctype}\r\n\r\n".encode(), path.read_bytes(), b"\r\n"]
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), "multipart/form-data; boundary=" + boundary


class Api:
    """JSON (and multipart) calls with a bearer token. Errors show the status and the start of the body."""

    def __init__(self, url: str):
        self.url, self.token = url, ""

    def call(self, method: str, path: str, data=None, raw: bytes = None, ctype: str = "application/json",
             timeout: int = 300):
        body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
        headers = {"Content-Type": ctype, "Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        req = urllib.request.Request(self.url + path, body, headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                got = r.read()
                return json.loads(got) if got else None
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{method} {path}: {e.code} {e.read()[:300]!r}") from None


def meter() -> dict:
    """Totals from the Bidwright meter (counts and dollars only)."""
    url = "https://" + erpnext_aws.hostname(erpnext_aws._find(erpnext_aws._ec2())["eip"]["PublicIp"],
                                            "bidwright-api") + "/meter/stats"
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


def write_csv(path: Path, rows: list) -> None:
    """The judge's input shape: section, description, quantity, unit (builders-takeoff evals/run.py)."""
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["section", "description", "quantity", "unit"])
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in ("section", "description", "quantity", "unit")})


def bidwright_rows(workspace: dict) -> list:
    """Worksheet items as take-off rows: worksheet name as section, item name and description, quantity, unit."""
    ws = workspace.get("workspace", workspace)
    rows = []
    for sheet in ws.get("worksheets") or []:
        for it in sheet.get("items") or []:
            words = " - ".join(x for x in (it.get("entityName"), it.get("description")) if x)
            rows.append({"section": sheet.get("name", ""), "description": words,
                         "quantity": it.get("quantity"), "unit": it.get("uom", "")})
    return rows


def oce_rows(measurements: list) -> list:
    """Plan-read measurements as take-off rows: sheet and page as section, annotation, value, unit."""
    rows = []
    for m in measurements:
        qty = m.get("count_value") if m.get("type") == "count" and m.get("count_value") is not None \
            else m.get("measurement_value")
        rows.append({"section": f"{m.get('document_name') or m.get('document_id', '')} p{m.get('page', '')}",
                     "description": m.get("annotation") or m.get("group_name", ""), "quantity": qty,
                     "unit": m.get("measurement_unit", "")})
    return rows


def _save(out: Path, run: dict) -> None:
    (out / "run.json").write_text(json.dumps(run, indent=1, default=str))


def bidwright(files: list, out: Path, project_name: str) -> dict:
    import bidwright_users as BU
    out.mkdir(parents=True, exist_ok=True)
    ssm = erpnext_aws._ssm()
    stored = BU.load_passwords(ssm)
    api = Api(BU.api_url())
    tok = api.call("POST", "/api/auth/login", {"email": BU.email(BU.ADMIN), "password": stored[BU.email(BU.ADMIN)]})
    api.token = tok["token"]
    api.call("PATCH", "/settings", {"integrations": {
        "anthropicKey": _key(), "agentRuntime": "claude-code", "agentModel": MODEL, "llmModel": MODEL,
        "documentExtractionProvider": "local"}})
    run = {"tool": "bidwright", "model": MODEL, "files": [p.name for p in files], "meter_before": meter()}
    fields = {"projectName": project_name, "packageName": project_name,
              "fileManifest": json.dumps([{"index": i, "relativePath": p.name} for i, p in enumerate(files)])}
    body, ctype = multipart(fields, [("file", p) for p in files])
    up = api.call("POST", "/ingestion/package", raw=body, ctype=ctype, timeout=900)
    pid = up["project"]["id"]
    run.update(project_id=pid, uploaded=time.time())
    _save(out, run)
    while True:
        st = api.call("GET", f"/projects/{pid}/ingestion-status")
        if st.get("status") in ("ready", "review", "quoted", "estimating"):
            break
        if st.get("status") in ("failed", "error"):
            raise RuntimeError(f"ingestion {st.get('status')}")
        time.sleep(20)
    run["ingested"] = time.time()
    start = api.call("POST", "/api/cli/start", {"projectId": pid, "runtime": "claude-code", "model": MODEL})
    run.update(session=start.get("sessionId"), started=time.time(), answers=0)
    _save(out, run)
    while True:
        time.sleep(30)
        st = api.call("GET", f"/api/cli/{pid}/status?mode=build_estimate")
        status = st.get("status")
        q = api.call("GET", f"/api/cli/{pid}/pending-question")
        if q and q.get("pending"):
            api.call("POST", f"/api/cli/{pid}/answer", {"answer": ANSWER, "questionId": q.get("questionId")})
            run["answers"] += 1
        usd = meter()["usd"] - run["meter_before"]["usd"]
        print(json.dumps({"status": status, "usd": round(usd, 3), "mins": round((time.time() - run["started"]) / 60)}),
              flush=True)
        if usd > STOP_USD:
            api.call("POST", f"/api/cli/{pid}/stop", {})
            run["stopped_at_usd"] = usd
            status = "stopped"
        if status in ("completed", "failed", "stopped", "none"):
            break
    run.update(status=status, ended=time.time(), meter_after=meter())
    rows = bidwright_rows(api.call("GET", f"/projects/{pid}/workspace"))
    write_csv(out / "takeoff.csv", rows)
    run["lines"] = len(rows)
    _save(out, run)
    return run


def oce(files: list, sheets: list, out: Path, project_name: str) -> dict:
    import oce_users as OU
    out.mkdir(parents=True, exist_ok=True)
    ssm = erpnext_aws._ssm()
    stored = OU.load_passwords(ssm)
    api = Api(OU.site_url())
    api.token = api.call("POST", "/api/v1/users/auth/login/", {"email": OU.email(OU.ADMIN),
                                                               "password": stored[OU.email(OU.ADMIN)]})["access_token"]
    api.call("PATCH", "/api/v1/ai/settings/", {"anthropic_api_key": _key(), "preferred_model": "claude-sonnet",
                                               "model_overrides": {"anthropic": MODEL}})
    meta = api.call("GET", "/api/v1/takeoff/plan-read/meta")
    run = {"tool": "oce", "model": MODEL, "files": [p.name for p in files], "sheets": sheets, "meta": meta}
    proj = api.call("POST", "/api/v1/projects/", {"name": project_name, "project_code": "TESTA-PILOT",
                                                  "currency": "GBP", "country_code": "GB", "locale": "en",
                                                  "description": "test A pilot"})
    pid = proj["id"]
    run.update(project_id=pid, docs={}, runs=[], started=time.time())
    for p in files:
        body, ctype = multipart({}, [("file", p)])
        for _ in range(5):
            try:
                d = api.call("POST", f"/api/v1/takeoff/documents/upload/?project_id={pid}", raw=body, ctype=ctype,
                             timeout=600)
                break
            except RuntimeError as e:
                if " 429 " not in str(e):
                    raise
                time.sleep(65)
        run["docs"][p.name] = {"id": d["id"], "pages": d.get("pages")}
    _save(out, run)
    for name in sheets:
        doc = run["docs"][name]
        for page in range(1, int(doc.get("pages") or 1) + 1):
            for _ in range(5):
                try:
                    r = api.call("POST", "/api/v1/takeoff/plan-read/", {
                        "project_id": pid, "document_id": doc["id"], "page": page, "mode": "full",
                        "scale_pixels_per_unit": None, "do_cost_match": False})
                    break
                except RuntimeError as e:
                    if " 429 " not in str(e):
                        raise
                    time.sleep(65)
            while r.get("status") not in ("review", "failed", "accepted", "done"):
                time.sleep(10)
                r = api.call("GET", f"/api/v1/takeoff/plan-read/runs/{r['id']}")
            run["runs"].append({k: r.get(k) for k in ("id", "status", "failure_reason", "proposal_count",
                                                      "model_used", "total_tokens", "cost_usd_estimate")}
                               | {"sheet": name, "page": page})
            print(json.dumps(run["runs"][-1]), flush=True)
            _save(out, run)
            if r.get("status") == "review":
                run["runs"][-1]["accept"] = api.call("POST", f"/api/v1/takeoff/plan-read/runs/{r['id']}/accept",
                                                     {"min_confidence": 0.0})
    run["ended"] = time.time()
    exp = api.call("GET", f"/api/v1/takeoff/measurements/export/?project_id={pid}&format=json")
    names = {v["id"]: k for k, v in run["docs"].items()}
    ms = [dict(m, document_name=names.get(m.get("document_id"), "")) for m in exp.get("measurements", [])]
    rows = oce_rows(ms)
    write_csv(out / "takeoff.csv", rows)
    run.update(lines=len(rows), total_tokens=sum(int(x.get("total_tokens") or 0) for x in run["runs"]))
    _save(out, run)
    return run


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["meter", "bidwright", "oce"])
    ap.add_argument("--files", type=Path)
    ap.add_argument("--only", default="", help="comma list of file names to load (default: every PDF in --files)")
    ap.add_argument("--sheets", default="", help="OCE: comma list of files to plan-read (default: all loaded)")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--name", default="Test A pilot")
    a = ap.parse_args(argv)
    if a.cmd == "meter":
        print(json.dumps(meter()))
        return
    files = sorted(a.files.glob("*.pdf"))
    if a.only:
        keep = set(a.only.split(","))
        files = [p for p in files if p.name in keep]
    if a.cmd == "bidwright":
        run = bidwright(files, a.out / "bidwright", a.name)
    else:
        sheets = a.sheets.split(",") if a.sheets else [p.name for p in files]
        run = oce(files, sheets, a.out / "oce", a.name)
    print(json.dumps({k: run.get(k) for k in ("tool", "status", "lines", "project_id")}))


if __name__ == "__main__":
    sys.exit(main())
