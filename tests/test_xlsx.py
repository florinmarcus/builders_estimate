"""Draft xlsx and quote (src/builders_estimate/xlsx.py, W2.6): the workbook opens, has the expected sheets, every
sheet is marked DRAFT; the quote is marked DRAFT and the module cannot send anything. Made-up data only."""
import ast
import json
import re
import zipfile
from decimal import Decimal as D
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

from builders_estimate import engine as en
from builders_estimate import evals as ev
from builders_estimate import xlsx as xl
from builders_estimate.schema import load_json

ROOT = Path(__file__).resolve().parents[1]
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}


@pytest.fixture(scope="module")
def est():
    mock = ev.load_mock()
    j = next(j for j in mock["jobs"] if j["id"] == "J-004")
    return en.price(j["request"], load_json(ROOT / "evals" / "rates.mock.v1.json"),
                    load_json(ROOT / "evals" / "prelims.mock.v1.json"))


def read_back(path):
    """{sheet name: [[cell text]]} with stdlib only: zipfile and ElementTree."""
    out = {}
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        names = [s.get("name") for s in wb.find("m:sheets", NS)]
        for i, name in enumerate(names, 1):
            root = ET.fromstring(z.read(f"xl/worksheets/sheet{i}.xml"))
            rows = []
            for row in root.iter(f"{{{NS['m']}}}row"):
                rows.append(["".join(c.itertext()) for c in row])
            out[name] = rows
    return out


def test_workbook_has_the_sheets_and_draft_marks(est, tmp_path):
    path = xl.write_xlsx(est, tmp_path / "d.xlsx")
    book = read_back(path)
    assert list(book) == list(xl.SHEETS)
    for name, rows in book.items():
        assert rows[0][0].startswith("DRAFT"), name


def test_lines_sheet_holds_every_line_with_a_total_formula(est, tmp_path):
    path = xl.write_xlsx(est, tmp_path / "d.xlsx")
    with zipfile.ZipFile(path) as z:
        sheet = z.read("xl/worksheets/sheet2.xml").decode()
    assert sheet.count("<f>ROUND(D") == len(est["lines"])
    assert "<f>SUM(J4:J" in sheet
    text = json.dumps(read_back(path)["Lines"])
    for ln in est["lines"]:
        assert ln["ref"] in text


def test_unit_rates_show_3_decimals_and_money_2(est, tmp_path):
    """ADR 0026: the rate cell keeps and shows 3 decimals; totals stay to the penny."""
    path = xl.write_xlsx(est, tmp_path / "d.xlsx")
    with zipfile.ZipFile(path) as z:
        styles, sheet = z.read("xl/styles.xml").decode(), z.read("xl/worksheets/sheet2.xml").decode()
    assert '<numFmt numFmtId="164" formatCode="#,##0.000"/>' in styles
    assert sheet.count(f's="{xl.RATE}"') == len(est["lines"])
    assert any(ln["unit_rate"] != ln["unit_rate"].quantize(D("0.01")) for ln in est["lines"])


def test_same_estimate_same_bytes(est, tmp_path):
    a, b = xl.write_xlsx(est, tmp_path / "a.xlsx"), xl.write_xlsx(est, tmp_path / "b.xlsx")
    assert a.read_bytes() == b.read_bytes()


