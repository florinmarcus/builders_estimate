"""Judge: score a draft estimate against a published answer key (W1.18). Plain code, no model, no readers.

Inputs are two JSON files only: an answer key (answer_key.v0, golden/key.py) and a draft (draft.v0, below).
Only key lines with fit a are scored; a draft line matching a fit b, c or d line is neutral (counted, no credit,
no penalty). Money is off by default: money_right, prelims and totals compare our prices with the firm's, and
consent for that is not confirmed (system map D3). Coverage and quantities only use the key's money as weights.

    python3 golden/judge.py KEY.json DRAFT.json          # short plain-English report
    python3 golden/judge.py KEY.json DRAFT.json --json   # the scores as JSON
    python3 golden/judge.py KEY.json DRAFT.json --money  # also money_right, prelims and totals
"""
from __future__ import annotations

import json
import re
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from key import KIND, UNITS  # noqa: E402
from key import money as dec  # noqa: E402  (judge's own `money` is the on/off flag)
from key import check as check_key  # noqa: E402
from storeys import draft_storey, key_storey  # noqa: E402

DRAFT_SCHEMA = "draft.v0"
QTY_TOL = 0.10  # a draft qty within 10% of the key qty is right
QTY_ZERO = Decimal("0.5")  # qty_close: credit falls in a straight line from 1 at QTY_TOL to 0 at 50% error
MIN_SIM = 0.3   # description word overlap (Jaccard) needed to match; a guess, to tune on real drafts
FAMILY = {"m2": "m2", "m": "m", "nr": "nr", "item": "lump", "sum": "lump", None: "lump",
          "week": "week", "hr": "hr", "%": "%"}  # item, sum and no unit all mean a lump sum
STOP = {"and", "or", "the", "to", "of", "in", "on", "with", "for", "a", "an", "as", "per", "x", "incl",
        "including", "inc", "all", "be", "by", "at", "is"}
NUM = (str, int, float, type(None))
DRAFT_LINE = {"line_id": str, "section": str, "storey": (str, type(None)), "type_code": (str, type(None)),
              "description": str, "unit": (str, type(None)), "qty": NUM, "rate": NUM, "amount": NUM, "kind": str}
ZERO = Decimal(0)
CODE_FIT = 2.0  # fit score of equal type codes: above any description score (at most 1)


def check_draft(draft: dict) -> list[str]:
    """Every problem with a draft, in plain English. Empty list = valid."""
    out = []
    if draft.get("schema") != DRAFT_SCHEMA:
        out.append(f"schema is {draft.get('schema')!r}, expected {DRAFT_SCHEMA!r}")
    if not isinstance(draft.get("job"), str):
        out.append("job field 'job' missing or wrong type")
    if not isinstance(draft.get("lines"), list):
        return out + ["job field 'lines' missing or wrong type"]
    seen = set()
    for n, ln in enumerate(draft["lines"]):
        if not isinstance(ln, dict):
            out.append(f"line {n}: not an object")
            continue
        where = f"line {n} ({ln.get('line_id', '?')})"
        for f, t in DRAFT_LINE.items():
            if f not in ln or not isinstance(ln[f], t) or isinstance(ln[f], bool):
                out.append(f"{where}: field {f!r} missing or wrong type")
        if ln.get("line_id") in seen:
            out.append(f"{where}: duplicate line_id")
        seen.add(ln.get("line_id"))
        if ln.get("kind") not in KIND:
            out.append(f"{where}: kind={ln.get('kind')!r} not in {sorted(KIND)}")
        if ln.get("unit") is not None and ln.get("unit") not in UNITS:
            out.append(f"{where}: unit {ln['unit']!r} not in {sorted(UNITS)}")
        for f in ("qty", "rate", "amount"):
            try:
                dec(ln.get(f))
            except ValueError as e:
                out.append(f"{where}: {f}: {e}")
    return out


def _norm(s) -> str | None:
    return re.sub(r"\s+", " ", s).strip().lower() if isinstance(s, str) and s.strip() else None


NUMBER_WORDS = {w: str(n) for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())}


