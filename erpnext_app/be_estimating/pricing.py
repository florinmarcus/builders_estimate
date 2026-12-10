"""Pricing rules of the be_estimating app (W2.35, ADR 0024): recompute every Estimate Line and the totals from the
Build-ups and the Rate Library, in plain Python. No frappe import, so it is tested without Frappe; the doctype
controllers only read the records, call price_estimate and write the result back. No model, no network (rule 6).

The rules are engine.py's (src/builders_estimate/engine.py), in the same order and rounding:

    cost per unit = sum over Build-up rows of qty per unit x (1 + waste %) x rate   (waste on materials only)
    rate          = cost x (1 + overheads %) x (1 + profit %)   markups "in rates"
                  = cost                                         markups "apart"
                    rounded half up to rate_places (3 in the app; engine.py rounds to the penny: rate_places=2)
    amount        = qty x rate, to the penny, for a priced line
    overheads     = 0 "in rates"; "apart": measured lines x overheads %, to the penny
    profit        = 0 "in rates"; "apart": (measured lines + overheads) x profit %, to the penny
    materials     = need summed over the job first, then whole packs (never per line)

The app's own rules on top (W2.31 gaps): line status (rate only: a rate, no amount; excluded, TBC, included: no rate,
no amount) and provisional sums (the estimator's sum, above 0, no build-up, never marked up). Design:
architecture/design/estimating-app.md.
"""
from __future__ import annotations

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal

HUNDRED = Decimal(100)
PENNY = Decimal("0.01")
KINDS = ("material", "labour", "plant", "subcontract")
SHOW = ("in rates", "apart")
STATUSES = ("priced", "rate only", "excluded", "TBC", "included")
LISTED = ("excluded", "TBC", "included")  # listed on the estimate, never priced


