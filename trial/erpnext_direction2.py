"""Direction 2 (W2.8): the agent prices the mock jobs in ERPNext as the estimator, then plain code reads each
quotation back into estimate.json, checks it and scores it against the mock sent estimate.

  python3 trial/erpnext_direction2.py          # enter (find or create), read back, convert, check, score
  python3 trial/erpnext_direction2.py --plan   # what would be entered: systems, BOM lines, quotation lines; no network

The agent is Claude in a Claude Code session: it wrote these REST calls and ran them as the mock estimator user
(rule 6: no model on the server). Inputs are the same as direction 3's: evals/mock.v1.json (requests and their
mapping), evals/rates.mock.v1.json, evals/prelims.mock.v1.json. Every record it makes has the prefix W28- (codes)
or "W2.8 mock" (names, titles), so existing trial data is never touched. Re-runnable: each record is found first.
Quotations stay drafts (docstatus 0): never submitted, never emailed (rule 5). BOMs stay drafts too: a draft BOM
already costs its lines. The password comes from Parameter Store and is never printed (rule 7).
Outputs (not in git): trial/out/w28/<job>.quotation.json, <job>.estimate.json, scores.json.
Design: architecture/design/direction2.md.
"""
from __future__ import annotations

import json
import pathlib
import sys
from decimal import ROUND_HALF_UP, Decimal

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from builders_estimate.engine import dumps  # noqa: E402
from builders_estimate.erpnext_read import quotation_to_estimate  # noqa: E402
from builders_estimate.schema import load_json  # noqa: E402
from builders_estimate.score import score  # noqa: E402

USER = "estimator@example.com"
USERS_PARAM = "/builders-lab/erpnext-trial/users"
COMPANY = "Mock Interiors Ltd"
PREFIX = "W28-"
PRELIMS = "PRELIMS"
CUSTOMER = "W2.8 mock main contractor"
ITEM_GROUP = "Fit-out (mock)"           # made in W1.8; used, not changed
OUT = pathlib.Path(__file__).parent / "out" / "w28"
EVALS = ROOT / "evals"
# Our units -> the trial site's UOMs. Counted resources used in fractions (0.12 bags per m2) use "Nr (part)"
# (W1.8: Nos is whole-number). The site has no lump-sum UOM: "item" goes to Unit.
SALE_UOM = {"m": "Meter", "m2": "Square Meter", "nr": "Nos", "item": "Unit", "hour": "Hour"}
RESOURCE_UOM = {**SALE_UOM, "nr": "Nr (part)"}
PENNY = Decimal("0.01")


def money(x: Decimal) -> Decimal:
    return Decimal(x).quantize(PENNY, rounding=ROUND_HALF_UP)


def inputs() -> tuple[dict, dict, dict]:
    """The mock jobs, rate library and prelims (Decimal numbers)."""
    return (load_json(EVALS / "mock.v1.json"), load_json(EVALS / "rates.mock.v1.json"),
            load_json(EVALS / "prelims.mock.v1.json"))


def uplift(rates: dict) -> Decimal:
    """(1 + overheads %) x (1 + profit %). ERPNext has no markup on a BOM, so the agent types it into each rate."""
    m = rates["markups"]
    if m.get("show") != "in rates":
        raise SystemExit("only markups 'in rates' are entered (the mock library's choice)")
    return (1 + Decimal(m["overheads_pct"]) / 100) * (1 + Decimal(m["profit_pct"]) / 100)


def bom_lines(system: dict, resources: dict) -> list[dict]:
    """One BOM row per build-up line. BOM Item has no waste field (G02): waste is folded into the qty."""
    rows = []
    for ln in system["lines"]:
        r = resources[ln["resource"]]
        waste = Decimal(ln.get("waste_pct", 0)) if r["kind"] == "material" else Decimal(0)
        rows.append({"item_code": PREFIX + r["code"], "qty": Decimal(ln["qty_per_unit"]) * (1 + waste / 100),
                     "uom": RESOURCE_UOM[r["unit"]], "rate": Decimal(r["price"])})
    return rows