def code(c) -> str | None:
    """A type code as compared: case, dashes, dots, spaces and leading zeros ignored (WT-01 = WT01 = wt_01 = WT-1);
    letter and number groups stay apart, so WT-01 is never WT-02 and ID.00.07 is not ID.07 (P23)."""
    if not isinstance(c, str):
        return None
    parts = [p.lstrip("0") or "0" if p.isdigit() else p for p in re.findall(r"[a-z]+|\d+", c.lower())]
    return "-".join(parts) or None


def words(text: str, numbers: bool = False) -> set[str]:
    """Description words for matching: lower case, no numbers, no small words, plural s dropped. numbers=True keeps
    the numbers (type 01 vs 05, 2 face vs 3 face): used only to break ties between lines that match equally."""
    out = set()
    for w in re.split(r"[^a-z0-9]+", text.lower()):
        w = NUMBER_WORDS.get(w, w)  # "two face" = "2 face"
        if numbers and w.isdigit():
            out.add(w.lstrip("0") or "0")
            continue
        if len(w) < 2 or w in STOP or re.fullmatch(r"[\d]+", w):
            continue
        out.add(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w)
    return out


def similarity(a: set, b: set) -> float:
    """Shared words over the shorter description (containment), so long spec text in one does not dilute it."""
    return len(a & b) / min(len(a), len(b)) if a and b else 0.0


def jaccard(a: set, b: set) -> float:
    """Shared words over all words: a tie-break only, so "Paint ceiling" prefers "Paint ceiling" over a longer line
    that merely contains both words."""
    return len(a & b) / len(a | b) if a and b else 0.0


def _fit_score(d: dict, k: dict, min_sim: float) -> float | None:
    """How well draft line d fits key line k (higher is better), or None when they cannot match."""
    if FAMILY.get(d["unit"]) != FAMILY.get(k["unit"]):
        return None
    ds, ks = draft_storey(d), key_storey(k)  # P20: the key's storey_id when it has one, else its words
    if ds and ks and ds != ks:
        return None
    dt = code(d["type_code"])
    kt = None if k.get("score") == "no_type" else code(k["type_code"])  # type split not scored: ignore it
    if dt and kt:
        return CODE_FIT if dt == kt else None
    s = similarity(words(d["description"]), words(k["description"]))
    return s if s >= min_sim else None


def _content(d: dict) -> tuple:
    """A draft line's matching order: by what it says, not where it sits in the file, so shuffling a draft never
    changes a score (the 'not yet taken' tie-break made two identical key lines swap with the draft's order)."""
    return tuple(str(d.get(f)) for f in ("description", "storey", "type_code", "unit", "section", "qty", "amount",
                                         "line_id"))


def whole_building(cands: list[tuple], best: tuple) -> list[str]:
    """P21: a draft line with no storey means the whole building (builders-takeoff ADR 0059 says the same). Given
    its best key line (which has a storey) and every key line it can match, as (rank, key line) in key order: the
    storeyed key lines that fit it as well as the best one. Type codes: the same code. No codes: the same
    description score (containment, then Jaccard and containment with numbers kept, so "2 face" never takes in
    "3 face"). Qty, section and unit spelling play no part."""
    rank = best[0]
    fit = rank[:1] if rank[0] == CODE_FIT else rank[:3]
    return [k["line_id"] for r, k in cands if key_storey(k) and r[:len(fit)] == fit]