def test_opens_in_openpyxl_if_installed(est, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")  # not a project dependency; a second reader when present
    wb = openpyxl.load_workbook(xl.write_xlsx(est, tmp_path / "d.xlsx"))
    assert wb.sheetnames == list(xl.SHEETS)
    assert wb["Summary"]["A1"].value.startswith("DRAFT")
    net = [r for r in wb["Summary"].iter_rows(values_only=True) if r[0] == "Net total"][0][1]
    assert D(str(net)) == est["totals"]["net_total"]


def test_text_is_escaped_and_control_characters_dropped(tmp_path):
    rows = [["a < b & c > d", "bell\x07here"]]
    root = ET.fromstring(xl.sheet_xml(rows))
    assert ["".join(c.itertext()) for c in root.iter(f"{{{NS['m']}}}c")] == ["a < b & c > d", "bellhere"]
    assert xl.col(1) == "A" and xl.col(26) == "Z" and xl.col(27) == "AA"


def test_quote_is_a_draft_with_the_price_and_no_send_action(est):
    q = xl.quote_text(est)
    assert q.startswith("DRAFT QUOTE - NOT SENT")
    assert "£9,094.61" in q
    for part in ("Inclusions:", "Exclusions", "Qualifications:", "Validity:"):
        assert part in q
    assert "4.6" in q  # the unpriced fire stopping is listed, not silently dropped


def test_engine_and_writer_have_no_way_to_send():
    """Rule 5: no mail, network or HTTP modules imported by the engine or the writer."""
    banned = {"smtplib", "email", "urllib", "http", "socket", "requests", "imaplib", "ftplib"}
    for mod in ("engine.py", "xlsx.py"):
        tree = ast.parse((ROOT / "src" / "builders_estimate" / mod).read_text())
        names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not names & banned, (mod, names & banned)
        assert not re.search(r"def\s+send", (ROOT / "src" / "builders_estimate" / mod).read_text())


def test_cli_from_an_estimate_file(est, tmp_path):
    src = tmp_path / "e.json"
    src.write_text(en.dumps(est))
    assert xl.main([str(src), "-o", str(tmp_path / "o.xlsx"), "--quote", str(tmp_path / "q.txt")]) == 0
    assert (tmp_path / "q.txt").read_text().startswith("DRAFT")


def _excel_value(formula, cells):
    """Evaluate the two formula forms we write per row, as Excel does: ROUND(Xn*Yn,2) (half away from zero) or a
    bare Xn*Yn (no rounding)."""
    m = re.fullmatch(r"ROUND\(([A-Z]+\d+)\*([A-Z]+\d+),2\)", formula)
    if m:
        return (cells[m.group(1)] * cells[m.group(2)]).quantize(D("0.01"), rounding="ROUND_HALF_UP")
    a, b = formula.split("*")
    return cells[a] * cells[b]


def test_line_and_labour_formulas_round_to_the_penny_like_the_json(tmp_path):
    """W2.16: 40 lines of 0.333 x £1.50 are £0.50 each in the JSON (£20.00); an unrounded D*I formula recalculated
    on open summed to £19.98. Each line and labour formula is ROUND(..., 2), so Excel's SUM equals the JSON."""
    lines = [{"ref": str(i), "description": "d", "qty": D("0.333"), "unit": "m2", "unit_rate": D("1.50"),
              "total": D("0.50")} for i in range(1, 41)]
    est = {"estimate": {"request": "J-X", "case": "A", "option": "o", "version": 1}, "lines": lines,
           "totals": {"lines": D("20.00"), "net_total": D("20.00")},
           "labour": [{"grade": "L", "hours": D("0.333"), "rate": D("1.50"), "total": D("0.50")}]}
    path = xl.write_xlsx(est, tmp_path / "r.xlsx")
    for n, cols in ((2, ("D", "I", "J")), (5, ("B", "C", "D"))):
        xml = zipfile.ZipFile(path).read(f"xl/worksheets/sheet{n}.xml").decode()
        rows = re.findall(r'<row r="(\d+)">(.*?)</row>', xml)
        got = D(0)
        for r, body in rows:
            f = re.search(rf'<c r="{cols[2]}{r}"[^>]*><f>(.*?)</f><v>(.*?)</v>', body)
            if not f or f.group(1).startswith("SUM"):
                continue
            assert f.group(1) == f"ROUND({cols[0]}{r}*{cols[1]}{r},2)"
            cells = {f"{c}{r}": D(re.search(rf'<c r="{c}{r}"[^>]*><v>(.*?)</v>', body).group(1)) for c in cols[:2]}
            got += _excel_value(f.group(1), cells)
        assert got == (D("20.00") if n == 2 else D("0.50"))


def test_cli_refuses_to_write_over_its_input(est, tmp_path, capsys):
    """W2.16: xlsx EST.json -o EST.json (or --quote EST.json) overwrote the estimate."""
    src = tmp_path / "e.json"
    src.write_text(en.dumps(est))
    before = src.read_bytes()
    assert xl.main([str(src), "-o", str(tmp_path / "d.xlsx"), "--quote", str(src)]) == 2
    assert xl.main([str(src), "-o", str(src)]) == 2
    assert src.read_bytes() == before and "inputs are never written" in capsys.readouterr().err
