"""Case B bill workbook in and out (src/builders_estimate/bill_xlsx.py, W2.17): read a main contractor's bill .xlsx
into request items by a layout file, write our rates into a copy of their workbook, layout kept. Every workbook here
is made up and built in this file (shared strings, merged headings, a page total, a repeated header, formulas and a
shared formula in the total column, a second bill sheet, a collection sheet, calcChain.xml); none is a real bill."""
import hashlib
import io
import re
import zipfile
from decimal import Decimal as D
from pathlib import Path
from xml.sax.saxutils import escape

import pytest

from builders_estimate import bill_xlsx as bx
from builders_estimate import pack, schema
from builders_estimate.bill import price_with_mapping
from builders_estimate.engine import dumps
from builders_estimate.schema import load_json
from builders_estimate.takeoff import read_workbook

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
RATES = EVALS / "rates.mock.v1.json"
PRELIMS = EVALS / "prelims.mock.v1.json"
PROMPT = ROOT / "src" / "builders_estimate" / "prompts" / "read_bill_layout.v1.md"
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


# ---- a small made-up xlsx builder: the parts a spreadsheet program writes, by hand ------------------------------

class F:
    """A formula cell: formula text (None for a shared formula child), cached value, shared index and range."""
    def __init__(self, formula, cached=0, si=None, ref=None):
        self.formula, self.cached, self.si, self.ref = formula, cached, si, ref


class S:
    """A styled cell: value (None for a blank styled cell) and style id."""
    def __init__(self, value, s):
        self.value, self.s = value, s


def _col(n):
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def make_book(sheets, shared=True, calc_chain=True):
    """sheets: [(name, rows, merges)]. Strings go to sharedStrings.xml when shared, else inline. Returns bytes."""
    strings, index = [], {}

    def sid(text):
        if text not in index:
            index[text] = len(strings)
            strings.append(text)
        return index[text]

    def cell(ref, v):
        s = ""
        if isinstance(v, S):
            s, v = f' s="{v.s}"', v.value
        if v is None:
            return f'<c r="{ref}"{s}/>' if s else ""
        if isinstance(v, F):
            if v.si is None:
                f = f"<f>{escape(v.formula)}</f>"
            elif v.formula:
                f = f'<f t="shared" ref="{v.ref}" si="{v.si}">{escape(v.formula)}</f>'
            else:
                f = f'<f t="shared" si="{v.si}"/>'
            return f'<c r="{ref}"{s}>{f}<v>{v.cached}</v></c>'
        if isinstance(v, (int, float, D)):
            return f'<c r="{ref}"{s}><v>{v}</v></c>'
        if shared:
            return f'<c r="{ref}"{s} t="s"><v>{sid(v)}</v></c>'
        return f'<c r="{ref}"{s} t="inlineStr"><is><t>{escape(v)}</t></is></c>'

    chain, parts = [], {}
    for i, (name, rows, merges) in enumerate(sheets, 1):
        body = []
        for r, row in enumerate(rows, 1):
            cells = "".join(cell(f"{_col(j)}{r}", v) for j, v in enumerate(row, 1))
            chain += [f'<c r="{_col(j)}{r}" i="{i}"/>' for j, v in enumerate(row, 1) if isinstance(v, F)]
            body.append(f'<row r="{r}" spans="1:7">{cells}</row>' if cells else f'<row r="{r}" spans="1:7"/>')
        mc = (f'<mergeCells count="{len(merges)}">' + "".join(f'<mergeCell ref="{m}"/>' for m in merges)
              + "</mergeCells>") if merges else ""
        parts[f"xl/worksheets/sheet{i}.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<worksheet xmlns="{NS}" xmlns:r="{RNS}">'
            f'<dimension ref="A1:G{len(rows)}"/><sheetViews><sheetView workbookViewId="0"/></sheetViews>'
            f'<sheetFormatPr defaultRowHeight="15"/><cols><col min="2" max="2" width="60" customWidth="1"/></cols>'
            f'<sheetData>{"".join(body)}</sheetData>{mc}<pageMargins left="0.7" right="0.7" top="0.75" '
            f'bottom="0.75" header="0.3" footer="0.3"/></worksheet>')
    n = len(sheets)
    over = "".join(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-'
                   f'officedocument.spreadsheetml.worksheet+xml"/>' for i in range(1, n + 1))
    if shared:
        over += ('<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-'
                 'officedocument.spreadsheetml.sharedStrings+xml"/>')
    if calc_chain:
        over += ('<Override PartName="/xl/calcChain.xml" ContentType="application/vnd.openxmlformats-'
                 'officedocument.spreadsheetml.calcChain+xml"/>')
    rels = "".join(f'<Relationship Id="rId{i}" Type="{RNS}/worksheet" Target="worksheets/sheet{i}.xml"/>'
                   for i in range(1, n + 1))
    rels += f'<Relationship Id="rId{n + 1}" Type="{RNS}/styles" Target="styles.xml"/>'
    if shared:
        rels += f'<Relationship Id="rId{n + 2}" Type="{RNS}/sharedStrings" Target="sharedStrings.xml"/>'
    if calc_chain:
        rels += f'<Relationship Id="rId{n + 3}" Type="{RNS}/calcChain" Target="calcChain.xml"/>'
    files = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<Types xmlns="http://'
            'schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="'
            'application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="'
            'application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-'
            'officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="'
            'application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/><Override PartName="/docProps/'
            'core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>' + over + "</Types>",
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<Relationships xmlns="http://'
            'schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="' + RNS +
            '/officeDocument" Target="xl/workbook.xml"/><Relationship Id="rId2" Type="http://schemas.openxmlformats'
            '.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>',
        "docProps/core.xml": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<cp:coreProperties '
            'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
            'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Made-up bill (test)</dc:title>'
            '</cp:coreProperties>',
        "xl/workbook.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<workbook xmlns="{NS}" '
            f'xmlns:r="{RNS}"><bookViews><workbookView activeTab="1"/></bookViews><sheets>'
            + "".join(f'<sheet name="{escape(s[0])}" sheetId="{i}" r:id="rId{i}"/>' for i, s in enumerate(sheets, 1))
            + '</sheets><calcPr calcId="191029"/></workbook>',
        "xl/_rels/workbook.xml.rels": '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<Relationships '
            'xmlns="http://schemas.openxmlformats.org/package/2006/relationships">' + rels + "</Relationships>",
        "xl/styles.xml": f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<styleSheet xmlns="{NS}">'
            '<fonts count="2"><font><sz val="10"/><name val="Arial"/></font><font><b/><sz val="10"/><name val="Arial"/>'
            '</font></fonts><fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill '
            'patternType="gray125"/></fill></fills><borders count="1"><border><left/><right/><top/><bottom/><diagonal/>'
            '</border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
            '</cellStyleXfs><cellXfs count="3"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
            '<xf numFmtId="4" fontId="0" fillId="0" borderId="0" xfId="0" applyNumberFormat="1"/><xf numFmtId="0" '
            'fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/></cellXfs></styleSheet>',
    }
    files.update(parts)
    if shared:
        files["xl/sharedStrings.xml"] = (
            f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<sst xmlns="{NS}" count="{len(strings)}" '
            f'uniqueCount="{len(strings)}">' + "".join(f"<si><t>{escape(t)}</t></si>" for t in strings) + "</sst>")
    if calc_chain:
        files["xl/calcChain.xml"] = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n<calcChain '
                                     f'xmlns="{NS}">{"".join(chain)}</calcChain>')
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buf.getvalue()


