"""Read a firm's quote workbook into plain rows, values and formulas side by side (W1.18).

Firms lay out quotes in their own way, but most sheets have a header row naming Description, Quantity, Unit, Rate
and Total. This finds that row on each sheet, maps the columns and gives one dict per row below it, with the cached
value and the formula (if any) for each mapped cell. It interprets nothing: which rows are priced, below the line
or notes is for the job's golden builder to decide.

    python3 golden/quote_rows.py QUOTE.xlsx   # print the rows, one per line
"""
from __future__ import annotations

import sys
from pathlib import Path

HEADERS = {  # column role -> header words seen in firms' quotes (lower case, stripped)
    "item": {"item", "ref", "no", "item no"},
    "description": {"description"},
    "qty": {"quantity", "qty"},
    "unit": {"unit"},
    "rate": {"rate", "rate (£)"},
    "amount": {"total", "total (£)", "amount", "amount (£)"},
}
SCAN_ROWS = 30  # the header row is near the top


def _role(text) -> str | None:
    if not isinstance(text, str):
        return None
    t = text.strip().lower()
    return next((role for role, words in HEADERS.items() if t in words), None)


def header(ws) -> tuple[int, dict[str, int]] | None:
    """(header row, {role: column}) for the first row naming a description and at least one money or qty column."""
    for r in range(1, min(ws.max_row, SCAN_ROWS) + 1):
        cols = {}
        for c in range(1, ws.max_column + 1):
            role = _role(ws.cell(r, c).value)
            if role and role not in cols:
                cols[role] = c
        if "description" in cols and {"qty", "rate", "amount"} & set(cols):
            return r, cols
    return None


def rows(path) -> list[dict]:
    """Every non-empty row below each sheet's header: sheet, row, and per role {value, formula}."""
    import openpyxl
    formulas = openpyxl.load_workbook(path)
    values = openpyxl.load_workbook(path, data_only=True)
    out = []
    for ws in formulas.worksheets:
        h = header(ws)
        if h is None:
            continue
        top, cols = h
        wv = values[ws.title]
        for r in range(top + 1, ws.max_row + 1):
            cells = {}
            for role, c in cols.items():
                raw, val = ws.cell(r, c).value, wv.cell(r, c).value
                formula = raw if isinstance(raw, str) and raw.startswith("=") else None
                cells[role] = {"value": val, "formula": formula}
            if any(v["value"] is not None or v["formula"] for v in cells.values()):
                out.append({"sheet": ws.title, "row": r, **cells})
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    for row in rows(Path(argv[1])):
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
