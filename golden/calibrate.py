"""Judge the judge (W1.18 step 3b): damage a perfect draft by a known amount and check the scores move exactly so.

A perfect draft is made from an answer key's own fit a lines. A recipe damages it (drops lines, changes quantities,
storeys, type codes or units, adds extras or neutral lines) and records which key line each draft line should still
hit. The expected scores are worked out from that record by plain sums here, apart from the judge's matcher. A case
passes when the judge's scores equal the expected ones (to 1e-9) and, where the case has a target level, the
expected score is within 5 points of it. The judge is plain code and the seeds are fixed, so these are exact checks;
only the drafts our tool makes are not deterministic.

    python3 golden/calibrate.py KEY.json [--out FILE] [--seed N]   # the whole ladder; exit 1 if a case fails
"""
from __future__ import annotations

import copy
import random
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import judge as J  # noqa: E402
from key import money as dec  # noqa: E402
from storeys import draft_storey, key_storey  # noqa: E402

EXACT = 1e-9      # judge score vs expected score
NEAR = 0.05       # expected score vs the case's target level
WRONG = Decimal("1.5")  # a "wrong" qty: 50% over, so qty_right and qty_close both give 0
CAL_STOREY = "Calibration storey (in no key)"
CAL_TYPE = "ZZ-CAL"
SCORES = ("coverage.money", "coverage.count", "qty_right.money", "qty_right.count", "qty_close.money",
          "qty_close.count", "extras", "neutral.b", "neutral.c", "neutral.d")
DRAFT_FIELDS = ("section", "storey", "type_code", "description", "unit", "qty", "rate", "amount", "kind")

# (case name, recipe, level, targets). Targets are money-weighted scores the case should land on (within NEAR).
ALL = {"coverage.money": 1.0, "qty_right.money": 1.0, "qty_close.money": 1.0}
LADDER = [("perfect", "none", None, ALL)]
LADDER += [(f"drop lines: coverage {lv:.0%}", "drop", lv, {"coverage.money": lv}) for lv in (1, .75, .5, .25, 0)]
LADDER += [(f"qty wrong (+50%) on a share: {lv:.0%} right", "qty_share", lv,
            {"coverage.money": 1.0, "qty_right.money": lv, "qty_close.money": lv}) for lv in (1, .75, .5, .25, 0)]
LADDER += [(f"qty off {name} on all lines", "qty_off", f,
            {"coverage.money": 1.0, "qty_right.money": r, "qty_close.money": c})
           for name, f, r, c in (("+5%", "1.05", 1, 1), ("+20%", "1.2", 0, .75), ("+30%", "1.3", 0, .5),
                                 ("-30%", "0.7", 0, .5), ("+50%", "1.5", 0, 0), ("+100%", "2", 0, 0),
                                 ("to qty 0", "0", 0, 0))]
LADDER += [(f"wrong storey on {lv:.0%} of the lines it can hit", "storey", lv, {}) for lv in (.5, 1)]
LADDER += [(f"wrong type code on {lv:.0%} of the lines it can hit", "type", lv, {}) for lv in (.5, 1)]
LADDER += [(f"unit m2 -> m on {lv:.0%} of the lines it can hit", "unit", lv, {}) for lv in (.5, 1)]
LADDER += [("5 extras added", "extras", 5, ALL),
           ("c/d key lines added (neutral)", "neutral", None, ALL),
           ("every quantity wrong", "all_qty_wrong", None,
            {"coverage.money": 1.0, "qty_right.money": 0, "qty_close.money": 0})]
# W1.18 step 3c: changes a real draft makes that must not move a score (our drafts do not copy the firm's layout)
LADDER += [("draft lines shuffled", "shuffle", None, ALL),
           ("every line split in two (half qty each)", "split", 2, ALL),
           ("every line split in ten", "split", 10, ALL),
           ("words reordered, upper case", "reword", None, ALL),
           ("storey left out where only its own key line fits", "no_storey", None, ALL),
           ("storeys merged into one whole-building line per type", "merge_storeys", None, ALL)]