# ---- the made-up bills ------------------------------------------------------------------------------------------

HEAD = ["Item", "Description", "Qty", "Unit", "Rate", "Total", "Notes"]
MONEY = 1


def simple_bill():
    """J-002's six items as a plain one-sheet bill, inline strings, no calcChain (a J-002-like bill)."""
    return make_book([("Bill", simple_rows(), [])], shared=False, calc_chain=False)


def simple_rows():
    return [["Item", "Description", "Qty", "Unit", "Rate £", "Total £"],
            ["2/B/1", "MF suspended plasterboard ceiling, one layer 12.5 mm board (mock)", 180, "m2"],
            ["2/B/2", "Wall lining, 12.5 mm board on dabs to blockwork (mock)", 150, "m2"],
            ["2/B/3", "Skim coat and two coats emulsion to board (mock)", 570, "m2"],
            ["2/B/4", "Partition type P1, 70 mm metal stud, one layer 12.5 mm board each side, to 3.0 m (mock)", 240,
             "m2"],
            ["2/B/5", "Door set FD30, frame, leaf and ironmongery, supply and fix (mock)", 8, "nr"],
            ["2/B/6", "Provisional sum: builders work in connection with services (mock)", None, "item", None, 2500]]


def bill_2_rows():
    rate = S(None, MONEY)
    return [
        ["Bill No. 2: internal finishes (made up)"],                                                   # 1 merged
        [],                                                                                            # 2
        HEAD,                                                                                          # 3 header
        [None, "Ceilings"],                                                                            # 4 merged
        ["A", "MF suspended ceiling, one layer 12.5 mm board", 180, "m²", rate, S(F("C5*E5"), MONEY)],  # 5
        ["B", "Wall lining, 12.5 mm board on dabs", "150", "sq m", rate,
         S(F("C6*E6", si=0, ref="F6:F7"), MONEY)],                                                     # 6 text qty
        ["C", "Skim coat and two coats emulsion", 570, "M2", rate, S(F(None, si=0), MONEY)],           # 7 shared
        [None, "Carried forward", None, None, None, S(F("SUM(F5:F7)"), MONEY)],                        # 8 skip
        HEAD,                                                                                          # 9 repeat
        [None, "Partitions and doors"],                                                                # 10
        ["D", "Partition type P1, 70 mm stud, one layer board each side", 240, "m2", rate,
         S(F("C11*E11"), MONEY)],                                                                      # 11
        ["E", "Door set FD30, supply and fix", 8, "No.", rate, S(F("C12*E12"), MONEY)],                # 12
        ["F", "Provisional sum: builders work in connection", None, "Item", None, S(2500, MONEY)],     # 13
        [None, "Carried to collection", None, None, None, S(F("SUM(F5:F13)", 2500), MONEY)],           # 14 skip
    ]


def full_bill(calc_chain=True):
    """A made-up bill: a cover, bill 2 (shared strings, merged headings, formulas, a shared formula, a page total,
    a repeated header, a provisional sum the main contractor priced), bill 3 on a second sheet, a collection."""
    bill3 = [HEAD,
             ["A", "Ceiling access panel 600 x 600", 4, "nr", S(None, MONEY), S(F("C2*E2"), MONEY)],
             ["B", "Softwood skirting 100 mm", 60, "m", S(None, MONEY), S(F("C3*E3"), MONEY)]]
    coll = [["Collection"], ["Bill 2", None, None, None, None, F("'Bill 2'!F14", 2500)],
            ["Bill 3", None, None, None, None, F("SUM('Bill 3'!F2:F3)")],
            ["Total to summary", None, None, None, None, F("SUM(F2:F3)", 2500)]]
    return make_book([("Cover", [["Made-up fit-out job: bills of quantities"], ["Not a real job"]], ["A1:F1"]),
                      ("Bill 2", bill_2_rows(), ["A1:G1", "B4:D4", "B10:D10"]),
                      ("Bill 3", bill3, []),
                      ("Collection", coll, [])], calc_chain=calc_chain)


def layout_for(data, blocks, units=None, job="J-002"):
    doc = {"schema": "bill_layout.v1",
           "job": {"id": job, "return_by": "2026-11-20", "vat_treatment": "domestic reverse charge",
                   "note": "made-up test layout"},
           "bill": {"file": "bill.xlsx", "sha256": hashlib.sha256(data).hexdigest()},
           "prompt": "read_bill_layout.v1", "made_by": "test", "made_on": "2026-12-08", "blocks": blocks}
    if units:
        doc["units"] = units
    return doc


COLS = {"ref": "A", "description": "B", "qty": "C", "unit": "D", "rate": "E", "total": "F"}
SIMPLE_BLOCKS = [{"sheet": "Bill", "header_row": 1, "first_row": 2, "columns": COLS}]
FULL_BLOCKS = [{"sheet": "Bill 2", "header_row": 3, "first_row": 4, "last_row": 14, "ref_prefix": "2/",
                "skip_rows": [8, 14], "headings": "join", "columns": COLS | {"note": "G"}},
               {"sheet": "Bill 3", "header_row": 1, "first_row": 2, "ref_prefix": "3/",
                "columns": COLS | {"note": "G"}}]


