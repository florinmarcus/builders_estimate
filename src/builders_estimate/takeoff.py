"""Take-off bridge: read a builders-takeoff draft into take-off lines, make a case A request from them, or fill a
case C scope's "to measure" items from them (W2.14, ADR 0017). Plain code, standard library only, no model, no
network.

builders-takeoff (the sibling repo, a Claude plugin on the firm's plan) writes a draft take-off measured to NRM 1:
review.vN.json (schema review.v0, the source of truth) and review.xlsx (the estimator's workbook, one tab per
section). This module reads either into lines: ref, section, NRM 1 code, description, qty, unit, basis, source,
working and open questions. Claude (rule 6) maps the lines to the firm's systems in a mapping.v1 file, following
prompts/map_takeoff.v1.md; bill.py's checks and pricing are reused. Case C: a "to measure" scope item is filled
from the take-off lines mapped to its system, only when no other scope item uses that system; a stated qty is never
overwritten. Take-off questions and guesses go into the draft estimate. Nothing is sent (rule 5).

  python3 -m builders_estimate.takeoff lines TAKEOFF
  python3 -m builders_estimate.takeoff check TAKEOFF --job J-010 --mapping M.json --rates R.json
  python3 -m builders_estimate.takeoff price TAKEOFF --job J-010 --return-by 2026-12-21 [--vat V] --mapping M.json
      --rates R.json [--prelims P.json] -o EST.json [--xlsx DRAFT.xlsx] [--quote QUOTE.txt]
  python3 -m builders_estimate.takeoff fill TAKEOFF --schedule S.json [--job J-008] --scope SC.json --mapping M.json
      --rates R.json [--prelims P.json] -o EST.json [--xlsx DRAFT.xlsx] [--quote QUOTE.txt]

TAKEOFF is a review.vN.json, a review.xlsx, or a folder (its highest review.vN.json).

Exit codes (ADR 0020): 0 done (price, fill: every item priced); 1 an input has a problem (nothing written); 2 the
command is wrong (nothing written); 3 price or fill wrote the draft, but some items are not priced (a NOT PRICED
line each). Design: architecture/design/takeoff-bridge.md.
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
import zipfile
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree

from builders_estimate.bill import apply_mapping, check_mapping
from builders_estimate.engine import EngineError, dumps, not_priced_exit, option_name, price
from builders_estimate.schedule import check_scope, load_schedule, price_with_scope
from builders_estimate.schedule import to_request as scope_request
from builders_estimate.schema import check_estimate, check_schedule, load_json

READS = ("review.v0",)       # the builders-takeoff review schema versions this reader knows
OPTION_A = option_name("d3")
UNITS = ("m", "m2", "m3", "nr", "item", "t")   # review.v0 units; all are request.v1 units too
BASIS_WORD = {"dimensioned": "written on drawing", "scaled": "scaled from drawing", "counted": "counted",
              "assumed": "GUESS", "provisional": "provisional sum", "builder": "builder"}
WORD_BASIS = {w: b for b, w in BASIS_WORD.items()}
XLSX_COLUMNS = ("Ref", "Description", "Quantity", "Unit", "Basis", "Drawing", "Page", "How measured", "NRM 1 code",
                "Question")   # the review.xlsx section tab columns we read (it has Specification too)
_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_REVIEW = re.compile(r"^review\.v(\d+)\.json$")
CONF_ORDER = ("sure", "likely", "guess")


class TakeoffError(ValueError):
    """A take-off file cannot be read."""


def D(x) -> Decimal:
    return x if isinstance(x, Decimal) else Decimal(str(x))


# ---- reading review.vN.json (the source of truth) ---------------------------------------------------------------

def _effective(line: dict) -> dict:
    """The line after the builder's changes (step 2), with 'removed' set: the same rule as builders-takeoff's own
    effective line (quantity, unit, description replace the field; how measured and basis replace the source's)."""
    out = copy.deepcopy(line)
    out["removed"] = False
    for ch in line.get("changes", []):
        if ch["field"] in ("how_measured", "basis"):
            out["source"][ch["field"]] = ch["now"]
        else:
            out[ch["field"]] = ch["now"]
    return out


def _source_text(src: dict, drawings: dict) -> str:
    """Drawing number (rev) and page for the main drawing and any others, '; ' between; the basis word if none."""
    if "drawing" not in src:
        return BASIS_WORD.get(src.get("basis"), "")
    out = []
    for c in [src] + src.get("also", []):
        d = drawings.get(c["drawing"], {"number": c["drawing"], "revision": "-"})
        rev = f" rev {d['revision']}" if d.get("revision") not in ("", "-", None) else ""
        out.append(f"{d['number']}{rev}" + (f", p{c['page']}" if "page" in c else ""))
    return "; ".join(out)


def read_review(doc: dict, name: str = "review.json") -> dict:
    """A review.v0 dict (builders-takeoff's review file) as a take-off: job, version, documents (drawings and
    specifications, with hashes), standing lines (removed lines left out, builder changes applied) and open
    questions. The file must have passed builders-takeoff's own check; here only what we use is checked."""
    if doc.get("schema") not in READS:
        raise TakeoffError(f"{name}: schema {doc.get('schema')!r} is not one this reader knows ({', '.join(READS)})")
    try:
        h = doc["header"]
        drawings = {d["id"]: d for d in h["drawings"]}
        open_qs = [q for q in doc.get("questions", []) if not q.get("answers")]
        docs = []
        for d in h["drawings"]:
            docs.append({"name": d["file"], "kind": "drawing", "sha256": d["sha256"], "pages": d["pages"]})
        for s in h.get("specifications", []):
            docs.append({"name": s["file"], "kind": "specification", "sha256": s["sha256"], "pages": s["pages"]})
        lines = []
        for sec in doc["sections"]:
            for raw in sec["lines"]:
                ln = _effective(raw)
                if ln["removed"]:
                    continue
                src = ln["source"]
                main = drawings.get(src.get("drawing"))
                qs = [f"{q['id']}: {q['text']}" for q in open_qs if q.get("line_ref") == ln["ref"]]
                lines.append({"ref": ln["ref"], "section": sec["id"], "element": sec["title"],
                              "nrm1_code": ln.get("nrm1_code", ""), "description": ln["description"],
                              "qty": D(ln["quantity"]), "unit": ln["unit"], "basis": src["basis"],
                              "source": _source_text(src, drawings), "working": src["how_measured"],
                              "document": main["file"] if main else None, "page": src.get("page") if main else None,
                              "questions": qs})
        questions = [{"id": q["id"], "section": q["section"], "line_ref": q.get("line_ref"), "text": q["text"]}
                     for q in open_qs]
        return {"format": doc["schema"], "file": name, "job": h["job"]["id"], "title": h["job"]["title"],
                "version": doc["version"], "saved_at": doc["saved_at"], "documents": docs, "lines": lines,
                "questions": questions}
    except (KeyError, TypeError) as e:
        raise TakeoffError(f"{name}: not a review file this reader can use (missing {e})") from None


# ---- reading review.xlsx (the estimator's workbook) -------------------------------------------------------------

def read_workbook(path: str | Path) -> dict[str, list[list]]:
    """Every sheet of an .xlsx as rows of values, in tab order: text as str, numbers as Decimal, empty as None.
    Reads inline strings, shared strings and plain values; formulas are read as their cached value."""
    try:
        z = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as e:
        raise TakeoffError(f"{path}: not an xlsx file ({e})") from None
    with z:
        names = set(z.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ElementTree.fromstring(z.read("xl/sharedStrings.xml"))
            shared = ["".join(t.text or "" for t in si.iter(f"{_MAIN}t")) for si in root.iter(f"{_MAIN}si")]
        rels = ElementTree.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        target = {r.get("Id"): r.get("Target") for r in rels}
        book = ElementTree.fromstring(z.read("xl/workbook.xml"))
        out = {}
        for sh in book.iter(f"{_MAIN}sheet"):
            t = target[sh.get(_REL_ID)].lstrip("/")
            part = t if t.startswith("xl/") else f"xl/{t}"
            out[sh.get("name")] = _sheet_rows(ElementTree.fromstring(z.read(part)), shared)
        return out


def _col_index(ref: str) -> int:
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group(0):
        n = n * 26 + ord(ch) - 64
    return n - 1


def _sheet_rows(root, shared: list[str]) -> list[list]:
    rows = []
    for row in root.iter(f"{_MAIN}row"):
        r = int(row.get("r", len(rows) + 1))
        while len(rows) < r - 1:
            rows.append([])
        values: list = []
        for c in row.iter(f"{_MAIN}c"):
            i = _col_index(c.get("r")) if c.get("r") else len(values)
            kind, v = c.get("t"), c.find(f"{_MAIN}v")
            if kind == "inlineStr":
                value = "".join(t.text or "" for t in c.iter(f"{_MAIN}t"))
            elif v is None or v.text is None:
                value = None
            elif kind == "s":
                value = shared[int(v.text)]
            elif kind in ("str", "e"):
                value = v.text
            elif kind == "b":
                value = v.text == "1"
            else:
                value = Decimal(v.text)
            values += [None] * (i + 1 - len(values))
            values[i] = value
        rows.append(values)
    return rows


def _text(v) -> str:
    return "" if v is None else str(v).strip()


def read_xlsx(path: str | Path) -> dict:
    """A builders-takeoff review.xlsx as a take-off. Section tabs are the tabs whose first row holds Ref, Quantity,
    Unit and NRM 1 code; Summary gives the job and version; Questions the open questions. The workbook has no file
    hashes, so documents are empty and lines name their drawing only as text."""
    book = read_workbook(path)
    name = Path(path).name
    summary = book.get("Summary")
    if summary is None:
        raise TakeoffError(f"{name}: no Summary tab: not a builders-takeoff review.xlsx")
    facts = {_text(r[0]): r[1] for r in summary if len(r) > 1 and _text(r[0])}
    title = _text(summary[0][1]) if summary and len(summary[0]) > 1 else ""
    qrows = book.get("Questions", [])
    questions = []
    if qrows:
        head = [_text(v) for v in qrows[0]]
        for r in qrows[1:]:
            row = dict(zip(head, r))
            if _text(row.get("Question")):
                questions.append({"id": _text(row["Question"]), "section": _text(row.get("Section")),
                                  "line_ref": _text(row.get("Line ref")) or None, "text": _text(row.get("Text"))})
    lines = []
    for tab, rows in book.items():
        head = [_text(v) for v in rows[0]] if rows else []
        if not {"Ref", "Quantity", "Unit", "NRM 1 code"} <= set(head):
            continue
        missing = [c for c in XLSX_COLUMNS if c not in head]
        if missing:
            raise TakeoffError(f"{name}: tab {tab!r} has no column {', '.join(missing)}")
        element = re.sub(r"^\d+\s+", "", tab)
        for n, r in enumerate(rows[1:], start=2):
            row = dict(zip(head, r))
            ref = _text(row.get("Ref"))
            if not ref:
                continue        # a section question, a note, or "no lines measured"
            qty, unit, basis = row.get("Quantity"), _text(row.get("Unit")), _text(row.get("Basis"))
            if not isinstance(qty, Decimal):
                raise TakeoffError(f"{name}: tab {tab!r} row {n} ({ref}): quantity is not a number")
            if unit not in UNITS:
                raise TakeoffError(f"{name}: tab {tab!r} row {n} ({ref}): unit {unit!r} is not one of "
                                   f"{', '.join(UNITS)}")
            if basis not in WORD_BASIS:
                raise TakeoffError(f"{name}: tab {tab!r} row {n} ({ref}): basis {basis!r} is not known")
            drawing, page = _text(row.get("Drawing")), _text(row.get("Page"))
            source = f"{drawing}, p{page}" if drawing and page and ";" not in page else drawing or basis
            lines.append({"ref": ref, "section": element, "element": element,
                          "nrm1_code": _text(row.get("NRM 1 code")), "description": _text(row.get("Description")),
                          "qty": qty, "unit": unit, "basis": WORD_BASIS[basis], "source": source,
                          "working": _text(row.get("How measured")), "document": None, "page": None,
                          "questions": [f"{q['id']}: {q['text']}" for q in questions if q["line_ref"] == ref]})
    if not lines:
        raise TakeoffError(f"{name}: no section tab with lines")
    version = facts.get("Version")
    return {"format": "review.xlsx", "file": name, "job": _text(facts.get("Job")), "title": title,
            "version": int(version) if isinstance(version, Decimal) else _text(version),
            "saved_at": _text(facts.get("Saved")), "documents": [], "lines": lines, "questions": questions}


def read_takeoff(path: str | Path) -> dict:
    """A take-off from a review.vN.json, a review.xlsx, or a folder (its highest review.vN.json). Refs must be
    unique."""
    p = Path(path)
    if p.is_dir():
        found = sorted((int(m.group(1)), f) for f in p.iterdir() if (m := _REVIEW.match(f.name)))
        if not found:
            raise TakeoffError(f"{p}: no review.vN.json in the folder")
        p = found[-1][1]
    if p.suffix.lower() == ".xlsx":
        tk = read_xlsx(p)
    else:
        try:
            doc = load_json(p)
        except (OSError, ValueError) as e:
            raise TakeoffError(f"{p}: cannot read ({e})") from None
        tk = read_review(doc, p.name)
    refs = [ln["ref"] for ln in tk["lines"]]
    dup = sorted({r for r in refs if refs.count(r) > 1})
    if dup:
        raise TakeoffError(f"{p.name}: line refs used more than once: {', '.join(dup)}")
    return tk


# ---- take-off -> request (case A) -------------------------------------------------------------------------------

def to_request(takeoff: dict, head: dict) -> dict:
    """A request.v1 (case A) from take-off lines, not mapped yet: one item per line, ref = the take-off's own ref,
    source take-off, qty and unit as measured, the drawing and page it came from. head: id, return_by,
    vat_treatment (and form_of_contract), which the take-off does not hold. The mapping comes from a mapping.v1
    file (prompt map_takeoff.v1)."""
    req_head = {"id": head["id"], "case": "A", "return_by": head["return_by"],
                "vat_treatment": head.get("vat_treatment", "not confirmed"),
                "note": f"made from take-off {takeoff['job']} v{takeoff['version']} ({takeoff['file']}) by takeoff.py"}
    if head.get("form_of_contract"):
        req_head["form_of_contract"] = head["form_of_contract"]
    docs, seen = [], set()
    for d in takeoff["documents"]:
        if d["name"] not in seen:
            seen.add(d["name"])
            docs.append(dict(d))
    items = []
    for ln in takeoff["lines"]:
        it = {"ref": ln["ref"], "source": "take-off", "description": ln["description"], "qty": ln["qty"],
              "unit": ln["unit"]}
        if ln["document"]:
            it["document"] = ln["document"]
            if ln["page"]:
                it["page"] = ln["page"]
        items.append(it)
    return {"schema": "request.v1", "request": req_head, "documents": docs, "items": items, "mapping": [],
            "unpriced": []}


def _carry(est: dict, takeoff: dict, used: set[str] | None = None) -> dict:
    """Put the take-off's own working, open questions and guesses into the estimate: a trace line per used line
    (source and how measured), each open question (for the used lines and their sections; all when used is None),
    an assumption for each guessed line. Returns est."""
    lines = [ln for ln in takeoff["lines"] if used is None or ln["ref"] in used]
    where = f"take-off {takeoff['job']} v{takeoff['version']} ({takeoff['file']})"
    for ln in lines:
        est["trace"].append({"ref": ln["ref"], "field": "take-off",
                             "formula": f"{ln['qty']} {ln['unit']}, measured: {ln['working']}",
                             "source": f"{where}, line {ln['ref']}, {ln['source']}, basis {ln['basis']}"
                                       + (f", NRM 1 {ln['nrm1_code']}" if ln["nrm1_code"] else "")})
        if ln["basis"] == "assumed":
            est["assumptions"].append({"item": ln["ref"], "kind": "take-off",
                                       "text": f"take-off line {ln['ref']} is a guess, not a measure: "
                                               f"{ln['working']}"})
    refs, sections = {ln["ref"] for ln in lines}, {ln["section"] for ln in lines}
    for q in takeoff["questions"]:
        if q["line_ref"] in refs or (q["line_ref"] is None and (used is None or q["section"] in sections)):
            ask = {"to": "estimator", "text": f"take-off {q['id']}: {q['text']}"}
            if q["line_ref"]:
                ask = {"item": q["line_ref"], **ask}
            est["questions"].append(ask)
    return est


def price_case_a(takeoff: dict, head: dict, mapping: dict, library: dict, prelims: dict | None = None,
                 option: str = OPTION_A) -> dict:
    """Case A: request from the take-off, check the mapping (bill.py's checks), price with the engine; each
    unmapped line's question to whom the mapping says; the take-off's questions, guesses and workings carried in.
    Raises EngineError listing every problem."""
    req = to_request(takeoff, head)
    problems = check_mapping(mapping, req, library)
    if problems:
        raise EngineError("mapping: " + "; ".join(problems))
    est = price(apply_mapping(req, mapping), library, prelims, option)
    asks = {e["item"]: e for e in mapping["items"] if e["status"] == "unmapped"}
    for q in est["questions"]:
        e = asks.get(q.get("item"))
        if e is not None and q["text"].startswith("not priced:"):
            q["to"] = e["to"]
            q["text"] = f"not priced: {e['reason']}. {e['question']}"
    est["assumptions"].insert(1, {"kind": "mapping", "text": (
        f"take-off {takeoff['job']} v{takeoff['version']} (builders-takeoff, measured to NRM 1) mapped to systems by "
        f"{mapping['made_by']} (prompt {mapping['prompt']}, {mapping['made_on']}); checked by plain code; an "
        f"estimator confirms each mapping and each quantity")})
    return _carry(est, takeoff)


# ---- case C: fill "to measure" items from the take-off ----------------------------------------------------------

def _lower(a: str, b: str) -> str:
    return max(a, b, key=CONF_ORDER.index)


def fill_scope(schedule: dict, scope: dict, takeoff: dict, mapping: dict, library: dict) -> tuple[dict, dict]:
    """Case C: the request from the scope file (schedule.py), with each "to measure" item filled from the take-off
    lines mapped to its system, when that item is the only scope item using the system. Never changes a stated qty
    (a priced item): a take-off total that differs from it becomes a question. Returns (request, report): report
    filled {ref: {qty, lines, confidence}}, not_filled {ref: reason}, checks [question texts with item],
    unused [take-off refs mapped to no scope item's system]. Raises EngineError if the scope or the mapping has a
    problem."""
    problems = check_scope(scope, schedule, library)
    head = {"id": schedule["job"], "return_by": schedule["return_by"], "vat_treatment": schedule["vat_treatment"]}
    problems += check_mapping(mapping, to_request(takeoff, head), library)
    if problems:
        raise EngineError("; ".join(problems))
    req = scope_request(schedule, scope)
    lines = {ln["ref"]: ln for ln in takeoff["lines"]}
    by_system: dict[str, list[dict]] = {}
    for e in mapping["items"]:
        if e["status"] == "mapped":
            by_system.setdefault(e["system"], []).append(e)
    users: dict[str, list[dict]] = {}
    for e in scope["items"]:
        if e["status"] != "excluded" and "system" in e:
            users.setdefault(e["system"], []).append(e)
    items = {it["ref"]: it for it in req["items"]}
    report = {"filled": {}, "not_filled": {}, "checks": [], "unused": []}
    used: set[str] = set()
    for e in scope["items"]:
        if e["status"] not in ("to measure", "priced"):
            continue
        maps = by_system.get(e["system"], [])
        refs = [m["item"] for m in maps]
        total = sum((D(lines[r]["qty"]) for r in refs), Decimal(0))
        sharers = [x["ref"] for x in users[e["system"]] if x["ref"] != e["ref"]]
        if e["status"] == "priced":
            if refs and not sharers and total != D(e["qty"]):
                report["checks"].append({"item": e["ref"], "text": (
                    f"the schedule states {e['qty']} {e['unit']}; the take-off measures {total} {e['unit']} as "
                    f"{e['system']} (lines {', '.join(refs)}). The stated qty is priced; check which is right")})
            continue
        if not refs:
            report["not_filled"][e["ref"]] = f"the take-off has no line mapped to {e['system']}"
        elif sharers:
            report["not_filled"][e["ref"]] = (f"take-off lines {', '.join(refs)} ({e['system']}) cannot be split "
                                              f"between scope items {', '.join([e['ref'], *sharers])}")
        else:
            conf = e["confidence"]
            for m in maps:
                conf = _lower(conf, m["confidence"])
            items[e["ref"]]["qty"] = total
            req["unpriced"] = [u for u in req["unpriced"] if u["item"] != e["ref"]]
            req["mapping"].append({"item": e["ref"], "system": e["system"], "confidence": conf,
                                   "why": f"{e['why']} Qty from take-off lines {', '.join(refs)}."})
            report["filled"][e["ref"]] = {"qty": total, "lines": refs, "confidence": conf}
            used.update(refs)
    systems = set(users)
    report["unused"] = [m["item"] for m in mapping["items"] if m["status"] == "mapped" and m["system"] not in systems]
    report["used"] = sorted(used)
    return req, report


def price_case_c(schedule: dict, scope: dict, takeoff: dict, mapping: dict, library: dict,
                 prelims: dict | None = None) -> tuple[dict, dict]:
    """Case C with a take-off: fill the "to measure" items (fill_scope), price through schedule.py (its
    questions, exclusions and assumptions), then say for each filled item where its qty came from, ask about each
    item not filled and each stated qty the take-off disagrees with, and carry the used lines' questions and
    guesses. Returns (estimate, report)."""
    req, report = fill_scope(schedule, scope, takeoff, mapping, library)
    est = price_with_scope(schedule, scope, library, prelims, request=req)
    for ref, f in report["filled"].items():
        est["assumptions"].append({"item": ref, "kind": "take-off", "text": (
            f"qty {f['qty']} from take-off {takeoff['job']} v{takeoff['version']} lines {', '.join(f['lines'])} "
            f"(measured to NRM 1, mapped by {mapping['prompt']}); an estimator checks it covers the clause")})
    for q in est["questions"]:
        why = report["not_filled"].get(q.get("item"))
        if why and q["text"].startswith("to measure:"):
            q["text"] += f" Not filled from the take-off: {why}."
    for c in report["checks"]:
        est["questions"].append({"item": c["item"], "to": "estimator", "text": c["text"]})
    if report["unused"]:
        est["assumptions"].append({"kind": "take-off", "text": (
            f"take-off lines {', '.join(report['unused'])} are mapped to systems no scope item uses: not priced")})
    return _carry(est, takeoff, set(report["used"])), report


# ---- command line -----------------------------------------------------------------------------------------------

def _write(est: dict, a) -> dict:
    est = json.loads(dumps(est), parse_float=Decimal)
    problems = check_estimate(est)
    if problems:
        raise EngineError("estimate: " + "; ".join(problems))
    Path(a.out).write_text(dumps(est))
    if a.xlsx:
        from builders_estimate.xlsx import write_xlsx
        write_xlsx(est, a.xlsx)
    if a.quote:
        from builders_estimate.xlsx import quote_text
        Path(a.quote).write_text(quote_text(est))
    return est


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.takeoff", description=__doc__.split("\n")[0])
    ap.add_argument("command", choices=("lines", "check", "price", "fill"))
    ap.add_argument("takeoff", help="review.vN.json, review.xlsx, or a folder of review.vN.json")
    ap.add_argument("--job", help="our job ID (case A), or the job in a mock.vN.json schedule file (case C)")
    ap.add_argument("--return-by", help="case A: the tender return date, YYYY-MM-DD")
    ap.add_argument("--vat", default="not confirmed", help="case A: VAT treatment")
    ap.add_argument("--mapping", help="mapping.v1 file written by Claude (prompt map_takeoff.v1)")
    ap.add_argument("--rates", help="rates.v1 library file")
    ap.add_argument("--prelims", help="prelims.v1 file")
    ap.add_argument("--schedule", help="case C: schedule.v1 file, or a mock.vN.json file with --job")
    ap.add_argument("--scope", help="case C: scope.v1 file")
    ap.add_argument("-o", "--out", help="estimate.json to write")
    ap.add_argument("--xlsx", help="draft estimate .xlsx to write")
    ap.add_argument("--quote", help="draft quote text to write")
    a = ap.parse_args(argv)
    try:
        tk = read_takeoff(a.takeoff)
    except TakeoffError as e:
        print(f"cannot read: {e}", file=sys.stderr)
        return 1
    if a.command == "lines":
        print(dumps({k: tk[k] for k in ("format", "file", "job", "version", "lines", "questions")}), end="")
        return 0
    need = {"check": ("job", "mapping", "rates"), "price": ("job", "return_by", "mapping", "rates", "out"),
            "fill": ("schedule", "scope", "mapping", "rates", "out")}[a.command]
    missing = [f"--{n.replace('_', '-')}" for n in need if not getattr(a, n)]
    if missing:
        print(f"{a.command} needs {', '.join(missing)}", file=sys.stderr)
        return 2
    inputs = {Path(p).resolve() for p in (a.takeoff, a.mapping, a.rates, a.prelims, a.schedule, a.scope) if p}
    outputs = [Path(p).resolve() for p in (a.out, a.xlsx, a.quote) if p]
    if inputs & set(outputs) or len(set(outputs)) < len(outputs):
        print("an output path is an input file or used twice: inputs are never written", file=sys.stderr)
        return 2
    try:
        mapping, library = load_json(a.mapping), load_json(a.rates)
        prelims = load_json(a.prelims) if a.prelims else None
        if a.command == "check":
            head = {"id": a.job, "return_by": a.return_by or tk["saved_at"]}
            problems = check_mapping(mapping, to_request(tk, head), library)
            for p in problems:
                print(f"- {p}", file=sys.stderr)
            if problems:
                return 1
            n = sum(e["status"] == "mapped" for e in mapping["items"])
            print(f"{a.mapping}: ok, {n} mapped, {len(mapping['items']) - n} unmapped")
            return 0
        if a.command == "price":
            head = {"id": a.job, "return_by": a.return_by, "vat_treatment": a.vat}
            est = _write(price_case_a(tk, head, mapping, library, prelims), a)
            report = None
        else:
            schedule, _ = load_schedule(a.schedule, a.job)
            problems = check_schedule(schedule)
            if problems:
                raise EngineError("schedule: " + "; ".join(problems))
            est, report = price_case_c(schedule, load_json(a.scope), tk, mapping, library, prelims)
            est = _write(est, a)
    except (OSError, ValueError) as e:
        print(f"cannot price: {e}", file=sys.stderr)
        return 1
    t = est["totals"]
    print(f"{est['estimate']['request']}: {len(est['lines'])} lines, net £{t['net_total']:,.2f} (DRAFT) -> {a.out}")
    if report is not None:
        for ref, f in report["filled"].items():
            print(f"  + {ref} filled: {f['qty']} from take-off lines {', '.join(f['lines'])}")
        for ref, why in report["not_filled"].items():
            print(f"  - {ref} not filled: {why}")
    for q in est["questions"]:
        print(f"  ? {q.get('item', '-')} [{q['to']}] {q['text']}")
    return not_priced_exit(est)


if __name__ == "__main__":
    sys.exit(main())