def units(key: dict) -> list[dict]:
    """The scored units, as golden.md defines them: one per drawn fit a key line; no_type lines grouped per storey
    and unit. Each: ids, score, qty (None if any line has none), money (in_total amounts)."""
    out, groups = [], {}
    for k in key["lines"]:
        if k["fit"] != "a" or k["kind"] == "running":
            continue
        score = k.get("score", "full")
        if score == "no_type":
            g = (key_storey(k), k["unit"])
            if g not in groups:
                groups[g] = {"score": score, "lines": []}
                out.append(groups[g])
            groups[g]["lines"].append(k)
        else:
            out.append({"score": score, "lines": [k]})
    for u in out:
        qs = [dec(k["qty"]) for k in u["lines"]]
        u["ids"] = [k["line_id"] for k in u["lines"]]
        u["qty"] = None if None in qs else sum(qs, Decimal(0))
        u["money"] = sum((dec(k["amount"]) or Decimal(0) for k in u["lines"] if k["position"] == "in_total"),
                         Decimal(0))
    return out


def could_match(d: dict, k: dict, min_sim: float = J.MIN_SIM) -> bool:
    """The matching rule as golden.md states it: same unit family, storeys agree when both given (the key's
    storey_id when it has one, P20), type codes agree
    when both given (a no_type key line's code is ignored), else shared description words / the shorter description's words >= min_sim."""
    if J.FAMILY.get(d["unit"]) != J.FAMILY.get(k["unit"]) or k["kind"] == "running":
        return False
    ds, ks = draft_storey(d), key_storey(k)
    if ds and ks and ds != ks:
        return False
    dt, kt = J.code(d["type_code"]), None if k.get("score") == "no_type" else J.code(k["type_code"])
    if dt and kt:
        return dt == kt
    a, b = J.words(d["description"]), J.words(k["description"])
    return bool(a and b) and len(a & b) / min(len(a), len(b)) >= min_sim


def as_draft(k: dict, prefix: str) -> dict:
    """A key line copied as a draft line; its storey_id, when it has one, becomes the draft's storey (P20)."""
    d = {"line_id": prefix + k["line_id"], **{f: k[f] for f in DRAFT_FIELDS}}
    if k.get("storey_id") is not None:
        d["storey"] = k["storey_id"]
    return d


def perfect(key: dict) -> dict:
    """draft.v0 made from the key's own fit a lines (prelims too), one draft line per key line. A key line with a
    storey_id gives the draft that id as its storey, as our drafts carry ids (P20)."""
    lines = []
    for k in key["lines"]:
        if k["fit"] == "a":
            lines.append(as_draft(k, "D-"))
    return {"schema": J.DRAFT_SCHEMA, "job": key["job"], "lines": lines}


def _pick(us: list[dict], share: float, seed: int) -> list[dict]:
    """Units holding about `share` of the money, greedy (largest first, ties by seed), never over the share.
    Weight is the unit's money, or 1 each when none has money. share 1 takes all, 0 none."""
    if share >= 1:
        return list(us)
    if share <= 0 or not us:
        return []
    w = {id(u): float(u["money"]) for u in us}
    if not any(w.values()):
        w = {id(u): 1.0 for u in us}
    order = list(us)
    random.Random(seed).shuffle(order)
    order.sort(key=lambda u: -w[id(u)])
    goal, got, out = share * sum(w.values()), 0.0, []
    for u in order:
        if w[id(u)] > 0 and got + w[id(u)] <= goal + 1e-9:
            out.append(u)
            got += w[id(u)]
    return out


def _scale(d: dict, f: Decimal) -> None:
    for fld in ("qty", "amount"):
        if dec(d[fld]) is not None:
            d[fld] = format(dec(d[fld]) * f, "f")