def _save(tmp, data, name="bill.xlsx"):
    p = tmp / name
    p.write_bytes(data)
    return p


def full_mapping():
    def m(ref, system, unit, conf="sure"):
        return {"item": ref, "status": "mapped", "unit": unit, "system": system, "confidence": conf, "why": "test"}

    def u(ref, unit, reason):
        return {"item": ref, "status": "unmapped", "unit": unit, "reason": reason, "question": "What to do?",
                "to": "estimator"}
    return {"schema": "mapping.v1", "request": "J-002", "library": {"name": "mock rates", "version": 1},
            "prompt": "map_bill.v1", "made_by": "test", "made_on": "2026-12-08", "note": "made up",
            "items": [m("2/A", "EST-CEIMF", "m2"), m("2/B", "EST-LINDD", "m2"), m("2/C", "EST-SKMDEC", "m2", "likely"),
                      m("2/D", "EST-PAR70", "m2"), m("2/E", "EST-DOOR", "nr", "likely"),
                      u("2/F", "item", "provisional sum"), u("3/A", "nr", "no system for access panels"),
                      u("3/B", "m", "no system for skirting")]}


def priced_full(tmp, calc_chain=True):
    data = full_bill(calc_chain)
    path, layout = _save(tmp, data), layout_for(data, FULL_BLOCKS)
    req, _ = bx.load_bill(path, layout)
    est = price_with_mapping(req, full_mapping(), load_json(RATES), load_json(PRELIMS))
    est = load_json(_save(tmp, dumps(est).encode(), "est.json"))
    return path, layout, est


# ---- reading ----------------------------------------------------------------------------------------------------

def test_simple_bill_reads_the_items(tmp_path):
    data = simple_bill()
    read = bx.read_bill(_save(tmp_path, data), layout_for(data, SIMPLE_BLOCKS))
    assert read["problems"] == []
    items = read["items"]
    assert [it["ref"] for it in items] == [f"2/B/{i}" for i in range(1, 7)]
    assert [it["qty"] for it in items] == [180, 150, 570, 240, 8, None]
    assert [it["unit"] for it in items] == ["m2", "m2", "m2", "m2", "nr", "item"]
    assert read["places"]["2/B/6"] == ("Bill", 7)
    assert all(it["document"] == "bill.xlsx" and it["source"] == "bill" for it in items)


def test_full_bill_reads_shared_strings_text_qty_units_headings_and_skips(tmp_path):
    data = full_bill()
    layout = layout_for(data, FULL_BLOCKS)
    read = bx.read_bill(_save(tmp_path, data), layout)
    assert read["problems"] == []
    items = {it["ref"]: it for it in read["items"]}
    assert list(items) == ["2/A", "2/B", "2/C", "2/D", "2/E", "2/F", "3/A", "3/B"]
    assert items["2/A"]["unit"] == "m2" and items["2/B"]["unit"] == "m2" and items["2/C"]["unit"] == "m2"
    assert items["2/B"]["qty"] == D("150")                     # qty typed as text
    assert items["2/E"]["unit"] == "nr" and items["2/F"]["unit"] == "item" and items["2/F"]["qty"] is None
    assert items["3/B"]["unit"] == "m"
    assert items["2/A"]["description"] == "Ceilings: MF suspended ceiling, one layer 12.5 mm board"
    assert items["2/D"]["description"].startswith("Partitions and doors: Partition type P1")
    assert items["3/A"]["description"] == "Ceiling access panel 600 x 600"      # no headings join on bill 3
    assert ("Bill 2", 9, "header repeated") in read["skipped"]
    assert {("Bill 2", 8, "skip_rows"), ("Bill 2", 14, "skip_rows")} <= set(read["skipped"])
    req = bx.to_request(read, layout)
    assert schema.check_request(req, mapped=False) == []
    assert req["documents"][0]["sha256"] == hashlib.sha256(data).hexdigest()


def test_unknown_unit_is_a_problem_unless_the_layout_names_it(tmp_path):
    data = full_bill()
    p = _save(tmp_path, data)
    bad = full_bill_with(tmp_path, 12, 3, "set")
    read = bx.read_bill(bad, layout_for(bad.read_bytes(), FULL_BLOCKS[:1]))
    assert read["items"] == []
    assert any("unit 'set' is not one we know" in x for x in read["problems"])
    ok = bx.read_bill(bad, layout_for(bad.read_bytes(), FULL_BLOCKS[:1], units={"Set": "nr"}))
    assert ok["problems"] == [] and ok["items"][4]["unit"] == "nr"
    wrong = layout_for(data, FULL_BLOCKS, units={"set": "sets"})
    assert any("'sets' is not one of our units" in x for x in bx.read_bill(p, wrong)["problems"])


def full_bill_with(tmp, row, col, value):
    """The full bill with one cell of Bill 2 changed (row 1-based, col 0-based)."""
    rows = bill_2_rows()
    rows[row - 1] = list(rows[row - 1]) + [None] * (col + 1 - len(rows[row - 1]))
    rows[row - 1][col] = value
    data = make_book([("Bill 2", rows, [])])
    return _save(tmp, data, "changed.xlsx")


@pytest.mark.parametrize("change, expect", [
    (lambda b: b[0]["columns"].update(qty="H"), "column H (qty) is empty: is it the right column?"),
    (lambda b: b[0].update(sheet="Bill 9"), "no such sheet; the workbook has 'Cover', 'Bill 2'"),
    (lambda b: b[0]["columns"].update(unit="C"), "column C is named for qty and unit"),
    (lambda b: b[0].update(first_row=3), "first_row 3 is not below header_row 3"),
    (lambda b: b[0].update(skip_rows=[8]), "row 14: a total (2500) but no qty or unit"),
    (lambda b: b[0].pop("ref_prefix") and b[1].pop("ref_prefix"), "ref 'A' is used more than once"),
    (lambda b: b[0]["columns"].update(ref="Z"), "column Z (ref) is empty"),
])
def test_layout_problems_are_found(tmp_path, change, expect):
    data = full_bill()
    blocks = [dict(b, columns=dict(b["columns"])) for b in FULL_BLOCKS]
    change(blocks)
    read = bx.read_bill(_save(tmp_path, data), layout_for(data, blocks))
    assert read["items"] == []
    assert any(expect in p for p in read["problems"]), read["problems"]


