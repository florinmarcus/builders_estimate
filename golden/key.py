"""Answer key v0: the firm's quote as raw facts, checked by plain code (W1.18).

An answer key holds what the firm's quote says, in the job's own words (its type codes, storeys, units), plus three
labels per line. It never holds our interpretation (house keys, NRM codes): a separate mapping file does that, made
by code, so a vocabulary change redoes the mapping, never the key. Keys are write-once: a fix is a new version.

    python3 golden/key.py check KEY.json     # validate + reconcile; exit 1 with the problems
    python3 golden/key.py publish KEY.json   # write-once to S3 golden/JOB/vN/key.json + hash row in golden/index.json
"""
from __future__ import annotations

import hashlib
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from storeys import STOREY_IDS  # noqa: E402

SCHEMA = "answer_key.v0"
FIT = {"a", "b", "c", "d"}  # a: fits the sweet spot; b: only later drawings; c: in no drawing; d: drawn, not quoted
KIND = {"measured", "package", "allowance", "running"}  # running = prelims, OH&P, discount and the like
POSITION = {"in_total", "below_line", "excluded", "by_others", "rate_only"}
UNITS = {"m2", "m", "nr", "item", "sum", "week", "hr", "%"}
SCORE = {"full", "no_type", "no_qty"}  # optional per line; default full. no_type: score count per storey, not the
# type split (e.g. doors drawn but typed in a schedule we lack); no_qty: a placeholder qty (rate-only items)
# Optional per line: storey_id, a takeoff storey id (golden/storeys.py STOREY_IDS) or null, made by code from storey
TOLERANCE = Decimal("1.00")
INDEX = Path(__file__).resolve().parent / "index.json"  # in git: sha256, version, line count; no job name
# (a plain hash of a job folder name could be guessed back, so the job is left out)  # pounds: rounding in the firm's workbook

LINE_FIELDS = {
    "line_id": str, "source": dict, "section": str, "storey": (str, type(None)),
    "type_code": (str, type(None)), "type_sheet": (str, type(None)), "type_revision": (str, type(None)),
    "description": str, "layer": (str, type(None)), "unit": (str, type(None)),
    "qty": (str, type(None)), "rate": (str, type(None)), "amount": (str, type(None)),
    "fit": str, "kind": str, "position": str, "note": (str, type(None)),
}
JOB_FIELDS = {"schema": str, "job": str, "version": int, "quote": dict, "sweet_spot": dict, "totals": dict,
              "built": dict, "lines": list}


def money(v) -> Decimal | None:
    if v is None:
        return None
    try:
        d = Decimal(str(v))
    except InvalidOperation:
        raise ValueError(f"not a number: {v!r}") from None
    if not d.is_finite():  # NaN and Infinity parse, then break every sum and compare: a plain problem, not a crash
        raise ValueError(f"not a finite number: {v!r}")
    return d