def damage(key: dict, recipe: str, level=None, seed: int = 0, min_sim: float = J.MIN_SIM):
    """(draft, hits): a damaged draft and, for each drawn draft line, the key line it should hit (None: no line).
    Recipes: none, drop, qty_share, qty_off, storey, type, unit, extras, neutral, all_qty_wrong, shuffle, split,
    reword, no_storey, merge_storeys (see LADDER). A whole-building line's hit is the list of key lines it covers."""
    draft = perfect(key)
    by_id = {d["line_id"]: d for d in draft["lines"]}
    by_key = {k["line_id"]: k for k in key["lines"]}
    hits = {d["line_id"]: d["line_id"][2:] for d in draft["lines"] if d["kind"] != "running"}
    us = units(key)
    drawn = [k for k in key["lines"] if k["kind"] != "running"]

    def lines_of(u):
        return [by_id["D-" + i] for i in u["ids"]]

    if recipe == "drop":
        gone = {d["line_id"] for u in _pick(us, 1 - level, seed) for d in lines_of(u)}
        draft["lines"] = [d for d in draft["lines"] if d["line_id"] not in gone]
        hits = {i: k for i, k in hits.items() if i not in gone}
    elif recipe == "qty_share":
        scored = [u for u in us if u["score"] != "no_qty" and u["qty"]]
        for u in _pick(scored, 1 - level, seed):
            for d in lines_of(u):
                _scale(d, WRONG)
    elif recipe == "qty_off":
        for d in draft["lines"]:
            if d["kind"] != "running":
                _scale(d, Decimal(level))
    elif recipe == "all_qty_wrong":
        rng = random.Random(seed)
        for d in draft["lines"]:
            if d["kind"] != "running":
                _scale(d, Decimal(rng.choice(("0", "1.5", "2", "3", "0.4"))))
    elif recipe in ("storey", "type", "unit"):
        change = {"storey": {"storey": CAL_STOREY}, "type": {"type_code": CAL_TYPE}, "unit": {"unit": "m"}}[recipe]

        def hurt(d):
            return {**d, **change}

        def can_hit(u):  # every line changes and then matches no key line at all
            ok = all(d["unit"] == "m2" for d in lines_of(u)) if recipe == "unit" else True
            return ok and not any(could_match(hurt(d), k, min_sim) for d in lines_of(u) for k in drawn)
        for u in _pick([u for u in us if can_hit(u)], level, seed):
            for d in lines_of(u):
                d.update(change)
                hits[d["line_id"]] = None
    elif recipe == "extras":
        for n in range(level):
            d = {"line_id": f"X-{n}", "section": "Calibration", "storey": CAL_STOREY, "type_code": f"ZZ-X{n}",
                 "description": f"Calibration extra zqx{n} qzv{n}", "unit": "nr", "qty": "1", "rate": "1",
                 "amount": "1", "kind": "measured"}
            assert not any(could_match(d, k, min_sim) for k in drawn), "extra matches a key line"
            draft["lines"].append(d)
            hits[d["line_id"]] = None
    elif recipe == "neutral":
        for k in drawn:
            if k["fit"] in ("b", "c", "d"):
                draft["lines"].append(as_draft(k, "N-"))
                hits["N-" + k["line_id"]] = k["line_id"]
    elif recipe == "shuffle":
        random.Random(seed).shuffle(draft["lines"])
    elif recipe == "split":  # each drawn line with a qty becomes `level` lines; the pieces add up exactly
        out = []
        for d in draft["lines"]:
            if d["kind"] == "running" or dec(d["qty"]) is None:
                out.append(d)
                continue
            hit = hits.pop(d["line_id"])
            left = {f: dec(d[f]) for f in ("qty", "amount")}
            for n in range(level):
                part = {**d, "line_id": f"{d['line_id']}/{n}"}
                for f, v in left.items():
                    piece = v if v is None or n == level - 1 else dec(d[f]) / level
                    part[f] = None if v is None else format(piece, "f")
                    left[f] = None if v is None else v - piece
                out.append(part)
                hits[part["line_id"]] = hit
        draft["lines"] = out
    elif recipe == "reword":  # same words, other order and case: the matcher compares word sets
        for d in draft["lines"]:
            d["description"] = " ".join(reversed(d["description"].replace(",", " ").split())).upper()
    elif recipe == "no_storey":
        for d in draft["lines"]:
            if d["kind"] != "running" and d["storey"] is not None and all(
                    k["line_id"] == hits[d["line_id"]] for k in drawn if could_match({**d, "storey": None}, k,
                                                                                      min_sim)):
                d["storey"] = None
    elif recipe == "merge_storeys":  # P21: one line, no storey, per type code and unit family, qty summed
        sets: dict = {}
        for d in draft["lines"]:
            k = by_key[d["line_id"][2:]]
            if d["kind"] != "running" and k.get("score") != "no_type" and J.code(k["type_code"]) and key_storey(k):
                sets.setdefault((J.code(k["type_code"]), J.FAMILY.get(k["unit"])), []).append(d)
        for ds in sets.values():
            ids = [d["line_id"][2:] for d in ds]
            whole = {**ds[0], "line_id": "W-" + ids[0], "storey": None}
            for f in ("qty", "amount"):
                vals = [dec(d[f]) for d in ds]
                whole[f] = None if None in vals else format(sum(vals, Decimal(0)), "f")
            # the key lines it can match by code: all of them here, every one with a storey, on 2+ storeys
            same_code = [k["line_id"] for k in drawn if k.get("score") != "no_type" and J.code(k["type_code"])
                         and could_match(whole, k, min_sim)]
            if len({key_storey(by_key[i]) for i in ids}) < 2 or same_code != ids:
                continue
            gone = {d["line_id"] for d in ds}
            draft["lines"] = [d for d in draft["lines"] if d["line_id"] not in gone] + [whole]
            for i in gone:
                del hits[i]
            hits[whole["line_id"]] = ids
    elif recipe != "none":
        raise ValueError(f"unknown recipe {recipe!r}")
    return draft, hits


