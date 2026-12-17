"""Test A pilot (W1.21, ADR 0007): one AI take-off run per tool on one job's drawings, through the tools' web APIs.

  python3 trial/testa.py meter                                  # Bidwright meter totals (tokens, dollars)
  python3 trial/testa.py bidwright --files DIR --out OUT        # key + model, upload, agent run, export
  python3 trial/testa.py oce --files DIR --out OUT [--sheets a.pdf,b.pdf]   # key + model, OCE's 5-step path, export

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
# Bidwright's agent is Claude Code; with the default 200k window it read a pack's drawing images faster than it could
# compact and stopped ("autocompact is thrashing", F-012, 16 Dec 2026). "[1m]" is Claude Code's name for the same
# model with its 1M window; the API model and price per token are the same.
BW_MODEL = MODEL + "[1m]"
STOP_USD = 90.0     # Florin, 16 Dec 2026: the Console's $100 limit is the only stop; this only guards a runaway run
ANSWER = ("No more information is available. Use your best judgement from the documents, note the assumption, "
          "and carry on with the take-off.")


ROOT = Path(".")   # the job folder: file names are paths below it (a pack can repeat a name in two folders)


def name(p: Path) -> str:
    return str(p.relative_to(ROOT)) if p.is_relative_to(ROOT) else p.name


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
        self.url, self.token, self.relogin = url, "", None   # relogin: a function that sets a fresh token

    def call(self, method: str, path: str, data=None, raw: bytes = None, ctype: str = "application/json",
             timeout: int = 300, _again: bool = True):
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
            if e.code == 401 and self.relogin and _again:   # a long run outlives OCE's login token
                self.relogin()
                return self.call(method, path, data, raw, ctype, timeout, _again=False)
            raise RuntimeError(f"{method} {path}: {e.code} {e.read()[:300]!r}") from None


def meter() -> dict:
    """Totals from the Bidwright meter (counts and dollars only)."""
    url = "https://" + erpnext_aws.hostname(erpnext_aws._find(erpnext_aws._ec2())["eip"]["PublicIp"],
                                            "bidwright-api") + "/meter/stats"
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


# US estimating units to the UK / NRM names the answer keys use (Florin, 16 Dec 2026): a label change, not tuning.
# Bidwright writes EA (each) and LS (lump sum); OCE writes pcs. A lump sum against a measured m2 stays a miss.
UNIT_MAP = {"ea": "nr", "each": "nr", "pcs": "nr", "pc": "nr", "ls": "item", "lsum": "item"}


def uk_unit(unit) -> str:
    u = str(unit or "").strip()
    return UNIT_MAP.get(u.lower(), u)


def write_csv(path: Path, rows: list) -> None:
    """The judge's input shape: section, description, quantity, unit (builders-takeoff evals/run.py)."""
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["section", "description", "quantity", "unit"])
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in ("section", "description", "quantity")} | {"unit": uk_unit(r.get("unit"))})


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


UK_UOMS = ["M", "M2", "M3", "NR", "ITEM", "KG", "T", "LS"]


