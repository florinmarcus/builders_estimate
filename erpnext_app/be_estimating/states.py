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

W2.40 (ADR 0026): the Estimate Assistant role (Claude's own API user) also passes check_assistant: Draft only, no
header input changed, no provisional sum amount set. rights() tells an Estimator from an assistant.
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

# W2.40, ADR 0026: Claude's own API user has the assistant role. It reads Build-ups, rates and Estimates and writes
# Draft lines only (role permissions in the doctype JSON; these checks in Estimate.validate).
ASSISTANT = "Estimate Assistant"
# Header fields the server sets on every save (never an input): currency is always GBP, the rest are computed
COMPUTED = ("currency", "lines_total", "overheads_amount", "profit_amount", "grand_total", "materials_to_order")
HEADER_INPUTS = tuple(f for f in ESTIMATE_FIELDS if f not in COMPUTED)
# What the assistant may set in the header of a new Estimate (app_client.new_estimate); the rest stay at defaults
ASSISTANT_NEW_FIELDS = ("job_ref", "job_title", "revision", "estimate_date", "notes")
HEADER_DEFAULTS = {"markups_shown": "in rates"}
# What the assistant may change on a line: what a line is, never money (rates and amounts are recomputed anyway)
ASSISTANT_LINE_FIELDS = ("section", "line_ref", "description", "qty", "unit", "build_up", "line_status",
                         "provisional_sum", "source_ref", "confidence", "note")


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


def rights(roles, user: str) -> tuple[bool, bool]:
    """(is_estimator, is_assistant) for a user and their roles (W2.40). The assistant role narrows a user even when
    other roles are added, so a user with both is an assistant, not an Estimator. Administrator holds every role in
    Frappe, so it is an Estimator, never an assistant (bench import-doc, set-up)."""
    roles = set(roles)
    if user == "Administrator":
        return True, False
    assistant = ASSISTANT in roles
    return (ROLE in roles and not assistant), assistant


def check_assistant(old_status: str | None, new_status: str, old_est: dict | None, new_est: dict,
                    old_lines: list[dict] | None, new_lines: list[dict]) -> list[str]:
    """Problems with one save of an Estimate by the assistant role (Claude's API user, ADR 0026); an empty list means
    it may go ahead. Raw field dicts, as the controller has them (old_* are None for a new Estimate).

    A new Estimate: Draft, only ASSISTANT_NEW_FIELDS set in the header (markups, customer and links stay the
    estimator's). An existing one: Draft before and after, no header input changed. Lines: any ASSISTANT_LINE_FIELDS
    may change; a provisional sum amount stays the estimator's (unchanged on a kept row, empty on a new one). Rates,
    amounts and totals are not checked here: the server overwrites them on every save (W2.35)."""
    out = []
    if old_status is not None and old_status != "Draft":
        return [f"the {ASSISTANT} role writes Draft Estimates only; this one is {old_status}"]
    if new_status != "Draft":
        out.append(f"the {ASSISTANT} role cannot set status {new_status}")
    if old_est is None:
        bad = [f for f in HEADER_INPUTS if f not in ASSISTANT_NEW_FIELDS
               and _norm(new_est.get(f)) not in ("", _norm(HEADER_DEFAULTS.get(f)))]
    else:
        bad = [f for f in HEADER_INPUTS if _norm(old_est.get(f)) != _norm(new_est.get(f))]
    if bad:
        out.append(f"the {ASSISTANT} role cannot set {', '.join(bad)}: the estimator's fields")
    kept = {ln.get("name"): ln for ln in old_lines or [] if ln.get("name")}
    for n, ln in enumerate(new_lines, 1):
        before = _norm(kept[ln["name"]].get("provisional_amount")) if ln.get("name") in kept else ""
        if _norm(ln.get("provisional_amount")) != before:
            out.append(f"the {ASSISTANT} role cannot set line {n} provisional_amount: the estimator's sum")
    return out


def can_delete(status: str) -> bool:
    """Only a Draft Estimate may be deleted; Approved and Issued ones are kept as they are."""
    return status == "Draft"


def next_revision(revisions) -> int:
    """The next revision number for a job: one above the highest it has (R n+1 when n is the latest)."""
    return max((int(r) for r in revisions), default=-1) + 1