def test_layout_from_another_file_and_bad_qty_are_problems(tmp_path):
    data = full_bill()
    other = layout_for(simple_bill(), FULL_BLOCKS)
    assert any("read from another file" in p for p in bx.read_bill(_save(tmp_path, data), other)["problems"])
    bad = full_bill_with(tmp_path, 11, 2, "about 240")
    read = bx.read_bill(bad, layout_for(bad.read_bytes(), FULL_BLOCKS[:1]))
    assert any("qty 'about 240' is not a number" in p for p in read["problems"])
    assert bx.check_layout({"schema": "bill_layout.v1"})[0].startswith("(top): missing required field")


def test_layout_file_checks_by_its_schema_field(tmp_path):
    data = full_bill()
    p = _save(tmp_path, dumps(layout_for(data, FULL_BLOCKS)).encode(), "layout.json")
    assert schema.check_file(p) == []
    doc = layout_for(data, FULL_BLOCKS)
    doc["made_on"] = "2026-13-01"
    p.write_text(dumps(doc))
    assert schema.check_file(p) == ["made_on: '2026-13-01' is not a real date"]


# ---- writing into a copy ----------------------------------------------------------------------------------------

def _entries(path):
    with zipfile.ZipFile(path) as z:
        return {n: z.read(n) for n in z.namelist()}


def _drop_cells(xml, refs):
    for ref in refs:
        xml = re.sub(rf'<c\b[^>]*?\sr="{ref}"[^>]*?(?:/>|>.*?</c>)', "", xml, flags=re.S)
    return xml


def test_write_changes_only_the_target_cells(tmp_path):
    path, layout, est = priced_full(tmp_path)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    out = tmp_path / "priced.xlsx"
    report = bx.write_rates(path, layout, est, out)
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before          # the input is never written
    assert report["priced"] == 5 and report["not priced"] == 3 and report["skipped"] == []
    old, new = _entries(path), _entries(out)
    assert list(new) == [n for n in old if n != "xl/calcChain.xml"]          # same entries, same order, no calcChain
    changed = {"xl/worksheets/sheet2.xml", "xl/worksheets/sheet3.xml", "xl/workbook.xml", "[Content_Types].xml",
               "xl/_rels/workbook.xml.rels"}
    for name in new:
        if name not in changed:
            assert new[name] == old[name], name                              # byte for byte
    # in each edited sheet only the target cells differ
    targets2 = [f"{c}{r}" for r in (5, 6, 7, 11, 12) for c in "EF"] + ["G7", "G12", "G13"]
    targets3 = ["G2", "G3"]
    for part, refs in (("xl/worksheets/sheet2.xml", targets2), ("xl/worksheets/sheet3.xml", targets3)):
        assert _drop_cells(new[part].decode(), refs) == _drop_cells(old[part].decode(), refs)
    wb = new["xl/workbook.xml"].decode()
    assert '<calcPr calcId="191029" fullCalcOnLoad="1"/>' in wb
    assert wb.replace(' fullCalcOnLoad="1"', "") == old["xl/workbook.xml"].decode()
    assert "calcChain" not in new["[Content_Types].xml"].decode()
    assert "calcChain" not in new["xl/_rels/workbook.xml.rels"].decode()
    assert new["[Content_Types].xml"].decode() == re.sub(r'<Override PartName="/xl/calcChain.xml"[^>]*/>', "",
                                                         old["[Content_Types].xml"].decode())
    # every cell that is not a target reads the same
    a, b = read_workbook(path), read_workbook(out)
    tgt = {("Bill 2", ref) for ref in targets2} | {("Bill 3", ref) for ref in targets3}
    for sheet in a:
        for r in range(max(len(a[sheet]), len(b[sheet]))):
            ra = a[sheet][r] if r < len(a[sheet]) else []
            rb = b[sheet][r] if r < len(b[sheet]) else []
            for c in range(max(len(ra), len(rb))):
                if (sheet, f"{_col(c + 1)}{r + 1}") in tgt:
                    continue
                va = ra[c] if c < len(ra) else None
                vb = rb[c] if c < len(rb) else None
                assert va == vb, (sheet, r + 1, c + 1)


def test_written_rates_totals_formulas_styles_and_notes(tmp_path):
    path, layout, est = priced_full(tmp_path)
    out = tmp_path / "priced.xlsx"
    report = bx.write_rates(path, layout, est, out)
    lines = {ln["ref"]: ln for ln in est["lines"]}
    book = read_workbook(out)["Bill 2"]
    for ref, row in (("2/A", 5), ("2/B", 6), ("2/C", 7), ("2/D", 11), ("2/E", 12)):
        assert book[row - 1][4] == lines[ref]["unit_rate"] and book[row - 1][5] == lines[ref]["total"]
    assert book[12][4] is None and book[12][5] == 2500                             # their PS amount kept
    assert book[12][6] == "DRAFT: NOT PRICED: provisional sum. What to do?"
    assert book[6][6] == "DRAFT: mapping likely: estimator to check" and book[4][6:] == []
    assert report["measured"] == sum(D(ln["total"]) for ln in est["lines"]) == D(est["totals"]["lines"])
    xml = _entries(out)["xl/worksheets/sheet2.xml"].decode()
    rate = re.escape(format(D(lines["2/A"]["unit_rate"]), "f"))
    assert re.search(rf'<c r="E5" s="1"><v>{rate}</v></c>', xml)                    # the style kept
    assert re.search(r'<c r="F5" s="1"><f>C5\*E5</f><v>[\d.]+</v></c>', xml)          # their formula kept
    assert '<f t="shared" ref="F6:F7" si="0">C6*E6</f>' in xml and '<f t="shared" si="0"/>' in xml
    assert '<f>SUM(F5:F13)</f><v>2500</v>' in xml                                    # their sums left to Excel
    b3 = read_workbook(out)["Bill 3"]
    assert b3[1][6].startswith("DRAFT: NOT PRICED") and b3[2][6].startswith("DRAFT: NOT PRICED")


