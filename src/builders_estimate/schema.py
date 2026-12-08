"""Load and check request.json and estimate.json (W2.3). Plain code, standard library only, no model.

The contract is in schemas/request.v1.json, schemas/estimate.v1.json, schemas/mapping.v1.json, schemas/jobs.v1.json,
schemas/schedule.v1.json, schemas/scope.v1.json and schemas/bill_layout.v1.json and .v2.json (JSON Schema words);
request.v2 and schedule.v2 add a source block for a file transcribed by Claude (W2.24, checked by transcribe.py). This file reads them with its own small checker, not a JSON Schema library: it knows only the keywords in
KEYWORDS, and a test fails if a schema uses another. Then plain-code checks the schema cannot say: unique refs, cross references, totals that add
up within a penny. Every check returns a list of plain-English problems; an empty list means the file passed.

  python3 -m builders_estimate.schema FILE.json [FILE.json ...]   # exit 1 if any file has a problem

Numbers are read as Decimal (money in Decimal, data-model.md). Design: architecture/design/evals.md.
"""
from __future__ import annotations

import datetime as dt
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

SCHEMAS = Path(__file__).resolve().parent / "schemas"
NAMES = ("request.v1", "estimate.v1", "mapping.v1", "jobs.v1", "schedule.v1", "scope.v1", "bill_layout.v1",
         "bill_layout.v2", "request.v2", "schedule.v2")
PENNY = Decimal("0.01")
# The JSON Schema keywords this checker understands. Annotation-only words are accepted and do nothing.
KEYWORDS = {"type", "required", "properties", "additionalProperties", "items", "enum", "minimum", "pattern",
            "minLength", "minItems"}
ANNOTATIONS = {"$schema", "$id", "title", "description"}


def load_json(path: str | Path) -> dict:
    """Read a JSON file with every non-integer number as Decimal (never float). NaN, Infinity and -Infinity (which
    Python's json accepts, but JSON does not) are refused with a ValueError naming the file."""
    def refuse(word: str):
        raise ValueError(f"{path}: {word} is not a number (NaN and Infinity are refused)")
    return json.loads(Path(path).read_text(), parse_float=Decimal, parse_constant=refuse)


def load_schema(name: str) -> dict:
    """One of NAMES, from schemas/<name>.json."""
    if name not in NAMES:
        raise ValueError(f"unknown schema {name!r}; known: {', '.join(NAMES)}")
    return json.loads((SCHEMAS / f"{name}.json").read_text())


def _is_type(value, kind: str) -> bool:
    if kind == "number":
        return isinstance(value, (int, Decimal, float)) and not isinstance(value, bool)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if kind == "null":
        return value is None
    return type(value) is {"object": dict, "array": list, "string": str, "boolean": bool}[kind]


def check_shape(value, schema: dict, where: str = "") -> list[str]:
    """Check one value against a schema (the KEYWORDS subset). Problems name the field path, e.g. lines[2].qty."""
    at = where or "(top)"
    unknown = set(schema) - KEYWORDS - ANNOTATIONS
    if unknown:
        raise ValueError(f"{at}: schema uses keywords this checker does not know: {sorted(unknown)}")
    if "enum" in schema and value not in schema["enum"]:
        return [f"{at}: {value!r} is not one of {', '.join(map(str, schema['enum']))}"]
    kinds = schema.get("type")
    if kinds is not None:
        kinds = [kinds] if isinstance(kinds, str) else kinds
        if not any(_is_type(value, k) for k in kinds):
            return [f"{at}: should be {' or '.join(kinds)}, not {type(value).__name__}"]
    out: list[str] = []
    if isinstance(value, dict):
        for key in schema.get("required", []):
            if key not in value:
                out.append(f"{at}: missing required field {key!r}")
        props = schema.get("properties", {})
        for key, sub in value.items():
            if key in props:
                out += check_shape(sub, props[key], f"{where}.{key}" if where else key)
            elif schema.get("additionalProperties", True) is False:
                out.append(f"{at}: unknown field {key!r}")
    elif isinstance(value, list):
        if len(value) < schema.get("minItems", 0):
            out.append(f"{at}: needs at least {schema['minItems']} entries")
        if "items" in schema:
            for i, sub in enumerate(value):
                out += check_shape(sub, schema["items"], f"{where}[{i}]")
    elif isinstance(value, str):
        if len(value) < schema.get("minLength", 0):
            out.append(f"{at}: is empty")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(f"{at}: {value!r} does not match {schema['pattern']}")
    elif value is not None and not isinstance(value, bool) and "minimum" in schema and value < schema["minimum"]:
        out.append(f"{at}: {value} is below {schema['minimum']}")
    return out


