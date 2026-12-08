"""Direction 2 blind (W2.22): the small tool a fresh reader (Claude, a headless `claude -p` run on the developer's
plan, rule 6) calls to price a mock job in ERPNext, choosing the ERPNext items itself.

  python3 trial/erpnext_tool.py items [--plan]                 # the firm's systems as ERPNext items (W28-EST-*)
  python3 trial/erpnext_tool.py quote JOB --lines L.json [--plan]  # check the lines, then make or replace the draft
  python3 trial/erpnext_tool.py read JOB                       # the draft quotation "W2.22 <JOB>" as JSON
  python3 trial/erpnext_tool.py record OUT.json                # all five read back into a recording (not for the reader)

Plain code; the reader only chooses. `items` lists each system item: code, name, UOM, our unit, the sell rate and
the build-up of its draft BOM (made in W2.8). `quote` checks the reader's lines against the job's bill or schedule
(every bill item once, every clause used, the item's unit = the bill unit, a case C qty stated in its clause), then
makes one draft quotation "W2.22 <JOB>": per priced line the item, the qty, rate = BOM total_cost x (1 + 8%) x
(1 + 6%) to the penny (as W2.8), description "<ref>: <text>"; one prelims line at cost x the same uplift; and in
the terms the VAT note and one "Not priced: <ref> (<status>[, <item>][, to <who>]): <text>" per item not quoted
(as W2.8 left unpriced items out of the quotation, G01: no field for them). --plan: no network; rates from the
local library build-ups, not ERPNext's BOMs.

Lines file: {"job": "J-005", "lines": [
  {"ref": "F/01", "item_code": "W28-EST-LINDD", "qty": 210, "unit": "m2", "text": "dry lining"},
  {"ref": "2.2", "item_code": "W28-EST-PAR92D", "qty": 112, "unit": "m2", "qty_text": "one hundred and twelve
   square metres", "text": "plant room enclosure"},
  {"ref": "F/05", "status": "unmapped", "note": "bulkhead in m2, system per m: measure in m run?", "to": "estimator"},
  {"ref": "2.3", "status": "to measure", "item_code": "W28-EST-LINDD", "unit": "m2", "note": "take off A-201"},
  {"ref": "1", "status": "note", "note": "two phases, five weeks"}]}
Status of a line without one: "priced". Others: "unmapped", "to measure", "excluded", "provisional", "note" (a
case C clause with no item). Case C refs are the clause ref, or "<clause>/a", "/b".

Records: one draft quotation per job, title "W2.22 <JOB>", customer "W2.8 mock main contractor" (W2.8's, used, not
changed). Items and BOMs are W2.8's, read only. Never submitted, never emailed (rule 5). The password comes from
Parameter Store inside this script and is never printed (rule 7). Design: architecture/design/direction2.md#blind-run.
"""
from __future__ import annotations

import json
import pathlib
import sys
from decimal import Decimal

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))
from builders_estimate.engine import dumps  # noqa: E402
from builders_estimate.run import latest, versions  # noqa: E402
from builders_estimate.schedule import _check_qty, clause_of  # noqa: E402
from builders_estimate.schema import load_json  # noqa: E402
from erpnext_direction2 import (COMPANY, CUSTOMER, PREFIX, PRELIMS, SALE_UOM, USER, USERS_PARAM,  # noqa: E402
                                bom_lines, money, uplift)

EVALS = ROOT / "evals"
TITLE = "W2.22 {job}"
JOBS = ("J-005", "J-006", "J-007", "J-008", "J-009")
STATUSES = ("priced", "unmapped", "to measure", "excluded", "provisional", "note")
UOM_UNIT = {v: k for k, v in SALE_UOM.items()}
KEEP = ("name", "doctype", "docstatus", "status", "title", "owner", "party_name", "company", "currency",
        "transaction_date", "net_total", "grand_total", "discount_amount", "terms")
KEEP_ROW = ("idx", "item_code", "item_name", "description", "qty", "uom", "rate", "amount")


def job_input(jid: str) -> dict:
    """The mock job (bill or schedule) from the eval files, the latest prelims and the library."""
    for p in versions(EVALS, "mock"):
        for job in load_json(p)["jobs"]:
            if job["id"] == jid:
                prelims = load_json(latest(EVALS, "prelims.mock"))["jobs"].get(jid, [])
                return {"job": job, "prelims_cost": sum((Decimal(x["cost"]) for x in prelims), Decimal(0)),
                        "rates": load_json(latest(EVALS, "rates.mock"))}
    raise SystemExit(f"no mock job {jid}")