def match(draft_lines: list[dict], key_lines: list[dict], min_sim: float = MIN_SIM) -> dict:
    """Each drawn draft line (kind not running) goes to its best key line, or to none. Many draft lines may go to
    one key line. Ties: closer description overall (Jaccard, numbers kept), then containment with numbers, exact unit, same section, nearer qty, a key line not yet
    taken, a fit a line, key order. The description comes before qty on purpose: qty is what we score, so letting
    it pick the pair would flatter qty_right (calibration found a 20% qty error moving a line to its neighbour).
    Draft lines are taken in content order (_content), never file order.
    A draft line with no storey whose best key line has a storey covers the whole group (whole_building); when
    the group has more than one key line it is listed in 'groups' (key order), 'pairs' keeps the best line.
    {'pairs': {draft_id: key_id}, 'groups': {draft_id: [key_ids]}, 'unmatched_draft': [ids],
    'unmatched_key': [ids]}"""
    keys = [k for k in key_lines if k["kind"] != "running"]
    pairs, groups, taken = {}, {}, set()
    for d in sorted((x for x in draft_lines if x["kind"] != "running"), key=_content):
        cands, dw = [], words(d["description"], numbers=True)
        for i, k in enumerate(keys):
            s = _fit_score(d, k, min_sim)
            if s is None:
                continue
            dq, kq = dec(d["qty"]), dec(k["qty"])
            near = -abs(float(dq - kq)) / max(float(kq), 1.0) if dq is not None and kq is not None else -1e9
            kw = words(k["description"], numbers=True)
            cands.append(((s, jaccard(dw, kw), similarity(dw, kw), d["unit"] == k["unit"],
                           _norm(d["section"]) == _norm(k["section"]), near, k["line_id"] not in taken,
                           k["fit"] == "a", -i), k))
        if not cands:
            continue
        best = max(cands, key=lambda c: c[0])
        pairs[d["line_id"]] = best[1]["line_id"]
        taken.add(best[1]["line_id"])
        if not draft_storey(d) and key_storey(best[1]):
            group = whole_building(cands, best)
            if len(group) > 1:
                groups[d["line_id"]] = group
                taken.update(group)
    return {"pairs": pairs, "groups": groups,
            "unmatched_draft": [d["line_id"] for d in draft_lines if d["kind"] != "running"
                                and d["line_id"] not in pairs],
            "unmatched_key": [k["line_id"] for k in keys if k["line_id"] not in taken]}


def _units(key_lines: list[dict], whole: dict | None = None) -> list[dict]:
    """Scored comparisons: one per drawn fit a key line, except no_type lines, grouped per storey and unit. Units
    that share a key line with a whole-building group (P21) become one unit: qty and money summed; no_qty if any
    part is no_qty."""
    out, groups = [], {}
    for k in key_lines:
        if k["fit"] != "a" or k["kind"] == "running":
            continue
        if k.get("score") == "no_type":
            g = (key_storey(k), k["unit"])
            if g not in groups:
                groups[g] = {"score": "no_type", "lines": []}
                out.append(groups[g])
            groups[g]["lines"].append(k)
        else:
            out.append({"score": k.get("score", "full"), "lines": [k]})
    out = _join(out, (whole or {}).values())
    for u in out:
        qs = [dec(k["qty"]) for k in u["lines"]]
        u["qty"] = None if any(q is None for q in qs) else sum(qs, ZERO)
        u["money"] = sum((dec(k["amount"]) or ZERO for k in u["lines"] if k["position"] == "in_total"), ZERO)
    return out


def _join(units: list[dict], groups) -> list[dict]:
    """Units joined so that each whole-building group lies in one unit (first unit's place, lines in unit order)."""
    for group in groups:
        ids = set(group)
        hit = [u for u in units if any(k["line_id"] in ids for k in u["lines"])]
        if len(hit) < 2:
            continue
        joined = {"score": "no_qty" if any(u["score"] == "no_qty" for u in hit) else "full",
                  "lines": [k for u in hit for k in u["lines"]]}
        units = [joined if u is hit[0] else u for u in units if not any(u is h for h in hit[1:])]
    return units


def _ratio(a, b) -> float | None:
    return float(a) / float(b) if b else None  # not rounded: calibration checks scores exactly (report rounds)


def close_credit(draft_qty: Decimal | None, key_qty: Decimal, qty_tol: float = QTY_TOL) -> float:
    """qty_close credit for one unit: 1 when the error is within qty_tol, falling in a straight line to 0 at 50%
    error, 0 beyond (a draft qty of 0 or double the key's is 0). No draft qty: 0."""
    if draft_qty is None or not key_qty:
        return 0.0
    tol = Decimal(str(qty_tol))
    if abs(draft_qty - key_qty) <= tol * abs(key_qty):  # the same test as qty_right
        return 1.0
    err = abs(draft_qty - key_qty) / abs(key_qty)
    if err >= QTY_ZERO or tol >= QTY_ZERO:
        return 0.0
    return float((QTY_ZERO - err) / (QTY_ZERO - tol))