def _duplicates(refs: list[str]) -> list[str]:
    seen, dup = set(), []
    for r in refs:
        if r in seen and r not in dup:
            dup.append(r)
        seen.add(r)
    return dup


def _date_ok(text: str, where: str) -> list[str]:
    try:
        dt.date.fromisoformat(text)
        return []
    except ValueError:
        return [f"{where}: {text!r} is not a real date"]


def _version(doc, kind: str) -> str:
    """kind.v2 when the file says so (a transcribed file with a source block, W2.24), else kind.v1."""
    return f"{kind}.v2" if isinstance(doc, dict) and doc.get("schema") == f"{kind}.v2" else f"{kind}.v1"


def _source_checks(doc: dict) -> list[str]:
    """A v2 file's source block, without the source file (transcribe.py:check_source); none for v1."""
    if not str(doc.get("schema", "")).endswith(".v2"):
        return []
    from builders_estimate.transcribe import check_source  # here: transcribe imports this module
    return check_source(doc)


def check_request(doc: dict, mapped: bool = True) -> list[str]:
    """All checks for one request.json: shape, then refs unique, links resolve, every item mapped or unpriced.
    mapped=False: a case B bill not yet mapped (its mapping comes from a mapping.json, bill.py), so an item may be
    neither mapped nor unpriced yet. request.v1, or request.v2 (a bill transcribed by Claude: its source block too)."""
    out = check_shape(doc, load_schema(_version(doc, "request")))
    if out:
        return out
    out += _date_ok(doc["request"]["return_by"], "request.return_by")
    refs = [it["ref"] for it in doc["items"]]
    out += [f"items: ref {r!r} is used more than once" for r in _duplicates(refs)]
    docs = {d["name"] for d in doc["documents"]}
    out += [f"documents: name {n!r} is used more than once" for n in _duplicates([d["name"] for d in doc["documents"]])]
    for it in doc["items"]:
        if "document" in it and it["document"] not in docs:
            out.append(f"items {it['ref']}: document {it['document']!r} is not in documents")
    maps = [m["item"] for m in doc["mapping"]]
    unpriced = [u["item"] for u in doc["unpriced"]]
    out += [f"mapping: item {r!r} is mapped more than once" for r in _duplicates(maps)]
    out += [f"unpriced: item {r!r} is listed more than once" for r in _duplicates(unpriced)]
    for part, listed in (("mapping", maps), ("unpriced", unpriced)):
        out += [f"{part}: item {r!r} is not in items" for r in listed if r not in refs]
    for r in set(maps) & set(unpriced):
        out.append(f"item {r!r} is both mapped and unpriced")
    for it in doc["items"] if mapped else []:
        if it["ref"] not in maps and it["ref"] not in unpriced:
            out.append(f"items {it['ref']}: neither mapped to a system nor listed as unpriced")
        if it["qty"] is None and it["ref"] not in unpriced:
            out.append(f"items {it['ref']}: has no qty, so it must be listed as unpriced")
    return out + _source_checks(doc)


def _near(a, b) -> bool:
    return abs(Decimal(a) - Decimal(b)) <= PENNY