def _merged(key: dict, hits: dict) -> list[dict]:
    """units(key), with the units a whole-building line covers (a hit that is a list) made into one (P21)."""
    us = units(key)
    for hit in hits.values():
        if not isinstance(hit, list):
            continue
        inside = [u for u in us if set(u["ids"]) & set(hit)]
        rest = [u for u in us if not set(u["ids"]) & set(hit)]
        if len(inside) > 1:
            qs = [u["qty"] for u in inside]
            us = rest + [{"ids": [i for u in inside for i in u["ids"]],
                          "score": "no_qty" if any(u["score"] == "no_qty" for u in inside) else "full",
                          "qty": None if None in qs else sum(qs, Decimal(0)),
                          "money": sum((u["money"] for u in inside), Decimal(0))}]
    return us


def expected(key: dict, draft: dict, hits: dict, qty_tol: float = J.QTY_TOL) -> dict:
    """The scores the judge must give, from the recipe's record of hits, by the definitions in golden.md."""
    fit = {k["line_id"]: k["fit"] for k in key["lines"]}
    by_key: dict = {}
    for d in draft["lines"]:
        hit = hits.get(d["line_id"]) if d["kind"] != "running" else None
        for i in (hit if isinstance(hit, list) else [hit] if hit else []):
            by_key.setdefault(i, []).append(d)
    tol = Decimal(str(qty_tol))
    cov = [0.0, 0.0, 0, 0]       # money hit, money all, lines hit, lines all
    qty = [0.0, 0.0, 0.0, 0.0, 0, 0]  # right money, close money, right n, close n, money all, n all
    for u in _merged(key, hits):
        ds = list({d["line_id"]: d for i in u["ids"] for d in by_key.get(i, [])}.values())
        cov[1] += float(u["money"])
        cov[3] += len(u["ids"])
        if not ds:
            continue
        cov[0] += float(u["money"])
        cov[2] += len(u["ids"])
        if u["score"] == "no_qty" or not u["qty"]:
            continue
        qs = [dec(d["qty"]) for d in ds]
        dq = None if None in qs else sum(qs, Decimal(0))
        right = dq is not None and abs(dq - u["qty"]) <= tol * abs(u["qty"])  # abs: a credit line has qty < 0
        if right:
            close = 1.0
        elif dq is None:
            close = 0.0
        else:
            err = float(abs(dq - u["qty"]) / abs(u["qty"]))
            close = min(1.0, max(0.0, (0.5 - err) / (0.5 - qty_tol)))
        qty[0] += float(u["money"]) * right
        qty[1] += float(u["money"]) * close
        qty[2] += right
        qty[3] += close
        qty[4] += float(u["money"])
        qty[5] += 1
    out = {"coverage.money": cov[0] / cov[1] if cov[1] else None,
           "coverage.count": cov[2] / cov[3] if cov[3] else None,
           "qty_right.money": qty[0] / qty[4] if qty[4] else None,
           "qty_right.count": qty[2] / qty[5] if qty[5] else None,
           "qty_close.money": qty[1] / qty[4] if qty[4] else None,
           "qty_close.count": qty[3] / qty[5] if qty[5] else None,
           "extras": sum(1 for d in draft["lines"] if d["kind"] != "running" and not hits.get(d["line_id"]))}
    for f in ("b", "c", "d"):  # the merge recipe only joins fit a lines, so a list hit is never neutral
        out["neutral." + f] = sum(1 for d in draft["lines"] if d["kind"] != "running"
                                  and not isinstance(hits.get(d["line_id"]), list)
                                  and fit.get(hits.get(d["line_id"])) == f)
    return out


def flat(s: dict) -> dict:
    """The judge's scores under the same names as expected()."""
    out = {f"{a}.{b}": s[a][b]["score"] for a in ("coverage", "qty_right", "qty_close") for b in ("money", "count")}
    out["extras"] = s["extras"]["count"]
    out.update({"neutral." + f: s["neutral"][f] for f in ("b", "c", "d")})
    return out


def _same(a, b) -> bool:
    return a is None and b is None or a is not None and b is not None and abs(a - b) <= EXACT


