"""Case B bill workbook in and out (W2.17, ADR 0019): read a main contractor's bill .xlsx into request items by a
small layout file, and write our rates and totals into a copy of their own workbook, layout kept. Plain code,
standard library only (zipfile and XML text), no model, no network.

Claude (on the firm's plan, rule 6) looks at the workbook (the `dump` command prints its first rows) and writes
layout.json (`bill_layout.v2`) by prompt prompts/read_bill_layout.v2.md: which sheets, the header row, the columns
for ref, description, qty, unit, rate and total, rows to skip (page totals, carried forward, collection lines) and,
optional (v2, W2.20), where the bill asks for our prelims, overheads and profit (an item or a cell). v1 layouts are
still read. This module checks the layout, reads the items (units to our list, qty from numbers or text) and, after
the engine has priced them, writes only the rate and total cells of priced items (and an optional note cell), and
our prelims, overheads and profit where the layout names them, into a copy. Every other zip entry is copied byte for
byte; in an edited sheet only the target cells change. The input file is never written. Nothing is sent (rule 5).

  python3 -m builders_estimate.bill_xlsx dump BILL.xlsx [--rows 40] [--sheet NAME]
  python3 -m builders_estimate.bill_xlsx check BILL.xlsx LAYOUT.json
  python3 -m builders_estimate.bill_xlsx read BILL.xlsx LAYOUT.json [-o REQUEST.json]
  python3 -m builders_estimate.bill_xlsx write BILL.xlsx LAYOUT.json ESTIMATE.json -o PRICED.xlsx

`write` exits 3 (ADR 0020) when the copy is written but an item is not priced, a rate of ours is not written, or a
named addition is not written; 1 on a problem in the bill or layout; 2 when the output is an input.
Design: architecture/design/bill-workbook.md.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import zipfile
from decimal import Decimal, InvalidOperation
from pathlib import Path
from xml.etree import ElementTree
from xml.sax.saxutils import escape

from builders_estimate.engine import dumps
from builders_estimate.schema import _date_ok, _duplicates, check_shape, load_json, load_schema
from builders_estimate.takeoff import TakeoffError, read_workbook

UNITS = ("m", "m2", "m3", "nr", "item", "hour", "week", "kg", "t")    # request.v1 units
ROLES = ("ref", "description", "qty", "unit", "rate", "total")
LAYOUTS = ("bill_layout.v1", "bill_layout.v2")
PARTS = ("prelims", "overheads", "profit")            # estimate totals a v2 layout may place (additions)
# Common bill unit words (after _unit_word: lower case, no spaces, dots or ^, superscripts as digits) -> our unit.
ALIASES = {"m": "m", "lm": "m", "linm": "m", "rm": "m", "metre": "m", "metres": "m", "meter": "m", "meters": "m",
           "m2": "m2", "sqm": "m2", "sqmetre": "m2", "sqmetres": "m2",
           "m3": "m3", "cum": "m3", "cubm": "m3",
           "nr": "nr", "no": "nr", "nos": "nr", "nr's": "nr", "number": "nr", "each": "nr", "ea": "nr",
           "item": "item", "items": "item", "sum": "item", "ls": "item", "lumpsum": "item",
           "hour": "hour", "hours": "hour", "hr": "hour", "hrs": "hour", "h": "hour",
           "week": "week", "weeks": "week", "wk": "week", "wks": "week",
           "kg": "kg", "t": "t", "tonne": "t", "tonnes": "t"}
_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
_QTY = re.compile(r"^(?:\d+|\d{1,3}(?:,\d{3})+|\d{1,3}(?: \d{3})+)(?:\.\d+)?$")   # 1250, 1,250, 1 250 (.5)
QTY_DP = 6                    # decimal places kept from a number cell: more is float drift
# workbook.xml children that come after calcPr (ECMA-376 order): a new calcPr goes before the first of these.
_AFTER_CALC = ("oleSize", "customWorkbookViews", "pivotCaches", "smartTagPr", "smartTagTypes", "webPublishing",
               "fileRecoveryPr", "webPublishObjects", "extLst")


class BillXlsxError(ValueError):
    """The bill workbook or its layout has a problem; the message lists every one."""


# ---- layout -----------------------------------------------------------------------------------------------------

def read_layout(path: str | Path) -> dict:
    """layout.json as a dict (numbers as Decimal). Raises BillXlsxError when it cannot be read."""
    try:
        doc = load_json(path)
    except (OSError, ValueError) as e:
        raise BillXlsxError(f"cannot read the layout: {e}") from None
    if not isinstance(doc, dict):
        raise BillXlsxError(f"{path}: not a layout (a JSON object)")
    return doc


def col_number(letters: str) -> int:
    """1-based column number: A -> 1, AA -> 27."""
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - 64
    return n


def _cell(rows: list[list], row: int, letters: str):
    vals = rows[row - 1] if 0 < row <= len(rows) else []
    i = col_number(letters) - 1
    return vals[i] if i < len(vals) else None


def _text(v) -> str:
    if v is None:
        return ""
    if isinstance(v, Decimal):
        return str(int(v)) if v == v.to_integral_value() else format(v.normalize(), "f")
    return str(v).strip()


def check_layout(layout: dict, book: dict[str, list[list]] | None = None, digest: str | None = None) -> list[str]:
    """All checks for one layout.json: shape, dates, unit words, columns. With the workbook (as read by
    takeoff.read_workbook) also: each sheet exists and each named column has a header; with its sha256, that the
    layout was read from this very file. Empty list = fine."""
    if layout.get("schema") not in LAYOUTS:
        return [f"schema: {layout.get('schema')!r} is not one of {', '.join(LAYOUTS)}"]
    out = check_shape(layout, load_schema(layout["schema"]))
    if out:
        return out
    out += _date_ok(layout["job"]["return_by"], "job.return_by") + _date_ok(layout["made_on"], "made_on")
    for word, unit in layout.get("units", {}).items():
        if unit not in UNITS:
            out.append(f"units: {word!r} -> {unit!r} is not one of our units ({', '.join(UNITS)})")
    if digest is not None and digest != layout["bill"]["sha256"]:
        out.append(f"bill.sha256: the layout was read from another file ({layout['bill']['sha256'][:12]}...), this "
                   f"workbook is {digest[:12]}...: a new revision? Read the layout again")
    for part, place in layout.get("additions", {}).items():
        if len(place) != 1:
            out.append(f"additions.{part}: give exactly one of ref (an item of the bill) or cell (Sheet!F12)")
        elif "cell" in place and book is not None and place["cell"].rsplit("!", 1)[0] not in book:
            out.append(f"additions.{part}: no sheet {place['cell'].rsplit('!', 1)[0]!r}; the workbook has "
                       f"{', '.join(map(repr, book))}")
    for i, b in enumerate(layout["blocks"]):
        at = f"blocks[{i}] (sheet {b['sheet']!r})"
        cols = b["columns"]
        for letter in _duplicates(list(cols.values())):
            roles = [r for r, c in cols.items() if c == letter]
            out.append(f"{at}: column {letter} is named for {' and '.join(roles)}")
        if b["first_row"] <= b["header_row"]:
            out.append(f"{at}: first_row {b['first_row']} is not below header_row {b['header_row']}")
        if "last_row" in b and b["last_row"] < b["first_row"]:
            out.append(f"{at}: last_row {b['last_row']} is above first_row {b['first_row']}")
        if book is None:
            continue
        if b["sheet"] not in book:
            out.append(f"{at}: no such sheet; the workbook has {', '.join(map(repr, book))}")
            continue
        rows = book[b["sheet"]]
        for role in ROLES:
            if not _text(_cell(rows, b["header_row"], cols[role])):
                out.append(f"{at}: header row {b['header_row']}, column {cols[role]} ({role}) is empty: is it the "
                           f"right column?")
    return out


# ---- reading the bill -------------------------------------------------------------------------------------------

def _unit_word(text: str) -> str:
    s = str(text).strip().lower().replace("²", "2").replace("³", "3")
    return re.sub(r"[\s.^]", "", s)


def unit_of(text: str, extra: dict | None = None) -> str | None:
    """Our unit for a bill's unit word, or None when not known. extra: the layout's own words (checked first)."""
    w = _unit_word(text)
    own = {_unit_word(k): v for k, v in (extra or {}).items()}
    return own.get(w) or ALIASES.get(w)


def _qty(v) -> tuple[Decimal | None, str | None]:
    """(qty, problem). Numbers as given, rounded to QTY_DP decimal places when they have more (a float stored as
    12.300000000000001 is 12.3); text such as '12.5', '1,250' or '12,500.5' read as a number, a comma or space only
    between groups of three digits ('12,5', '1.250,5' and '1,2,3' are problems, W2.19); empty is None."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, None
    if isinstance(v, Decimal):
        if v.as_tuple().exponent < -QTY_DP:                         # float drift: 12.300000000000001 is 12.3
            v = v.quantize(Decimal(1).scaleb(-QTY_DP))
            v = v.quantize(Decimal(1)) if v == v.to_integral_value() else v.normalize()
        return (v, None) if v >= 0 else (None, f"qty {v} is below 0")
    t = str(v).strip()
    if not _QTY.match(t):
        return None, f"qty {t!r} is not a number"
    try:
        return Decimal(t.replace(",", "").replace(" ", "")), None
    except InvalidOperation:                        # pragma: no cover - _QTY already allows only digits
        return None, f"qty {str(v).strip()!r} is not a number"


