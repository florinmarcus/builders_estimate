"""Draft estimate .xlsx and draft quote text from an estimate.json (W2.6, ADR 0009, 0011). Plain code, standard
library only (zipfile and XML text), no model, no network.

The xlsx is made from the JSON twin only, and never read back. Every sheet starts with a DRAFT line. The quote is
text for an estimator to check and send themselves: this module has no way to send anything (rule 5).

  python3 -m builders_estimate.xlsx ESTIMATE.json -o OUT.xlsx [--quote OUT.txt]

Design: architecture/design/engine.md. Layout is our guess until we see the firm's own sheet (P23).
"""
from __future__ import annotations

import argparse
import re
import sys
import zipfile
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

DRAFT = "DRAFT - for an estimator to check. Not sent: builders_estimate never sends a price or quote."
SHEETS = ("Summary", "Lines", "Build-ups", "Materials", "Labour", "Assumptions", "Questions", "Trace", "Quote draft")
VALIDITY_DAYS = 30  # our guess until the firm's own quote is seen (P23)
MONEY, BOLD, RATE = 1, 2, 3  # style ids in STYLES; RATE shows a unit rate to 3 decimals (ADR 0026)
STAMP = (2026, 1, 1, 0, 0, 0)  # fixed zip time: the same estimate gives the same bytes
_BAD = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

STYLES = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0.000"/></numFmts>
<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>
<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>
<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="4"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/><xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/><xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/></cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


class Cell:
    """One cell: a value (text or number), an optional formula (its cached value is `value`) and a style id."""
    __slots__ = ("value", "formula", "style")

    def __init__(self, value, formula: str | None = None, style: int = 0):
        self.value, self.formula, self.style = value, formula, style


def col(n: int) -> str:
    """Column letters for a 1-based column number: 1 -> A, 27 -> AA."""
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell_xml(ref: str, c) -> str:
    if not isinstance(c, Cell):
        c = Cell(c)
    s = f' s="{c.style}"' if c.style else ""
    if c.value is None and c.formula is None:
        return ""
    if isinstance(c.value, (int, Decimal, float)) and not isinstance(c.value, bool):
        f = f"<f>{escape(c.formula)}</f>" if c.formula else ""
        return f'<c r="{ref}"{s}>{f}<v>{format(Decimal(c.value), "f")}</v></c>'
    text = escape(_BAD.sub("", str(c.value)))
    return f'<c r="{ref}"{s} t="inlineStr"><is><t xml:space="preserve">{text}</t></is></c>'


def sheet_xml(rows: list[list]) -> str:
    """One worksheet from rows of cells (plain values or Cell)."""
    body = []
    for i, row in enumerate(rows, 1):
        cells = "".join(_cell_xml(f"{col(j)}{i}", v) for j, v in enumerate(row, 1))
        body.append(f'<row r="{i}">{cells}</row>')
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(body)}</sheetData></worksheet>')


def _head(title: str, cols: list[str]) -> list[list]:
    return [[Cell(DRAFT, style=BOLD)], [Cell(title, style=BOLD)], [Cell(c, style=BOLD) for c in cols]]


def _m(x) -> Cell:
    return Cell(x, style=MONEY) if x is not None else Cell(None)