def bidwright_setup(api: Api, catalog: list, source: str = "") -> dict:
    """Set-up for a UK job, as its makers' data model expects (Florin, 16 Dec 2026): the agent is held to each
    entity category's units (seeded imperial: EA, LF, SF ...; any other unit is silently replaced by the default),
    so Material and Subcontractor get metric units; org currency and time zone; one catalog of item TYPES
    (name, unit; no quantity, no price) linked to Material, never built from the job being run. Our earlier
    catalogs are deleted first, so the agent sees only this one. `source` names where the item types came from."""
    done = {}
    api.call("PATCH", "/settings", {"defaults": {"currency": "GBP", "timezone": "Europe/London",
                                                 "dateFormat": "DD/MM/YYYY"}})
    cats = api.call("GET", "/entity-categories")
    cats = cats if isinstance(cats, list) else cats.get("items", cats.get("categories", []))
    cat_ids = {}
    for c in cats:
        name = (c.get("name") or "").lower()
        if name in ("material", "materials", "subcontractor", "subcontractors"):
            default = "M2" if name.startswith("material") else "ITEM"
            api.call("PATCH", f"/entity-categories/{c['id']}", {"validUoms": UK_UOMS, "defaultUom": default})
            cat_ids[name] = c["id"]
    done["categories"] = sorted(cat_ids)
    cl = api.call("GET", "/catalogs")
    cl = cl if isinstance(cl, list) else cl.get("items", cl.get("catalogs", []))
    for c in cl:   # only one of our catalogs at a time: the agent searches every catalog in the org
        if (c.get("name") or "").startswith(("UK item types", "UK house item types")):
            api.call("DELETE", f"/catalogs/{c['id']}")
    cat = api.call("POST", "/catalogs", {"name": f"UK item types ({source})", "kind": "materials",
                                          "description": "Item types and units only; no quantities or prices"})
    for i, (nm, unit) in enumerate(catalog):
        api.call("POST", f"/catalogs/{cat['id']}/items", {"name": nm, "unit": unit, "code": f"UK{i + 1:03d}"})
    mat = next((v for k, v in cat_ids.items() if k.startswith("material")), None)
    if mat:
        api.call("PATCH", f"/entity-categories/{mat}", {"itemSource": "catalog", "catalogId": cat["id"]})
    done.update(catalog_id=cat["id"], catalog_items=len(catalog), catalog_source=source)
    return done


def _resumable(out: Path) -> dict | None:
    """A saved run that started its agent but never ended, so it can be rejoined, else None."""
    try:
        run = json.loads((out / "run.json").read_text())
    except (OSError, ValueError):
        return None
    return run if run.get("project_id") and run.get("started") and not run.get("ended") else None


def _bidwright_start(api, files: list, project_name: str, catalog: list | None, source: str) -> dict:
    """Set up, upload the package, wait for ingestion and start the agent. Returns the run record."""
    run = {"tool": "bidwright", "model": BW_MODEL, "files": [name(p) for p in files], "meter_before": meter()}
    if catalog is not None:
        run["setup"] = bidwright_setup(api, catalog, source)
    fields = {"projectName": project_name, "packageName": project_name, "location": "United Kingdom",
              "fileManifest": json.dumps([{"index": i, "relativePath": name(p)} for i, p in enumerate(files)])}
    body, ctype = multipart(fields, [("file", p) for p in files])
    up = api.call("POST", "/ingestion/package", raw=body, ctype=ctype, timeout=900)
    pid = up["project"]["id"]
    run.update(project_id=pid, uploaded=time.time())
    while True:
        st = api.call("GET", f"/projects/{pid}/ingestion-status")
        if st.get("status") in ("ready", "review", "quoted", "estimating"):
            break
        if st.get("status") in ("failed", "error"):
            raise RuntimeError(f"ingestion {st.get('status')}")
        time.sleep(20)
    run["ingested"] = time.time()
    start = api.call("POST", "/api/cli/start", {"projectId": pid, "runtime": "claude-code", "model": BW_MODEL})
    run.update(session=start.get("sessionId"), started=time.time(), answers=0)
    return run


def bidwright(files: list, out: Path, project_name: str, catalog: list | None = None, source: str = "") -> dict:
    import bidwright_users as BU
    out.mkdir(parents=True, exist_ok=True)
    ssm = erpnext_aws._ssm()
    stored = BU.load_passwords(ssm)
    api = Api(BU.api_url())

    def login():
        api.token = ""
        api.token = api.call("POST", "/api/auth/login", {"email": BU.email(BU.ADMIN),
                                                         "password": stored[BU.email(BU.ADMIN)]}, _again=False)["token"]
    login()
    api.relogin = login
    api.call("PATCH", "/settings", {"integrations": {
        "anthropicKey": _key(), "agentRuntime": "claude-code", "agentModel": BW_MODEL, "llmModel": MODEL,
        "documentExtractionProvider": "local",
        "autoReview": False}})   # its own review pass after the build: ~8 min and ~15% of the cost, build unchanged
    run = _resumable(out)
    if run:   # our poller died mid-run (container restart); the agent kept going on the server: rejoin it
        pid = run["project_id"]
        run["resumed"] = run.get("resumed", 0) + 1
    else:
        run = _bidwright_start(api, files, project_name, catalog, source)
        pid = run["project_id"]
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