def test_write_without_calc_chain_keeps_types_and_rels(tmp_path):
    path, layout, est = priced_full(tmp_path, calc_chain=False)
    out = tmp_path / "priced.xlsx"
    bx.write_rates(path, layout, est, out)
    old, new = _entries(path), _entries(out)
    assert new["[Content_Types].xml"] == old["[Content_Types].xml"]
    assert new["xl/_rels/workbook.xml.rels"] == old["xl/_rels/workbook.xml.rels"]


def test_write_refuses_its_input_a_given_rate_and_a_formula_rate(tmp_path):
    path, layout, est = priced_full(tmp_path)
    with pytest.raises(bx.BillXlsxError, match="never written"):
        bx.write_rates(path, layout, est, path)
    other = dict(est, estimate=dict(est["estimate"], request="J-009"))
    with pytest.raises(bx.BillXlsxError, match="the estimate is for J-009"):
        bx.write_rates(path, layout, other, tmp_path / "o.xlsx")
    given = full_bill_with(tmp_path, 5, 4, 42)                                      # the bill gives 2/A's rate
    lay = layout_for(given.read_bytes(), FULL_BLOCKS[:1])
    mapping = full_mapping()
    mapping["items"] = [e for e in mapping["items"] if e["item"].startswith("2/")]
    req, _ = bx.load_bill(given, lay)
    est2 = price_with_mapping(req, mapping, load_json(RATES))
    r = bx.write_rates(given, lay, est2, tmp_path / "g.xlsx")
    assert r["priced"] == 4 and "already gives a rate (42)" in r["skipped"][0]
    assert read_workbook(tmp_path / "g.xlsx")["Bill 2"][4][4] == 42
    xml, skipped = bx.edit_sheet('<worksheet><sheetData><row r="1"><c r="A1"><f>B1</f><v>1</v></c></row>'
                                 '</sheetData></worksheet>', {"A1": ("value", D(2)), "C1": ("text", "x & y")})
    assert skipped == ["A1: holds a formula, not written over"]
    assert xml.endswith('<c r="C1" t="inlineStr"><is><t xml:space="preserve">x &amp; y</t></is></c></row>'
                        '</sheetData></worksheet>')


def _priced_with(tmp, row, col, value, name):
    """Bill 2 alone with one cell changed, priced by the 2/ mapping: (report, the written copy's Bill 2, estimate)."""
    bill = full_bill_with(tmp, row, col, value)
    lay = layout_for(bill.read_bytes(), FULL_BLOCKS[:1])
    mapping = full_mapping()
    mapping["items"] = [e for e in mapping["items"] if e["item"].startswith("2/")]
    req, _ = bx.load_bill(bill, lay)
    est = price_with_mapping(req, mapping, load_json(RATES))
    est = load_json(_save(tmp, dumps(est).encode(), f"{name}.json"))
    out = tmp / f"{name}.xlsx"
    return bx.write_rates(bill, lay, est, out), read_workbook(out)["Bill 2"], est


@pytest.mark.parametrize("value", ["Incl", "5000", 5000])
def test_their_total_value_or_text_is_never_written_over(tmp_path, value):
    """W2.19: the total cell was always planned as keep_formula, so a plain 5000 or "Incl" became our total."""
    r, b2, est = _priced_with(tmp_path, 5, 5, value, "t")
    lines = {ln["ref"]: ln for ln in est["lines"]}
    assert b2[4][5] == (D(value) if isinstance(value, int) else value)           # theirs kept
    assert b2[4][4] == lines["2/A"]["unit_rate"]                                   # our rate still written
    assert r["priced"] == 4 and any("their total holds a value" in x and "2/A" in x for x in r["skipped"])
    assert r["measured"] == sum(D(lines[k]["total"]) for k in ("2/B", "2/C", "2/D", "2/E"))


def test_a_formula_rate_refuses_the_whole_row(tmp_path):
    """W2.19: the rate was refused (it holds a formula) but its total was still written and counted."""
    r, b2, est = _priced_with(tmp_path, 5, 4, F("E4*0", 0), "f")                  # a formula, cached 0
    lines = {ln["ref"]: ln for ln in est["lines"]}
    assert b2[4][4] == 0 and b2[4][5] == 0                                       # rate and total as they were
    assert r["priced"] == 4 and any("rate cell holds a formula" in x for x in r["skipped"])
    assert r["measured"] == sum(D(lines[k]["total"]) for k in ("2/B", "2/C", "2/D", "2/E"))


@pytest.mark.parametrize("text, expect", [("1,250", D(1250)), ("12,500.5", D("12500.5")), ("1 250", D(1250)),
                                          ("12.5", D("12.5")), ("12,5", None), ("1.250,5", None), ("1,2,3", None),
                                          ("1,25", None)])
def test_qty_commas_only_between_groups_of_three(text, expect):
    """W2.19: every comma was dropped: "12,5" read as 125, "1.250,5" as 1.2505, "1,2,3" as 123."""
    qty, bad = bx._qty(text)
    assert qty == expect and (bad is None) == (expect is not None), (text, qty, bad)


def test_number_cells_lose_float_drift():
    """W2.19: <v>12.300000000000001</v> went to the estimate as is."""
    assert str(bx._qty(D("12.300000000000001"))[0]) == "12.3"
    assert str(bx._qty(D("1250"))[0]) == "1250" and str(bx._qty(D("12.50"))[0]) == "12.50"
    assert str(bx._qty(D("2.0000000000001"))[0]) == "2"


def test_edit_sheet_inserts_cells_in_column_order_and_fills_empty_rows():
    xml = ('<x:worksheet xmlns:x="m"><x:sheetData><x:row r="2"><x:c r="A2"/><x:c r="D2"/></x:row><x:row r="3"/>'
           '</x:sheetData></x:worksheet>')
    out, _ = bx.edit_sheet(xml, {"B2": ("value", D("1.50")), "A3": ("value", D(3))})
    assert '<x:c r="A2"/><x:c r="B2"><x:v>1.50</x:v></x:c><x:c r="D2"/>' in out
    assert '<x:row r="3"><x:c r="A3"><x:v>3</x:v></x:c></x:row>' in out
    assert bx._full_calc('<workbook><sheets/></workbook>') == '<workbook><sheets/><calcPr fullCalcOnLoad="1"/></workbook>'
    assert bx._full_calc('<workbook><sheets/><extLst/></workbook>') == \
        '<workbook><sheets/><calcPr fullCalcOnLoad="1"/><extLst/></workbook>'