def sheets(est: dict) -> dict[str, list[list]]:
    """The rows of every sheet, by name (SHEETS order). Only from the estimate.json."""
    h, t = est["estimate"], est["totals"]
    title = f"{h['request']} case {h['case']}, {h['option']}, version {h['version']}"
    out = {}
    out["Summary"] = _head(f"Summary: {title}", ["What", "Value"]) + [
        ["Job", h["request"]], ["Case", h["case"]], ["Option", h["option"]], ["Version", h["version"]],
        ["Made by", h.get("made_by", "")], ["Rates as at", h.get("rates_as_at", "")],
        ["Lines", _m(t["lines"])], ["Prelims", _m(t.get("prelims"))], ["Overheads", _m(t.get("overheads"))],
        ["Profit", _m(t.get("profit"))], [Cell("Net total", style=BOLD), _m(t["net_total"])],
        ["VAT", t.get("vat_note", "")], ["Questions open", len(est.get("questions", []))],
        ["Status", "DRAFT: not checked by an estimator; not sent"]]

    rows = _head(f"Lines: {title}", ["Ref", "System", "Description", "Qty", "Unit", "Materials £/unit",
                                     "Labour h/unit", "Labour £/unit", "Unit rate £", "Total £", "Confidence"])
    first = len(rows) + 1
    for ln in est["lines"]:
        r = len(rows) + 1
        rows.append([ln["ref"], ln.get("system", ""), ln["description"], ln["qty"], ln["unit"],
                     _m(ln.get("materials_per_unit")), ln.get("labour_hours_per_unit"), _m(ln.get("labour_per_unit")),
                     Cell(ln["unit_rate"], style=RATE), Cell(ln["total"], f"ROUND(D{r}*I{r},2)", MONEY),
                     ln.get("confidence", "")])
    last = len(rows)
    rows.append([Cell("Total", style=BOLD)] + [None] * 8 + [Cell(t["lines"], f"SUM(J{first}:J{last})", MONEY)])
    out["Lines"] = rows

    rows = _head(f"Build-ups: {title}", ["Ref", "Resource", "Formula", "Source"])
    for e in est.get("trace", []):
        if e["field"].startswith("build_up:") or e["field"] == "cost_rate":
            rows.append([e["ref"], e["field"].split(":", 1)[-1], e["formula"], e.get("source", "")])
    out["Build-ups"] = rows

    rows = _head(f"Materials to order: {title}", ["Resource", "Unit", "Net qty", "Waste %", "Pack",
                                                  "Order qty", "Total £ (whole packs)"])
    for m in est.get("materials", []):
        rows.append([m["resource"], m["unit"], m["net_qty"], m.get("waste_pct"), m.get("pack_name", ""),
                     m["order_qty"], _m(m["total"])])
    out["Materials"] = rows

    rows = _head(f"Labour: {title}", ["Grade", "Hours", "Rate £/h", "Total £"])
    for i, lab in enumerate(est.get("labour", [])):
        r = len(rows) + 1
        rows.append([lab["grade"], lab["hours"], _m(lab["rate"]), Cell(lab["total"], f"ROUND(B{r}*C{r},2)", MONEY)])
    out["Labour"] = rows

    out["Assumptions"] = _head(f"Assumptions: {title}", ["Item", "Kind", "Text"]) + [
        [a.get("item", ""), a.get("kind", ""), a["text"]] for a in est.get("assumptions", [])]
    out["Questions"] = _head(f"Questions: {title}", ["Item", "To", "Text"]) + [
        [q.get("item", ""), q.get("to", ""), q["text"]] for q in est.get("questions", [])]
    out["Trace"] = _head(f"Trace: where every number comes from: {title}", ["Ref", "Field", "Formula", "Source"]) + [
        [e["ref"], e["field"], e["formula"], e.get("source", "")] for e in est.get("trace", [])]
    out["Quote draft"] = [[Cell(DRAFT, style=BOLD)]] + [[line] for line in quote_text(est).splitlines()]
    return out


def write_xlsx(est: dict, path: str | Path) -> Path:
    """Write the draft estimate workbook. Same estimate, same bytes."""
    return write_workbook(sheets(est), path)


