"""Score one candidate estimate.json against the one the firm sent (W2.3, ADR 0004). Plain code, no model.

  python3 -m builders_estimate.score CANDIDATE.json SENT.json [--matches M.json] [--split S] [--csv]

Both files are checked first (schema.py); a file with problems is not scored. Lines are matched by a matching
table if one is given ({"candidate ref": "sent ref"}, cases A and C, P20), then by the same ref (case B: bill item
number). No description fallback. The score holds percentages and counts only, never pounds: the sheet built from
it can go in git, the estimates cannot (rules 1-2). Definitions: architecture/design/evals.md.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass, field
from decimal import Decimal

from builders_estimate.schema import check_estimate, load_json

HUNDRED = Decimal(100)


@dataclass(frozen=True)
class JobScore:
    """One candidate against the sent estimate for one job. Percentages as Decimal, unrounded; None = not scored."""
    job: str
    case: str
    option: str
    price_delta_pct: Decimal          # (ours - sent) / sent net total x 100, signed
    matched: int
    missed: int                       # sent lines with no match in ours
    missed_value_pct: Decimal         # their total as % of the sent lines' total
    extra: int                        # our lines with no match in theirs
    extra_value_pct: Decimal          # their total as % of the sent lines' total
    rate_delta_pct: Decimal | None    # median of |our rate - sent rate| / sent rate x 100, matched lines
    qty_delta_pct: Decimal | None     # same for qty; cases A and C only (case B quantities are given)
    unit_mismatch: tuple[str, ...] = field(default_factory=tuple)  # matched sent refs left out of rate and qty

    @property
    def price_delta_abs_pct(self) -> Decimal:
        return abs(self.price_delta_pct)


def median(values: list[Decimal]) -> Decimal | None:
    """Plain median; None for no values."""
    if not values:
        return None
    s = sorted(values)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2


def pct_change(ours: Decimal, sent: Decimal) -> Decimal | None:
    """(ours - sent) / sent x 100; None when sent is 0 (no base to compare with)."""
    return None if sent == 0 else (ours - sent) / sent * HUNDRED


def match_lines(candidate: dict, sent: dict, table: dict[str, str] | None = None) -> list[tuple[str, str]]:
    """Pairs (candidate ref, sent ref): first from the matching table, then by identical ref. One-to-one."""
    ours = [ln["ref"] for ln in candidate["lines"]]
    theirs = {ln["ref"] for ln in sent["lines"]}
    pairs, used_ours, used_theirs = [], set(), set()
    for c_ref, s_ref in (table or {}).items():
        if c_ref in ours and s_ref in theirs and c_ref not in used_ours and s_ref not in used_theirs:
            pairs.append((c_ref, s_ref))
            used_ours.add(c_ref)
            used_theirs.add(s_ref)
    for ref in ours:
        if ref not in used_ours and ref in theirs and ref not in used_theirs:
            pairs.append((ref, ref))
            used_ours.add(ref)
            used_theirs.add(ref)
    return pairs


def score(candidate: dict, sent: dict, table: dict[str, str] | None = None) -> JobScore:
    """Score two checked estimates for the same job. Raises ValueError if they are for different jobs or cases,
    or if the sent net total or lines' total is 0 (nothing to compare against)."""
    c_head, s_head = candidate["estimate"], sent["estimate"]
    if (c_head["request"], c_head["case"]) != (s_head["request"], s_head["case"]):
        raise ValueError(f"not the same job: {c_head['request']} case {c_head['case']} vs "
                         f"{s_head['request']} case {s_head['case']}")
    sent_net = Decimal(sent["totals"]["net_total"])
    sent_lines_value = sum((Decimal(ln["total"]) for ln in sent["lines"]), Decimal(0))
    if sent_net == 0 or sent_lines_value == 0:
        raise ValueError("the sent estimate totals 0: nothing to compare against")
    c_lines = {ln["ref"]: ln for ln in candidate["lines"]}
    s_lines = {ln["ref"]: ln for ln in sent["lines"]}
    pairs = match_lines(candidate, sent, table)
    c_matched = {c for c, _ in pairs}
    s_matched = {s for _, s in pairs}
    missed = [s_lines[r] for r in s_lines if r not in s_matched]
    extra = [c_lines[r] for r in c_lines if r not in c_matched]

    rate_d, qty_d, mismatch = [], [], []
    for c_ref, s_ref in pairs:
        c, s = c_lines[c_ref], s_lines[s_ref]
        if c["unit"] != s["unit"]:
            mismatch.append(s_ref)
            continue
        r = pct_change(Decimal(c["unit_rate"]), Decimal(s["unit_rate"]))
        if r is not None:
            rate_d.append(abs(r))
        q = pct_change(Decimal(c["qty"]), Decimal(s["qty"]))
        if q is not None:
            qty_d.append(abs(q))

    def share(lines: list[dict]) -> Decimal:
        return sum((Decimal(ln["total"]) for ln in lines), Decimal(0)) / sent_lines_value * HUNDRED

    return JobScore(
        job=s_head["request"], case=s_head["case"], option=c_head["option"],
        price_delta_pct=pct_change(Decimal(candidate["totals"]["net_total"]), sent_net),
        matched=len(pairs), missed=len(missed), missed_value_pct=share(missed),
        extra=len(extra), extra_value_pct=share(extra),
        rate_delta_pct=median(rate_d),
        qty_delta_pct=None if s_head["case"] == "B" else median(qty_d),
        unit_mismatch=tuple(mismatch))


def score_files(candidate_path: str, sent_path: str, matches_path: str | None = None) -> tuple[JobScore | None, list[str]]:
    """Load, check and score. Returns (score, []) or (None, problems). A file that cannot be read, or is not JSON,
    is a problem too (ADR 0020: exit 1), never a traceback."""
    try:
        cand, sent = load_json(candidate_path), load_json(sent_path)
        table = load_json(matches_path) if matches_path else None
    except (OSError, ValueError) as e:
        return None, [f"cannot read: {e}"]
    problems = [f"candidate: {p}" for p in check_estimate(cand)] + [f"sent: {p}" for p in check_estimate(sent)]
    if problems:
        return None, problems
    if table is not None and not (isinstance(table, dict) and all(isinstance(v, str) for v in table.values())):
        return None, ['matches: should be one JSON object {"candidate ref": "sent ref"}']
    try:
        return score(cand, sent, table), []
    except ValueError as e:
        return None, [str(e)]


def main(argv: list[str] | None = None) -> int:
    from builders_estimate.sheet import Row, csv_text, markdown

    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.score", description=__doc__.split("\n")[0])
    ap.add_argument("candidate")
    ap.add_argument("sent")
    ap.add_argument("--matches", help='matching table: {"candidate ref": "sent ref"} (cases A and C)')
    ap.add_argument("--split", default="mock", choices=["mock", "tuning", "held-out"])
    ap.add_argument("--csv", action="store_true", help="CSV instead of a Markdown table")
    a = ap.parse_args(argv)
    result, problems = score_files(a.candidate, a.sent, a.matches)
    if result is None:
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    rows = [Row(result, a.split)]
    print(csv_text(rows) if a.csv else markdown(rows), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