# ---- the draft pack, end to end on a J-002-like made-up bill ----------------------------------------------------

def _bill_job(tmp, extra=None, name="job"):
    job = tmp / name
    job.mkdir()
    data = simple_bill()
    (job / "bill.xlsx").write_bytes(data)
    (job / "layout.json").write_text(dumps(layout_for(data, SIMPLE_BLOCKS)))
    (job / "mapping.json").write_bytes((EVALS / "mappings" / "J-002.mock.v1.json").read_bytes())
    for name, text in (extra or {}).items():
        (job / name).write_text(text)
    return job


def test_pack_from_the_bill_workbook_equals_the_typed_request(tmp_path, capsys):
    job = _bill_job(tmp_path)
    before = {p.name: p.read_bytes() for p in job.iterdir()}
    out = tmp_path / "pack"
    assert pack.main([str(job), "--rates", str(RATES), "--prelims", str(PRELIMS), "-o", str(out)]) == 3  # ADR 0020
    text = capsys.readouterr().out
    assert "DRAFT pack for J-002 (case B): net £36,437.54; 5 priced, 1 not priced" in text
    assert "priced-bill.xlsx is a copy of their bill.xlsx: 5 rates written" in text
    assert {p.name: p.read_bytes() for p in job.iterdir()} == before            # the job folder is not written
    est = load_json(out / "estimate.json")
    book = read_workbook(out / "priced-bill.xlsx")
    assert list(book) == ["Bill"]                                                 # their layout, not ours
    rows = book["Bill"]
    lines = {ln["ref"]: ln for ln in est["lines"]}
    for r in rows[1:6]:
        assert r[4] == lines[r[0]]["unit_rate"] and r[5] == lines[r[0]]["total"]
    assert rows[6][5] == 2500                                                     # their provisional sum kept
    typed = tmp_path / "typed"
    req = next(j for j in load_json(EVALS / "mock.v1.json")["jobs"] if j["id"] == "J-002")["request"]
    typed.mkdir()
    (typed / "request.json").write_text(dumps(req))
    (typed / "mapping.json").write_bytes((job / "mapping.json").read_bytes())
    assert pack.main([str(typed), "--rates", str(RATES), "--prelims", str(PRELIMS),
                      "-o", str(tmp_path / "p2")]) == 3                             # 1 not priced (ADR 0020)
    assert load_json(tmp_path / "p2" / "estimate.json")["totals"] == est["totals"]
    assert "Priced bill" in read_workbook(tmp_path / "p2" / "priced-bill.xlsx")     # old path: our own layout


def test_pack_bill_workbook_folder_problems(tmp_path, capsys):
    both = _bill_job(tmp_path, {"request.json": "{}"})
    assert pack.main([str(both), "--rates", str(RATES), "-o", str(tmp_path / "o1")]) == 2
    assert "both request.json and layout.json" in capsys.readouterr().err
    no_layout = tmp_path / "nl"
    no_layout.mkdir()
    (no_layout / "bill.xlsx").write_bytes(simple_bill())
    assert pack.main([str(no_layout), "--rates", str(RATES), "-o", str(tmp_path / "o2")]) == 2
    assert "bill.xlsx is here: follow read_bill_layout.v2" in capsys.readouterr().err
    assert pack.main([str(no_layout), "--rates", str(RATES), "-o", str(tmp_path / "o3"), "--case", "B"]) == 2
    assert "has bill.xlsx but no layout.json" in capsys.readouterr().err
    changed = tmp_path / "ch"
    changed.mkdir()
    for p in _bill_job(tmp_path, name="good").iterdir():
        (changed / p.name).write_bytes(p.read_bytes())
    (changed / "bill.xlsx").write_bytes(full_bill())                             # a new revision of the bill
    assert pack.main([str(changed), "--rates", str(RATES), "-o", str(tmp_path / "o4")]) == 1
    assert "read from another file" in capsys.readouterr().err
    assert not (tmp_path / "o4").exists()


# ---- command line and prompt ------------------------------------------------------------------------------------

def test_commands_dump_check_read_write(tmp_path, capsys):
    path, layout, est = priced_full(tmp_path)
    lay = _save(tmp_path, dumps(layout).encode(), "layout.json")
    assert bx.main(["dump", str(path), "--rows", "6", "--sheet", "Bill 2"]) == 0
    text = capsys.readouterr().out
    assert hashlib.sha256(path.read_bytes()).hexdigest() in text
    assert "merged: A1:G1, B4:D4, B10:D10" in text and "   5 | A:A | B:MF suspended ceiling" in text
    assert bx.main(["check", str(path), str(lay)]) == 0
    assert "ok, 8 items, 2 heading rows, 3 rows skipped" in capsys.readouterr().out
    assert bx.main(["read", str(path), str(lay), "-o", str(tmp_path / "req.json")]) == 0
    assert schema.check_request(load_json(tmp_path / "req.json"), mapped=False) == []
    assert bx.main(["read", str(path), str(lay), "-o", str(path)]) == 2
    estp = _save(tmp_path, dumps(est).encode(), "est.json")
    assert bx.main(["write", str(path), str(lay), str(estp), "-o", str(tmp_path / "w.xlsx")]) == 3  # ADR 0020
    assert "5 priced, 3 not priced" in capsys.readouterr().out
    bad = layout_for(path.read_bytes(), [dict(FULL_BLOCKS[0], sheet="Nope")])
    assert bx.main(["check", str(path), str(_save(tmp_path, dumps(bad).encode(), "bad.json"))]) == 1


def test_prompt_exists_and_names_the_commands():
    text = PROMPT.read_text()
    assert "bill_xlsx dump" in text and "bill_xlsx check" in text and "bill_layout.v1" in text
    assert "Never edit this file" in text
    v2 = PROMPT.with_name("read_bill_layout.v2.md").read_text()
    for must in ("bill_xlsx dump", "bill_xlsx check", '"schema": "bill_layout.v2"', '"prompt": "read_bill_layout.v2"',
                 '"additions"', "Never edit this file", "unmapped"):
        assert must in v2, must


# ---- our prelims, overheads and profit into their bill (layout v2 additions, W2.20, P67) ----------------------------