def write_workbook(data: dict[str, list[list]], path: str | Path) -> Path:
    """Write a workbook from rows of cells per sheet name (in order). Plain zip and XML; same rows, same bytes."""
    names = list(data)
    ct = "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-'
                 f'officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, len(names) + 1))
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://'
            'schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="'
            'application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="'
            'application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
            'officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="'
            f'application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>{ct}</Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="http://'
            'schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://'
            'schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>',
        "xl/workbook.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<workbook xmlns="http://'
            'schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/'
            'officeDocument/2006/relationships"><sheets>'
            + "".join(f'<sheet name="{escape(n)}" sheetId="{i}" r:id="rId{i}"/>' for i, n in enumerate(names, 1))
            + '</sheets><calcPr fullCalcOnLoad="1"/></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships '
            'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                      f'relationships/worksheet" Target="worksheets/sheet{i}.xml"/>' for i in range(1, len(names) + 1))
            + f'<Relationship Id="rId{len(names) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
              'relationships/styles" Target="styles.xml"/></Relationships>',
        "xl/styles.xml": STYLES,
    }
    for i, n in enumerate(names, 1):
        files[f"xl/worksheets/sheet{i}.xml"] = sheet_xml(data[n])
    path = Path(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(zipfile.ZipInfo(name, STAMP), text.encode("utf-8"), zipfile.ZIP_DEFLATED)
    return path


def _gbp(x) -> str:
    return f"£{Decimal(x):,.2f}"


def quote_text(est: dict) -> str:
    """The draft quote: cover, price, inclusions, exclusions, qualifications, questions, validity. Plain text,
    marked DRAFT; for the estimator to check, change and send themselves."""
    h, t = est["estimate"], est["totals"]
    out = [f"DRAFT QUOTE - NOT SENT - for an estimator to check, change and send. Job {h['request']}.",
           "",
           "To: the main contractor (name and address: the estimator fills these in)",
           f"Re: price for job {h['request']} (case {h['case']}), rates as at {h.get('rates_as_at', 'not stated')}",
           "",
           f"Our price for the work below is {_gbp(t['net_total'])}, net of VAT.",
           f"VAT: {t.get('vat_note', 'not stated')}.",
           "",
           "Inclusions:"]
    out += [f"- {ln['ref']}: {ln['description']}: {ln['qty']} {ln['unit']}, {_gbp(ln['total'])}" for ln in est["lines"]]
    if t.get("prelims"):
        out.append(f"- Preliminaries: {_gbp(t['prelims'])}")
    gone = ("exclusion", "not priced")
    exc = [a for a in est.get("assumptions", []) if a.get("kind") in gone]
    qual = [a for a in est.get("assumptions", []) if a.get("kind") not in gone + ("draft",)]
    out += ["", "Exclusions and items not priced (estimator to decide: exclude, or priced under another line):"]
    out += [f"- {a['item'] + ': ' if a.get('item') else ''}{a['text']}" for a in exc] or ["- none listed"]
    out += ["", "Qualifications:"] + ([f"- {a['text']}" for a in qual] or ["- none listed"])
    mc = [q for q in est.get("questions", []) if q.get("to") == "main contractor"]
    if mc:
        out += ["", "Tender queries:"] + [f"- {q.get('item') + ': ' if q.get('item') else ''}{q['text']}" for q in mc]
    out += ["", f"Validity: {VALIDITY_DAYS} days from the date of this quote (our guess until the firm's own term is "
                "known).",
            "", "DRAFT: made by plain code from estimate.json. Not checked, not sent."]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    from builders_estimate.schema import check_estimate, load_json

    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.xlsx", description=__doc__.split("\n")[0])
    ap.add_argument("estimate")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--quote")
    a = ap.parse_args(argv)
    outputs = [Path(x).resolve() for x in (a.out, a.quote) if x]
    if Path(a.estimate).resolve() in outputs or len(set(outputs)) < len(outputs):
        print("an output path is the input file or used twice: inputs are never written", file=sys.stderr)
        return 2
    try:
        est = load_json(a.estimate)
    except (OSError, ValueError) as e:                  # ADR 0020: an input that cannot be read, exit 1
        print(f"cannot read: {e}", file=sys.stderr)
        return 1
    problems = check_estimate(est)
    if problems:
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    write_xlsx(est, a.out)
    if a.quote:
        Path(a.quote).write_text(quote_text(est))
    print(f"DRAFT -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