def points_per_metre(ratio) -> float | None:
    """OCE's scale for 1:N in PDF points per metre (its frontend's scale helper): 72 / (0.0254 * N)."""
    try:
        n = float(ratio)
    except (TypeError, ValueError):
        return None
    return 72 / (0.0254 * n) if n > 0 else None


def _retry(fn, tries: int = 4, wait: int = 60):
    """Call fn; on OCE's rate limit (429) wait and try again."""
    for k in range(tries):
        try:
            return fn()
        except RuntimeError as e:
            if " 429 " not in str(e) or k == tries - 1:
                raise
            time.sleep(wait)


def _plan_read(api: Api, pid: str, doc_id: str, page: int, ppu, tries: int = 3) -> dict:
    """One vision read of one page; a run that fails as provider_unavailable (timeout, dropped connection) is
    started again after 60, 120 s (the 3 F-012 sheets of the first pilot)."""
    for k in range(tries):
        r = _retry(lambda: api.call("POST", "/api/v1/takeoff/plan-read/", {
            "project_id": pid, "document_id": doc_id, "page": page, "mode": "full",
            "scale_pixels_per_unit": ppu, "do_cost_match": False}))
        while r.get("status") not in ("review", "failed", "accepted", "done"):
            time.sleep(10)
            r = api.call("GET", f"/api/v1/takeoff/plan-read/runs/{r['id']}")
        r["tries"] = k + 1
        if r.get("status") != "failed" or r.get("failure_reason") not in ("provider_unavailable", "rate_limited"):
            return r
        time.sleep(60 * (k + 1))
    return r


def oce_uk_setup(api: Api) -> dict:
    """OCE's own onboarding for a UK user (Florin, 16 Dec 2026): region UK_GBP (GBP, NRM, its cost database) and
    the open CWICR UK cost database loaded. Its UK pack (NRM, VAT, CIS, metric units) needs no switch: it applies to
    projects with country GB. No model calls."""
    done = {}
    for key, method, path, body, tmo in (
            ("provision", "POST", "/api/v1/onboarding/provision", {"region": "UK_GBP", "demo_ids": []}, 900),
            ("cwicr", "POST", "/api/v1/costs/load-cwicr/UK_GBP", None, 1800),
            ("loaded", "GET", "/api/v1/costs/loaded-databases/", None, 120)):
        try:
            done[key] = str(api.call(method, path, body, timeout=tmo))[:300]
        except RuntimeError as e:
            done[key + "_error"] = str(e)[:200]
    return done