def _part(right, total) -> dict:
    return {"score": _ratio(right, total), "right": _num(right), "total": _num(total)}


def _num(v):
    # float first: round(Decimal, 2) overflows the Decimal context on very large numbers (1e30) and crashed the judge
    return int(v) if isinstance(v, int) else round(float(v), 2)


def judge(key: dict, draft: dict, qty_tol: float = QTY_TOL, min_sim: float = MIN_SIM, money: bool = False) -> dict:
    """Scores (each 0-1, None when there is nothing to score) with the counts behind them. money=True adds
    money_right, prelims and totals (off by default: consent to score our prices not confirmed, system map D3)."""
    problems = check_key(key) + check_draft(draft)
    if problems:
        raise ValueError("inputs not valid: " + "; ".join(problems[:5]))
    m = match(draft["lines"], key["lines"], min_sim)
    by_key: dict[str, list[dict]] = {}
    for d in draft["lines"]:
        for kid in m["groups"].get(d["line_id"], [m["pairs"].get(d["line_id"])]):
            if kid:
                by_key.setdefault(kid, []).append(d)
    fit_of = {k["line_id"]: k["fit"] for k in key["lines"]}
    units = _units(key["lines"], m["groups"])

    cov_m = cov_mt = ZERO
    cov_n = cov_nt = 0
    q_m = q_mt = ZERO
    q_n = q_nt = 0
    c_m, c_n = 0.0, 0.0  # qty_close credit, money-weighted and by count
    skipped_no_qty = skipped_no_key_qty = 0
    diff = base = ZERO
    missed = []
    for u in units:
        ds = list({d["line_id"]: d for k in u["lines"] for d in by_key.get(k["line_id"], [])}.values())
        cov_mt += u["money"]
        cov_nt += len(u["lines"])
        if not ds:
            missed += [k["line_id"] for k in u["lines"]]
            continue
        cov_m += u["money"]
        cov_n += len(u["lines"])
        if u["money"] > 0:
            diff += abs(sum((dec(d["amount"]) or ZERO for d in ds), ZERO) - u["money"])
            base += u["money"]
        if u["score"] == "no_qty":
            skipped_no_qty += 1
            continue
        if not u["qty"]:
            skipped_no_key_qty += 1
            continue
        dqs = [dec(d["qty"]) for d in ds]
        dq = sum(dqs, ZERO) if all(q is not None for q in dqs) else None
        ok = dq is not None and abs(dq - u["qty"]) <= Decimal(str(qty_tol)) * abs(u["qty"])
        credit = close_credit(dq, u["qty"], qty_tol)
        q_mt += u["money"]
        q_nt += 1
        c_m += credit * float(u["money"])
        c_n += credit
        if ok:
            q_m += u["money"]
            q_n += 1

    neutral = {"b": 0, "c": 0, "d": 0}
    for did, kid in m["pairs"].items():  # neutral: the line covers no fit a key line; counted by its best line
        if fit_of[kid] in neutral and "a" not in {fit_of[g] for g in m["groups"].get(did, [])}:
            neutral[fit_of[kid]] += 1
    drawn = [d for d in draft["lines"] if d["kind"] != "running"]
    drawn_money = sum((dec(d["amount"]) or ZERO for d in drawn), ZERO)
    extra_money = sum((dec(d["amount"]) or ZERO for d in drawn if d["line_id"] in m["unmatched_draft"]), ZERO)
    key_run = sum((dec(k["amount"]) or ZERO for k in key["lines"]
                   if k["kind"] == "running" and k["fit"] == "a" and k["position"] == "in_total"), ZERO)
    draft_run = sum((dec(d["amount"]) or ZERO for d in draft["lines"] if d["kind"] == "running"), ZERO)
    draft_total = sum((dec(d["amount"]) or ZERO for d in draft["lines"]), ZERO)
    key_total = dec(key["totals"]["total"])
    err = diff / base if base else None
    out = {
        "schema": "judge.v0", "job": key["job"], "key_version": key["version"], "draft_job": draft["job"],
        "params": {"qty_tol": qty_tol, "min_sim": min_sim, "money": money},
        "coverage": {"money": _part(cov_m, cov_mt), "count": _part(cov_n, cov_nt)},
        "qty_right": {"money": _part(q_m, q_mt), "count": _part(q_n, q_nt),
                      "skipped_no_qty": skipped_no_qty, "skipped_no_key_qty": skipped_no_key_qty},
        "qty_close": {"money": {"score": c_m / float(q_mt) if q_mt else None, "right": round(c_m, 2),
                                "total": _num(q_mt)},
                      "count": {"score": c_n / q_nt if q_nt else None, "right": round(c_n, 4), "total": q_nt}},
        "neutral": neutral,
        "extras": {"count": len(m["unmatched_draft"]), "money": _num(extra_money),
                   "share": _ratio(extra_money, drawn_money)},
        "unmatched": {"scored_key": missed, "key_all": len(m["unmatched_key"]), "draft": m["unmatched_draft"]},
        "pairs": m["pairs"], "groups": m["groups"],
    }
    if money:
        out["money_right"] = {"score": None if err is None else max(0.0, 1 - float(err)),
                              "error": None if err is None else float(err),
                              "abs_diff": _num(diff), "key_money": _num(base)}
        out["totals"] = {"key_total": _num(key_total), "draft_total": _num(draft_total),
                         "ratio": _ratio(draft_total, key_total)}
        out["prelims"] = {"score": None if not key_run else max(0.0, 1 - float(abs(draft_run - key_run) / key_run)),
                          "key": _num(key_run), "draft": _num(draft_run)}
    return out