def offline_items(rates: dict) -> dict:
    """The system items as W2.8 entered them, costed from the local library (each BOM row to the penny, as ERPNext
    rounds it). Only for --plan: a live run reads ERPNext's own BOM total_cost."""
    resources = {r["code"]: r for r in rates["resources"]}
    out = {}
    for s in rates["systems"]:
        rows = bom_lines(s, resources)
        out[PREFIX + s["code"]] = {
            "name": s["name"], "uom": SALE_UOM[s["unit"]], "unit": s["unit"],
            "cost": sum((money(r["qty"] * r["rate"]) for r in rows), Decimal(0)),
            "build_up": [f"{r['item_code']} {r['qty'].normalize()} {r['uom']}" for r in rows]}
    return out


def live_items(site) -> dict:
    """The W28-EST-* items and their active draft BOMs on the site (read only)."""
    out = {}
    for it in site.find("Item", [["name", "like", PREFIX + "EST-%"]], ("name", "item_name", "stock_uom")):
        out[it["name"]] = {"name": it["item_name"].removeprefix("W2.8 mock: "), "uom": it["stock_uom"],
                           "unit": UOM_UNIT.get(it["stock_uom"]), "cost": None, "build_up": []}
    for b in site.find("BOM", [["item", "like", PREFIX + "EST-%"], ["is_active", "=", 1], ["docstatus", "=", 0]],
                       ("name", "item", "total_cost")):
        if b["item"] in out and out[b["item"]]["cost"] is None:
            bom = site.get("BOM", b["name"])
            names = [str(r.get("item_name") or r["item_code"]).removeprefix("W2.8 mock: ") for r in bom["items"]]
            out[b["item"]].update(cost=Decimal(str(b["total_cost"])), bom=b["name"],
                                  build_up=[f"{n} {r['qty']} {r['uom']}" for n, r in zip(names, bom["items"])])
    return out


def item_list(items: dict, up: Decimal) -> list[dict]:
    """What `items` prints: no cost price, only the sell rate a quote line gets."""
    return [{"item_code": c, "name": i["name"], "uom": i["uom"], "unit": i["unit"],
             "sell_rate": None if i["cost"] is None else str(money(i["cost"] * up)), "build_up": i["build_up"]}
            for c, i in sorted(items.items())]


def check_lines(job: dict, doc: dict, items: dict) -> list[str]:
    """The reader's lines against the job's bill (case B) or schedule (case C) and the items. Empty = fine."""
    out = []
    if doc.get("job") != job["id"]:
        out.append(f"lines file is for {doc.get('job')!r}, the job is {job['id']}")
    lines = doc.get("lines")
    if not isinstance(lines, list) or not lines:
        return out + ["no lines"]
    sched = job.get("schedule")
    bill = {it["ref"]: it for it in job["request"]["items"]} if sched is None else {}
    clauses = {c["ref"]: c["text"] for c in sched["clauses"]} if sched else {}
    seen = []
    for n, ln in enumerate(lines, 1):
        ref, st = ln.get("ref"), ln.get("status", "priced")
        where = f"line {n} ({ref})"
        if not isinstance(ref, str) or not ref:
            out.append(f"line {n}: no ref")
            continue
        seen.append(ref)
        if st not in STATUSES:
            out.append(f"{where}: status {st!r} is not one of {', '.join(STATUSES)}")
            continue
        if sched is None and ref not in bill:
            out.append(f"{where}: not an item in the bill")
            continue
        if sched is not None and clause_of(ref) not in clauses:
            out.append(f"{where}: clause {clause_of(ref)} is not in the schedule")
            continue
        if st == "note" and sched is None:
            out.append(f"{where}: 'note' is for a schedule clause with no item; a bill item is priced or not priced")
        code = ln.get("item_code")
        if code is not None and code not in items:
            out.append(f"{where}: item {code} is not a system item (see `items`)")
            continue
        unit = bill[ref]["unit"] if sched is None else ln.get("unit")
        if st == "priced":
            if code is None:
                out.append(f"{where}: priced, so it needs item_code")
                continue
            if items[code]["unit"] != unit:
                out.append(f"{where}: the bill or line unit is {unit}, item {code} is per {items[code]['unit']} "
                           f"(no unit conversion)")
            try:
                qty = Decimal(str(ln.get("qty")))
            except ArithmeticError:
                qty = None
            if qty is None or not qty.is_finite() or qty <= 0:
                out.append(f"{where}: priced, so it needs a qty above 0")
            elif sched is None and qty != Decimal(str(bill[ref]["qty"])):
                out.append(f"{where}: qty {qty} is not the bill's {bill[ref]['qty']} (never change the bill)")
            elif sched is not None:
                if not ln.get("qty_text"):
                    out.append(f"{where}: a schedule qty needs qty_text, the clause's own words for it")
                else:
                    e = {"qty": qty, "qty_text": ln["qty_text"], "unit": unit, "clause": clause_of(ref)}
                    out += _check_qty(where, e, clauses[clause_of(ref)])
        else:
            if not ln.get("note"):
                out.append(f"{where}: {st}, so it needs a note (the reason or the question)")
            if st == "to measure" and code is None:
                out.append(f"{where}: to measure, so it needs the item_code it will be priced as")
            elif st == "to measure" and items[code]["unit"] != unit:
                out.append(f"{where}: to measure in {unit}, item {code} is per {items[code]['unit']} (measure it in "
                           f"the item's unit)")
            elif st != "to measure" and code is not None:
                out.append(f"{where}: {st}, so it should have no item_code")
        if ln.get("to") not in (None, "estimator", "main contractor"):
            out.append(f"{where}: to is 'estimator' or 'main contractor'")
    out += [f"{r}: more than one line" for r in sorted({r for r in seen if seen.count(r) > 1})]
    if sched is None:
        out += [f"bill item {r}: no line (quote it, or say why not)" for r in bill if r not in seen]
    else:
        used = {clause_of(r) for r in seen}
        out += [f"clause {c}: no line (an item, or a note)" for c in clauses if c not in used]
    return out