def oce_estimator(api: Api, pid: str, out: Path) -> dict:
    """OCE's AI estimator, every stage accepted as proposed (its UI asks a person at each stage): confirmed
    measurements grouped, matched to the UK catalogue, groups at or above its UI's default confidence (0.78)
    confirmed, applied to a new BOQ, BOQ read back. Tries catalogue id GB_LONDON, then UK_GBP (its loader and its
    estimator name the UK base differently)."""
    res = {}
    for cat in ("GB_LONDON", "UK_GBP"):
        r = {"catalogue": cat}
        try:
            rid = api.call("POST", "/api/v1/ai-estimator/runs", {"project_id": pid, "source": "takeoff",
                                                                 "catalogue_id": cat, "currency": "GBP"},
                           timeout=900)["id"]
            for step, body in (("analyze", {"use_ai": True}),
                               ("confirm", {"stage": "source", "edits": {"catalogue_id": cat, "region": cat,
                                                                         "currency": "GBP"}}),
                               ("confirm", {"stage": "grouping"}), ("match", {"max_groups": 200}),
                               ("bulk-confirm", {"threshold": 0.78}), ("confirm", {"stage": "matching"})):
                try:
                    api.call("POST", f"/api/v1/ai-estimator/runs/{rid}/{step}", body, timeout=1800)
                except RuntimeError as e:
                    r.setdefault("errors", []).append(f"{step}: {str(e)[:150]}")
            groups = api.call("GET", f"/api/v1/ai-estimator/runs/{rid}/groups").get("groups", [])
            r["groups"] = len(groups)
            r["groups_confirmed"] = sum(1 for g in groups if g.get("status") == "confirmed")
            prev = api.call("GET", f"/api/v1/ai-estimator/runs/{rid}/preview")
            r["preview_positions"], r["can_apply"] = len(prev.get("positions", [])), prev.get("can_apply")
            rows = []
            try:
                api.call("POST", f"/api/v1/ai-estimator/runs/{rid}/confirm", {"stage": "assembly"}, timeout=900)
                app = api.call("POST", f"/api/v1/ai-estimator/runs/{rid}/apply", {"append": False}, timeout=900)
                r["applied"] = {k: app.get(k) for k in ("boq_id", "positions_created", "grand_total")}
                boq = api.call("GET", f"/api/v1/boq/boqs/{app['boq_id']}")
                rows = [{"section": "estimator BOQ", "description": ps.get("description", ""),
                         "quantity": ps.get("quantity"), "unit": ps.get("unit", "")} for ps in boq.get("positions", [])]
            except RuntimeError as e:
                r.setdefault("errors", []).append(f"apply: {str(e)[:150]}")
            if not rows:   # not applied: score the preview so the grouping still counts
                rows = [{"section": "estimator preview", "description": x.get("description", ""),
                         "quantity": x.get("quantity"), "unit": x.get("unit", "")} for x in prev.get("positions", [])]
            write_csv(out / "estimator-boq.csv", rows)
            r["rows"] = len(rows)
        except RuntimeError as e:
            r.setdefault("errors", []).append(str(e)[:150])
        res[cat] = r
        if r.get("groups_confirmed"):
            break
    return res