def _pct(v) -> str:
    return "n/a" if v is None else f"{v:.0%}"


def report(s: dict) -> str:
    """A short plain-English report of judge() output."""
    c, q, qc, e = s["coverage"], s["qty_right"], s["qty_close"], s["extras"]
    lines = [
        f"Job {s['job']} (key v{s['key_version']}). Scored: fit a lines only.",
        f"Coverage: {_pct(c['money']['score'])} of key money, {c['count']['right']} of {c['count']['total']} lines.",
        f"Qty right (within {s['params']['qty_tol']:.0%}): {_pct(q['money']['score'])} by money, "
        f"{q['count']['right']} of {q['count']['total']} checks. Skipped: {q['skipped_no_qty']} no_qty, "
        f"{q['skipped_no_key_qty']} with no key qty.",
        f"Qty close (graded, 0 at 50% off): {_pct(qc['money']['score'])} by money, "
        f"{_pct(qc['count']['score'])} by count.",
    ]
    if s["params"].get("money"):
        mr, p, t = s["money_right"], s["prelims"], s["totals"]
        lines += [
            f"Money right: {_pct(mr['score'])} (off by {mr['abs_diff']:,.2f} on {mr['key_money']:,.2f}).",
            f"Prelims: {_pct(p['score'])} (draft {p['draft']:,.2f}, key {p['key']:,.2f}).",
            f"Totals: draft {t['draft_total']:,.2f}, key {t['key_total']:,.2f}.",
        ]
    else:
        lines.append("Money and prelims: off (consent to score prices not confirmed; --money turns them on).")
    lines += [
        f"Neutral matches (fit b/c/d): {s['neutral']['b']}/{s['neutral']['c']}/{s['neutral']['d']}.",
        f"Extras (match nothing, not scored): {e['count']} lines, {_pct(e['share'])} of drawn draft money.",
    ]
    if s["unmatched"]["scored_key"]:
        lines.append("Missed key lines: " + ", ".join(s["unmatched"]["scored_key"][:10])
                     + (" ..." if len(s["unmatched"]["scored_key"]) > 10 else ""))
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if a not in ("--json", "--money")]
    if len(args) != 2:
        print(__doc__)
        return 2
    key, draft = (json.loads(Path(a).read_text()) for a in args)
    try:
        s = judge(key, draft, money="--money" in argv)
    except ValueError as e:
        print(e)
        return 1
    print(json.dumps(s, indent=1) if "--json" in argv else report(s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
