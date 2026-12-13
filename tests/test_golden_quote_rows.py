"""Tests for golden/quote_rows.py with a made-up quote workbook (mock data only)."""
import sys
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "golden"))
import quote_rows  # noqa: E402


def _mock(path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Partitions"
    ws["A1"] = "Client: "
    ws.append([])
    ws.append(["Item", "Description", "Quantity", "Unit", "Rate", "Total"])
    ws.append([1, "Mock wall type WT-01", "=3*10", "m2", 30, "=C4*E4"])
    ws.append([None, "Note: no rate", None, None, None, None])
    ws.append([])
    ws.append(["TOTAL", None, None, None, None, "=SUM(F4:F5)"])
    notes = wb.create_sheet("Notes")
    notes["A1"] = "free text, no header"
    wb.save(path)


def test_rows_map_columns_and_keep_formulas(tmp_path):
    p = tmp_path / "q.xlsx"
    _mock(p)
    rows = quote_rows.rows(p)
    assert [r["row"] for r in rows] == [4, 5, 7]  # blank row skipped, sheet without a header skipped
    first = rows[0]
    assert first["sheet"] == "Partitions"
    assert first["description"]["value"] == "Mock wall type WT-01"
    assert first["qty"]["formula"] == "=3*10"
    assert first["rate"] == {"value": 30, "formula": None}
    assert first["amount"]["formula"] == "=C4*E4"
    assert rows[2]["item"]["value"] == "TOTAL"


def test_header_needs_description_and_a_number_column(tmp_path):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Ref ", "Description", "Unit", None, "Rate", "Total (£)"])
    assert quote_rows.header(ws) == (1, {"item": 1, "description": 2, "unit": 3, "rate": 5, "amount": 6})
    ws2 = wb.create_sheet()
    ws2.append(["No", "Description", "Remarks"])
    assert quote_rows.header(ws2) is None