def oce(files: list, sheets: list, out: Path, project_name: str, uk: bool = False) -> dict:
    """OCE's whole take-off path for PDF drawings, every proposal accepted as it comes (no human edits):
    1 detect-scale per drawing (text layer), 2 vision plan-read per page with that scale, accept,
    3 recognize per page (offline vector detection) with that scale, accept each, 4 analyze (Claude on the text
    layer) per document, scope of works included, its items into a BOQ, 5 ai-estimator groups the accepted
    measurements (groups read back; applying them to a BOQ needs catalogue rates). CAD (DWG, IFC) steps do not apply: PDF only."""
    import oce_users as OU
    out.mkdir(parents=True, exist_ok=True)
    ssm = erpnext_aws._ssm()
    stored = OU.load_passwords(ssm)
    api = Api(OU.site_url())

    def login():
        api.token = ""
        api.token = api.call("POST", "/api/v1/users/auth/login/", {
            "email": OU.email(OU.ADMIN), "password": stored[OU.email(OU.ADMIN)]}, _again=False)["access_token"]
    login()
    api.relogin = login
    api.call("PATCH", "/api/v1/ai/settings/", {"anthropic_api_key": _key(), "preferred_model": "claude-sonnet",
                                               "model_overrides": {"anthropic": MODEL},
                                               "timeouts": {"anthropic": 600}})
    meta = api.call("GET", "/api/v1/takeoff/plan-read/meta")
    run = {"tool": "oce", "model": MODEL, "files": [name(p) for p in files], "sheets": sheets, "meta": meta,
           "steps": {}}
    if uk:
        run["setup"] = oce_uk_setup(api)
    pid = api.call("POST", "/api/v1/projects/", {"name": project_name, "project_code": "TESTA",
                                                 "currency": "GBP", "country_code": "GB", "locale": "en",
                                                 "description": "test A"} | ({"region": "UK", "classification_standard": "nrm"} if uk else {}))["id"]
    run.update(project_id=pid, docs={}, runs=[], started=time.time())
    for p in files:
        body, ctype = multipart({}, [("file", p)])
        try:
            d = _retry(lambda: api.call("POST", f"/api/v1/takeoff/documents/upload/?project_id={pid}", raw=body,
                                        ctype=ctype, timeout=600), wait=65)
        except RuntimeError as e:           # OCE refuses some PDFs ("Failed to parse PDF document"): skip, log
            run.setdefault("upload_failed", {})[name(p)] = str(e)[-160:]
            continue
        run["docs"][name(p)] = {"id": d["id"], "pages": d.get("pages")}
    _save(out, run)
    sheets = [x for x in sheets if x in run["docs"]]
    files = [p for p in files if name(p) in run["docs"]]
    # 1 scale
    for sheet in sheets:
        doc = run["docs"][sheet]
        try:
            sc = api.call("GET", f"/api/v1/takeoff/documents/{doc['id']}/detect-scale/")
            best = (sc or {}).get("best") or {}
        except RuntimeError as e:
            best = {"error": str(e)[:120]}
        doc["scale"] = {k: best.get(k) for k in ("ratio", "label", "confidence", "error")}
        doc["ppu"] = points_per_metre(best.get("ratio"))
    run["steps"]["scale_found"] = sum(1 for n in sheets if run["docs"][n]["ppu"])
    # 2 vision plan-read and 3 recognize, per page
    recog = 0
    for sheet in sheets:
        doc = run["docs"][sheet]
        for page in range(1, int(doc.get("pages") or 1) + 1):
            r = _plan_read(api, pid, doc["id"], page, doc["ppu"])
            row = {k: r.get(k) for k in ("id", "status", "failure_reason", "proposal_count", "model_used",
                                         "total_tokens", "cost_usd_estimate", "tries")} | {"sheet": sheet, "page": page}
            if r.get("status") == "review":
                row["accept"] = api.call("POST", f"/api/v1/takeoff/plan-read/runs/{r['id']}/accept",
                                         {"min_confidence": 0.0})
            q = "" if doc["ppu"] is None else f"&scale_pixels_per_unit={doc['ppu']}"
            try:
                rc = api.call("POST", f"/api/v1/takeoff/documents/{doc['id']}/recognize/?page={page}{q}")
                ids = [c["measurement_id"] for c in rc.get("candidates", []) if c.get("measurement_id")]
                for mid in ids:
                    api.call("POST", f"/api/v1/takeoff/measurements/{mid}/review/", {"action": "accept"})
                row["recognized"] = len(ids)
                recog += len(ids)
            except RuntimeError as e:
                row["recognize_error"] = str(e)[:160]
            run["runs"].append(row)
            print(json.dumps(row | {"accept": (row.get("accept") or {}).get("confirmed")}), flush=True)
            _save(out, run)
    run["steps"]["plan_read_confirmed"] = sum(int((x.get("accept") or {}).get("confirmed") or 0) for x in run["runs"])
    run["steps"]["recognized_accepted"] = recog
    # 4 analyze: Claude on each document's text layer, items into one BOQ
    elements = []
    for p in files:
        doc = run["docs"][name(p)]
        try:
            an = api.call("POST", f"/api/v1/takeoff/documents/{doc['id']}/analyze/", timeout=900)
            els = an.get("elements", [])
            doc["analyze"] = len(els)
            elements += [dict(e, document_name=name(p)) for e in els]
        except RuntimeError as e:
            doc["analyze_error"] = str(e)[:160]
    run["steps"]["analyze_items"] = len(elements)
    boq_rows = []
    try:
        boq = api.call("POST", "/api/v1/boq/boqs/", {"project_id": pid, "name": "Test A take-off",
                                                     "description": "analyze items, accepted as proposed"})
        items = [{"description": e.get("description") or "", "quantity": e.get("quantity") or 0,
                  "unit": e.get("unit") or "", "source": "takeoff",
                  "metadata": {"category": e.get("category"), "document": e.get("document_name")}} for e in elements]
        if items:
            api.call("POST", f"/api/v1/boq/boqs/{boq['id']}/positions/bulk/", {"items": items})
        full = api.call("GET", f"/api/v1/boq/boqs/{boq['id']}")
        for ps in full.get("positions", []):
            boq_rows.append({"section": "BOQ", "description": ps.get("description", ""),
                             "quantity": ps.get("quantity"), "unit": ps.get("unit", "")})
        run["steps"]["boq_positions"] = len(boq_rows)
    except RuntimeError as e:
        run["steps"]["boq_error"] = str(e)[:160]
        boq_rows = [{"section": f"analyze {e.get('document_name')}", "description": e.get("description", ""),
                     "quantity": e.get("quantity"), "unit": e.get("unit", "")} for e in elements]
    if uk:
        run["estimator"] = oce_estimator(api, pid, out)
    # 5 ai-estimator: group the accepted measurements (groups read back; applying them to a BOQ needs catalogue rates)
    try:
        est = api.call("POST", "/api/v1/ai-estimator/runs", {"project_id": pid, "source": "takeoff"}, timeout=900)
        api.call("POST", f"/api/v1/ai-estimator/runs/{est['id']}/confirm", {"stage": "source", "edits": {}},
                 timeout=900)
        groups = api.call("GET", f"/api/v1/ai-estimator/runs/{est['id']}/groups").get("groups", [])
        run["steps"]["estimator_groups"] = len(groups)
        write_csv(out / "estimator-groups.csv", [{"section": "ai-estimator", "description": g.get("description") or "",
                                                  "quantity": g.get("primary_quantity"), "unit": g.get("chosen_unit") or ""}
                                                 for g in groups])
    except (RuntimeError, AttributeError, TypeError) as e:
        run["steps"]["estimator_error"] = str(e)[:160]
    run["ended"] = time.time()
    exp = api.call("GET", f"/api/v1/takeoff/measurements/export/?project_id={pid}&format=json")
    names = {v["id"]: k for k, v in run["docs"].items()}
    ms = [dict(m, document_name=names.get(m.get("document_id"), "")) for m in exp.get("measurements", [])]
    m_rows = oce_rows(ms)
    write_csv(out / "measurements.csv", m_rows)
    write_csv(out / "boq.csv", boq_rows)
    est = out / "estimator-boq.csv"
    est_rows = list(csv.DictReader(open(est))) if uk and est.exists() else []
    rows = boq_rows + est_rows + [r for r in m_rows if r["quantity"] not in (None, "", 0)]
    write_csv(out / "takeoff.csv", rows)
    run.update(lines=len(rows), total_tokens=sum(int(x.get("total_tokens") or 0) for x in run["runs"]))
    _save(out, run)
    return run


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["meter", "bidwright", "oce"])
    ap.add_argument("--files", type=Path)
    ap.add_argument("--only", default="", help="comma list of file names to load (default: every PDF in --files)")
    ap.add_argument("--skip", default="", help="comma list of words: leave out files whose path has one")
    ap.add_argument("--sheets", default="", help="OCE: comma list of files to plan-read (default: all loaded)")
    ap.add_argument("--out", type=Path)
    ap.add_argument("--name", default="Test A pilot")
    ap.add_argument("--setup", type=Path, help="set-up run: JSON list of [item type, unit] for Bidwright; OCE: UK set-up")
    a = ap.parse_args(argv)
    if a.cmd == "meter":
        print(json.dumps(meter()))
        return
    global ROOT
    ROOT = a.files
    files = sorted(a.files.rglob("*.pdf"))
    if a.only:
        keep = set(a.only.split(","))
        files = [p for p in files if name(p) in keep or p.name in keep]
    if a.skip:
        files = [p for p in files if not any(w in name(p) for w in a.skip.split(","))]
    if a.cmd == "bidwright":
        cat = json.loads(a.setup.read_text()) if a.setup else None
        run = bidwright(files, a.out / "bidwright", a.name, cat, a.setup.stem if a.setup else "")
    else:
        sheets = a.sheets.split(",") if a.sheets else [name(p) for p in files]
        run = oce(files, sheets, a.out / "oce", a.name, uk=bool(a.setup))
    print(json.dumps({k: run.get(k) for k in ("tool", "status", "lines", "project_id")}))


if __name__ == "__main__":
    sys.exit(main())