def check_estimate(doc: dict) -> list[str]:
    """All checks for one estimate.json: shape, then line refs unique, each sum within a penny."""
    out = check_shape(doc, load_schema("estimate.v1"))
    if out:
        return out
    if "rates_as_at" in doc["estimate"]:
        out += _date_ok(doc["estimate"]["rates_as_at"], "estimate.rates_as_at")
    out += [f"lines: ref {r!r} is used more than once" for r in _duplicates([ln["ref"] for ln in doc["lines"]])]
    for ln in doc["lines"]:
        if not _near(Decimal(ln["qty"]) * Decimal(ln["unit_rate"]), ln["total"]):
            out.append(f"lines {ln['ref']}: total {ln['total']} is not qty {ln['qty']} x rate {ln['unit_rate']}")
    for lab in doc.get("labour", []):
        if not _near(Decimal(lab["hours"]) * Decimal(lab["rate"]), lab["total"]):
            out.append(f"labour {lab['grade']}: total {lab['total']} is not hours x rate")
    for mat in doc.get("materials", []):
        if mat["order_qty"] < mat["net_qty"]:
            out.append(f"materials {mat['resource']}: order qty {mat['order_qty']} is below net qty {mat['net_qty']}")
    t = doc["totals"]
    line_sum = sum((Decimal(ln["total"]) for ln in doc["lines"]), Decimal(0))
    if not _near(line_sum, t["lines"]):
        out.append(f"totals.lines {t['lines']} is not the sum of line totals {line_sum}")
    net = sum((Decimal(t.get(k, 0)) for k in ("lines", "prelims", "overheads", "profit")), Decimal(0))
    if not _near(net, t["net_total"]):
        out.append(f"totals.net_total {t['net_total']} is not lines + prelims + overheads + profit {net}")
    return out


def check_estimate_against_request(estimate: dict, request: dict) -> list[str]:
    """Cross check: same job and case; every line prices a request item; every mapped item has a line."""
    out = []
    if estimate["estimate"]["request"] != request["request"]["id"]:
        out.append(f"estimate is for {estimate['estimate']['request']}, request is {request['request']['id']}")
    if estimate["estimate"]["case"] != request["request"]["case"]:
        out.append(f"estimate says case {estimate['estimate']['case']}, request says {request['request']['case']}")
    items = {it["ref"] for it in request["items"]}
    lines = {ln["ref"] for ln in estimate["lines"]}
    out += [f"lines {r}: not an item in the request" for r in sorted(lines - items)]
    out += [f"items {m['item']}: mapped but has no estimate line" for m in request["mapping"] if m["item"] not in lines]
    return out


def check_schedule(doc: dict) -> list[str]:
    """One schedule.json (case C input): shape, a real return date, clause refs and document names unique.
    schedule.v1, or schedule.v2 (transcribed by Claude: its source block too)."""
    out = check_shape(doc, load_schema(_version(doc, "schedule")))
    if out:
        return out
    out += _date_ok(doc["return_by"], "return_by")
    out += [f"clauses: ref {r!r} is used more than once" for r in _duplicates([c["ref"] for c in doc["clauses"]])]
    out += [f"documents: name {n!r} is used more than once" for n in _duplicates([d["name"] for d in doc["documents"]])]
    return out + _source_checks(doc)


def check_file(path: str | Path) -> list[str]:
    """Check one file by its own `schema` field. request.v1 and v2, estimate.v1, schedule.v1 and v2 in full; mapping.v1 and
    scope.v1 by shape only (their checks against a request or schedule and a library are bill.py:check_mapping and
    schedule.py:check_scope); jobs.v1 in full by intake.py:check_manifest; bill_layout.v1 and v2 without the workbook by
    bill_xlsx.py:check_layout."""
    try:
        doc = load_json(path)
    except (OSError, ValueError) as e:
        return [f"cannot read: {e}"]
    kind = doc.get("schema") if isinstance(doc, dict) else None
    if kind in ("request.v1", "request.v2"):
        return check_request(doc, mapped=kind == "request.v1")  # a v2 is a bill as transcribed: mapped later
    if kind == "estimate.v1":
        return check_estimate(doc)
    if kind in ("mapping.v1", "scope.v1"):
        return check_shape(doc, load_schema(kind))
    if kind in ("schedule.v1", "schedule.v2"):
        return check_schedule(doc)
    if kind in ("bill_layout.v1", "bill_layout.v2"):
        from builders_estimate.bill_xlsx import check_layout  # here: bill_xlsx imports this module
        return check_layout(doc)
    if kind == "jobs.v1":
        from builders_estimate.intake import check_manifest  # here, not at the top: intake imports this module
        return check_manifest(doc)
    return [f"schema field is {kind!r}; expected one of {', '.join(NAMES)}"]


def main(argv: list[str] | None = None) -> int:
    paths = sys.argv[1:] if argv is None else argv
    if not paths:
        print(__doc__)
        return 2
    bad = 0
    for p in paths:
        problems = check_file(p)
        bad += bool(problems)
        print(f"{p}: {'ok' if not problems else f'{len(problems)} problem(s)'}")
        for line in problems:
            print(f"  - {line}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
