"""Estimate states of the be_estimating app (W2.36, ADR 0024): who may move an Estimate from Draft to Approved to
Issued, what may change in each state, and the next revision number. No frappe import, so it is tested without
Frappe; the Estimate controller builds two snapshots (before and after a save) and calls check_change. Design:
architecture/design/estimating-app.md, "Approve, quote, freeze".

    Draft    -> Draft     any user with write: anything may change (every number is recomputed on save)
    Draft    -> Approved  Estimator only
    Approved -> Draft     Estimator only, the status only (the controller then clears the Quotation link)
    Approved -> Issued    Estimator only, the status only, and a Quotation must be linked
    Approved or Issued -> the same: nothing may change (frozen, never repriced)
    Issued   -> anything else: refused; make a new revision
"""
from __future__ import annotations

import datetime as dt
from decimal import Decimal

ROLE = "Estimator"
STATES = ("Draft", "Approved", "Issued")
FROZEN = ("Approved", "Issued")
MOVES = {("Draft", "Approved"), ("Approved", "Draft"), ("Approved", "Issued")}  # all Estimator only

# Every field the Estimate and Estimate Line doctypes hold (inputs and stored numbers). status is compared apart.
# tests/test_estimate_states.py checks these lists against the doctype JSON, so a new field cannot be missed.
ESTIMATE_FIELDS = ("job_ref", "job_title", "revision", "estimate_date", "customer", "currency", "overheads_pct",
                   "profit_pct", "markups_shown", "lines_total", "overheads_amount", "profit_amount", "grand_total",
                   "materials_to_order", "notes", "quotation", "revised_from")
LINE_FIELDS = ("section", "line_ref", "description", "qty", "unit", "build_up", "line_status", "provisional_sum",
               "provisional_amount", "source_ref", "confidence", "note", "cost_rate", "rate", "amount")


def _norm(v):
    """One field value in a form that compares the same from the database and from a client: empty, None and 0 are
    one value; numbers by their value (120 = 120.0); dates as ISO text; text with its ends trimmed."""
    if v is None or v == "" or v == 0:
        return ""
    if isinstance(v, bool):
        return "1" if v else ""
    if isinstance(v, (int, float, Decimal)):
        return format(Decimal(repr(v) if isinstance(v, float) else v).normalize(), "f")
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return str(v).strip()


def snapshot(est: dict, lines: list[dict]) -> dict:
    """What a save may not change on a frozen Estimate: every field in ESTIMATE_FIELDS, and every line (in order)
    with every field in LINE_FIELDS, as comparable text."""
    return {"fields": {f: _norm(est.get(f)) for f in ESTIMATE_FIELDS},
            "lines": [{f: _norm(ln.get(f)) for f in LINE_FIELDS} for ln in lines]}


def changed(old: dict, new: dict) -> list[str]:
    """The names of what differs between two snapshots: field names, 'lines' (count), 'line N field'."""
    out = [f for f in ESTIMATE_FIELDS if old["fields"][f] != new["fields"][f]]
    if len(old["lines"]) != len(new["lines"]):
        out.append("lines")
    else:
        for n, (a, b) in enumerate(zip(old["lines"], new["lines"]), 1):
            out += [f"line {n} {f}" for f in LINE_FIELDS if a[f] != b[f]]
    return out


def check_change(old_status: str | None, new_status: str, old: dict | None, new: dict,
                 is_estimator: bool) -> list[str]:
    """Problems with one save of an Estimate; an empty list means it may go ahead. old_status and old are None for a
    new Estimate. old and new are snapshot() results. is_estimator: the user has the Estimator role."""
    if new_status not in STATES:
        return [f"status should be one of {', '.join(STATES)}"]
    if old_status is None:
        out = [] if new_status == "Draft" else ["a new Estimate starts as Draft"]
        if new["fields"]["quotation"]:
            out.append("a new Estimate has no Quotation yet")
        return out
    if old_status == new_status == "Draft":
        return []
    if old_status == new_status:
        diff = changed(old, new)
        return [f"{old_status} Estimate is frozen: cannot change {', '.join(diff)}"
                + ("; make a new revision" if old_status == "Issued" else "; an Estimator can move it back to Draft")
                ] if diff else []
    if (old_status, new_status) not in MOVES:
        return [f"cannot move an Estimate from {old_status} to {new_status}"
                + ("; make a new revision" if old_status == "Issued" else "")]
    out = [] if is_estimator else [f"only the {ROLE} role can move an Estimate from {old_status} to {new_status}"]
    if old_status in FROZEN:
        diff = changed(old, new)
        if diff:
            out.append(f"{old_status} Estimate: only the status may change, not {', '.join(diff)}")
    if new_status == "Issued" and not new["fields"]["quotation"]:
        out.append("make the draft Quotation before Issued")
    return out


def can_delete(status: str) -> bool:
    """Only a Draft Estimate may be deleted; Approved and Issued ones are kept as they are."""
    return status == "Draft"


def next_revision(revisions) -> int:
    """The next revision number for a job: one above the highest it has (R n+1 when n is the latest)."""
    return max((int(r) for r in revisions), default=-1) + 1