def run_case(key: dict, name: str, recipe: str, level, targets: dict, seed: int, qty_tol: float = J.QTY_TOL,
             min_sim: float = J.MIN_SIM) -> dict:
    draft, hits = damage(key, recipe, level, seed, min_sim)
    s = J.judge(key, draft, qty_tol=qty_tol, min_sim=min_sim)
    exp, got = expected(key, draft, hits, qty_tol), flat(s)
    wrong = [f for f in SCORES if not _same(exp[f], got[f])]
    off = [f for f, t in targets.items() if exp[f] is not None and abs(exp[f] - t) > NEAR + EXACT]
    said = {i: s["groups"].get(i, s["pairs"].get(i)) for i in hits}
    pairs = {i: {"judge": said[i], "expected": hits[i]} for i in hits if said[i] != hits[i]}
    base = {d["line_id"]: d for d in perfect(key)["lines"]}
    now = {d["line_id"]: d for d in draft["lines"]}
    touched = sum(i not in now or now[i] != d for i, d in base.items()) + sum(i not in base for i in now)
    return {"case": name, "recipe": recipe, "level": level, "seed": seed, "touched": touched, "targets": targets,
            "expected": exp,
            "got": got, "differ": wrong, "off_target": off, "pairs_differ": pairs, "ok": not wrong and not off}


def ladder(key: dict, seed: int = 1, qty_tol: float = J.QTY_TOL, min_sim: float = J.MIN_SIM) -> list[dict]:
    """Every case in LADDER, each with its own fixed seed."""
    return [run_case(key, name, recipe, level, targets, seed * 1000 + n, qty_tol, min_sim)
            for n, (name, recipe, level, targets) in enumerate(LADDER)]


def _p(v) -> str:
    return "n/a" if v is None else f"{100 * v:.1f}"


def _scores(e: dict) -> str:
    s = (f"cov {_p(e['coverage.money'])}/{_p(e['coverage.count'])} · right {_p(e['qty_right.money'])}/"
         f"{_p(e['qty_right.count'])} · close {_p(e['qty_close.money'])}/{_p(e['qty_close.count'])}")
    if e["extras"]:
        s += f" · extras {e['extras']}"
    if e["neutral.b"] or e["neutral.c"] or e["neutral.d"]:
        s += f" · neutral b/c/d {e['neutral.b']}/{e['neutral.c']}/{e['neutral.d']}"
    return s


def table(cases: list[dict]) -> str:
    """Markdown table: case, target, expected, got, pass. Scores in % as money/count."""
    short = {"coverage.money": "cov", "qty_right.money": "right", "qty_close.money": "close"}
    rows = ["| Case | Target | Expected | Got | Pass |", "|---|---|---|---|---|"]
    for c in cases:
        t = ", ".join(f"{short[f]} {100 * v:.0f}" for f, v in c["targets"].items()) or "-"
        got = "same" if not c["differ"] else _scores(c["got"])
        why = "yes" if c["ok"] else "NO: " + ", ".join(
            [f"differ {', '.join(c['differ'])}"] * bool(c["differ"]) + [f"off target {', '.join(c['off_target'])}"]
            * bool(c["off_target"]))
        rows.append(f"| {c['case']} ({c['touched']} lines touched) | {t} | {_scores(c['expected'])} | {got} | {why} |")
    return "\n".join(rows)


def main(argv: list[str]) -> int:
    import json
    args, out, seed = list(argv[1:]), None, 1
    if "--out" in args:
        i = args.index("--out")
        out = Path(args[i + 1])
        del args[i:i + 2]
    if "--seed" in args:
        i = args.index("--seed")
        seed = int(args[i + 1])
        del args[i:i + 2]
    if len(args) != 1:
        print(__doc__)
        return 2
    key = json.loads(Path(args[0]).read_text())
    cases = ladder(key, seed)
    n_ok = sum(c["ok"] for c in cases)
    head = (f"Calibration: job {key['job']}, key v{key['version']}, seed {seed}, qty_tol {J.QTY_TOL:.0%}, "
            f"money off. {n_ok} of {len(cases)} cases pass.\nScores in %, money-weighted/by count. "
            f"Expected: from what each recipe did, by golden.md's definitions. Got: the judge.")
    text = head + "\n\n" + table(cases)
    for c in cases:
        if c["pairs_differ"]:
            text += f"\n\n{c['case']}: draft lines the judge paired otherwise than expected: " + ", ".join(
                f"{d} -> {p['judge']} (expected {p['expected']})" for d, p in c["pairs_differ"].items())
    print(text)
    if out:
        out.write_text(text + "\n")
    return 0 if n_ok == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
