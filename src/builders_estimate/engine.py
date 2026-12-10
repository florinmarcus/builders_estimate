"""Build-up engine: price a request.json with a rate library into an estimate.json (W2.6, ADR 0008, 0011).
Plain code, standard library only, no model, no network.

  python3 -m builders_estimate.engine REQUEST.json --rates RATES.json -o OUT.json
      [--prelims PRELIMS.json] [--xlsx OUT.xlsx] [--quote OUT.txt] [--option "d3 v1"] [--job J-002]

REQUEST.json is a request.v1 file, or a mock.vN.json file with --job. The rules (the logic of the trial model
trial/estimate_model.py, in Decimal):

    cost per unit of a system = sum over its lines of
        material:           qty per unit x (1 + waste %) x price
        labour:             hours per unit x rate
        plant, subcontract: qty per unit x price (no waste)
    unit rate  = cost per unit x (1 + overheads %) x (1 + profit %), to 3 decimals (markups "in rates"),
                 or cost per unit to 3 decimals (markups "apart": overheads and profit become two totals)
    line total = qty x unit rate, to the penny
    prelims    = the job's lump sums (or a % of measured cost if none are given), marked up the same way
    materials to order: summed over the job first, then rounded up to whole packs (not per line)

A mapped item that cannot be priced (its system is not in the library, or the units differ) is never dropped: it
gets a "not priced" assumption (so the quote lists it) and a question. The command still writes the draft, prints a
NOT PRICED line per item not priced (that one, or an item the request leaves unpriced) and exits 3 (ADR 0020).
An output path that is an input, or used twice, is refused (exit 2).

Money is Decimal, rounded half up: unit rates to 3 decimals, amounts and totals to the penny (ADR 0026, as the
be_estimating app's pricing.py). Every number in the output has a trace entry saying where it came
from. The output is a draft for an estimator to check (rule 5). Design: architecture/design/engine.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from pathlib import Path

from builders_estimate.schema import check_estimate, check_estimate_against_request, check_request, load_json

PENNY = Decimal("0.01")
RATE_PLACES = Decimal("0.001")  # unit rates to 3 decimals, half up (ADR 0026; the app's pricing.py rate_places=3)
# Option names (W2.25, P83; ADR 0015): one name per option and version, the same in every case and from every command
# (pack, bill, schedule, takeoff, engine, runner). The case has its own column on the score sheet, so it is never in
# the name: a real job's row lines up with the mock rows. A new version of an option changes its name here.
OPTIONS = {"d3": "d3 v1", "d2": "d2 erpnext v1"}
HUNDRED = Decimal(100)
KINDS = ("material", "labour", "plant", "subcontract")
UNITS = ("m", "m2", "m3", "nr", "item", "hour", "week", "kg", "t")
SHOW = ("in rates", "apart")
MADE_BY = "builders_estimate.engine (plain code)"


class EngineError(ValueError):
    """The request, library or prelims cannot be priced; the message lists every problem."""


def D(x) -> Decimal:
    """A number as Decimal; floats through their text, so 0.1 stays 0.1."""
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        return Decimal(repr(x))
    return Decimal(x)


def money(x: Decimal) -> Decimal:
    """Round half up to the penny."""
    return D(x).quantize(PENNY, rounding=ROUND_HALF_UP)


def rate_round(x: Decimal) -> Decimal:
    """Round a unit rate half up to 3 decimals (ADR 0026)."""
    return D(x).quantize(RATE_PLACES, rounding=ROUND_HALF_UP)


def qround(x: Decimal, places: str = "0.001") -> Decimal:
    """Round a quantity half up (default 3 places)."""
    return D(x).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def packs_needed(need: Decimal, pack: Decimal) -> int:
    """Whole packs to buy for a need: the need divided by the pack size, rounded up. 0 need is 0 packs."""
    if pack <= 0:
        raise ValueError("pack size must be above 0")
    return int((D(need) / D(pack)).to_integral_value(rounding=ROUND_CEILING))


def _num(x) -> str:
    """Plain text of a number for formulas: no exponent, no trailing zeros past the point."""
    d = D(x)
    text = format(d, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _gbp(x) -> str:
    return f"£{money(x):,.2f}"


def _rate(x) -> str:
    return f"£{rate_round(x):,.3f}"


# ---- library and prelims ------------------------------------------------------------------------------------------

def check_library(lib: dict) -> list[str]:
    """Plain checks for a rates.v1 library: header, unique codes, kinds and units known, numbers not negative,
    every system line names a resource, waste only on materials. Empty list = fine."""
    out = []
    if not isinstance(lib, dict) or lib.get("schema") != "rates.v1":
        return ["library: schema field should be rates.v1"]
    for key in ("name", "version", "priced_on", "note", "markups", "resources", "systems"):
        if key not in lib:
            out.append(f"library: missing {key!r}")
    if out:
        return out
    mk = lib["markups"]
    if mk.get("show") not in SHOW:
        out.append(f"markups.show should be one of {', '.join(SHOW)}")
    for k in ("overheads_pct", "profit_pct"):
        if not isinstance(mk.get(k), (int, Decimal)) or mk[k] < 0:
            out.append(f"markups.{k} should be a number, 0 or more")
    if "prelims_default_pct" in lib and (not isinstance(lib["prelims_default_pct"], (int, Decimal))
                                         or lib["prelims_default_pct"] < 0):
        out.append("prelims_default_pct should be a number, 0 or more")
    res = {}
    for r in lib["resources"]:
        code = r.get("code", "?")
        if code in res:
            out.append(f"resources: code {code} is used more than once")
        res[code] = r
        if r.get("kind") not in KINDS:
            out.append(f"resources {code}: kind should be one of {', '.join(KINDS)}")
        if r.get("unit") not in UNITS:
            out.append(f"resources {code}: unit {r.get('unit')!r} is not one of {', '.join(UNITS)}")
        if not r.get("name"):
            out.append(f"resources {code}: needs a name")
        if not isinstance(r.get("price"), (int, Decimal)) or r["price"] < 0:
            out.append(f"resources {code}: price should be a number, 0 or more")
        if "pack" in r and (not isinstance(r["pack"], (int, Decimal)) or r["pack"] <= 0):
            out.append(f"resources {code}: pack should be above 0 (leave it out for no packs)")
    seen = set()
    for s in lib["systems"]:
        code = s.get("code", "?")
        if code in seen:
            out.append(f"systems: code {code} is used more than once")
        seen.add(code)
        if s.get("unit") not in UNITS:
            out.append(f"systems {code}: unit {s.get('unit')!r} is not one of {', '.join(UNITS)}")
        if not s.get("lines"):
            out.append(f"systems {code}: needs at least one line")
        for ln in s.get("lines", []):
            r = res.get(ln.get("resource"))
            if r is None:
                out.append(f"systems {code}: resource {ln.get('resource')!r} is not in resources")
                continue
            if not isinstance(ln.get("qty_per_unit"), (int, Decimal)) or ln["qty_per_unit"] < 0:
                out.append(f"systems {code} {r['code']}: qty_per_unit should be a number, 0 or more")
            w = ln.get("waste_pct", 0)
            if not isinstance(w, (int, Decimal)) or w < 0:
                out.append(f"systems {code} {r['code']}: waste_pct should be a number, 0 or more")
            elif w and r.get("kind") != "material":
                out.append(f"systems {code} {r['code']}: waste only applies to materials")
    return out


def job_prelims(prelims: dict | None, job: str) -> list[dict] | None:
    """The lump sums for one job from a prelims.v1 file, or None if the file or the job is not there."""
    if prelims is None:
        return None
    if prelims.get("schema") != "prelims.v1" or not isinstance(prelims.get("jobs"), dict):
        raise EngineError("prelims: schema field should be prelims.v1, with a jobs object")
    items = prelims["jobs"].get(job)
    if items is None:
        return None
    bad = [p for p in items if not p.get("code") or not p.get("name")
           or not isinstance(p.get("cost"), (int, Decimal)) or p["cost"] < 0]
    if bad:
        raise EngineError(f"prelims {job}: each item needs code, name and a cost of 0 or more")
    return items


# ---- pricing --------------------------------------------------------------------------------------------------

def build_up(system: dict, resources: dict, source: str) -> dict:
    """Cost of one unit of a system, unrounded, with one trace formula per line. Returns materials, labour, plant,
    subcontract, cost (their sum), labour hours, and lines [{resource, kind, qpu, gross, cost, formula, source}]."""
    out = {"material": Decimal(0), "labour": Decimal(0), "plant": Decimal(0), "subcontract": Decimal(0),
           "hours": Decimal(0), "lines": []}
    for ln in system["lines"]:
        r = resources[ln["resource"]]
        qpu, price = D(ln["qty_per_unit"]), D(r["price"])
        waste = D(ln.get("waste_pct", 0))
        gross = qpu * (1 + waste / HUNDRED)
        cost = gross * price
        out[r["kind"]] += cost
        if r["kind"] == "labour":
            out["hours"] += qpu
            formula = f"{_num(qpu)} h x {_gbp(price)}/h = £{_num(cost)}"
        elif waste:
            formula = f"{_num(qpu)} {r['unit']} x (1 + {_num(waste)}% waste) x {_gbp(price)}/{r['unit']} = £{_num(cost)}"
        else:
            formula = f"{_num(qpu)} {r['unit']} x {_gbp(price)}/{r['unit']} = £{_num(cost)}"
        note = f"; {ln['note']}" if ln.get("note") else ""
        out["lines"].append({"resource": r["code"], "kind": r["kind"], "qpu": qpu, "gross": gross, "cost": cost,
                             "formula": f"{r['code']} {r['name']}: {formula}",
                             "source": f"{source}, system {system['code']} v{system.get('version', 1)}{note}"})
    out["cost"] = out["material"] + out["labour"] + out["plant"] + out["subcontract"]
    return out


def _item_source(req: dict, item: dict) -> str:
    where = f"request {req['request']['id']} item {item['ref']}"
    if item.get("document"):
        where += f", {item['document']}" + (f" p{item['page']}" if item.get("page") else "")
    return where


def option_name(key: str) -> str:
    """The name an estimate and the score sheet give an option: d3 (our engine) or d2 (ERPNext), see OPTIONS."""
    return OPTIONS[key]


def price(request: dict, library: dict, prelims: dict | None = None, option: str = OPTIONS["d3"],
          version: int = 1) -> dict:
    """Price one checked request.json with a library into an estimate.json (a dict, numbers as Decimal).
    Raises EngineError if the request or library has problems, or no item can be priced."""
    problems = [f"request: {p}" for p in check_request(request)] + check_library(library)
    if problems:
        raise EngineError("; ".join(problems))
    head = request["request"]
    job = head["id"]
    lib_src = f"library {library['name']} v{library['version']} ({library['priced_on']})"
    resources = {r["code"]: r for r in library["resources"]}
    systems = {s["code"]: s for s in library["systems"]}
    items = {it["ref"]: it for it in request["items"]}
    mk = library["markups"]
    oh, pr = D(mk["overheads_pct"]), D(mk["profit_pct"])
    in_rates = mk["show"] == "in rates"
    uplift = (1 + oh / HUNDRED) * (1 + pr / HUNDRED)
    trace, lines, assumptions, questions = [], [], [], []

    def tr(ref, field, formula, source=lib_src):
        trace.append({"ref": ref, "field": field, "formula": formula, "source": source})

    need: dict[str, list[Decimal]] = {}  # resource -> [net qty, gross qty] over the job
    hours: dict[str, Decimal] = {}
    measured_cost = Decimal(0)
    for m in request["mapping"]:
        item = items[m["item"]]
        system = systems.get(m["system"])
        why = None
        if system is None:
            why = f"system {m['system']} is not in the library {library['name']} v{library['version']}"
        elif system["unit"] != item["unit"]:
            why = f"item is in {item['unit']}, system {system['code']} is per {system['unit']}"
        if why is not None:  # mapped but cannot be priced: a question and a "not priced" entry, never dropped
            questions.append({"item": item["ref"], "to": "estimator", "text": f"{why}: not priced"})
            assumptions.append({"item": item["ref"], "kind": "not priced",
                                "text": f"{item['description']}: not priced in this draft (mapped, but {why})"})
            continue
        ref, qty = item["ref"], D(item["qty"])
        bu = build_up(system, resources, lib_src)
        for b in bu["lines"]:
            tr(ref, f"build_up:{b['resource']}", b["formula"], b["source"])
            if b["kind"] == "material":
                acc = need.setdefault(b["resource"], [Decimal(0), Decimal(0)])
                acc[0] += b["qpu"] * qty
                acc[1] += b["gross"] * qty
            elif b["kind"] == "labour":
                hours[b["resource"]] = hours.get(b["resource"], Decimal(0)) + b["qpu"] * qty
        cost_rate = bu["cost"]
        measured_cost += cost_rate * qty
        tr(ref, "cost_rate", f"materials £{_num(bu['material'])} + labour £{_num(bu['labour'])} + plant "
                             f"£{_num(bu['plant'])} + subcontract £{_num(bu['subcontract'])} = £{_num(cost_rate)}")
        if in_rates:
            rate = rate_round(cost_rate * uplift)
            tr(ref, "unit_rate", f"cost £{_num(cost_rate)} x (1 + {_num(oh)}% overheads) x (1 + {_num(pr)}% "
                                 f"profit) = £{_num(cost_rate * uplift)}, to 3 decimals = {_rate(rate)}")
        else:
            rate = rate_round(cost_rate)
            tr(ref, "unit_rate", f"cost £{_num(cost_rate)}, to 3 decimals = {_rate(rate)} (overheads and profit "
                                 f"shown apart)")
        total = money(qty * rate)
        tr(ref, "qty", f"{_num(qty)} {item['unit']} as given", _item_source(request, item))
        tr(ref, "materials_per_unit", f"sum of material lines = £{_num(bu['material'])}, to the penny")
        tr(ref, "labour_hours_per_unit", f"sum of labour hours = {_num(bu['hours'])} h")
        tr(ref, "labour_per_unit", f"sum of labour lines = £{_num(bu['labour'])}, to the penny")
        tr(ref, "total", f"{_num(qty)} x {_rate(rate)} = {_gbp(total)}, to the penny")
        lines.append({"ref": ref, "system": system["code"], "description": item["description"], "qty": item["qty"],
                      "unit": item["unit"], "materials_per_unit": money(bu["material"]),
                      "labour_hours_per_unit": qround(bu["hours"]), "labour_per_unit": money(bu["labour"]),
                      "unit_rate": rate, "total": total, "confidence": m["confidence"]})
        if m["confidence"] != "sure":
            why = f": {m['why']}" if m.get("why") else ""
            assumptions.append({"item": ref, "kind": "mapping",
                                "text": f"mapped to {system['code']} ({m['confidence']}){why}"})
    if not lines:
        raise EngineError(f"{job}: no item could be priced")

    for u in request["unpriced"]:
        it = items[u["item"]]
        to = "main contractor" if re.search(r"\bask\b|\bmain contractor\b", u["reason"]) else "estimator"
        questions.append({"item": it["ref"], "to": to, "text": f"not priced: {u['reason']}"})
        assumptions.append({"item": it["ref"], "kind": "not priced",
                            "text": f"{it['description']}: not priced in this draft ({u['reason']})"})

    # prelims
    lumps = job_prelims(prelims, job)
    if lumps is None:
        pct = D(library.get("prelims_default_pct", 0))
        prelims_cost = measured_cost * pct / HUNDRED
        tr("prelims", "cost", f"{_num(pct)}% of measured cost £{_num(measured_cost)} = £{_num(prelims_cost)} "
                              f"(library default: no prelims given for {job})")
        questions.append({"to": "estimator", "text": f"prelims are a default {_num(pct)}% of measured cost: "
                                                     f"set the job's own prelims"})
    else:
        prelims_cost = Decimal(0)
        for p in lumps:
            prelims_cost += D(p["cost"])
            tr("prelims", f"item:{p['code']}", f"{p['name']}: £{_num(p['cost'])} at cost",
               f"prelims file, job {job}")
        tr("prelims", "cost", f"sum of {len(lumps)} lump sums = £{_num(prelims_cost)}", f"prelims file, job {job}")

    lines_total = sum((ln["total"] for ln in lines), Decimal(0))
    tr("totals", "lines", f"sum of {len(lines)} line totals = {_gbp(lines_total)}")
    if in_rates:
        prelims_total = money(prelims_cost * uplift)
        tr("totals", "prelims", f"£{_num(prelims_cost)} x (1 + {_num(oh)}%) x (1 + {_num(pr)}%), to the penny "
                                f"= {_gbp(prelims_total)}")
        overheads = profit = Decimal("0.00")
        tr("totals", "overheads", f"0: {_num(oh)}% overheads are in the unit rates and prelims")
        tr("totals", "profit", f"0: {_num(pr)}% profit is in the unit rates and prelims")
        assumptions.append({"kind": "pricing", "text": f"unit rates and prelims include overheads {_num(oh)}% and "
                                                        f"profit {_num(pr)}%, so overheads and profit are 0 here"})
    else:
        prelims_total = money(prelims_cost)
        overheads = money((lines_total + prelims_total) * oh / HUNDRED)
        profit = money((lines_total + prelims_total + overheads) * pr / HUNDRED)
        tr("totals", "prelims", f"£{_num(prelims_cost)}, to the penny = {_gbp(prelims_total)}")
        tr("totals", "overheads", f"({_gbp(lines_total)} + {_gbp(prelims_total)}) x {_num(oh)}% = {_gbp(overheads)}")
        tr("totals", "profit", f"({_gbp(lines_total)} + {_gbp(prelims_total)} + {_gbp(overheads)}) x {_num(pr)}% "
                               f"= {_gbp(profit)}")
    net = lines_total + prelims_total + overheads + profit
    tr("totals", "net_total", f"{_gbp(lines_total)} + {_gbp(prelims_total)} + {_gbp(overheads)} + {_gbp(profit)} "
                              f"= {_gbp(net)}")

    materials = []
    for code in sorted(need):
        r = resources[code]
        net_q, gross_q = need[code]
        if r.get("pack"):
            pack = D(r["pack"])
            n = packs_needed(gross_q, pack)
            order = qround(n * pack)
            pack_txt = f"{_num(gross_q)} / {_num(pack)} = {n} x {r.get('pack_name') or 'pack'}"
        else:
            order = qround(gross_q)
            pack_txt = "no pack size: order the need"
        waste = qround((gross_q - net_q) / net_q * HUNDRED, "0.01") if net_q else Decimal("0.00")
        cost = money(order * D(r["price"]))
        name = f"{code} {r['name']}"
        row = {"resource": name, "unit": r["unit"], "net_qty": qround(net_q), "waste_pct": waste,
               "order_qty": order, "total": cost}
        if r.get("pack_name"):
            row["pack_name"] = r["pack_name"]
        materials.append(row)
        tr(name, "net_qty", f"sum over lines of qty x qty per unit = {_num(net_q)} {r['unit']}")
        tr(name, "waste_pct", f"(with waste {_num(gross_q)} - net {_num(net_q)}) / net = {_num(waste)}%")
        tr(name, "order_qty", f"{pack_txt}: {_num(order)} {r['unit']}")
        tr(name, "total", f"{_num(order)} {r['unit']} x {_gbp(r['price'])} = {_gbp(cost)} (buying whole packs)")

    labour = []
    for code in sorted(hours):
        r = resources[code]
        h = qround(hours[code], "0.01")
        total = money(h * D(r["price"]))
        name = f"{code} {r['name']}"
        labour.append({"grade": name, "hours": h, "rate": D(r["price"]), "total": total})
        tr(name, "hours", f"sum over lines of qty x hours per unit = {_num(hours[code])} h, to 0.01 h")
        tr(name, "rate", f"{_gbp(r['price'])}/h")
        tr(name, "total", f"{_num(h)} h x {_gbp(r['price'])} = {_gbp(total)}")

    vat = {"standard": "VAT at the standard rate is added to this net total",
           "domestic reverse charge": "domestic reverse charge: the main contractor accounts for VAT",
           "zero rated": "zero rated",
           "not confirmed": "VAT treatment not confirmed by the main contractor"}[head["vat_treatment"]]
    if head["vat_treatment"] == "not confirmed":
        questions.append({"to": "main contractor", "text": "confirm the VAT treatment (reverse charge or standard)"})
    assumptions.insert(0, {"kind": "draft", "text": "draft for an estimator to check; never sent by "
                                                    "builders_estimate (rule 5)"})
    est = {
        "schema": "estimate.v1",
        "estimate": {"request": job, "case": head["case"], "option": option, "version": version,
                     "made_by": MADE_BY, "rates_as_at": library["priced_on"]},
        "lines": lines,
        "materials": materials,
        "labour": labour,
        "totals": {"lines": lines_total, "prelims": prelims_total, "overheads": overheads, "profit": profit,
                   "net_total": net, "vat_note": vat},
        "assumptions": assumptions,
        "questions": questions,
        "trace": trace,
    }
    return est


# ---- files ----------------------------------------------------------------------------------------------------

def dumps(doc) -> str:
    """JSON text with Decimal written exactly as a number (never through float)."""
    marks = {}

    def walk(x):
        if isinstance(x, Decimal):
            key = f"\u0000D{len(marks)}\u0000"
            marks[key] = format(x, "f")
            return key
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        return x

    text = json.dumps(walk(doc), indent=1, ensure_ascii=False)
    return re.sub(r'"\\u0000D\d+\\u0000"', lambda m: marks[json.loads(m.group(0))], text) + "\n"


def not_priced(est: dict) -> list[str]:
    """The items a draft does not price (its "not priced" entries), one "ref: why" each, in the draft's order."""
    return [f"{a.get('item') or '-'}: {a['text']}" for a in est.get("assumptions", []) if a.get("kind") == "not priced"]