def check(key: dict) -> list[str]:
    """Every problem with a key, in plain English. Empty list = valid and reconciled."""
    out = []
    for f, t in JOB_FIELDS.items():
        if not isinstance(key.get(f), t):
            out.append(f"job field {f!r} missing or wrong type")
    if out:
        return out
    if key["schema"] != SCHEMA:
        out.append(f"schema is {key['schema']!r}, expected {SCHEMA!r}")
    for f in ("file", "sha256", "sheet_total_cell"):
        if f not in key["quote"]:
            out.append(f"quote.{f} missing")
    for f in ("drawing_state", "input_view"):
        if f not in key["sweet_spot"]:
            out.append(f"sweet_spot.{f} missing")
    if "commit" not in key["built"]:
        out.append("built.commit missing")
    seen = set()
    for n, ln in enumerate(key["lines"]):
        where = f"line {n} ({ln.get('line_id', '?')})"
        for f, t in LINE_FIELDS.items():
            if f not in ln or not isinstance(ln[f], t):
                out.append(f"{where}: field {f!r} missing or wrong type")
        if ln.get("line_id") in seen:
            out.append(f"{where}: duplicate line_id")
        seen.add(ln.get("line_id"))
        for f, allowed in (("fit", FIT), ("kind", KIND), ("position", POSITION)):
            if ln.get(f) not in allowed:
                out.append(f"{where}: {f}={ln.get(f)!r} not in {sorted(allowed)}")
        if ln.get("score", "full") not in SCORE:
            out.append(f"{where}: score={ln.get('score')!r} not in {sorted(SCORE)}")
        if ln.get("score", "full") != "full" and ln.get("fit") != "a":
            out.append(f"{where}: score only narrows a scored (fit a) line")
        if "storey_id" in ln and ln["storey_id"] is not None and ln["storey_id"] not in STOREY_IDS:
            out.append(f"{where}: storey_id={ln['storey_id']!r} not in {list(STOREY_IDS)} or null")
        elif ln.get("storey_id") is not None and not (isinstance(ln.get("storey"), str) and ln["storey"].strip()):
            out.append(f"{where}: storey_id without a storey (the id is made from the firm's words)")
        if ln.get("unit") is not None and ln["unit"] not in UNITS:
            out.append(f"{where}: unit {ln['unit']!r} not in {sorted(UNITS)}")
        if not {"file", "sheet", "row"} <= set(ln.get("source") or {}):
            out.append(f"{where}: source needs file, sheet, row")
        try:
            q, r, a = money(ln.get("qty")), money(ln.get("rate")), money(ln.get("amount"))
        except ValueError as e:
            out.append(f"{where}: {e}")
            continue
        if q is not None and r is not None and a is not None and abs(q * r - a) > TOLERANCE:
            out.append(f"{where}: qty x rate = {q * r} but amount = {a}")
        if ln.get("position") == "rate_only" and a is not None:
            out.append(f"{where}: rate_only line must have no amount")
    out += reconcile(key)
    return out


def reconcile(key: dict) -> list[str]:
    """Lines in the total must add up to the quote total (the firm's own figure)."""
    try:
        total = money(key["totals"].get("total"))
        lines = sum((money(ln.get("amount")) or Decimal(0)) for ln in key["lines"] if ln.get("position") == "in_total")
    except (ValueError, TypeError) as e:
        return [f"totals: {e}"]
    if total is None:
        return ["totals.total missing"]
    if abs(lines - total) > TOLERANCE:
        return [f"lines in the total add up to {lines}, the quote total is {total} (difference {lines - total})"]
    return []


def publish(key: dict, s3, bucket: str, index: Path = INDEX) -> str:
    """Write a valid key once to golden/JOB/vN/key.json and record its hash in the git index.
    Refuses to overwrite: a correction is a new version."""
    problems = check(key)
    if problems:
        raise ValueError("key not valid: " + "; ".join(problems[:5]))
    data = json.dumps(key, indent=1, sort_keys=True).encode()
    s3key = f"golden/{key['job']}/v{key['version']}/key.json"
    try:
        s3.head_object(Bucket=bucket, Key=s3key)
        raise FileExistsError(f"{s3key} exists: keys are write-once, publish version {key['version'] + 1}")
    except FileExistsError:
        raise
    except Exception:  # noqa: BLE001  (not found: go on)
        pass
    s3.put_object(Bucket=bucket, Key=s3key, Body=data, ContentType="application/json",
                  ServerSideEncryption="AES256")
    rows = json.loads(index.read_text()) if index.exists() else []
    rows.append({"version": key["version"], "sha256": hashlib.sha256(data).hexdigest(),
                 "lines": len(key["lines"]), "built_commit": key["built"]["commit"]})
    index.write_text(json.dumps(rows, indent=1) + "\n")
    return s3key


def main(argv: list[str]) -> int:
    if len(argv) != 3 or argv[1] not in ("check", "publish"):
        print(__doc__)
        return 2
    k = json.loads(Path(argv[2]).read_text())
    if argv[1] == "publish":
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
        import jobsync
        print(publish(k, jobsync.client(), jobsync.bucket()))
        return 0
    problems = check(k)
    print("\n".join(problems) or "ok: valid and reconciled")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