def additions_bill(summary_f5=None, prelims_qty=None, prelims_total=None):
    """A made-up bill: a preliminaries bill (1/A a lump sum, 1/B 'overheads and profit' qty 1 with a formula
    total), J-002's six items, and a summary page with blank cells for our prelims and our overheads and profit."""
    money = S(None, MONEY)
    prelims = [HEAD,
               ["A", "Preliminaries: site set-up and management (made up)", prelims_qty, "item", money,
                S(prelims_total, MONEY)],
               ["B", "Overheads and profit (made up)", 1, "item", money, S(F("C3*E3"), MONEY)]]
    items = simple_rows()
    summary = [["Summary (made up)"],
               ["Measured work", None, None, None, None, F("SUM(Bill!F2:F7)")],
               ["Preliminaries", None, None, None, None, F("SUM('Bill 1'!F2:F3)")],
               ["Our prelims", None, None, None, None, S(None, MONEY)],
               ["Our overheads and profit", None, None, None, None, S(summary_f5, MONEY)],
               ["A formula line", None, None, None, None, F("F2*0")]]
    return make_book([("Bill 1", prelims, []), ("Bill", items, []), ("Summary", summary, [])])


ADD_BLOCKS = [{"sheet": "Bill 1", "header_row": 1, "first_row": 2, "ref_prefix": "1/", "columns": COLS},
              {"sheet": "Bill", "header_row": 1, "first_row": 2, "columns": COLS}]


def additions_case(tmp, additions, apart=True, **bill):
    """(bill path, v2 layout, estimate) for J-002 priced with markups apart (so overheads and profit are totals)."""
    data = additions_bill(**bill)
    path = _save(tmp, data)
    layout = layout_for(data, ADD_BLOCKS) | {"schema": "bill_layout.v2", "prompt": "read_bill_layout.v2"}
    if additions is not None:
        layout["additions"] = additions
    else:
        layout |= {"schema": "bill_layout.v1", "prompt": "read_bill_layout.v1"}
    assert bx.check_layout(layout) == []
    mapping = load_json(EVALS / "mappings" / "J-002.mock.v1.json")
    mapping["items"] += [{"item": r, "status": "unmapped", "unit": "item", "reason": "our prelims, overheads and "
                          "profit go here (layout additions)", "question": "-", "to": "estimator"}
                         for r in ("1/A", "1/B")]
    lib = load_json(RATES)
    if apart:
        lib["markups"]["show"] = "apart"
    req, _ = bx.load_bill(path, layout)
    est = load_json(_save(tmp, dumps(price_with_mapping(req, mapping, lib, load_json(PRELIMS))).encode(), "e.json"))
    return path, layout, est


def test_prelims_into_an_item_and_overheads_and_profit_into_one_summary_cell(tmp_path):
    path, layout, est = additions_case(tmp_path, {"prelims": {"ref": "1/A"}, "overheads": {"cell": "Summary!F5"},
                                                  "profit": {"cell": "Summary!F5"}})
    t = {k: D(est["totals"][k]) for k in ("prelims", "overheads", "profit")}
    assert all(v > 0 for v in t.values())
    out = tmp_path / "priced.xlsx"
    r = bx.write_rates(path, layout, est, out)
    book = read_workbook(out)
    assert book["Bill 1"][1][4] is None and book["Bill 1"][1][5] == t["prelims"]  # no qty: the total only
    assert book["Summary"][4][5] == t["overheads"] + t["profit"]                  # two parts, one cell: summed
    assert book["Summary"][3][5] is None                                          # not named: not written
    assert r["added"] == [("prelims", "Bill 1!F2", t["prelims"]), ("overheads and profit", "Summary!F5",
                                                                    t["overheads"] + t["profit"])]
    assert r["not added"] == [] and r["additions refused"] == 0 and r["addition refs"] == ["1/A"]
    assert r["not priced"] == 2                                                   # 2/B/6 and 1/B (nothing for it)
    assert bx.write_exit(est, r) == 3
    text = pack.summary(est, "B", tmp_path, ["priced-bill.xlsx"], r)
    assert f"Our prelims (£{t['prelims']:,.2f}) written in Bill 1!F2." in text
    assert "not in its totals" not in text and "2 not priced" in text            # 1/A holds our prelims: not one


def test_an_item_of_qty_1_gets_rate_and_total_its_formula_kept(tmp_path):
    path, layout, est = additions_case(tmp_path, {"prelims": {"cell": "Summary!F4"}, "overheads": {"ref": "1/B"},
                                                  "profit": {"ref": "1/B"}})
    out = tmp_path / "priced.xlsx"
    r = bx.write_rates(path, layout, est, out)
    oh_p = D(est["totals"]["overheads"]) + D(est["totals"]["profit"])
    row = read_workbook(out)["Bill 1"][2]
    assert row[4] == oh_p and row[5] == oh_p
    xml = _entries(out)["xl/worksheets/sheet1.xml"].decode()
    assert re.search(r'<c r="F3" s="1"><f>C3\*E3</f><v>[\d.]+</v></c>', xml)       # their formula kept
    assert read_workbook(out)["Summary"][3][5] == D(est["totals"]["prelims"])
    assert r["addition refs"] == ["1/B"] and r["not priced"] == 2                  # 2/B/6, 1/A


@pytest.mark.parametrize("bill, additions, why", [
    ({"summary_f5": 999}, {"profit": {"cell": "Summary!F5"}}, "the cell holds their own value (999)"),
    ({"summary_f5": "Incl"}, {"profit": {"cell": "Summary!F5"}}, "the cell holds their own value (Incl)"),
    ({}, {"profit": {"cell": "Summary!F6"}}, "the cell holds a formula"),
    ({"prelims_qty": 2}, {"prelims": {"ref": "1/A"}}, "item 1/A has qty 2"),
    ({"prelims_total": 4000}, {"prelims": {"ref": "1/A"}}, "item 1/A's total holds their value (4000)"),
])
def test_their_own_value_or_formula_is_never_written_over(tmp_path, bill, additions, why):
    path, layout, est = additions_case(tmp_path, additions, **bill)
    out = tmp_path / "priced.xlsx"
    r = bx.write_rates(path, layout, est, out)
    assert r["added"] == [] and r["additions refused"] == 1 and any(why in s for s in r["skipped"])
    assert bx.write_exit(est, r) == 3
    old, new = read_workbook(path), read_workbook(out)
    assert new["Summary"] == old["Summary"] and new["Bill 1"][1] == old["Bill 1"][1]
    names = pack.summary(est, "B", tmp_path, ["priced-bill.xlsx"], r)
    assert "Our prelims, overheads and profit (£" in names and "are not in its totals" in names