def plan(mock: dict, rates: dict, prelims: dict) -> dict:
    """What the agent enters, with no network: systems used, their BOM rows, and per job the quotation lines
    (ref, system, qty, UOM, request text) and the prelims at cost."""
    resources = {r["code"]: r for r in rates["resources"]}
    systems = {s["code"]: s for s in rates["systems"]}
    used, jobs = {}, {}
    for job in mock["jobs"]:
        req = job["request"]
        items = {it["ref"]: it for it in req["items"]}
        lines = []
        for m in req["mapping"]:
            it, sysm = items[m["item"]], systems[m["system"]]
            if it["unit"] != sysm["unit"]:
                raise SystemExit(f"{job['id']} {it['ref']}: unit {it['unit']} vs system {sysm['unit']}")
            used[sysm["code"]] = sysm
            lines.append({"ref": it["ref"], "system": sysm["code"], "qty": Decimal(it["qty"]),
                          "uom": SALE_UOM[it["unit"]], "text": it["description"]})
        cost = sum((Decimal(p["cost"]) for p in prelims["jobs"].get(job["id"], [])), Decimal(0))
        jobs[job["id"]] = {"lines": lines, "prelims_cost": cost,
                           "vat_note": req["request"].get("vat_treatment", "not confirmed")}
    return {"systems": {c: {"unit": s["unit"], "name": s["name"], "rows": bom_lines(s, resources)}
                        for c, s in sorted(used.items())},
            "resources": sorted({ln["resource"] for s in used.values() for ln in s["lines"]}),
            "jobs": jobs}


# ---------------------------------------------------------------- server steps (as the estimator)

def _num(x):
    return float(x) if isinstance(x, Decimal) else x


def enter_items(site, rates: dict, p: dict) -> list[str]:
    """Resources as non-stock purchase items costed at the mock price (valuation_rate); systems and prelims as
    non-stock sales items."""
    from erpnext_estimate import ensure
    made = []
    resources = {r["code"]: r for r in rates["resources"]}
    for code in p["resources"]:
        r = resources[code]
        _, new = ensure(site, "Item", [["name", "=", PREFIX + code]], {
            "item_code": PREFIX + code, "item_name": f"W2.8 mock: {r['name']}"[:140], "item_group": ITEM_GROUP,
            "stock_uom": RESOURCE_UOM[r["unit"]], "is_stock_item": 0, "is_purchase_item": 1, "is_sales_item": 0,
            "include_item_in_manufacturing": 1, "valuation_rate": _num(r["price"])})
        made += [PREFIX + code] if new else []
    sales = [(c, s["name"], SALE_UOM[s["unit"]]) for c, s in p["systems"].items()]
    sales.append((PRELIMS, "Preliminaries (mock)", "Unit"))
    for code, name, uom in sales:
        _, new = ensure(site, "Item", [["name", "=", PREFIX + code]], {
            "item_code": PREFIX + code, "item_name": f"W2.8 mock: {name}"[:140], "item_group": ITEM_GROUP,
            "stock_uom": uom, "is_stock_item": 0, "is_purchase_item": 0, "is_sales_item": 1})
        made += [PREFIX + code] if new else []
    return made


def enter_boms(site, p: dict) -> dict:
    """One draft BOM per system (a rate build-up for one unit), costed at valuation rate. Returns
    {system: {bom, total_cost, rows}} with ERPNext's own figures."""
    from erpnext_estimate import ensure
    out = {}
    for code, s in p["systems"].items():
        name, created = ensure(site, "BOM", [["item", "=", PREFIX + code], ["is_active", "=", 1],
                                             ["docstatus", "=", 0]], {
            "item": PREFIX + code, "company": COMPANY, "quantity": 1, "uom": SALE_UOM[s["unit"]], "currency": "GBP",
            "conversion_rate": 1, "is_active": 1, "is_default": 0, "with_operations": 0,
            "rm_cost_as_per": "Valuation Rate",
            "items": [{**{k: _num(v) for k, v in row.items()}} for row in s["rows"]]})
        bom = site.get("BOM", name)
        out[code] = {"bom": name, "created": created, "total_cost": bom.get("total_cost"),
                     "rows": [{"item_code": r["item_code"], "qty": r["qty"], "rate": r["rate"], "amount": r["amount"]}
                              for r in bom["items"]]}
    return out


