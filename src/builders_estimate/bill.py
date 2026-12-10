"""Direction 3, case B: check Claude's mapping.json, price the bill with the engine, write a priced copy (W2.7,
ADR 0012). Plain code, standard library only, no model, no network.

Claude (on the firm's plan, rule 6) follows prompts/map_bill.v1.md to write mapping.json: one entry per bill item,
mapped to a system of the firm's library or unmapped with a question. This module checks that file, applies it to
the request, prices with engine.price and writes the rates into a new workbook in the bill's own order. It never
edits an input file and never sends anything (rule 5).

  python3 -m builders_estimate.bill REQUEST.json --mapping M.json --rates R.json -o EST.json --bill BILL.xlsx
      [--prelims P.json] [--xlsx DRAFT.xlsx] [--quote QUOTE.txt] [--job J-002] [--check]

REQUEST.json is a request.v1 file, or a mock.vN.json file with --job (then the score against the job's sent
estimate is printed, percentages only). --check: check the mapping and stop.

Exit codes (ADR 0020): 0 written, every item priced; 1 an input has a problem (nothing written); 2 the command is
wrong (nothing written); 3 written, but some items are not priced (a NOT PRICED line each). Design:
architecture/design/priced-bill.md.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from decimal import Decimal
from pathlib import Path

from builders_estimate.engine import EngineError, dumps, load_request, not_priced_exit, option_name, price
from builders_estimate.schema import (_duplicates, check_estimate, check_request, check_shape, load_json,
                                      load_schema)
from builders_estimate.xlsx import BOLD, DRAFT, MONEY, RATE, Cell, write_workbook

OPTION = option_name("d3")
NOT_PRICED = "NOT PRICED"


def check_mapping(mapping: dict, request: dict, library: dict) -> list[str]:
    """All checks for one mapping.json against its request and library. Empty list = fine."""
    out = check_shape(mapping, load_schema("mapping.v1"))
    if out:
        return out
    job = request["request"]["id"]
    if mapping["request"] != job:
        out.append(f"mapping is for {mapping['request']}, request is {job}")
    lib = mapping["library"]
    if (lib["name"], lib["version"]) != (library.get("name"), library.get("version")):
        out.append(f"mapping read library {lib['name']} v{lib['version']}, pricing uses "
                   f"{library.get('name')} v{library.get('version')}")
    items = {it["ref"]: it for it in request["items"]}
    systems = {s["code"]: s for s in library.get("systems", [])}
    refs = [e["item"] for e in mapping["items"]]
    out += [f"items: {r} has more than one entry" for r in _duplicates(refs)]
    out += [f"items: {r} is not a bill item" for r in refs if r not in items]
    out += [f"bill item {r}: has no entry (map it or mark it unmapped)" for r in items if r not in refs]
    for e in mapping["items"]:
        ref, it = e["item"], items.get(e["item"])
        if it is not None and e["unit"] != it["unit"]:
            out.append(f"{ref}: unit read as {e['unit']}, the bill says {it['unit']}")
        if e["status"] == "mapped":
            out += [f"{ref}: mapped, so it needs {k!r}" for k in ("system", "confidence", "why") if k not in e]
            out += [f"{ref}: mapped, so it should have no {k!r}" for k in ("reason", "question", "to") if k in e]
            if it is not None and it["qty"] is None:
                out.append(f"{ref}: has no qty in the bill, so it cannot be mapped (mark it unmapped)")
            sysm = systems.get(e.get("system"))
            if "system" in e and sysm is None:
                out.append(f"{ref}: system {e['system']} is not in the library")
            elif sysm is not None and sysm["unit"] != e["unit"]:
                out.append(f"{ref}: item is per {e['unit']}, system {sysm['code']} is per {sysm['unit']} "
                           f"(no unit conversion: mark it unmapped with a question)")
        else:
            out += [f"{ref}: unmapped, so it needs {k!r}" for k in ("reason", "question", "to") if k not in e]
            out += [f"{ref}: unmapped, so it should have no {k!r}" for k in ("system", "confidence") if k in e]
        out += [f"{ref}: considered system {c} is not in the library" for c in e.get("considered", [])
                if c not in systems]
    return out


def apply_mapping(request: dict, mapping: dict) -> dict:
    """A copy of the request whose mapping and unpriced lists come from the (checked) mapping file. The request
    passed in is not changed."""
    req = copy.deepcopy(request)
    req["mapping"] = [{k: e[k] for k in ("system", "confidence", "why")} | {"item": e["item"]}
                      for e in mapping["items"] if e["status"] == "mapped"]
    req["unpriced"] = [{"item": e["item"], "reason": e["reason"]}
                       for e in mapping["items"] if e["status"] == "unmapped"]
    return req


def price_with_mapping(request: dict, mapping: dict, library: dict, prelims: dict | None = None,
                       option: str = OPTION) -> dict:
    """Check the mapping, apply it, price with the engine. Each unmapped item's question goes to whom the mapping
    says. Raises EngineError listing every problem."""
    problems = check_mapping(mapping, request, library)
    if problems:
        raise EngineError("mapping: " + "; ".join(problems))
    est = price(apply_mapping(request, mapping), library, prelims, option)
    asks = {e["item"]: e for e in mapping["items"] if e["status"] == "unmapped"}
    for q in est["questions"]:
        e = asks.get(q.get("item"))
        if e is not None and q["text"].startswith("not priced:"):
            q["to"] = e["to"]
            q["text"] = f"not priced: {e['reason']}. {e['question']}"
    est["assumptions"].insert(1, {"kind": "mapping", "text": (
        f"bill items mapped to systems by {mapping['made_by']} (prompt {mapping['prompt']}, {mapping['made_on']}); "
        f"checked by plain code; an estimator confirms each mapping")})
    return est


def priced_bill_rows(request: dict, est: dict) -> dict[str, list[list]]:
    """The priced bill copy: every bill item in the bill's order, our rate and total filled in where priced, a note
    where not; then our totals below. And a Questions sheet."""
    lines = {ln["ref"]: ln for ln in est["lines"]}
    why = {u["item"]: u["reason"] for u in request.get("unpriced", [])}
    asks = {q["item"]: q["text"] for q in est.get("questions", []) if q.get("item")}
    h, t = est["estimate"], est["totals"]
    rows = [[Cell(DRAFT, style=BOLD)],
            [Cell(f"Priced bill: {h['request']} case {h['case']}, {h['option']}, version {h['version']}. "
                  f"A copy: the bill file itself is not changed.", style=BOLD)],
            [Cell(c, style=BOLD) for c in ("Ref", "Description", "Qty", "Unit", "Rate £", "Total £", "Our system",
                                           "Note")]]
    first = len(rows) + 1
    for it in request["items"]:
        r = len(rows) + 1
        ln = lines.get(it["ref"])
        if ln is None:
            reason = why.get(it["ref"]) or asks.get(it["ref"]) or "no estimate line"
            rows.append([it["ref"], it["description"], it["qty"], it["unit"], None, None, "",
                         f"{NOT_PRICED}: {reason}"])
            continue
        conf = ln.get("confidence", "")
        rows.append([it["ref"], it["description"], it["qty"], it["unit"], Cell(ln["unit_rate"], style=RATE),
                     Cell(ln["total"], f"ROUND(C{r}*E{r},2)", MONEY), ln.get("system", ""),
                     "" if conf == "sure" else f"mapping {conf}: estimator to check"])
    last = len(rows)
    rows.append([])
    sub = len(rows) + 1
    rows.append([Cell("Measured items (bill rows above)", style=BOLD)] + [None] * 4
                + [Cell(t["lines"], f"SUM(F{first}:F{last})", MONEY)])
    extra = [("Preliminaries (ours, not a bill item)", t.get("prelims")), ("Overheads", t.get("overheads")),
             ("Profit", t.get("profit"))]
    for label, value in extra:
        rows.append([label] + [None] * 4 + [Cell(value if value is not None else 0, style=MONEY)])
    end = len(rows)
    rows.append([Cell("Net total (DRAFT)", style=BOLD)] + [None] * 4
                + [Cell(t["net_total"], f"SUM(F{sub}:F{end})", MONEY)])
    rows.append(["VAT", t.get("vat_note", "")])
    questions = [[Cell(DRAFT, style=BOLD)], [Cell("Questions", style=BOLD)],
                 [Cell(c, style=BOLD) for c in ("Item", "To", "Text")]]
    questions += [[q.get("item", ""), q.get("to", ""), q["text"]] for q in est.get("questions", [])]
    return {"Priced bill": rows, "Questions": questions}


def write_priced_bill(request: dict, est: dict, path: str | Path) -> Path:
    """Write the priced bill copy as a new .xlsx. Same inputs, same bytes."""
    return write_workbook(priced_bill_rows(request, est), path)


def run(request: dict, mapping: dict, library: dict, prelims: dict | None, out: str | Path, bill: str | Path,
        xlsx: str | Path | None = None, quote: str | Path | None = None) -> dict:
    """Price and write estimate.json, the priced bill and (optional) the draft xlsx and quote. Returns the estimate
    as written (numbers as Decimal). Raises EngineError, writing nothing, if anything has a problem; if a write
    fails, no output is written or changed (_write_all)."""
    est = price_with_mapping(request, mapping, library, prelims)
    est = json.loads(dumps(est), parse_float=Decimal)
    problems = check_estimate(est)
    if problems:
        raise EngineError("estimate: " + "; ".join(problems))
    from builders_estimate.xlsx import quote_text, write_xlsx
    writers = [(out, lambda p: Path(p).write_text(dumps(est))),
               (bill, lambda p: write_priced_bill(apply_mapping(request, mapping), est, p))]
    if xlsx:
        writers.append((xlsx, lambda p: write_xlsx(est, p)))
    if quote:
        writers.append((quote, lambda p: Path(p).write_text(quote_text(est))))
    _write_all(writers)
    return est


def _write_all(writers: list) -> None:
    """Write every output to a temporary file beside it, then move them all into place. If any write fails, the
    temporary files are removed and no output is written or changed."""
    done = []
    try:
        for target, write in writers:
            target = Path(target)
            tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
            done.append((tmp, target))
            write(tmp)
    except BaseException:
        for tmp, _ in done:
            tmp.unlink(missing_ok=True)
        raise
    for tmp, target in done:
        os.replace(tmp, target)


def _mock_job(path: str | Path, job: str | None) -> dict | None:
    doc = load_json(path)
    if not str(doc.get("schema", "")).startswith("mock.v") or not job:
        return None
    return next((j for j in doc.get("jobs", []) if j.get("id") == job), None)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.bill", description=__doc__.split("\n")[0])
    ap.add_argument("request", help="request.v1 file (the bill items), or a mock.vN.json file with --job")
    ap.add_argument("--mapping", required=True, help="mapping.v1 file written by Claude")
    ap.add_argument("--rates", required=True, help="rates.v1 library file")
    ap.add_argument("--prelims", help="prelims.v1 file")
    ap.add_argument("--job", help="job id when REQUEST is a mock.vN.json file")
    ap.add_argument("--check", action="store_true", help="check the mapping only; write nothing")
    ap.add_argument("-o", "--out", help="estimate.json to write")
    ap.add_argument("--bill", help="priced bill copy .xlsx to write")
    ap.add_argument("--xlsx", help="draft estimate .xlsx to write")
    ap.add_argument("--quote", help="draft quote text to write")
    a = ap.parse_args(argv)
    try:
        req = load_request(a.request, a.job)
        mapping, library = load_json(a.mapping), load_json(a.rates)
        prelims = load_json(a.prelims) if a.prelims else None
    except (OSError, ValueError) as e:
        print(f"cannot read: {e}", file=sys.stderr)
        return 1
    problems = [f"request: {p}" for p in check_request(req, mapped=False)] or check_mapping(mapping, req, library)
    if problems:
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    if a.check:
        n = sum(e["status"] == "mapped" for e in mapping["items"])
        print(f"{a.mapping}: ok, {n} mapped, {len(mapping['items']) - n} unmapped")
        return 0
    if not (a.out and a.bill):
        print("give -o and --bill (or --check)", file=sys.stderr)
        return 2
    inputs = {Path(p).resolve() for p in (a.request, a.mapping, a.rates, a.prelims) if p}
    outputs = [Path(p).resolve() for p in (a.out, a.bill, a.xlsx, a.quote) if p]
    if inputs & set(outputs) or len(set(outputs)) < len(outputs):
        print("an output path is an input file or used twice: inputs are never written", file=sys.stderr)
        return 2
    try:
        est = run(req, mapping, library, prelims, a.out, a.bill, a.xlsx, a.quote)
    except (OSError, ValueError) as e:
        print(f"cannot price: {e}", file=sys.stderr)
        return 1
    t = est["totals"]
    print(f"{est['estimate']['request']}: {len(est['lines'])} lines, net £{t['net_total']:,.2f} (DRAFT) -> {a.out}, "
          f"{a.bill}")
    job = _mock_job(a.request, a.job)
    if job is not None:
        from builders_estimate.score import score
        from builders_estimate.sheet import Row, markdown
        print(markdown([Row(score(est, job["sent"], job.get("matches") or None), "mock")]), end="")
    return not_priced_exit(est)


if __name__ == "__main__":
    sys.exit(main())
