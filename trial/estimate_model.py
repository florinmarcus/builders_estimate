"""Sample fit-out estimate as plain data and plain sums (W1.8). No network, no model.

Mock job, made-up rates: none of these figures is a real price. The same numbers feed the ERPNext v16 records
built by `trial/erpnext_estimate.py`, so the site can be checked against this file.

Method (one line per measured item):
    material cost per unit = sum(qty per unit x (1 + waste %) x unit price)
    labour cost per unit   = sum(hours per unit x labour rate)
    cost rate              = materials + labour
    sell rate              = cost rate x (1 + overheads %) x (1 + profit %), rounded to pence
Preliminaries are a lump sum, marked up the same way. Materials for ordering are summed over the job first,
then rounded up to whole boards, lengths or packs (not per line).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

JOB = "J-002 (mock)"
JOB_TITLE = "J-002 Office fit-out, Level 2 (mock)"
CUSTOMER = "Mock Main Contractor Two Ltd"
SUPPLIERS = ("Mock Drylining Merchant Ltd", "Mock Builders Merchant Ltd")
OVERHEADS = 0.08  # mock
PROFIT = 0.06  # mock
VAT_RATE = 0.20
VAT_TREATMENT = "domestic reverse charge"  # subcontractor to a VAT- and CIS-registered main contractor

# Unit names used here; erpnext_estimate.resolve_uoms maps them to the site's UOM records.
M, M2, NR, HOUR = "m", "m2", "nr", "hour"


@dataclass(frozen=True)
class Resource:
    """A priced resource: a material or a labour grade. `pack` is the buying unit size (0 = no rounding)."""
    code: str
    name: str
    uom: str
    price: float
    kind: str  # "material" or "labour"
    pack: float = 0.0
    pack_name: str = ""


@dataclass(frozen=True)
class Component:
    resource: str
    qty_per_unit: float
    waste: float = 0.0  # materials only


@dataclass(frozen=True)
class MeasuredItem:
    code: str
    name: str
    uom: str
    qty: float
    components: tuple = field(default_factory=tuple)
    cost_head: str = "Measured work"


RESOURCES = {r.code: r for r in [
    Resource("MAT-BRD125", "Plasterboard 12.5 mm, 2400 x 1200 (mock)", M2, 3.20, "material", 2.88, "sheet"),
    Resource("MAT-STD70", "Metal C stud 70 mm, 3.0 m (mock)", M, 1.30, "material", 3.0, "length"),
    Resource("MAT-TRK72", "Metal U track 72 mm, 3.0 m (mock)", M, 1.15, "material", 3.0, "length"),
    Resource("MAT-MFSEC", "MF ceiling section, 3.6 m (mock)", M, 1.05, "material", 3.6, "length"),
    Resource("MAT-MFHNG", "MF hanger and fixing set (mock)", NR, 0.40, "material", 50, "box of 50"),
    Resource("MAT-SUNDRY", "Screws, tape and joint compound per m2 (mock)", M2, 0.90, "material"),
    Resource("MAT-ADHES", "Board adhesive, 25 kg bag (mock)", NR, 8.50, "material", 1, "bag"),
    Resource("MAT-SKIM", "Finish plaster, 25 kg bag (mock)", NR, 9.80, "material", 1, "bag"),
    Resource("MAT-PAINT", "Emulsion paint, litre (mock)", "litre", 4.20, "material", 10, "10 litre tub"),
    Resource("MAT-DOOR", "Door set, FD30, frame and leaf (mock)", NR, 185.00, "material", 1, "set"),
    Resource("MAT-IRON", "Ironmongery set per door (mock)", NR, 65.00, "material", 1, "set"),
    Resource("LAB-DRY", "Drylining labour (mock)", HOUR, 30.00, "labour"),
    Resource("LAB-PLS", "Plasterer labour (mock)", HOUR, 32.00, "labour"),
    Resource("LAB-DEC", "Decorator labour (mock)", HOUR, 26.00, "labour"),
    Resource("LAB-JNR", "Joiner labour (mock)", HOUR, 30.00, "labour"),
]}

ITEMS = [
    MeasuredItem("EST-PAR70", "Metal stud partition 70 mm, one layer 12.5 mm board each side, to 3.0 m (mock)",
                 M2, 240, (Component("MAT-BRD125", 2.0, 0.10), Component("MAT-STD70", 2.0, 0.05),
                           Component("MAT-TRK72", 0.7, 0.05), Component("MAT-SUNDRY", 1.0),
                           Component("LAB-DRY", 0.55))),
    MeasuredItem("EST-CEIMF", "MF suspended plasterboard ceiling, one layer 12.5 mm (mock)",
                 M2, 180, (Component("MAT-BRD125", 1.0, 0.12), Component("MAT-MFSEC", 3.2, 0.05),
                           Component("MAT-MFHNG", 1.2, 0.05), Component("MAT-SUNDRY", 1.0),
                           Component("LAB-DRY", 0.70))),
    MeasuredItem("EST-LINDD", "Wall lining, 12.5 mm board on dabs (mock)",
                 M2, 150, (Component("MAT-BRD125", 1.0, 0.10), Component("MAT-ADHES", 0.12, 0.05),
                           Component("MAT-SUNDRY", 1.0), Component("LAB-DRY", 0.35))),
    MeasuredItem("EST-SKMDEC", "Skim coat and two coats emulsion on board (mock)",
                 M2, 570, (Component("MAT-SKIM", 0.08, 0.10), Component("MAT-PAINT", 0.25, 0.10),
                           Component("LAB-PLS", 0.25), Component("LAB-DEC", 0.20))),
    MeasuredItem("EST-DOOR", "Door set FD30 with ironmongery, supply and fix (mock)",
                 NR, 8, (Component("MAT-DOOR", 1.0), Component("MAT-IRON", 1.0), Component("LAB-JNR", 3.0))),
]

# Preliminaries: (code, name, cost). Lump sums, mock.
PRELIMS = [
    ("PRE-SUPV", "Site supervision, 120 h at 35.00 (mock)", 4200.00),
    ("PRE-WELF", "Welfare, waste and skips (mock)", 1200.00),
    ("PRE-ACCS", "Access towers hire (mock)", 600.00),
]


def r2(x: float) -> float:
    """Round half up to pence (money), avoiding binary float surprises."""
    return math.floor(x * 100 + 0.5 + 1e-9) / 100


def uplift() -> float:
    return (1 + OVERHEADS) * (1 + PROFIT)


def build_up(item: MeasuredItem, resources: dict = RESOURCES) -> dict:
    """Rate build-up for one unit of a measured item: material and labour lines, cost rate, sell rate."""
    lines, mat, lab = [], 0.0, 0.0
    for c in item.components:
        res = resources[c.resource]
        gross = c.qty_per_unit * (1 + c.waste)
        cost = gross * res.price
        lines.append({"resource": res.code, "kind": res.kind, "uom": res.uom, "qty_per_unit": c.qty_per_unit,
                      "waste": c.waste, "gross_qty_per_unit": round(gross, 6), "price": res.price,
                      "cost": round(cost, 6)})
        if res.kind == "labour":
            lab += cost
        else:
            mat += cost
    cost_rate = mat + lab
    return {"item": item.code, "uom": item.uom, "qty": item.qty, "lines": lines, "materials": round(mat, 6),
            "labour": round(lab, 6), "cost_rate": round(cost_rate, 6), "sell_rate": r2(cost_rate * uplift())}


def material_orders(items: list = ITEMS, resources: dict = RESOURCES) -> list:
    """Job totals per material, summed first, then rounded up to whole packs (boards, lengths, bags)."""
    totals: dict = {}
    for it in items:
        for c in it.components:
            res = resources[c.resource]
            if res.kind == "material":
                totals[res.code] = totals.get(res.code, 0.0) + c.qty_per_unit * (1 + c.waste) * it.qty
    out = []
    for code, need in sorted(totals.items()):
        res = resources[code]
        packs = math.ceil(round(need / res.pack, 6)) if res.pack else None
        order_qty = round(packs * res.pack, 3) if packs else round(need, 3)
        out.append({"resource": code, "uom": res.uom, "need": round(need, 3), "packs": packs,
                    "pack_name": res.pack_name, "order_qty": order_qty})
    return out


def estimate(items: list = ITEMS, resources: dict = RESOURCES) -> dict:
    """The whole estimate: build-ups, quote lines, prelims, totals, VAT treatment and cost heads for the budget."""
    ups = [build_up(it, resources) for it in items]
    lines = [{"item": u["item"], "uom": u["uom"], "qty": u["qty"], "rate": u["sell_rate"],
              "amount": r2(u["qty"] * u["sell_rate"])} for u in ups]
    prelims_cost = sum(c for _, _, c in PRELIMS)
    prelims_sell = r2(prelims_cost * uplift())
    lines.append({"item": "EST-PRELIMS", "uom": NR, "qty": 1, "rate": prelims_sell, "amount": prelims_sell})
    net = r2(sum(ln["amount"] for ln in lines))
    materials = r2(sum(u["materials"] * u["qty"] for u in ups))
    labour = r2(sum(u["labour"] * u["qty"] for u in ups))
    cost = r2(materials + labour + prelims_cost)
    vat = 0.0 if VAT_TREATMENT == "domestic reverse charge" else r2(net * VAT_RATE)
    return {
        "job": JOB, "customer": CUSTOMER, "overheads": OVERHEADS, "profit": PROFIT,
        "build_ups": ups, "quote_lines": lines, "net_total": net,
        "vat": {"treatment": VAT_TREATMENT, "rate_if_standard": VAT_RATE, "vat_charged": vat,
                "vat_customer_accounts_for": r2(net * VAT_RATE) if vat == 0.0 else 0.0},
        "grand_total": r2(net + vat),
        "cost": {"materials": materials, "labour": labour, "preliminaries": prelims_cost, "total": cost},
        "margin": r2(net - cost),
        "budget_by_cost_head": {"Materials (mock)": materials, "Labour (mock)": labour,
                                "Preliminaries (mock)": prelims_cost},
        "material_orders": material_orders(items, resources),
    }


if __name__ == "__main__":
    import json
    print(json.dumps(estimate(), indent=1))