def enter_customer(site) -> str:
    from erpnext_estimate import ensure
    name, _ = ensure(site, "Customer", [["name", "=", CUSTOMER]],
                     {"customer_name": CUSTOMER, "customer_type": "Company"})
    return name


def quotation_doc(job_id: str, jp: dict, boms: dict, up: Decimal, customer: str) -> dict:
    """The draft quotation the agent types: one line per mapped item, rate = ERPNext BOM cost x uplift to the
    penny; one prelims line. The bill ref goes at the start of the description (no ref field, G01)."""
    rows = [{"item_code": PREFIX + ln["system"], "qty": _num(ln["qty"]), "uom": ln["uom"],
             "rate": _num(money(Decimal(str(boms[ln["system"]]["total_cost"])) * up)),
             "description": f"{ln['ref']}: {ln['text']}"} for ln in jp["lines"]]
    if jp["prelims_cost"]:
        rows.append({"item_code": PREFIX + PRELIMS, "qty": 1, "uom": "Unit",
                     "rate": _num(money(jp["prelims_cost"] * up)), "description": "Preliminaries (mock)"})
    return {"quotation_to": "Customer", "party_name": customer, "company": COMPANY, "order_type": "Sales",
            "title": f"W2.8 mock {job_id} estimate", "transaction_date": "2026-12-08", "valid_till": "2027-01-07",
            "currency": "GBP", "selling_price_list": "Standard Selling", "ignore_pricing_rule": 1,
            "terms": f"VAT: {jp['vat_note']} (mock). Draft for an estimator to check, not sent.",
            "items": rows, "docstatus": 0}


def enter_quotation(site, job_id: str, doc: dict) -> tuple[str, bool]:
    """Find the draft by title, else insert it as a draft. Never submitted."""
    found = site.first("Quotation", [["title", "=", doc["title"]], ["docstatus", "=", 0]])
    if found:
        return found, False
    return site.insert("Quotation", doc)["name"], True


def run(site) -> dict:
    mock, rates, prelims = inputs()
    p, up = plan(mock, rates, prelims), uplift(rates)
    res = {"user": USER, "items_created": enter_items(site, rates, p)}
    boms = enter_boms(site, p)
    res["boms"] = {c: {k: v for k, v in b.items() if k != "rows"} for c, b in boms.items()}
    customer = enter_customer(site)
    OUT.mkdir(parents=True, exist_ok=True)
    res["jobs"] = {}
    for job in mock["jobs"]:
        jid = job["id"]
        name, created = enter_quotation(site, jid, quotation_doc(jid, p["jobs"][jid], boms, up, customer))
        q = site.get("Quotation", name)                                  # the read-back: plain code from here
        (OUT / f"{jid}.quotation.json").write_text(json.dumps(q, indent=1, default=str))
        est, problems = quotation_to_estimate(q, job["request"], prefix=PREFIX, prelims_items=(PRELIMS,))
        row = {"quotation": name, "created": created, "docstatus": q["docstatus"], "status": q.get("status"),
               "net_total": q["net_total"], "problems": problems}
        if est is not None:
            (OUT / f"{jid}.estimate.json").write_text(dumps(est))
            s = score(est, job["sent"], job["matches"] or None)
            row["score"] = {"price_delta_pct": str(round(s.price_delta_pct, 2)), "matched": s.matched,
                            "missed": s.missed, "extra": s.extra,
                            "rate_delta_pct": None if s.rate_delta_pct is None else str(round(s.rate_delta_pct, 2)),
                            "qty_delta_pct": None if s.qty_delta_pct is None else str(round(s.qty_delta_pct, 2))}
        res["jobs"][jid] = row
    (OUT / "scores.json").write_text(json.dumps(res, indent=1, default=str))
    return res


def main() -> None:
    if "--plan" in sys.argv:
        print(dumps(plan(*inputs())), end="")
        return
    sys.path.insert(0, str(pathlib.Path(__file__).parent))
    import erpnext_aws
    from erpnext_estimate import Site
    pw = json.loads(erpnext_aws._ssm().get_parameter(Name=USERS_PARAM, WithDecryption=True)
                    ["Parameter"]["Value"])[USER]
    site = Site(erpnext_aws._site(), USER, pw)
    del pw
    print(json.dumps(run(site), indent=1, default=str))


if __name__ == "__main__":
    main()