def _nonzero(v) -> bool:
    if isinstance(v, Decimal):
        return v != 0
    return bool(_text(v)) and _text(v) not in ("-", "0")


def digest_of(path: str | Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_bill(xlsx: str | Path, layout: dict) -> dict:
    """The bill items of a main contractor's workbook, by its layout. Returns {items (request.v1 items, bill order),
    places (ref -> (sheet, row)), problems, skipped (sheet, row, why), headings (count), digest}. With any problem,
    items is empty: nothing is half read."""
    try:
        book = read_workbook(xlsx)
        digest = digest_of(xlsx)
    except (TakeoffError, OSError) as e:
        raise BillXlsxError(f"cannot read the bill: {e}") from None
    res = {"items": [], "places": {}, "problems": [], "skipped": [], "headings": 0, "digest": digest}
    problems = check_layout(layout, book, digest)
    if problems:
        res["problems"] = problems
        return res
    items, places, seen = [], {}, {}
    name = layout["bill"]["file"]
    for b in layout["blocks"]:
        rows, cols, sheet = book[b["sheet"]], b["columns"], b["sheet"]
        skip = set(b.get("skip_rows", []))
        head = [_text(_cell(rows, b["header_row"], cols[r])).lower() for r in ("ref", "description", "qty", "unit")]
        heading, after_item = [], True
        for r in range(b["first_row"], b.get("last_row", len(rows)) + 1):
            at = f"sheet {sheet!r} row {r}"
            if r in skip:
                res["skipped"].append((sheet, r, "skip_rows"))
                continue
            v = {role: _cell(rows, r, cols[role]) for role in ROLES}
            t = {role: _text(v[role]) for role in ROLES}
            if not any(t.values()):
                continue
            if [t[k].lower() for k in ("ref", "description", "qty", "unit")] == head:
                res["skipped"].append((sheet, r, "header repeated"))
                continue
            if not (t["unit"] or t["qty"]):
                if _nonzero(v["total"]):
                    problems.append(f"{at}: a total ({t['total']}) but no qty or unit: a page total, carried "
                                    f"forward or collection line? Add the row to skip_rows")
                elif t["description"] or t["ref"]:
                    if after_item:
                        heading, after_item = [], False
                    heading.append(" ".join(x for x in (t["ref"], t["description"]) if x))
                    res["headings"] += 1
                continue
            after_item = True
            ref = (b.get("ref_prefix", "") + t["ref"]) if t["ref"] else ""
            if not ref:
                problems.append(f"{at}: an item (it has a qty or unit) with no ref in column {cols['ref']}")
            if not t["description"]:
                problems.append(f"{at}: item {ref or '?'} has no description in column {cols['description']}")
            unit = unit_of(t["unit"], layout.get("units")) if t["unit"] else None
            if not t["unit"]:
                problems.append(f"{at}: item {ref or '?'} has a qty but no unit")
            elif unit is None:
                problems.append(f"{at}: item {ref or '?'}: unit {t['unit']!r} is not one we know "
                                f"({', '.join(UNITS)}); if it is one of ours by another word, add it to the layout's "
                                f"units")
            qty, bad = _qty(v["qty"])
            if bad:
                problems.append(f"{at}: item {ref or '?'}: {bad}")
            desc = t["description"]
            if b.get("headings") == "join" and heading:
                desc = f"{' / '.join(heading)}: {desc}"
            if ref:
                seen.setdefault(ref, []).append(at)
                places[ref] = (sheet, r)
            items.append({"ref": ref, "source": "bill", "description": desc, "qty": qty, "unit": unit or t["unit"],
                          "document": name})
    for ref in _duplicates([it["ref"] for it in items if it["ref"]]):
        problems.append(f"items: ref {ref!r} is used more than once ({'; '.join(seen[ref])}): give each page or block "
                        f"its own ref_prefix")
    if not items and not problems:
        problems.append("no items found: check first_row, last_row and the columns")
    for part, place in layout.get("additions", {}).items():
        if "ref" in place and place["ref"] not in places:
            problems.append(f"additions.{part}: ref {place['ref']!r} is not an item read from the bill")
    res["problems"] = problems
    if not problems:
        res["items"], res["places"] = items, places
    return res


def to_request(read: dict, layout: dict) -> dict:
    """A request.v1 (case B, not yet mapped) from a clean read_bill result and its layout's job details."""
    job = layout["job"]
    head = {"id": job["id"], "case": "B", "return_by": job["return_by"], "vat_treatment": job["vat_treatment"]}
    if "form_of_contract" in job:
        head["form_of_contract"] = job["form_of_contract"]
    note = (f"bill items read by plain code from {layout['bill']['file']} by layout ({layout['prompt']}, "
            f"{layout['made_by']}, {layout['made_on']})")
    head["note"] = f"{job['note']}. {note}" if job.get("note") else note
    return {"schema": "request.v1", "request": head,
            "documents": [{"name": layout["bill"]["file"], "kind": "bill", "sha256": read["digest"]}],
            "items": read["items"], "mapping": [], "unpriced": []}


def load_bill(xlsx: str | Path, layout: dict) -> tuple[dict, dict]:
    """(request, places) from the workbook and its layout. Raises BillXlsxError listing every problem."""
    read = read_bill(xlsx, layout)
    if read["problems"]:
        raise BillXlsxError("; ".join(read["problems"]))
    return to_request(read, layout), read["places"]


# ---- writing into a copy ----------------------------------------------------------------------------------------

def sheet_parts(z: zipfile.ZipFile) -> dict[str, str]:
    """Sheet name -> its part in the zip (xl/worksheets/sheetN.xml), from workbook.xml and its rels."""
    rels = ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    target = {r.get("Id"): r.get("Target") for r in rels}
    out = {}
    for sh in ElementTree.fromstring(z.read("xl/workbook.xml")).iter(f"{_MAIN}sheet"):
        t = target[sh.get(_REL_ID)].lstrip("/")
        out[sh.get("name")] = t if t.startswith("xl/") else f"xl/{t}"
    return out


def _prefix(xml: str, tag: str) -> str:
    m = re.search(rf"<(\w+:)?{tag}\b", xml)
    return (m.group(1) or "") if m else ""


def _new_cell(p: str, ref: str, attrs: str, kind: str, value, formula: str = "") -> str:
    attrs = re.sub(r'\s+t="[^"]*"', "", attrs)
    attrs = re.sub(r'\s+r="[^"]*"', "", attrs)
    if kind == "text":
        text = escape(_BAD.sub("", str(value)))
        return f'<{p}c r="{ref}"{attrs} t="inlineStr"><{p}is><{p}t xml:space="preserve">{text}</{p}t></{p}is></{p}c>'
    return f'<{p}c r="{ref}"{attrs}>{formula}<{p}v>{format(Decimal(value), "f")}</{p}v></{p}c>'


def edit_sheet(xml: str, cells: dict[str, tuple[str, object]]) -> tuple[str, list[str]]:
    """Set cells in one worksheet's XML text, changing nothing else. cells: ref -> (kind, value), kind one of
    'value' (a number; refused over a formula), 'keep_formula' (a number as the cached value; a formula already in
    the cell is kept as it is) or 'text' (an inline string; refused over a formula). Returns the new XML and what was
    not written, with why. A cell's own style (s) is kept."""
    p = _prefix(xml, "sheetData")
    skipped = []
    for ref, (kind, value) in cells.items():
        letters, row = re.match(r"([A-Z]+)(\d+)$", ref).groups()
        m = re.search(rf'<{p}row\b[^>]*?\sr="{row}"[^>]*?(?:/>|>.*?</{p}row>)', xml, re.S)
        if m is None:
            raise BillXlsxError(f"row {row} not found in the sheet XML (rows without numbers?): open and save the bill "
                                f"in Excel, then read the layout again")
        rowxml = m.group(0)
        c = re.search(rf'<{p}c\b([^>]*?\sr="{ref}"[^>]*?)(?:/>|>(.*?)</{p}c>)', rowxml, re.S)
        if c is not None:
            attrs, body = c.group(1), c.group(2) or ""
            f = re.search(rf"<{p}f\b[^>]*?(?:/>|>.*?</{p}f>)", body, re.S)
            if f is not None and kind != "keep_formula":
                skipped.append(f"{ref}: holds a formula, not written over")
                continue
            new = _new_cell(p, ref, attrs, kind, value, f.group(0) if f is not None else "")
            rowxml = rowxml[:c.start()] + new + rowxml[c.end():]
        else:
            new = _new_cell(p, ref, "", kind, value)
            if rowxml.endswith("/>"):
                rowxml = rowxml[:-2] + f">{new}</{p}row>"
            else:
                at = rowxml.rindex(f"</{p}row>")
                for o in re.finditer(rf'<{p}c\b[^>]*?\sr="([A-Z]+)\d+"', rowxml):
                    if col_number(o.group(1)) > col_number(letters):
                        at = o.start()
                        break
                rowxml = rowxml[:at] + new + rowxml[at:]
        xml = xml[:m.start()] + rowxml + xml[m.end():]
    return xml, skipped


def _full_calc(xml: str) -> str:
    """workbook.xml with calcPr fullCalcOnLoad="1": Excel recalculates every formula when it opens the copy."""
    p = _prefix(xml, "workbook")
    m = re.search(rf"<{p}calcPr\b([^>]*?)(/?)>", xml)
    if m is not None:
        attrs = re.sub(r'\s+fullCalcOnLoad="[^"]*"', "", m.group(1))
        return xml[:m.start()] + f'<{p}calcPr{attrs} fullCalcOnLoad="1"{m.group(2)}>' + xml[m.end():]
    later = [x.start() for t in _AFTER_CALC if (x := re.search(rf"<{p}{t}\b", xml))]
    at = min(later) if later else xml.rindex(f"</{p}workbook>")
    return xml[:at] + f'<{p}calcPr fullCalcOnLoad="1"/>' + xml[at:]


def _formula_refs(xml: str) -> set[str]:
    """The refs of a worksheet's cells that hold a formula (<f>, a shared formula child included)."""
    return set(re.findall(r'<(?:\w+:)?c\b[^>]*?\sr="([A-Z]+\d+)"[^>]*?>\s*<(?:\w+:)?f\b', xml))


def plan_rates(xlsx_in: str | Path, layout: dict, est: dict) -> tuple[dict[str, dict], dict]:
    """The cells to write (sheet name -> ref -> (kind, value)) and a report. A priced item gets our rate and our
    total (a formula in the total cell is kept, its cached value set). Not written, with why, and not counted as
    priced or measured: a row whose rate cell holds a figure or a formula (neither cell), and the total of a row whose
    total cell holds their own value or text such as "Incl" (the rate is still written, W2.19). Then our prelims,
    overheads and profit where a v2 layout names a place (plan_additions). Raises BillXlsxError when the bill and the
    estimate do not belong together."""
    request, places = load_bill(xlsx_in, layout)
    if est["estimate"]["request"] != layout["job"]["id"]:
        raise BillXlsxError(f"the estimate is for {est['estimate']['request']}, the layout for {layout['job']['id']}")
    lines = {ln["ref"]: ln for ln in est["lines"]}
    stray = [r for r in lines if r not in places]
    if stray:
        raise BillXlsxError(f"estimate lines not in the bill: {', '.join(stray)}")
    book = read_workbook(xlsx_in)
    with zipfile.ZipFile(xlsx_in) as z:
        formulas = {name: _formula_refs(z.read(part).decode("utf-8")) for name, part in sheet_parts(z).items()}
    why = {a["item"]: a["text"] for a in est.get("assumptions", []) if a.get("kind") == "not priced" and a.get("item")}
    asks = {q["item"]: q["text"] for q in est.get("questions", []) if q.get("item")}
    block = {}
    for b in layout["blocks"]:
        for r in range(b["first_row"], b.get("last_row", len(book[b["sheet"]])) + 1):
            block.setdefault((b["sheet"], r), b["columns"])
    targets = {pl["ref"]: part for part, pl in layout.get("additions", {}).items() if "ref" in pl}
    cells: dict[str, dict] = {}
    report = {"priced": 0, "not priced": 0, "skipped": [], "measured": Decimal(0)}

    def put_note(ref: str, note: str) -> None:
        sheet, row = places[ref]
        cols = block[(sheet, row)]
        if "note" not in cols:
            return
        if _text(_cell(book[sheet], row, cols["note"])):
            report["skipped"].append(f"{ref} ({sheet}!{cols['note']}{row}): note cell not empty; not written over")
        else:
            cells.setdefault(sheet, {})[f"{cols['note']}{row}"] = ("text", note)

    def not_priced(ref: str) -> None:
        report["not priced"] += 1
        ask = asks.get(ref, "")
        ask = ask[len("not priced: "):] if ask.startswith("not priced: ") else ask
        put_note(ref, f"DRAFT: NOT PRICED: {ask or why.get(ref) or 'no estimate line'}")

    for it in request["items"]:
        sheet, row = places[it["ref"]]
        cols = block[(sheet, row)]
        mine = cells.setdefault(sheet, {})
        ln = lines.get(it["ref"])
        note = None
        if it["ref"] in targets:
            if ln is not None:
                raise BillXlsxError(f"additions.{targets[it['ref']]}: the layout puts our {targets[it['ref']]} in "
                                    f"item {it['ref']}, but the estimate prices it as a line: map it unmapped")
            continue                                          # plan_additions writes it, or calls it not priced
        if ln is not None:
            given = _cell(book[sheet], row, cols["rate"])
            if _nonzero(given):
                report["skipped"].append(f"{it['ref']} ({sheet}!{cols['rate']}{row}): the bill already gives a rate "
                                         f"({_text(given)}); not written over")
                continue
            rate_at, total_at = f"{cols['rate']}{row}", f"{cols['total']}{row}"
            if rate_at in formulas.get(sheet, set()):                 # W2.19: the whole row, not the total alone
                report["skipped"].append(f"{it['ref']} ({sheet}!{rate_at}): the rate cell holds a formula; rate and "
                                         f"total not written")
                continue
            mine[rate_at] = ("value", Decimal(ln["unit_rate"]))
            total = _cell(book[sheet], row, cols["total"])
            if total_at not in formulas.get(sheet, set()) and _nonzero(total):
                report["skipped"].append(f"{it['ref']} ({sheet}!{total_at}): not written: their total holds a value "
                                         f"({_text(total)}); our rate is written, the total is theirs to check")
                continue                                            # W2.19: never over their figure or "Incl"
            mine[total_at] = ("keep_formula", Decimal(ln["total"]))
            report["priced"] += 1
            report["measured"] += Decimal(ln["total"])
            if ln.get("confidence", "sure") != "sure":
                note = f"DRAFT: mapping {ln['confidence']}: estimator to check"
        else:
            not_priced(it["ref"])
        if note:
            put_note(it["ref"], note)
    qty = {it["ref"]: it["qty"] for it in request["items"]}
    plan_additions(layout, est, book, formulas, places, block, qty, cells, report)
    for ref in targets:
        parts = [p for p in PARTS if layout["additions"].get(p, {}).get("ref") == ref]
        if ref in report["addition refs"]:
            put_note(ref, f"DRAFT: our {' and '.join(parts)}: estimator to check")
        elif all(Decimal(est["totals"].get(p, 0)) == 0 for p in parts):
            report["addition refs"].append(ref)
            put_note(ref, f"DRAFT: our {' and '.join(parts)}: £0 here, in our rates")
        else:
            not_priced(ref)
    return cells, report


def plan_additions(layout: dict, est: dict, book: dict, formulas: dict, places: dict, block: dict, qty: dict,
                   cells: dict, report: dict) -> None:
    """Our prelims, overheads and profit (the estimate's totals) into the places a v2 layout names (W2.20, P67).
    Parts named at one place are summed there. A part of £0 (markups in our rates) is not written. Same rules as a
    rate: never over their own value or text, never over a formula in a cell we set (a total's formula is kept, its
    cached value set). Not written, with why: a cell that holds a formula or their value; an item whose qty is not 1
    or empty, whose rate cell holds a figure or formula, whose total holds their value, or (no qty) whose total is a
    formula. Adds to report: added [(parts, Sheet!cell, amount)], not added [(part, amount)] (refused or not named:
    the estimator adds them), addition refs (items written), additions refused (named parts not written)."""
    named = layout.get("additions", {})
    amount = {p: Decimal(est["totals"].get(p, 0)) for p in PARTS}
    report.update({"added": [], "not added": [], "addition refs": [], "additions refused": 0})
    groups: dict[tuple[str, str], list[str]] = {}
    for p in PARTS:
        if amount[p] == 0:
            continue
        if p not in named:
            report["not added"].append((p, amount[p]))
            continue
        kind = "ref" if "ref" in named[p] else "cell"
        groups.setdefault((kind, named[p][kind]), []).append(p)
    for (kind, where), parts in groups.items():
        label, total, todo, why = " and ".join(parts), sum(amount[p] for p in parts), {}, None
        if kind == "cell":
            sheet, ref = where.rsplit("!", 1)
            letters, row = re.match(r"([A-Z]+)(\d+)$", ref).groups()
            v, at = _cell(book[sheet], int(row), letters), where
            if ref in formulas.get(sheet, set()):
                why = "the cell holds a formula"
            elif _nonzero(v):
                why = f"the cell holds their own value ({_text(v)})"
            else:
                todo[ref] = ("value", total)
        else:
            sheet, row = places[where]
            cols, f, q = block[(sheet, row)], formulas.get(sheet, set()), qty[where]
            rate_at, total_at = f"{cols['rate']}{row}", f"{cols['total']}{row}"
            rate_v, total_v = _cell(book[sheet], row, cols["rate"]), _cell(book[sheet], row, cols["total"])
            at = f"{sheet}!{total_at}"
            if q is not None and q != 1:
                why = f"item {where} has qty {_text(q)}: a lump sum goes in an item of qty 1 or no qty"
            elif rate_at in f:
                why = f"item {where}'s rate cell holds a formula"
            elif _nonzero(rate_v):
                why = f"item {where} already has a rate ({_text(rate_v)})"
            elif total_at not in f and _nonzero(total_v):
                why = f"item {where}'s total holds their value ({_text(total_v)})"
            elif q is None and total_at in f:
                why = f"item {where} has no qty and its total is a formula"
            else:
                if q is not None:
                    todo[rate_at] = ("value", total)
                todo[total_at] = ("keep_formula", total)
        mine = cells.setdefault(sheet, {})
        clash = sorted(set(todo) & set(mine))
        if clash:
            raise BillXlsxError(f"additions.{parts[0]}: {sheet}!{clash[0]} is also a cell we write for an item: "
                                f"name another place")
        if why is not None:
            report["skipped"].append(f"our {label} £{total:,.2f} ({at}): not written: {why}")
            report["additions refused"] += len(parts)
            report["not added"] += [(p, amount[p]) for p in parts]
            continue
        mine.update(todo)
        report["added"].append((label, at, total))
        if kind == "ref":
            report["addition refs"].append(where)
    report["not added"].sort(key=lambda x: PARTS.index(x[0]))


def write_rates(xlsx_in: str | Path, layout: dict, est: dict, xlsx_out: str | Path) -> dict:
    """Write our rates and totals into a copy of the main contractor's workbook. Only the rate and total cells of
    priced items change (a total cell's formula is kept, its cached value set to our total) and, when the layout
    names a note column, a note on unpriced and not-sure items. Every other zip entry is copied byte for byte, except:
    workbook.xml gets fullCalcOnLoad="1" and calcChain.xml (Excel's cache of formula order) is dropped, with its
    content type and relationship, so Excel recalculates the bill's own sums on open and rebuilds the cache, rather
    than show stale totals or offer to repair the file. The input is never written. Returns a report: priced, not
    priced, skipped (with why), measured (sum of our totals written)."""
    src, dst = Path(xlsx_in), Path(xlsx_out)
    if src.resolve() == dst.resolve():
        raise BillXlsxError("the output is the bill itself: the bill is never written")
    cells, report = plan_rates(src, layout, est)
    tmp = dst.with_name(f".{dst.name}.{os.getpid()}.tmp")
    try:
        with zipfile.ZipFile(src) as zin:
            names = zin.namelist()
            parts = sheet_parts(zin)
            new: dict[str, bytes] = {}
            for sheet, todo in cells.items():
                if todo:
                    xml, skipped = edit_sheet(zin.read(parts[sheet]).decode("utf-8"), todo)
                    report["skipped"] += [f"{sheet}!{s}" for s in skipped]
                    new[parts[sheet]] = xml.encode("utf-8")
            new["xl/workbook.xml"] = _full_calc(zin.read("xl/workbook.xml").decode("utf-8")).encode("utf-8")
            chain = "xl/calcChain.xml" in names
            if chain:
                ct = zin.read("[Content_Types].xml").decode("utf-8")
                new["[Content_Types].xml"] = re.sub(r'<(\w+:)?Override\b[^>]*PartName="/xl/calcChain\.xml"[^>]*/>',
                                                    "", ct).encode("utf-8")
                rels = zin.read("xl/_rels/workbook.xml.rels").decode("utf-8")
                new["xl/_rels/workbook.xml.rels"] = re.sub(
                    r'<(\w+:)?Relationship\b[^>]*Target="[^"]*calcChain\.xml"[^>]*/>', "", rels).encode("utf-8")
            with zipfile.ZipFile(tmp, "w") as zout:
                for info in zin.infolist():
                    if chain and info.filename == "xl/calcChain.xml":
                        continue
                    zi = zipfile.ZipInfo(info.filename, info.date_time)
                    zi.compress_type, zi.external_attr = info.compress_type, info.external_attr
                    zout.writestr(zi, new.get(info.filename) or zin.read(info.filename))
        os.replace(tmp, dst)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return report


def write_exit(est: dict, report: dict) -> int:
    """ADR 0020 for a written copy: 3 when an item is not priced, a rate of ours is not written, or a named addition
    is not written; else 0."""
    short = report["not priced"] or report["priced"] < len(est["lines"]) or report.get("additions refused", 0)
    return 3 if short else 0


# ---- command line -----------------------------------------------------------------------------------------------

def dump(xlsx: str | Path, rows: int = 40, sheet: str | None = None) -> str:
    """The workbook as text for Claude to read: its sha256, each sheet's merged ranges and first rows, one line per
    row: row number, then column:value for each cell that is not empty."""
    book = read_workbook(xlsx)
    out = [f"{xlsx}: sha256 {digest_of(xlsx)}; sheets: {', '.join(map(repr, book))}"]
    with zipfile.ZipFile(xlsx) as z:
        parts = sheet_parts(z)
        merged = {n: re.findall(r'<(?:\w+:)?mergeCell\b[^>]*\sref="([A-Z0-9:]+)"', z.read(p).decode("utf-8"))
                  for n, p in parts.items()}
    from builders_estimate.xlsx import col
    for name, data in book.items():
        if sheet is not None and name != sheet:
            continue
        out += ["", f"== sheet {name!r}: {len(data)} rows; merged: {', '.join(merged.get(name, [])) or 'none'}"]
        for r, vals in enumerate(data[:rows], 1):
            cells = [f"{col(i)}:{_text(v)}" for i, v in enumerate(vals, 1) if _text(v)]
            if cells:
                out.append(f"{r:>4} | " + " | ".join(cells))
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.bill_xlsx", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dump", help="print the workbook's first rows, for writing the layout")
    d.add_argument("bill")
    d.add_argument("--rows", type=int, default=40)
    d.add_argument("--sheet")
    for name in ("check", "read", "write"):
        s = sub.add_parser(name)
        s.add_argument("bill")
        s.add_argument("layout")
        if name == "write":
            s.add_argument("estimate")
        if name in ("read", "write"):
            s.add_argument("-o", "--out", required=name == "write")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "dump":
            print(dump(a.bill, a.rows, a.sheet), end="")
            return 0
        layout = read_layout(a.layout)
        if getattr(a, "out", None) and Path(a.out).resolve() in {Path(x).resolve() for x in
                                                                 (a.bill, a.layout, getattr(a, "estimate", a.bill))}:
            print("the output is an input file: inputs are never written", file=sys.stderr)
            return 2
        if a.cmd == "write":
            est = load_json(a.estimate)
            r = write_rates(a.bill, layout, est, a.out)
            print(f"DRAFT -> {a.out}: {r['priced']} priced, {r['not priced']} not priced, measured £{r['measured']:,.2f}"
                  + "".join(f"\n- our {x[0]} £{x[2]:,.2f} written in {x[1]}" for x in r["added"])
                  + "".join(f"\n- not written: {s}" for s in r["skipped"]))
            return write_exit(est, r)
        read = read_bill(a.bill, layout)
        if read["problems"]:
            for p in read["problems"]:
                print(f"- {p}", file=sys.stderr)
            return 1
        req = to_request(read, layout)
        if a.cmd == "check":
            print(f"{a.layout}: ok, {len(req['items'])} items, {read['headings']} heading rows, "
                  f"{len(read['skipped'])} rows skipped")
            for it in req["items"]:
                sheet, row = read["places"][it["ref"]]
                print(f"  {sheet}!{row}  {it['ref']}  {it['qty'] if it['qty'] is not None else '-'} {it['unit']}  "
                      f"{it['description'][:70]}")
        elif a.out:
            Path(a.out).write_text(dumps(req))
            print(f"{len(req['items'])} items -> {a.out}")
        else:
            print(dumps(req), end="")
        return 0
    except (BillXlsxError, TakeoffError, OSError, ValueError) as e:
        print(f"cannot: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
