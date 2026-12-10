"""Direction 3, case C: check Claude's scope.json against the schedule of works, turn it into a request, price what
has a qty, list what is to measure and what is excluded (W2.13). Plain code, standard library only, no model, no
network.

Claude (on the firm's plan, rule 6) follows prompts/read_schedule.v1.md to read a main contractor's schedule of
works, scope email or tender letter (a schedule.v1: numbered clauses of prose) and write scope.json: one entry per
thing to price, with the qty the schedule states (and the exact words that state it), or "to measure", "unmapped",
"excluded" or "provisional"; plus notes (exclusions and assumptions to carry into the quote). This module checks
that file against the schedule and the library, makes a request.json from it, prices with engine.price and puts
every question, exclusion and assumption into the draft estimate. It never edits an input and never sends (rule 5).

  python3 -m builders_estimate.schedule SCHEDULE.json --scope S.json --rates R.json [--check]
      [--prelims P.json] [-o EST.json] [--xlsx DRAFT.xlsx] [--quote QUOTE.txt] [--job J-008]

SCHEDULE.json is a schedule.v1 file, or a mock.vN.json file with --job (then the score against the job's sent
estimate is printed, percentages only). --check: check the scope file and stop.

Exit codes (ADR 0020): 0 written, every item priced; 1 an input has a problem (nothing written); 2 the command is
wrong (nothing written); 3 written, but some items are not priced (to measure, unmapped, provisional, or mapped but
not priceable; a NOT PRICED line each; excluded items are not counted). Design: architecture/design/schedule.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

from builders_estimate.engine import EngineError, dumps, not_priced_exit, option_name, price
from builders_estimate.schema import _duplicates, check_estimate, check_schedule, check_shape, load_json, load_schema

OPTION = option_name("d3")
NOT_PRICED = ("to measure", "unmapped", "provisional")
NEEDS = {
    "priced": ("system", "confidence", "why", "qty", "qty_text"),
    "to measure": ("system", "confidence", "why", "reason", "question", "to"),
    "unmapped": ("reason", "question", "to"),
    "excluded": ("reason",),
    "provisional": ("reason", "question", "to"),
}
BANNED = {
    "priced": ("reason", "question", "to"),
    "to measure": ("qty", "qty_text"),
    "unmapped": ("system", "confidence", "qty", "qty_text"),
    "excluded": ("system", "confidence", "qty", "qty_text"),
    "provisional": ("system", "confidence", "qty", "qty_text"),
}

# ---- reading a qty in a clause: digits or plain number words, then an optional unit ------------------------------

ONES = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
    "seventeen eighteen nineteen".split())}
TENS = {w: 10 * (i + 2) for i, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split())}
SCALES = {"hundred": 100, "thousand": 1000}
UNITS = [  # longest first; matched on the words right after the number
    (r"(square\s+met(re|er)s?|sq\.?\s*m|sqm|m2|m²)", "m2"),
    (r"(cubic\s+met(re|er)s?|m3|m³)", "m3"),
    (r"(linear\s+met(re|er)s?|lin\.?\s*m|met(re|er)s?\s+run|m\s+run|met(re|er)s?|lm|m)", "m"),
    (r"(nr|no\.?|number)", "nr"),
    (r"(items?)", "item"),
    (r"(hours?|hrs?)", "hour"),
    (r"(weeks?)", "week"),
]
# a number right after one of these words names a place or a document, not a qty (Level 2, Room 4, Rev 3)
LABELS = set("level levels floor storey room rooms clause clauses phase stage block plot zone grid unit section page "
             "drawing drawings dwg rev revision no number ref type".split())


def norm(text: str) -> str:
    """Lower case, one space between words, plain hyphens and quotes: the form two texts are compared in."""
    text = text.lower().replace("–", "-").replace("—", "-").replace("’", "'").replace(" ", " ")
    return re.sub(r"\s+", " ", text).strip()


def _words_number(words: list[str]) -> tuple[int | None, int]:
    """A number written in words at the start of words (e.g. one hundred and twelve). Returns (value, words used)."""
    total, part, used, seen = 0, 0, 0, False
    for i, w in enumerate(words):
        if w in ONES:
            part += ONES[w]
        elif w in TENS:
            part += TENS[w]
        elif w in SCALES and seen:
            if SCALES[w] == 100:
                part *= 100
            else:
                total, part = total + part * SCALES[w], 0
        elif w == "and" and seen and i + 1 < len(words) and (words[i + 1] in ONES or words[i + 1] in TENS):
            continue
        else:
            break
        seen, used = True, i + 1
    return (total + part, used) if seen else (None, 0)


def tokens(text: str) -> list[str]:
    """The words and numbers of text, in the form read_qty and the qty check compare: a number keeps its decimal
    point and its thousands commas (1,250 and 12,500.5 are one token; a comma not followed by three digits is
    punctuation: "12, all" is 12, W2.19); a clause number stays one token (1.5.2, not 1.5); a letter code joined to a
    number by a hyphen stays one word (A-10, not 10); other hyphens split words; x and × are words; a full stop ending
    a word is dropped."""
    return [w for w, _ in _spaced(text)]


def _spaced(text: str) -> list[tuple[str, bool]]:
    """tokens(text), each with whether only one space parts it from a number before it ("1 250": a thousands
    group?)."""
    t = re.sub(r"\b([a-z][a-z0-9]*)-(?=[0-9])", r"\1~", norm(text).replace("×", " x "))
    t = t.replace("-", " ")
    out, end = [], None
    for m in re.finditer(r"[0-9]{1,3}(?:,[0-9]{3})+(?![0-9])(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)*"
                         r"|[a-z²³.][a-z0-9²³.~]*", t):
        w = m.group(0).rstrip(".")
        if w:
            out.append((w, bool(out) and out[-1][0][0].isdigit() and t[end:m.start()] == " "))
            end = m.end()
    return out


def _number_at(toks: list[str], i: int) -> tuple[Decimal | None, int]:
    """The number starting at toks[i] (digits or plain words) and how many tokens it uses. (None, 0) if none."""
    tok = toks[i]
    if tok[0].isdigit():
        try:
            return Decimal(tok.replace(",", "")), 1
        except InvalidOperation:
            return None, 0
    n, used = _words_number(toks[i:])
    return (Decimal(n), used) if n is not None else (None, 0)


def _unit_at(toks: list[str], i: int) -> str | None:
    """The unit named by the words at toks[i:], if any."""
    rest = " ".join(toks[i:i + 3])
    for pattern, unit in UNITS:
        if re.match(pattern + r"(\s|$)", rest):
            return unit
    return None


def read_qty(text: str) -> tuple[Decimal | None, str | None]:
    """The first number in text (digits like 1,250 or 42.5, or plain words like forty-two) and the unit right after
    it, if one is named. (None, None) when there is no number."""
    toks = tokens(text)
    for i in range(len(toks)):
        value, used = _number_at(toks, i)
        if value is not None:
            return value, _unit_at(toks, i + used)
    return None, None


# ---- checks -----------------------------------------------------------------------------------------------------

def clause_of(ref: str) -> str:
    """The clause a scope ref belongs to: 3.2/a -> 3.2."""
    return ref.split("/")[0]


def check_scope(scope: dict, schedule: dict, library: dict) -> list[str]:
    """All checks for one scope.json against its schedule and library. Empty list = fine."""
    out = check_shape(scope, load_schema("scope.v1"))
    if out:
        return out
    if scope["job"] != schedule["job"]:
        out.append(f"scope is for {scope['job']}, schedule is {schedule['job']}")
    lib = scope["library"]
    if (lib["name"], lib["version"]) != (library.get("name"), library.get("version")):
        out.append(f"scope read library {lib['name']} v{lib['version']}, pricing uses "
                   f"{library.get('name')} v{library.get('version')}")
    clauses = {c["ref"]: c["text"] for c in schedule["clauses"]}
    systems = {s["code"]: s for s in library.get("systems", [])}
    refs = [e["ref"] for e in scope["items"]]
    out += [f"items: {r} has more than one entry" for r in _duplicates(refs)]
    cited = {e["clause"] for e in scope["items"]} | {n["clause"] for n in scope["notes"]}
    out += [f"clause {c}: has no item and no note (price it, or say why not)" for c in clauses if c not in cited]
    for n in scope["notes"]:
        if n["clause"] not in clauses:
            out.append(f"note: clause {n['clause']} is not in the schedule")
    for e in scope["items"]:
        ref, st, text = e["ref"], e["status"], clauses.get(e["clause"])
        if text is None:
            out.append(f"{ref}: clause {e['clause']} is not in the schedule")
        if clause_of(ref) != e["clause"]:
            out.append(f"{ref}: ref should be the clause ref {e['clause']} (or {e['clause']}/a, /b...)")
        out += [f"{ref}: {st}, so it needs {k!r}" for k in NEEDS[st] if k not in e]
        out += [f"{ref}: {st}, so it should have no {k!r}" for k in BANNED[st] if k in e]
        if st == "excluded" and ("question" in e) != ("to" in e):
            out.append(f"{ref}: excluded: give both 'question' and 'to', or neither")
        if "confidence" in e and "system" not in e:
            out.append(f"{ref}: confidence without a system")
        sysm = systems.get(e.get("system"))
        if "system" in e and sysm is None:
            out.append(f"{ref}: system {e['system']} is not in the library")
        elif sysm is not None and sysm["unit"] != e["unit"]:
            out.append(f"{ref}: item is per {e['unit']}, system {sysm['code']} is per {sysm['unit']} "
                       f"(no unit conversion: mark it to measure in {sysm['unit']}, or unmapped)")
        out += [f"{ref}: considered system {c} is not in the library" for c in e.get("considered", [])
                if c not in systems]
        if st == "priced" and "qty" in e and "qty_text" in e and text is not None:
            out += _check_qty(ref, e, text)
    return out


def _find(needle: list[str], hay: list[str]) -> list[int]:
    """Every place needle starts in hay, as whole tokens."""
    n = len(needle)
    return [i for i in range(len(hay) - n + 1) if hay[i:i + n] == needle]


def _number_word(tok: str) -> bool:
    return tok in ONES or tok in TENS or tok in SCALES


def _check_qty(ref: str, e: dict, clause_text: str) -> list[str]:
    """A priced qty must be stated in its clause: qty_text is in the clause as whole words, word for word; the
    number it holds is a whole number of the clause (not part of a bigger one: "12" in "120", "twenty" in "one
    hundred and twenty", "250" in "1 250") and reads as qty; it is not one side of a product or a size ("2 x 30 m2",
    "30 x 600"); the unit the clause names right after that number (whether or not qty_text copies it) is the item's
    unit; a number with no unit after it does not follow a label word (LABELS: Level 2, Room 4). When qty_text is in
    the clause more than once, one place passing every rule is enough ("3" in "Room 3: supply 3 chairs", W2.19)."""
    want, spaced = tokens(e["qty_text"]), _spaced(clause_text)
    clause = [w for w, _ in spaced]
    starts = _find(want, clause) if want else []
    if not starts:
        return [f"{ref}: qty_text {e['qty_text']!r} is not in clause {e['clause']} word for word"]
    k = next((i for i in range(len(want)) if _number_at(want, i)[0] is not None), None)
    if k is None:
        return [f"{ref}: qty_text {e['qty_text']!r} holds no number"]
    first = None
    for st in starts:
        out = _qty_at(ref, e, clause, st + k, spaced[st + k][1])
        if not out:
            return []
        first = first if first is not None else out
    return first


def _qty_at(ref: str, e: dict, clause: list[str], p: int, one_space: bool = False) -> list[str]:
    """The qty rules (_check_qty) for the number at clause[p]; one_space: only a space parts it from the number
    before it."""
    out = []
    before = clause[p - 1] if p > 0 else ""
    if _number_word(clause[p]) and (_number_word(before) or (before == "and" and p > 1
                                                             and _number_word(clause[p - 2]))):
        out.append(f"{ref}: qty_text {e['qty_text']!r} is part of a bigger number in clause {e['clause']}")
    if one_space and re.fullmatch(r"[0-9]{3}", clause[p]) and re.fullmatch(r"[0-9]{1,3}", before):
        out.append(f"{ref}: qty_text {e['qty_text']!r} may be part of a bigger number ({before} {clause[p]}) in "
                   f"clause {e['clause']}")
    value, used = _number_at(clause, p)
    after = clause[p + used] if p + used < len(clause) else ""
    if before == "x" or after == "x":
        out.append(f"{ref}: qty_text {e['qty_text']!r} is one side of a product or a size (x) in clause "
                   f"{e['clause']}: mark it to measure, or give the total and say how in why")
    unit = _unit_at(clause, p + used)
    if before in LABELS and unit is None:
        out.append(f"{ref}: qty_text {e['qty_text']!r}: {before} {clause[p]} names a place or a document, not a qty")
    if value != Decimal(str(e["qty"])):
        out.append(f"{ref}: qty_text {e['qty_text']!r} reads as {value}, qty is {e['qty']}")
    if e["qty"] == 0:
        out.append(f"{ref}: qty is 0")
    if unit is not None and unit != e["unit"]:
        out.append(f"{ref}: qty_text {e['qty_text']!r} is in {unit}, the item is per {e['unit']} "
                   f"(no unit conversion: mark it to measure)")
    return out


# ---- scope -> request -> estimate -------------------------------------------------------------------------------

def to_request(schedule: dict, scope: dict) -> dict:
    """A request.v1 (case C) from a checked scope file: every item except the excluded ones; priced items mapped,
    the rest unpriced with their reason. The schedule and scope are not changed."""
    head = {"id": schedule["job"], "case": "C", "return_by": schedule["return_by"],
            "vat_treatment": schedule["vat_treatment"],
            "note": f"made from scope file ({scope['prompt']}, {scope['made_on']}) by schedule.py"}
    if "form_of_contract" in schedule:
        head["form_of_contract"] = schedule["form_of_contract"]
    sched_docs = [d["name"] for d in schedule["documents"] if d["kind"] in ("schedule", "scope", "invitation")]
    items, mapping, unpriced = [], [], []
    for e in scope["items"]:
        if e["status"] == "excluded":
            continue
        it = {"ref": e["ref"], "source": "schedule", "description": e["text"],
              "qty": e["qty"] if e["status"] == "priced" else None, "unit": e["unit"]}
        if sched_docs:
            it["document"] = sched_docs[0]
        items.append(it)
        if e["status"] == "priced":
            mapping.append({"item": e["ref"], "system": e["system"], "confidence": e["confidence"], "why": e["why"]})
        else:
            unpriced.append({"item": e["ref"], "reason": f"{e['status']}: {e['reason']}"})
    return {"schema": "request.v1", "request": head, "documents": [dict(d) for d in schedule["documents"]],
            "items": items, "mapping": mapping, "unpriced": unpriced}


def price_with_scope(schedule: dict, scope: dict, library: dict, prelims: dict | None = None,
                     option: str = OPTION, request: dict | None = None) -> dict:
    """Check the scope file, make the request, price with the engine, then put each item's own question (to whom
    the scope says), the exclusions and the assumptions into the estimate. request: one made from this scope and
    filled further (takeoff.py fills "to measure" items from a take-off); else to_request's. Raises EngineError
    listing every problem."""
    problems = check_scope(scope, schedule, library)
    if problems:
        raise EngineError("scope: " + "; ".join(problems))
    est = price(request if request is not None else to_request(schedule, scope), library, prelims, option)
    asks = {e["ref"]: e for e in scope["items"] if e["status"] in NOT_PRICED}
    for q in est["questions"]:
        e = asks.get(q.get("item"))
        if e is not None and q["text"].startswith("not priced:"):
            q["to"] = e["to"]
            q["text"] = f"{e['status']}: {e['reason'].rstrip('.')}. {e['question']}"
            if e["status"] == "to measure":
                q["text"] += (f" Measure it by take-off from the drawings (a builders-takeoff draft can fill it: "
                              f"takeoff.py fill), then price it as {e['system']} per {e['unit']}.")
    for e in scope["items"]:
        if e["status"] == "excluded":
            est["assumptions"].append({"item": e["ref"], "kind": "exclusion", "text": f"{e['text']}: {e['reason']}"})
            if "question" in e:
                est["questions"].append({"item": e["ref"], "to": e["to"], "text": f"excluded: {e['question']}"})
    for n in scope["notes"]:
        if n["kind"] != "info":
            est["assumptions"].append({"item": n["clause"], "kind": n["kind"], "text": n["text"]})
    est["assumptions"].insert(1, {"kind": "scope", "text": (
        f"schedule of works read into items by {scope['made_by']} (prompt {scope['prompt']}, {scope['made_on']}); "
        f"checked by plain code; an estimator confirms each item, qty and exclusion")})
    return est


def summary(scope: dict) -> dict[str, list[str]]:
    """Scope refs by status, in schedule order: what is priced, what waits to be measured, what is excluded."""
    out: dict[str, list[str]] = {}
    for e in scope["items"]:
        out.setdefault(e["status"], []).append(e["ref"])
    return out


def compare_to_key(scope: dict, key: list[dict]) -> dict:
    """A scope.v1 against the setter's answer key for one job (W2.13). Each key entry: item (ref), expect (a
    status), system (expected for priced and to measure), qty (expected for priced), also_ok (other answers taken
    as right: {status, system}), trap (why the item is hard, or null). An answer is right when its status, its
    system (priced, to measure) and its qty (priced) are as the key says. Counts right, wrong, missing (a key item
    with no entry) and extra (an entry not in the key); per trap item whether it was caught."""
    got = {e["ref"]: e for e in scope["items"]}
    out = {"right": 0, "wrong": 0, "missing": 0, "extra": 0, "misses": [], "traps": {}}

    def fits(e: dict, ans: dict) -> bool:
        if e["status"] != ans["status"]:
            return False
        if ans["status"] in ("priced", "to measure") and e.get("system") != ans.get("system"):
            return False
        return ans["status"] != "priced" or Decimal(str(e.get("qty"))) == Decimal(str(ans.get("qty")))

    for k in key:
        e = got.get(k["item"])
        main = {"status": k["expect"], "system": k.get("system"), "qty": k.get("qty")}
        ok = e is not None and any(fits(e, a) for a in [main, *k.get("also_ok", [])])
        kind = "missing" if e is None else "right" if ok else "wrong"
        out[kind] += 1
        if not ok:
            out["misses"].append({"item": k["item"], "expect": k["expect"], "system": k.get("system"),
                                  "got": None if e is None else {f: e.get(f) for f in ("status", "system", "qty")}})
        if k.get("trap"):
            out["traps"][k["item"]] = ok
    keyed = {k["item"] for k in key}
    extra = [e["ref"] for e in scope["items"] if e["ref"] not in keyed]
    out["extra"] = len(extra)
    out["extras"] = extra
    return out


# ---- command line -----------------------------------------------------------------------------------------------

def load_schedule(path: str | Path, job: str | None = None) -> tuple[dict, dict | None]:
    """(schedule, mock job or None) from a schedule.v1 file, or a mock.vN.json file with --job."""
    doc = load_json(path)
    if str(doc.get("schema", "")).startswith("mock.v"):
        found = next((j for j in doc.get("jobs", []) if j.get("id") == job), None)
        if found is None or "schedule" not in found:
            raise ValueError(f"{path}: no case C job {job!r} with a schedule")
        return found["schedule"], found
    return doc, None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.schedule", description=__doc__.split("\n")[0])
    ap.add_argument("schedule", help="schedule.v1 file, or a mock.vN.json file with --job")
    ap.add_argument("--scope", required=True, help="scope.v1 file written by Claude")
    ap.add_argument("--rates", required=True, help="rates.v1 library file")
    ap.add_argument("--prelims", help="prelims.v1 file")
    ap.add_argument("--job", help="job id when SCHEDULE is a mock.vN.json file")
    ap.add_argument("--check", action="store_true", help="check the scope file only; write nothing")
    ap.add_argument("-o", "--out", help="estimate.json to write")
    ap.add_argument("--xlsx", help="draft estimate .xlsx to write")
    ap.add_argument("--quote", help="draft quote text to write")
    a = ap.parse_args(argv)
    try:
        schedule, job = load_schedule(a.schedule, a.job)
        scope, library = load_json(a.scope), load_json(a.rates)
        prelims = load_json(a.prelims) if a.prelims else None
    except (OSError, ValueError) as e:
        print(f"cannot read: {e}", file=sys.stderr)
        return 1
    problems = [f"schedule: {p}" for p in check_schedule(schedule)] or check_scope(scope, schedule, library)
    if problems:
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    counts = ", ".join(f"{len(v)} {k}" for k, v in summary(scope).items())
    if a.check:
        print(f"{a.scope}: ok, {counts}")
        return 0
    if not a.out:
        print("give -o (or --check)", file=sys.stderr)
        return 2
    inputs = {Path(p).resolve() for p in (a.schedule, a.scope, a.rates, a.prelims) if p}
    outputs = [Path(p).resolve() for p in (a.out, a.xlsx, a.quote) if p]
    if inputs & set(outputs) or len(set(outputs)) < len(outputs):
        print("an output path is an input file or used twice: inputs are never written", file=sys.stderr)
        return 2
    try:
        est = json.loads(dumps(price_with_scope(schedule, scope, library, prelims)), parse_float=Decimal)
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
    except (OSError, ValueError) as e:
        print(f"cannot price: {e}", file=sys.stderr)
        return 1
    t = est["totals"]
    print(f"{est['estimate']['request']}: {counts}; {len(est['lines'])} lines, net £{t['net_total']:,.2f} (DRAFT) "
          f"-> {a.out}")
    for q in est["questions"]:
        print(f"  ? {q.get('item', '-')} [{q['to']}] {q['text']}")
    for x in est["assumptions"]:
        if x.get("kind") == "exclusion":
            print(f"  x {x.get('item', '-')} {x['text']}")
    if job is not None:
        from builders_estimate.score import score
        from builders_estimate.sheet import Row, markdown
        print(markdown([Row(score(est, job["sent"], job.get("matches") or None), "mock")]), end="")
    return not_priced_exit(est)


if __name__ == "__main__":
    sys.exit(main())