def not_priced_exit(est: dict) -> int:
    """Print one NOT PRICED line (stderr) per item the draft does not price. 3 when there is any, else 0 (ADR 0020:
    the draft is written, the estimator must see what is missing). Used by bill.py, schedule.py and takeoff.py."""
    items = not_priced(est)
    for p in items:
        print(f"NOT PRICED: {p}", file=sys.stderr)
    return 3 if items else 0


def load_request(path: str | Path, job: str | None = None) -> dict:
    """A request.v1 file, or the request of one job in a mock.vN.json file."""
    doc = load_json(path)
    if str(doc.get("schema", "")).startswith("mock.v"):
        if not job:
            raise EngineError(f"{path} holds mock jobs: name one with --job")
        found = [j for j in doc.get("jobs", []) if j.get("id") == job]
        if not found:
            raise EngineError(f"{path}: no job {job}")
        return found[0]["request"]
    return doc


def main(argv: list[str] | None = None) -> int:
    from builders_estimate.xlsx import quote_text, write_xlsx

    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.engine", description=__doc__.split("\n")[0])
    ap.add_argument("request", help="request.v1 file, or a mock.vN.json file with --job")
    ap.add_argument("--rates", required=True, help="rates.v1 library file")
    ap.add_argument("-o", "--out", required=True, help="estimate.json to write")
    ap.add_argument("--prelims", help="prelims.v1 file with lump sums per job")
    ap.add_argument("--xlsx", help="draft estimate .xlsx to write")
    ap.add_argument("--quote", help="draft quote text file to write")
    ap.add_argument("--option", default=option_name("d3"),
                    help=f"option name in the estimate (default: {option_name('d3')})")
    ap.add_argument("--job", help="job id when REQUEST is a mock.vN.json file")
    a = ap.parse_args(argv)
    inputs = {Path(x).resolve() for x in (a.request, a.rates, a.prelims) if x}
    outputs = [Path(x).resolve() for x in (a.out, a.xlsx, a.quote) if x]
    if inputs & set(outputs) or len(set(outputs)) < len(outputs):
        print("an output path is an input file or used twice: inputs are never written", file=sys.stderr)
        return 2
    try:
        req = load_request(a.request, a.job)
        est = price(req, load_json(a.rates), load_json(a.prelims) if a.prelims else None, a.option)
    except (OSError, ValueError) as e:
        print(f"cannot price: {e}", file=sys.stderr)
        return 1
    problems = check_estimate(json.loads(dumps(est), parse_float=Decimal))
    if problems:
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    Path(a.out).write_text(dumps(est))
    if a.xlsx:
        write_xlsx(est, a.xlsx)
    if a.quote:
        Path(a.quote).write_text(quote_text(est))
    t = est["totals"]
    print(f"{est['estimate']['request']}: {len(est['lines'])} lines, net {_gbp(t['net_total'])} (DRAFT) -> {a.out}")
    code = not_priced_exit(est)  # every item not priced: mapped but not priceable, or unpriced in the request (W2.20)
    named = {a.get("item") for a in est["assumptions"] if a.get("kind") == "not priced"}
    lost = [p for p in check_estimate_against_request(est, req) if p.split(":")[0].removeprefix("items ") not in named]
    for p in lost:  # a cross-check failure with no "not priced" entry: never expected, still never silent
        print(f"NOT PRICED: {p}", file=sys.stderr)
    return 3 if lost else code


if __name__ == "__main__":
    sys.exit(main())