class PricingError(ValueError):
    """The estimate cannot be priced; .problems lists every problem, one line each."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def D(x) -> Decimal:
    """A number as Decimal; floats through their text, so 0.1 stays 0.1 (as engine.py D). None and "" are 0."""
    if x is None or x == "":
        return Decimal(0)
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        return Decimal(repr(x))
    return Decimal(x)


def round_to(x, places: int) -> Decimal:
    """Round half up to a number of decimal places (2 is the penny, as engine.py money)."""
    return D(x).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def packs_needed(need: Decimal, pack: Decimal) -> int:
    """Whole packs to buy for a need, rounded up (as engine.py packs_needed)."""
    return int((D(need) / D(pack)).to_integral_value(rounding=ROUND_CEILING))


def check_build_up(code: str, build_up: dict, items: dict) -> list[str]:
    """Problems with one Build-up: at least one row, each row's item known, numbers 0 or more, waste only on
    materials (as engine.py check_library). Empty list = fine."""
    out = []
    if not build_up.get("rows"):
        out.append(f"Build-up {code}: needs at least one row")
    for i, row in enumerate(build_up.get("rows", []), 1):
        item = items.get(row.get("item"))
        if item is None:
            out.append(f"Build-up {code} row {i}: rate library item {row.get('item')!r} not found")
            continue
        if item.get("kind") not in KINDS:
            out.append(f"Build-up {code} row {i}: {row['item']} kind should be one of {', '.join(KINDS)}")
        if D(item.get("rate")) < 0:
            out.append(f"Build-up {code} row {i}: {row['item']} rate should be 0 or more")
        if D(row.get("qty_per_unit")) < 0:
            out.append(f"Build-up {code} row {i}: qty per unit should be 0 or more")
        waste = D(row.get("waste_pct"))
        if waste < 0:
            out.append(f"Build-up {code} row {i}: waste % should be 0 or more")
        elif waste and item.get("kind") != "material":
            out.append(f"Build-up {code} row {i}: waste only applies to materials ({row['item']} is {item.get('kind')})")
    return out


def cost_per_unit(build_up: dict, items: dict) -> tuple[Decimal, list[dict]]:
    """Cost of one unit of a Build-up, unrounded (as engine.py build_up), and its rows [{item, kind, qpu, gross}]."""
    cost, rows = Decimal(0), []
    for row in build_up["rows"]:
        item = items[row["item"]]
        qpu = D(row.get("qty_per_unit"))
        waste = D(row.get("waste_pct")) if item["kind"] == "material" else Decimal(0)
        gross = qpu * (1 + waste / HUNDRED)
        cost += gross * D(item["rate"])
        rows.append({"item": row["item"], "kind": item["kind"], "qpu": qpu, "gross": gross})
    return cost, rows


def price_estimate(lines: list[dict], build_ups: dict, items: dict, overheads_pct=0, profit_pct=0,
                   show: str = "in rates", rate_places: int = 3) -> dict:
    """Price one estimate. Inputs are plain dicts (numbers as Decimal, int, float or str):

    lines:     [{line_status, qty, unit, build_up, provisional_sum, provisional_amount}] in the estimate's order
    build_ups: {code: {unit, rows: [{item, qty_per_unit, waste_pct}]}}
    items:     {code: {kind, unit, rate, pack_size, pack_name}}   (the Rate Library Items)

    Returns {lines: [{unit, cost_rate, rate, amount}] in the same order, lines_total, overheads, profit,
    grand_total, materials: [{item, unit, net_qty, waste_pct, packs, pack_size, pack_name, order_qty, total}]}.
    Raises PricingError listing every problem. Every rate and amount is computed here; none is read from a line."""
    oh, pr = D(overheads_pct), D(profit_pct)
    problems = []
    if show not in SHOW:
        problems.append(f"markups shown should be one of {', '.join(SHOW)}")
    if oh < 0 or pr < 0:
        problems.append("overheads % and profit % should be 0 or more")
    for code in sorted({ln.get("build_up") for ln in lines if ln.get("build_up")}):
        if code not in build_ups:
            problems.append(f"Build-up {code} not found")
        else:
            problems += check_build_up(code, build_ups[code], items)
    if problems:
        raise PricingError(problems)

    in_rates = show == "in rates"
    uplift = (1 + oh / HUNDRED) * (1 + pr / HUNDRED) if in_rates else Decimal(1)
    zero = round_to(0, 2)
    out_lines, need = [], {}  # need: item -> [net qty, gross qty] over the job's priced lines
    measured = provisional = Decimal(0)
    for n, ln in enumerate(lines, 1):
        status, code = ln.get("line_status") or "priced", ln.get("build_up")
        unit, qty = ln.get("unit") or "", D(ln.get("qty"))
        where = f"line {n}" + (f" ({ln['ref']})" if ln.get("ref") else "")
        res = {"unit": unit, "cost_rate": round_to(0, 3), "rate": round_to(0, rate_places), "amount": zero}
        out_lines.append(res)
        if status not in STATUSES:
            problems.append(f"{where}: line status should be one of {', '.join(STATUSES)}")
            continue
        if ln.get("provisional_sum"):
            amount = D(ln.get("provisional_amount"))
            if status != "priced":
                problems.append(f"{where}: a provisional sum is a priced line, not {status}")
            elif code:
                problems.append(f"{where}: a provisional sum takes the estimator's sum, not a Build-up")
            elif amount <= 0:
                problems.append(f"{where}: a provisional sum needs its amount, above 0")
            else:
                res["amount"] = round_to(amount, 2)
                provisional += res["amount"]
            continue
        if status in LISTED:
            continue  # listed, never priced: no rate, no amount
        if not code:
            problems.append(f"{where}: a {status} line needs a Build-up")
            continue
        bu = build_ups[code]
        if not unit:
            res["unit"] = unit = bu["unit"]
        elif unit != bu["unit"]:
            problems.append(f"{where}: line is in {unit}, Build-up {code} is per {bu['unit']}")
            continue
        cost, rows = cost_per_unit(bu, items)
        res["cost_rate"] = round_to(cost, 3)
        res["rate"] = rate = round_to(cost * uplift, rate_places)
        if status == "rate only":
            continue  # a rate, never an amount
        if qty <= 0:
            problems.append(f"{where}: a priced line needs a qty above 0 (or make it rate only)")
            continue
        res["amount"] = round_to(qty * rate, 2)
        measured += res["amount"]
        for r in rows:
            if r["kind"] == "material":
                acc = need.setdefault(r["item"], [Decimal(0), Decimal(0)])
                acc[0] += r["qpu"] * qty
                acc[1] += r["gross"] * qty
    if problems:
        raise PricingError(problems)

    if in_rates:
        overheads = profit = zero
    else:
        overheads = round_to(measured * oh / HUNDRED, 2)
        profit = round_to((measured + overheads) * pr / HUNDRED, 2)
    lines_total = measured + provisional
    materials = []
    for code in sorted(need):
        item = items[code]
        net_q, gross_q = need[code]
        pack = D(item.get("pack_size"))
        packs = packs_needed(gross_q, pack) if pack > 0 else None
        order = round_to(packs * pack if packs is not None else gross_q, 3)
        waste = round_to((gross_q - net_q) / net_q * HUNDRED, 2) if net_q else round_to(0, 2)
        materials.append({"item": code, "unit": item.get("unit", ""), "net_qty": round_to(net_q, 3),
                          "waste_pct": waste, "packs": packs, "pack_size": pack if packs is not None else None,
                          "pack_name": item.get("pack_name") or "", "order_qty": order,
                          "total": round_to(order * D(item["rate"]), 2)})
    return {"lines": out_lines, "lines_total": lines_total, "overheads": overheads, "profit": profit,
            "grand_total": lines_total + overheads + profit, "materials": materials}


def materials_text(materials: list[dict]) -> str:
    """The materials to order as plain text, one row each (shown read-only on the Estimate)."""
    rows = []
    for m in materials:
        if m["packs"] is not None:
            pack = f"{m['packs']} x {m['pack_name'] or 'pack'} ({_num(m['pack_size'])} {m['unit']} each)"
        else:
            pack = "no pack size"
        rows.append(f"{m['item']}: need {_num(m['net_qty'])} {m['unit']} + {_num(m['waste_pct'])}% waste; "
                    f"{pack} = {_num(m['order_qty'])} {m['unit']}, £{m['total']:,.2f}")
    return "\n".join(rows)


def _num(x) -> str:
    text = format(D(x), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text
