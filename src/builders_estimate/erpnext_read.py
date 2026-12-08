"""Turn an ERPNext Quotation (its REST JSON) into an estimate.json (W2.8, direction 2). Plain code, standard library
only, no model, no network: the trial script fetches the quotation (trial/erpnext_direction2.py), this file only
converts a dict that is already here, so it is tested offline on a made-up recorded quotation.

  python3 -m builders_estimate.erpnext_read QUOTATION.json REQUEST.json [-o OUT.json] [--option "d2 erpnext v1"]
      [--prefix W28-] [--prelims-item W28-PRELIMS]

How a quotation carries what estimate.json needs (ERPNext has no bill structure, G01):
- each line's description starts "<request item ref>: " (the agent types it); the ref is the estimate line ref;
- item code = the system code, after an optional record prefix (W28-EST-PAR70 -> EST-PAR70);
- the prelims item's lines go to totals.prelims, not to lines;
- UOM names map back to our units by UOM_TO_UNIT; an unknown UOM is a problem, not a guess.
- the terms hold the VAT note, then one "Not priced: <ref> (<status>[, <item>][, to <who>]): <text>" per item the
  agent did not quote (W2.22, terms_notes): they become assumptions and questions.
Overheads and profit are inside the rates (the agent typed them in), so totals.overheads and totals.profit are 0.
A schedule job (case C, mock.v3) has no request: schedule_request makes one from the schedule and the quotation.
choices() lists what the agent chose per ref, for the answer keys (W2.22). Design: architecture/design/direction2.md.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
from decimal import Decimal
from pathlib import Path

from builders_estimate.engine import dumps, option_name
from builders_estimate.schema import check_estimate, check_estimate_against_request, load_json

PENNY = Decimal("0.01")
# The trial site's UOM names (trial/erpnext_estimate.py:resolve_uoms) -> estimate.v1 units. "Unit" is used for
# lump-sum items ("item"): the site has no lump-sum UOM and Nos already means nr.
UOM_TO_UNIT = {"Meter": "m", "Metre": "m", "Square Meter": "m2", "Square Metre": "m2", "Cubic Meter": "m3",
               "Nos": "nr", "Unit": "item", "Hour": "hour", "Week": "week", "Kg": "kg", "Tonne": "t"}
REF_AT_START = re.compile(r"^\s*(\S+?):\s+(.+)$", re.S)
TAG = re.compile(r"<[^>]+>")
NOT_PRICED = re.compile(r"Not priced: (?P<ref>\S+) \((?P<head>[^()]*)\): (?P<text>.*?)(?=\s*Not priced: |\s*$)", re.S)
STATUSES = ("unmapped", "to measure", "excluded", "provisional", "note")


def D(x) -> Decimal:
    """A number as Decimal; floats from JSON through their text (ERPNext sends floats)."""
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        return Decimal(repr(x))
    return Decimal(x if x is not None else 0)


def plain_text(text) -> str:
    """ERPNext text fields may hold HTML (<div>, <p>, &amp;): tags out, entities decoded, spaces squeezed."""
    return " ".join(html.unescape(TAG.sub(" ", str(text or ""))).split())


def split_ref(description) -> tuple[str | None, str]:
    """'2/B/1: MF ceiling' -> ('2/B/1', 'MF ceiling'). No 'ref: ' at the start -> (None, the text)."""
    text = plain_text(description)
    m = REF_AT_START.match(text)
    return (m.group(1), m.group(2).strip()) if m else (None, text)


def terms_notes(terms, prefix: str = "") -> tuple[str, list[dict], list[str]]:
    """The quotation terms -> (the text before the first "Not priced:", the not-priced entries, problems). Each
    entry: ref, status, system (to measure: the item it will be priced as, prefix off) or None, to or None, text."""
    text = plain_text(terms)
    at = text.find("Not priced: ")
    if at < 0:
        return text, [], []
    entries, problems = [], []
    for m in NOT_PRICED.finditer(text, at):
        parts = [p.strip() for p in m["head"].split(",")]
        status, system, to = parts[0], None, None
        for p in parts[1:]:
            if p.startswith("to "):
                to = p[3:]
            else:
                system = p[len(prefix):] if prefix and p.startswith(prefix) else p
        if status not in STATUSES:
            problems.append(f"terms: {m['ref']}: status {status!r} is not one of {', '.join(STATUSES)}")
        if to not in (None, "estimator", "main contractor"):
            problems.append(f"terms: {m['ref']}: to {to!r} is not 'estimator' or 'main contractor'")
        entries.append({"ref": m["ref"], "status": status, "system": system, "to": to, "text": m["text"].strip()})
    return text[:at].strip(), entries, problems


def quotation_to_estimate(quotation: dict, request: dict, option: str = option_name("d2"), version: int = 1,
                          prefix: str = "", prelims_items: tuple[str, ...] = ("PRELIMS",)) -> tuple[dict | None, list[str]]:
    """One ERPNext Quotation dict and the request it prices -> (estimate.v1 dict, []) or (None, problems).

    Lines are read in the quotation's row order. Money and quantities are Decimal; the line total is ERPNext's
    `amount`, the unit rate its `rate`. The result passes schema.check_estimate and check_estimate_against_request,
    or the problems from those checks come back instead."""
    out: list[str] = []
    if quotation.get("doctype", "Quotation") != "Quotation":
        return None, [f"not a Quotation: doctype {quotation.get('doctype')!r}"]
    name = quotation.get("name", "?")
    if quotation.get("docstatus") == 2:
        out.append(f"{name}: cancelled (docstatus 2)")
    if quotation.get("currency", "GBP") != "GBP":
        out.append(f"{name}: currency {quotation.get('currency')!r}, expected GBP")
    if D(quotation.get("discount_amount")) != 0:
        out.append(f"{name}: has a discount of {quotation.get('discount_amount')}; estimate.v1 has no discount field")
    head = request["request"]
    vat_text, notes, bad = terms_notes(quotation.get("terms"), prefix)
    out += bad
    mapping = {m["item"]: m for m in request.get("mapping", [])}
    items = {it["ref"]: it for it in request.get("items", [])}
    prelims_codes = {prefix + p for p in prelims_items} | set(prelims_items)

    lines, trace, prelims = [], [], Decimal(0)
    for row in sorted(quotation.get("items", []), key=lambda r: r.get("idx", 0)):
        code, idx = row.get("item_code", ""), row.get("idx", "?")
        src = f"ERPNext Quotation {name}, row {idx}"
        if code in prelims_codes:
            prelims += D(row.get("amount"))
            trace.append({"ref": "prelims", "field": f"row:{idx}", "formula": f"{code}: amount {row.get('amount')}",
                          "source": src})
            continue
        ref, text = split_ref(row.get("description") or row.get("item_name"))
        unit = UOM_TO_UNIT.get(row.get("uom", ""))
        if ref is None:
            out.append(f"row {idx} ({code}): description does not start with '<item ref>: '")
            continue
        if unit is None:
            out.append(f"row {idx} ({code}): UOM {row.get('uom')!r} has no estimate unit (UOM_TO_UNIT)")
            continue
        qty, rate, amount = D(row.get("qty")), D(row.get("rate")), D(row.get("amount"))
        line = {"ref": ref, "system": code[len(prefix):] if prefix and code.startswith(prefix) else code,
                "description": text or code, "qty": qty, "unit": unit, "unit_rate": rate, "total": amount}
        if ref in mapping and "confidence" in mapping[ref]:
            line["confidence"] = mapping[ref]["confidence"]
        lines.append(line)
        trace.append({"ref": ref, "field": "unit_rate", "formula": f"ERPNext rate {row.get('rate')} x qty "
                                                                   f"{row.get('qty')} = amount {row.get('amount')}",
                      "source": src})
    if not lines:
        out.append(f"{name}: no priced lines")
    if out:
        return None, out

    lines_total = sum((ln["total"] for ln in lines), Decimal(0))
    net = D(quotation.get("net_total"))
    if abs(lines_total + prelims - net) > PENNY:
        out.append(f"{name}: net_total {net} is not lines {lines_total} + prelims {prelims}")
    assumptions = [{"kind": "source", "text": f"read back from ERPNext Quotation {name} "
                                              f"(docstatus {quotation.get('docstatus')}, status "
                                              f"{quotation.get('status', '?')}): a draft for an estimator to check"},
                   {"kind": "pricing", "text": "overheads and profit are inside the ERPNext rates and prelims"}]
    for u in request.get("unpriced", []):
        assumptions.append({"item": u["item"], "kind": "not priced", "text": u["reason"]})
    for ref in sorted(set(mapping) - {ln["ref"] for ln in lines}):
        assumptions.append({"item": ref, "kind": "not priced", "text": "mapped in the request, no line in ERPNext"})
    questions = []
    for n in notes:
        kind = {"excluded": "exclusion", "note": "note"}.get(n["status"], "not priced")
        assumptions.append({"item": n["ref"], "kind": kind, "text": f"{n['status']}: {n['text']}"})
        if kind == "not priced":
            questions.append({"item": n["ref"], "text": f"{n['status']}: {n['text']}"} | ({"to": n["to"]} if n["to"]
                                                                                          else {}))
    est = {"schema": "estimate.v1",
           "estimate": {"request": head["id"], "case": head["case"], "option": option, "version": version,
                        "made_by": f"ERPNext Quotation {name} by an ERPNext user"},  # never the owner: an email
           "lines": lines,
           "totals": {"lines": lines_total, "prelims": prelims, "overheads": Decimal(0), "profit": Decimal(0),
                      "net_total": net},
           "assumptions": assumptions, "trace": trace}
    if questions:
        est["questions"] = questions
    if quotation.get("transaction_date"):
        est["estimate"]["rates_as_at"] = str(quotation["transaction_date"])[:10]
    vat = vat_text or head.get("vat_treatment")
    if vat:
        est["totals"]["vat_note"] = vat
    trace.append({"ref": "totals", "field": "net_total", "formula": f"ERPNext net_total {quotation.get('net_total')}",
                  "source": f"ERPNext Quotation {name}"})
    out += check_estimate(est) + check_estimate_against_request(est, request)
    return (None, out) if out else (est, [])


def _priced_rows(quotation: dict, prefix: str, prelims_items: tuple[str, ...]):
    prelims_codes = {prefix + p for p in prelims_items} | set(prelims_items)
    for row in sorted(quotation.get("items", []), key=lambda r: r.get("idx", 0)):
        code = row.get("item_code", "")
        if code not in prelims_codes:
            ref, text = split_ref(row.get("description") or row.get("item_name"))
            yield ref, text, code[len(prefix):] if prefix and code.startswith(prefix) else code, row


def schedule_request(schedule: dict, quotation: dict, prefix: str = "",
                     prelims_items: tuple[str, ...] = ("PRELIMS",)) -> tuple[dict | None, list[str]]:
    """A request.v1 (case C) for a schedule job priced in ERPNext with no scope file (W2.22): one item per quotation
    line (ref, text, qty, unit from the quotation), mapped to its item. Items not quoted stay in the terms
    (quotation_to_estimate turns them into assumptions and questions), so the request has no unpriced list. Every
    ref's clause (2.1/a -> 2.1), quoted or in the terms, must be in the schedule. Returns (request, []) or (None,
    problems)."""
    clauses = {c["ref"] for c in schedule["clauses"]}
    out, items, mapping = [], [], []
    for ref, text, system, row in _priced_rows(quotation, prefix, prelims_items):
        if ref is None:
            continue  # quotation_to_estimate reports it
        items.append({"ref": ref, "source": "schedule", "description": text or system, "qty": D(row.get("qty")),
                      "unit": UOM_TO_UNIT.get(row.get("uom", ""), "item")})
        mapping.append({"item": ref, "system": system})
    _, notes, _ = terms_notes(quotation.get("terms"), prefix)
    for it in items + notes:
        if it["ref"].split("/")[0] not in clauses:
            out.append(f"{it['ref']}: clause {it['ref'].split('/')[0]} is not in the schedule {schedule['job']}")
    if out:
        return None, out
    head = {"id": schedule["job"], "case": "C", "return_by": schedule["return_by"],
            "vat_treatment": schedule["vat_treatment"], "note": "made from an ERPNext quotation by erpnext_read.py"}
    return {"schema": "request.v1", "request": head, "documents": [dict(d) for d in schedule["documents"]],
            "items": items, "mapping": mapping, "unpriced": []}, []


def choices(quotation: dict, prefix: str = "", prelims_items: tuple[str, ...] = ("PRELIMS",)) -> list[dict]:
    """What the agent chose per ref, in quotation order then terms order: {ref, status, system, qty}. A quoted line
    is "priced" with its item and qty; a not-priced entry keeps its status (and its item, for "to measure"). Notes
    (a clause with no item) are left out. For the answer keys: evals.compare_to_key (case B, via as_mapping) and
    schedule.compare_to_key (case C, {"items": choices})."""
    out = [{"ref": ref, "status": "priced", "system": system, "qty": D(row.get("qty"))}
           for ref, _, system, row in _priced_rows(quotation, prefix, prelims_items)]
    _, notes, _ = terms_notes(quotation.get("terms"), prefix)
    out += [{"ref": n["ref"], "status": n["status"], "system": n["system"], "qty": None}
            for n in notes if n["status"] != "note"]
    return out


def as_mapping(chosen: list[dict]) -> dict:
    """choices() as a mapping.v1-like dict for evals.compare_to_key: priced is mapped, anything else unmapped."""
    return {"items": [{"item": c["ref"], "status": "mapped" if c["status"] == "priced" else "unmapped",
                       "system": c["system"] if c["status"] == "priced" else None} for c in chosen]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.erpnext_read", description=__doc__.split("\n")[0])
    ap.add_argument("quotation", help="an ERPNext Quotation as JSON (GET /api/resource/Quotation/<name>, 'data')")
    ap.add_argument("request", help="the request.v1 file it prices")
    ap.add_argument("-o", "--out")
    ap.add_argument("--option", default=option_name("d2"))
    ap.add_argument("--prefix", default="", help="record prefix on item codes, e.g. W28-")
    ap.add_argument("--prelims-item", action="append", default=None, help="item code(s) of prelims lines")
    a = ap.parse_args(argv)
    if a.out and Path(a.out).resolve() in {Path(a.quotation).resolve(), Path(a.request).resolve()}:
        print("the output path is an input file: inputs are never written", file=sys.stderr)
        return 2
    try:
        q, request = load_json(a.quotation), load_json(a.request)
    except (OSError, ValueError) as e:                  # ADR 0020: an input that cannot be read, exit 1
        print(f"cannot read: {e}", file=sys.stderr)
        return 1
    q = q.get("data", q)
    est, problems = quotation_to_estimate(q, request, a.option, prefix=a.prefix,
                                          prelims_items=tuple(a.prelims_item or ["PRELIMS"]))
    if est is None:
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    text = dumps(est)
    if a.out:
        Path(a.out).write_text(text)
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
