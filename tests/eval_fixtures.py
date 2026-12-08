"""Tiny made-up eval fixtures for the harness tests (W2.3). Mock only: job J-901 does not exist, rates are invented."""
from __future__ import annotations

import copy
from decimal import Decimal as D

MOCK_SHA = "0" * 64


def request() -> dict:
    return {
        "schema": "request.v1",
        "request": {"id": "J-901", "case": "B", "return_by": "2026-12-20", "vat_treatment": "domestic reverse charge",
                    "note": "made-up test job"},
        "documents": [{"name": "bill.xlsx", "kind": "bill", "sha256": MOCK_SHA, "pages": 2}],
        "items": [
            {"ref": "1/A", "source": "bill", "description": "Partition type P1 (mock)", "qty": D("100"), "unit": "m2",
             "document": "bill.xlsx", "page": 1},
            {"ref": "1/B", "source": "bill", "description": "Ceiling type C1 (mock)", "qty": D("50"), "unit": "m2"},
            {"ref": "1/C", "source": "bill", "description": "Bulkhead (mock)", "qty": D("10"), "unit": "m"},
            {"ref": "1/E", "source": "bill", "description": "Provisional sum (mock)", "qty": None, "unit": "item"},
        ],
        "mapping": [
            {"item": "1/A", "system": "EST-PAR70", "confidence": "sure"},
            {"item": "1/B", "system": "EST-CLG1", "confidence": "likely", "why": "grid named in spec (mock)"},
            {"item": "1/C", "system": "EST-BLK1", "confidence": "guess"},
        ],
        "unpriced": [{"item": "1/E", "reason": "no quantity given"}],
    }


def line(ref: str, qty: str, unit: str, rate: str, total: str) -> dict:
    return {"ref": ref, "description": f"line {ref} (mock)", "qty": D(qty), "unit": unit, "unit_rate": D(rate),
            "total": D(total)}


def sent() -> dict:
    """What the firm 'sent': lines 5,000.00; net 6,000.00 (made up)."""
    return {
        "schema": "estimate.v1",
        "estimate": {"request": "J-901", "case": "B", "option": "sent", "version": 1},
        "lines": [line("1/A", "100", "m2", "30.00", "3000.00"),
                  line("1/B", "50", "m2", "20.00", "1000.00"),
                  line("1/C", "10", "m", "100.00", "1000.00")],
        "totals": {"lines": D("5000.00"), "prelims": D("400.00"), "overheads": D("300.00"), "profit": D("300.00"),
                   "net_total": D("6000.00"), "vat_note": "domestic reverse charge"},
    }


def candidate() -> dict:
    """Ours: 1/A rate +10%, 1/B rate -5%, 1/C missed, 1/D extra; net 6,300.00 = +5% (made up)."""
    return {
        "schema": "estimate.v1",
        "estimate": {"request": "J-901", "case": "B", "option": "d3 v1", "version": 1, "rates_as_at": "2026-12-01"},
        "lines": [line("1/A", "100", "m2", "33.00", "3300.00"),
                  line("1/B", "50", "m2", "19.00", "950.00"),
                  line("1/D", "5", "nr", "50.00", "250.00")],
        "labour": [{"grade": "drylining (mock)", "hours": D("10"), "rate": D("30.00"), "total": D("300.00")}],
        "materials": [{"resource": "board (mock)", "unit": "m2", "net_qty": D("200"), "waste_pct": D("10"),
                       "order_qty": D("230.4"), "total": D("500.00")}],
        "totals": {"lines": D("4500.00"), "prelims": D("900.00"), "overheads": D("450.00"), "profit": D("450.00"),
                   "net_total": D("6300.00")},
        "assumptions": [{"item": "1/A", "text": "head track standard (mock)"}],
        "questions": [{"to": "main contractor", "text": "ceiling grid make? (mock)"}],
        "trace": [{"ref": "1/A", "field": "unit_rate", "formula": "materials + labour, marked up",
                   "source": "mock library v1"}],
    }


def as_case(doc: dict, case: str) -> dict:
    d = copy.deepcopy(doc)
    d["estimate"]["case"] = case
    return d