def test_not_named_keeps_the_old_behaviour(tmp_path):
    """A v1 layout (no additions): only rates are written; the summary gives our prelims, overheads and profit for
    the estimator to add, as before W2.20."""
    path, layout, est = additions_case(tmp_path, None)
    r = bx.write_rates(path, layout, est, tmp_path / "priced.xlsx")
    parts = {p: D(est["totals"][p]) for p in ("prelims", "overheads", "profit")}
    assert r["added"] == [] and r["not added"] == list(parts.items()) and r["additions refused"] == 0
    assert read_workbook(tmp_path / "priced.xlsx")["Summary"] == read_workbook(path)["Summary"]
    text = pack.summary(est, "B", tmp_path, ["priced-bill.xlsx"], r)
    assert f"Our prelims, overheads and profit (£{sum(parts.values()):,.2f}) are not in its totals" in text


def test_summary_lists_the_pack_files_when_our_parts_are_not_placed(tmp_path):
    """P78: the out-file list stays the files written, not the letters of the parts not placed."""
    path, layout, est = additions_case(tmp_path, None)
    r = bx.write_rates(path, layout, est, tmp_path / "priced.xlsx")
    files = ["estimate.json", "priced-bill.xlsx", "quote.md"]
    text = pack.summary(est, "B", tmp_path, files, r)
    assert f"  -> {tmp_path}/estimate.json, priced-bill.xlsx, quote.md\n" in text


def test_overheads_and_profit_in_our_rates_are_not_written_and_not_missing(tmp_path):
    """Markups 'in rates' (the mock library): overheads and profit are £0, so nothing goes in 1/B; it gets a note,
    is not counted as not priced, and no part is refused."""
    path, layout, est = additions_case(tmp_path, {"overheads": {"ref": "1/B"}, "profit": {"ref": "1/B"}},
                                       apart=False)
    layout["blocks"] = [dict(b, columns=COLS | {"note": "G"}) for b in layout["blocks"]]
    r = bx.write_rates(path, layout, est, tmp_path / "priced.xlsx")
    assert r["added"] == [] and r["additions refused"] == 0 and r["addition refs"] == ["1/B"]
    assert r["not added"] == [("prelims", D(est["totals"]["prelims"]))]
    assert read_workbook(tmp_path / "priced.xlsx")["Bill 1"][2][6] == "DRAFT: our overheads and profit: £0 here, in " \
                                                                       "our rates"
    assert pack.counts(est, r)["not priced"] == 2                                 # 2/B/6 and 1/A, not 1/B


def test_additions_layout_problems(tmp_path):
    data = additions_bill()
    base = layout_for(data, ADD_BLOCKS) | {"schema": "bill_layout.v2", "prompt": "read_bill_layout.v2"}
    both = base | {"additions": {"prelims": {"ref": "1/A", "cell": "Summary!F4"}}}
    assert bx.check_layout(both) == ["additions.prelims: give exactly one of ref (an item of the bill) or cell "
                                     "(Sheet!F12)"]
    assert "does not match" in bx.check_layout(base | {"additions": {"profit": {"cell": "F5"}}})[0]
    book = read_workbook(_save(tmp_path, data))
    assert "no sheet 'Nope'" in bx.check_layout(base | {"additions": {"profit": {"cell": "Nope!F5"}}}, book)[0]
    read = bx.read_bill(tmp_path / "bill.xlsx", base | {"additions": {"prelims": {"ref": "9/Z"}}})
    assert read["problems"] == ["additions.prelims: ref '9/Z' is not an item read from the bill"]
    v1 = layout_for(data, ADD_BLOCKS) | {"additions": {"prelims": {"ref": "1/A"}}}
    assert bx.check_layout(v1) == ["(top): unknown field 'additions'"]                # v1 is never widened
    assert "is not one of bill_layout.v1, bill_layout.v2" in bx.check_layout(base | {"schema": "bill_layout.v9"})[0]
    assert schema.check_file(_save(tmp_path, dumps(both).encode(), "l.json"))[0].startswith("additions.prelims")


def test_an_addition_item_the_estimate_prices_is_refused(tmp_path):
    path, layout, est = additions_case(tmp_path, {"prelims": {"ref": "2/B/1"}})
    with pytest.raises(bx.BillXlsxError, match="puts our prelims in item 2/B/1, but the estimate prices it"):
        bx.write_rates(path, layout, est, tmp_path / "o.xlsx")
    path, layout, est = additions_case(tmp_path, {"prelims": {"cell": "Bill!F2"}})
    with pytest.raises(bx.BillXlsxError, match="Bill!F2 is also a cell we write for an item"):
        bx.write_rates(path, layout, est, tmp_path / "o.xlsx")


def test_pack_writes_our_prelims_into_their_bill(tmp_path, capsys):
    job = tmp_path / "job"
    job.mkdir()
    path, layout, _ = additions_case(job, {"prelims": {"ref": "1/A"}}, apart=False)
    (job / "e.json").unlink()                                                     # only the job's own files
    (job / "layout.json").write_text(dumps(layout))
    mapping = load_json(EVALS / "mappings" / "J-002.mock.v1.json")
    mapping["items"] += [{"item": r, "status": "unmapped", "unit": "item", "reason": "layout additions",
                          "question": "-", "to": "estimator"} for r in ("1/A", "1/B")]
    (job / "mapping.json").write_text(dumps(mapping))
    out = tmp_path / "pack"
    assert pack.main([str(job), "--rates", str(RATES), "--prelims", str(PRELIMS), "-o", str(out)]) == 3  # 2/B/6, 1/B
    text = capsys.readouterr().out
    est = load_json(out / "estimate.json")
    assert f"Our prelims (£{D(est['totals']['prelims']):,.2f}) written in Bill 1!F2." in text
    assert "5 priced, 2 not priced" in text and "not in its totals" not in text   # overheads, profit: £0 (in rates)
    assert read_workbook(out / "priced-bill.xlsx")["Bill 1"][1][5] == D(est["totals"]["prelims"])
