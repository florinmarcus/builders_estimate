"""An approved Estimate as a draft ERPNext Quotation (W2.36, ADR 0024): the items, the terms text and the total the
Quotation must reach. No frappe import, so it is tested without Frappe; the Estimate controller reads the stored
Estimate, calls quotation_doc and inserts the result with docstatus 0. Never submitted, never emailed (rule 5).
Design: architecture/design/estimating-app.md, "Approve, quote, freeze".

- A priced line: one Quotation Item, its qty, its unit and the app's stored rate (3 decimals). Amount = qty x rate
  to the penny, as pricing.py, so the sum is the Estimate's.
- A provisional sum: one item, qty 1, at the estimator's sum; also named in the terms.
- Overheads and profit: "in rates", already in each rate; "apart", two items at the Estimate's own amounts.
- Rate only, excluded, TBC and included lines: no item (no zero lines), one "Not priced: ..." paragraph each in
  the terms, as ADR 0022.
- Sections: a heading per section in the terms, with its subtotal; the items keep the Estimate's order.
"""
from __future__ import annotations

from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Decimal
from html import escape

from be_estimating.pricing import D, round_to

ITEM_CODE = "BE-EST-LINE"  # the one non-stock ERPNext Item every Quotation row uses
# the app's units (engine.py UNITS) -> ERPNext UOM names
UOM = {"m": "Meter", "m2": "Square Meter", "m3": "Cubic Meter", "nr": "Nos", "item": "Unit", "hour": "Hour",
       "week": "Week", "kg": "Kg", "t": "Tonne"}
# the line Item's own stock unit: ERPNext's Unit and Nos are whole-number only, and 85.5 m2 at a conversion of 1 is
# 85.5 in the stock unit, so the stock unit must allow fractions
STOCK_UOM = "Estimate unit"
# ERPNext System Settings rounding method -> how a row amount is rounded (row_amount)
ROUNDING = {"half-up": ROUND_HALF_UP, "half-even": ROUND_HALF_EVEN}
NOT_ITEMS = ("rate only", "excluded", "TBC", "included")


class QuotingError(ValueError):
    """The Estimate cannot become a Quotation; .problems lists every problem."""

    def __init__(self, problems: list[str]):
        super().__init__("; ".join(problems))
        self.problems = problems


def _text(*parts) -> str:
    return " ".join(" ".join(str(p).split()) for p in parts if p)


def _money(x) -> str:
    return f"£{round_to(x, 2):,.2f}"


def _rate(x) -> str:
    text = format(round_to(x, 3), "f")
    return "£" + (text[:-1] if text.endswith("0") else text)


def is_item(ln: dict) -> bool:
    """A line that becomes a Quotation Item: a priced line or a provisional sum."""
    return (ln.get("line_status") or "priced") == "priced"


def section_totals(lines: list[dict]) -> list[tuple[str, Decimal]]:
    """Each section in the Estimate's order of first use, with the sum of its priced amounts (provisional sums in)."""
    out: dict[str, Decimal] = {}
    for ln in lines:
        sec = _text(ln.get("section")) or "(no section)"
        out.setdefault(sec, Decimal(0))
        if is_item(ln):
            out[sec] += round_to(ln.get("amount"), 2)
    return list(out.items())


def not_priced(ln: dict) -> str:
    """One ADR 0022 paragraph: 'Not priced: <ref> (<status>[, <rate> per <unit>]): <description> - <note>'."""
    status = ln.get("line_status")
    head = status + (f", {_rate(ln.get('rate'))} per {ln.get('unit')}" if status == "rate only" else "")
    body = _text(ln.get("description")) + (f" - {_text(ln.get('note'))}" if _text(ln.get("note")) else "")
    body = body.replace("Not priced:", "Not priced -")  # one paragraph per line, as erpnext_tool.terms_text
    return f"Not priced: {_text(ln.get('line_ref')) or '(no ref)'} ({head}): {body}"


def terms_html(est: dict, lines: list[dict]) -> str:
    """The Quotation terms: a draft note, then per section a heading, its subtotal and its not-priced lines, then
    the provisional sums, then how overheads and profit are shown. Plain HTML, every text escaped."""
    paras = [f"<p>{escape(_text('Draft from estimate', est.get('name'), 'for an estimator to check. Not sent.'))}</p>",
             "<p>Prices in GBP, before VAT. VAT: not confirmed.</p>"]
    for sec, total in section_totals(lines):
        paras.append(f"<h4>{escape(sec)}</h4>")
        paras.append(f"<p>{escape(f'Priced in this section: {_money(total)}')}</p>")
        for ln in lines:
            if (_text(ln.get("section")) or "(no section)") == sec and not is_item(ln):
                paras.append(f"<p>{escape(not_priced(ln))}</p>")
    prov = [ln for ln in lines if is_item(ln) and ln.get("provisional_sum")]
    if prov:
        paras.append("<h4>Provisional sums</h4>")
        for ln in prov:
            paras.append("<p>" + escape(f"Provisional sum: {_text(ln.get('line_ref'))}: {_text(ln.get('description'))}"
                                        f" {_money(ln.get('amount'))}, in the total; adjusted against the actual cost."
                                        ) + "</p>")
    if est.get("markups_shown") == "apart":
        paras.append(f"<p>{escape('Overheads and profit are shown as their own lines.')}</p>")
    else:
        paras.append(f"<p>{escape('Overheads and profit are in the rates.')}</p>")
    return "".join(paras)