def terms_text(vat: str, lines: list[dict]) -> str:
    """The VAT note and one 'Not priced: ...' paragraph per line not quoted (erpnext_read.terms_notes reads it)."""
    paras = [f"VAT: {vat} (mock). Draft for an estimator to check, not sent."]
    for ln in lines:
        st = ln.get("status", "priced")
        if st == "priced":
            continue
        head = ", ".join([st] + ([ln["item_code"]] if ln.get("item_code") else [])
                         + ([f"to {ln['to']}"] if ln.get("to") else []))
        note = " ".join(str(ln["note"]).split()).replace("Not priced:", "Not priced -")
        paras.append(f"Not priced: {ln['ref']} ({head}): {note}")
    return "".join(f"<p>{p}</p>" for p in paras)


def quotation_doc(job: dict, doc: dict, items: dict, up: Decimal, prelims_cost: Decimal) -> dict:
    """The draft quotation for checked lines. Rates are typed in by this code from the BOM cost (G04)."""
    sched = job.get("schedule")
    bill = {it["ref"]: it for it in job["request"]["items"]} if sched is None else {}
    rows = []
    for ln in doc["lines"]:
        if ln.get("status", "priced") != "priced":
            continue
        it = items[ln["item_code"]]
        text = " ".join(str(ln.get("text") or (bill[ln["ref"]]["description"] if bill else it["name"])).split())
        rows.append({"item_code": ln["item_code"], "qty": float(Decimal(str(ln["qty"]))), "uom": it["uom"],
                     "rate": float(money(it["cost"] * up)), "description": f"{ln['ref']}: {text}"})
    if prelims_cost:
        rows.append({"item_code": PREFIX + PRELIMS, "qty": 1, "uom": "Unit", "rate": float(money(prelims_cost * up)),
                     "description": "Preliminaries (mock)"})
    vat = (sched or job["request"]["request"]).get("vat_treatment", "not confirmed")
    return {"quotation_to": "Customer", "party_name": CUSTOMER, "company": COMPANY, "order_type": "Sales",
            "title": TITLE.format(job=job["id"]), "transaction_date": "2026-12-08", "valid_till": "2027-01-07",
            "currency": "GBP", "selling_price_list": "Standard Selling", "ignore_pricing_rule": 1,
            "terms": terms_text(vat, doc["lines"]), "items": rows, "docstatus": 0}


def trim(q: dict) -> dict:
    """A read-back trimmed to the fields the reader uses (as recorded/erpnext.mock.v1.json)."""
    return {**{k: q.get(k) for k in KEEP}, "items": [{k: r.get(k) for k in KEEP_ROW} for r in q.get("items", [])]}


# ---------------------------------------------------------------- server steps (as the estimator)

def site():
    import erpnext_aws
    from erpnext_estimate import Site
    pw = json.loads(erpnext_aws._ssm().get_parameter(Name=USERS_PARAM, WithDecryption=True)
                    ["Parameter"]["Value"])[USER]
    s = Site(erpnext_aws._site(), USER, pw)
    del pw
    return s