def _row(description: str, qty, unit: str, rate) -> dict:
    return {"item_code": ITEM_CODE, "item_name": description[:140], "description": escape(description),
            "qty": float(D(qty)), "uom": UOM[unit], "conversion_factor": 1, "rate": float(D(rate))}


def row_amount(qty, rate, rounding: str = "half-up") -> Decimal:
    """A Quotation row's amount as ERPNext works it out: qty x rate to the penny, rounded the site's way. ERPNext's
    "Commercial Rounding" is half-up, like the app; its "Banker's Rounding" settings take a half penny to even."""
    if rounding not in ROUNDING:
        raise ValueError(f"rounding should be one of {', '.join(ROUNDING)}")
    return (D(qty) * D(rate)).quantize(Decimal("0.01"), rounding=ROUNDING[rounding])


def quotation_doc(est: dict, lines: list[dict], company: str, rounding: str = "half-up") -> dict:
    """An approved Estimate (its stored fields and lines, numbers as saved; never repriced) -> {doc, total,
    erpnext_total}. doc is a Quotation dict, docstatus 0, for frappe.get_doc(doc).insert(); total is the Estimate's
    grand total; erpnext_total is what ERPNext will add the items up to with the site's rounding (row_amount). The
    app's install sets Commercial Rounding (W2.39), so the two are equal; they differ only by half pennies if the
    site is set back to banker's rounding, and the terms then say so (a guard, kept on purpose). Raises
    QuotingError listing every problem."""
    problems = []
    if est.get("status") != "Approved":
        problems.append(f"only an Approved Estimate makes a Quotation (this one is {est.get('status')})")
    if not est.get("customer"):
        problems.append("set the Estimate's customer first")
    rows, measured, provisional = [], Decimal(0), Decimal(0)
    for n, ln in enumerate(lines, 1):
        if not is_item(ln):
            continue
        ref = _text(ln.get("line_ref")) or f"line {n}"
        unit = ln.get("unit") or "item"
        if unit not in UOM:
            problems.append(f"{ref}: unit {unit!r} has no ERPNext UOM")
            continue
        amount = round_to(ln.get("amount"), 2)
        if ln.get("provisional_sum"):
            rows.append(_row(f"{ref}: {_text(ln.get('description'))} (provisional sum)", 1, "item", amount))
            provisional += amount
            continue
        qty, rate = D(ln.get("qty")), round_to(ln.get("rate"), 3)
        if round_to(qty * rate, 2) != amount or amount <= 0:
            problems.append(f"{ref}: stored amount {amount} is not qty x rate; save the Estimate as Draft again")
            continue
        rows.append(_row(f"{ref}: {_text(ln.get('description'))}", qty, unit, rate))
        measured += amount
    lines_total, grand = round_to(est.get("lines_total"), 2), round_to(est.get("grand_total"), 2)
    oh, pr = round_to(est.get("overheads_amount"), 2), round_to(est.get("profit_amount"), 2)
    if measured + provisional != lines_total:
        problems.append(f"lines total {lines_total} is not the sum of the lines ({measured + provisional}); "
                        "save the Estimate as Draft again")
    if est.get("markups_shown") == "apart":
        for label, pct, amount in (("Overheads", est.get("overheads_pct"), oh), ("Profit", est.get("profit_pct"), pr)):
            if amount:
                rows.append(_row(f"{label} ({_text(format(D(pct).normalize(), 'f'))}%)", 1, "item", amount))
    elif oh or pr:
        problems.append("markups are in the rates but overheads or profit amounts are set; save as Draft again")
    total = lines_total + oh + pr
    if total != grand:
        problems.append(f"grand total {grand} is not lines + overheads + profit ({total})")
    if not rows:
        problems.append("no priced line: nothing to quote")
    if problems:
        raise QuotingError(problems)
    erpnext_total = sum((row_amount(r["qty"], r["rate"], rounding) for r in rows), Decimal(0))
    terms = terms_html(est, lines)
    if erpnext_total != grand:
        terms += "<p>" + escape(
            f"Rounding: this ERPNext site rounds half pennies to even, so the items add to {_money(erpnext_total)}; "
            f"the estimate's total is {_money(grand)}. Check before sending.") + "</p>"
    doc = {"doctype": "Quotation", "quotation_to": "Customer", "party_name": est["customer"], "company": company,
           "order_type": "Sales", "currency": "GBP", "ignore_pricing_rule": 1, "docstatus": 0,
           "disable_rounded_total": 1,
           "title": _text(est.get("job_title")) or est.get("name"), "be_estimate": est.get("name"),
           "terms": terms, "items": rows}
    return {"doc": doc, "total": grand, "erpnext_total": erpnext_total}