def find_draft(s, jid: str) -> str | None:
    return s.first("Quotation", [["title", "=", TITLE.format(job=jid)], ["docstatus", "=", 0]])


def put_quotation(s, jid: str, doc: dict) -> tuple[str, bool]:
    """Replace our own draft's lines and terms, or insert a new draft. Never submitted."""
    name = find_draft(s, jid)
    if name:
        s.update("Quotation", name, {"items": doc["items"], "terms": doc["terms"]})
        return name, False
    return s.insert("Quotation", doc)["name"], True


def record(s, out: pathlib.Path) -> dict:
    """The W2.8 recording's jobs unchanged plus the five W2.22 read-backs: a new recording file (never edits v1)."""
    v1 = json.loads((EVALS / "recorded" / "erpnext.mock.v1.json").read_text())  # floats kept as floats
    jobs = v1["jobs"]
    for jid in JOBS:
        name = find_draft(s, jid)
        if name is None:
            raise SystemExit(f"no draft quotation {TITLE.format(job=jid)}")
        jobs[jid] = trim(s.get("Quotation", name))
    rec = {"schema": "recorded.v1",
           "note": "Recorded read-backs of draft ERPNext v16 quotations on the mock trial site, trimmed to the fields "
                   "the reader uses. J-002 to J-004: W2.8's, copied unchanged from erpnext.mock.v1.json (mapping "
                   "from the request, not blind). J-005 to J-009: W2.22, a fresh blind reader chose the ERPNext "
                   "items and quantities itself through trial/erpnext_tool.py (blind). Made-up mock data only: mock "
                   "company, mock customer, example.com user, mock rates. Read by python3 -m builders_estimate.run. "
                   "Never edit: a new run is a new version file.",
           "option": v1["option"], "source": v1["source"], "recorded_on": "2026-12-08", "reader": v1["reader"],
           "blind": list(JOBS), "jobs": jobs}
    out.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
    return {j: {"name": q["name"], "docstatus": q["docstatus"], "net_total": q["net_total"]} for j, q in jobs.items()}


def main(argv: list[str] | None = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    plan = "--plan" in a
    a = [x for x in a if x != "--plan"]
    if not a or a[0] not in ("items", "quote", "read", "record"):
        print(__doc__.split("\n\n")[1], file=sys.stderr)
        return 2
    cmd = a[0]
    if cmd == "record":
        if len(a) != 2:
            print("record OUT.json", file=sys.stderr)
            return 2
        print(json.dumps(record(site(), pathlib.Path(a[1])), indent=1, default=str))
        return 0
    rates = load_json(latest(EVALS, "rates.mock"))
    up = uplift(rates)
    if cmd == "items":
        items = offline_items(rates) if plan else live_items(site())
        print(json.dumps(item_list(items, up), indent=1))
        return 0
    if len(a) < 2 or a[1] not in JOBS:
        print(f"{cmd} JOB: JOB is one of {', '.join(JOBS)}", file=sys.stderr)
        return 2
    jid = a[1]
    if cmd == "read":
        s = site()
        name = find_draft(s, jid)
        if name is None:
            print(f"no draft quotation {TITLE.format(job=jid)} yet", file=sys.stderr)
            return 1
        print(json.dumps(trim(s.get("Quotation", name)), indent=1, default=str))
        return 0
    if len(a) != 4 or a[2] != "--lines":
        print("quote JOB --lines LINES.json [--plan]", file=sys.stderr)
        return 2
    try:
        doc = json.loads(pathlib.Path(a[3]).read_text())
    except (OSError, ValueError) as e:
        print(f"cannot read the lines file: {e}", file=sys.stderr)
        return 1
    ji = job_input(jid)
    s = None if plan else site()
    items = offline_items(rates) if plan else live_items(s)
    problems = check_lines(ji["job"], doc, items)
    if problems:
        print("\n".join(f"- {p}" for p in problems), file=sys.stderr)
        print("nothing sent: fix the lines and run quote again", file=sys.stderr)
        return 1
    qdoc = quotation_doc(ji["job"], doc, items, up, ji["prelims_cost"])
    if plan:
        print(dumps(qdoc), end="")
        return 0
    name, created = put_quotation(s, jid, qdoc)
    q = s.get("Quotation", name)
    print(json.dumps({"quotation": name, "created": created, "docstatus": q["docstatus"], "status": q.get("status"),
                      "lines": len(q["items"]), "net_total": q["net_total"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
