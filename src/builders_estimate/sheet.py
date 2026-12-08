"""Score sheet: one row per option and job, one summary row per option and case, held-out jobs only (W2.3).

Percentages and counts only, never pounds, so the sheet may go in git (rules 1-2). Cases are never pooled into one
number. Set-up hours, check hours, time saved and run cost are not here yet: logged by hand (P33).
Design: architecture/design/evals.md.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from builders_estimate.score import JobScore, median

HEADER = ("Option", "Job", "Case", "Split", "Price delta", "Missed (n, % value)", "Extra (n, % value)",
          "Rate delta", "Qty delta", "Notes")
TENTH = Decimal("0.1")


@dataclass(frozen=True)
class Row:
    score: JobScore
    split: str  # mock, tuning or held-out


def pct(value: Decimal | None, signed: bool = False) -> str:
    """One decimal place and a % sign; 'n/a' for None."""
    if value is None:
        return "n/a"
    v = value.quantize(TENTH, rounding=ROUND_HALF_UP)
    if v == 0:
        return "0.0%"
    return f"{v:+}%" if signed else f"{v}%"


def job_cells(r: Row) -> list[str]:
    s = r.score
    note = f"unit differs on {len(s.unit_mismatch)} matched line(s)" if s.unit_mismatch else ""
    return [s.option, s.job, s.case, r.split, pct(s.price_delta_pct, signed=True),
            f"{s.missed}, {pct(s.missed_value_pct)}", f"{s.extra}, {pct(s.extra_value_pct)}",
            pct(s.rate_delta_pct), pct(s.qty_delta_pct), note]


def summary_cells(rows: list[Row]) -> list[list[str]]:
    """Per option and case, held-out rows only: medians of |price delta|, rate and qty delta; summed counts."""
    groups: dict[tuple[str, str], list[JobScore]] = {}
    for r in rows:
        if r.split == "held-out":
            groups.setdefault((r.score.option, r.score.case), []).append(r.score)
    out = []
    for (option, case), scores in sorted(groups.items()):
        rates = [s.rate_delta_pct for s in scores if s.rate_delta_pct is not None]
        qtys = [s.qty_delta_pct for s in scores if s.qty_delta_pct is not None]
        jobs = f"all ({len(scores)} job{'s' if len(scores) != 1 else ''})"
        out.append([option, jobs, case, "held-out",
                    "median abs " + pct(median([s.price_delta_abs_pct for s in scores])),
                    f"{sum(s.missed for s in scores)}, n/a", f"{sum(s.extra for s in scores)}, n/a",
                    pct(median(rates)), pct(median(qtys)), "summary: medians, counts summed"])
    return out


def table(rows: list[Row]) -> list[list[str]]:
    """Header, job rows (by option, job), then summary rows. Raises ValueError if any cell holds a £ sign."""
    body = [job_cells(r) for r in sorted(rows, key=lambda r: (r.score.option, r.score.job))]
    cells = [list(HEADER)] + body + summary_cells(rows)
    if any("£" in c for row in cells for c in row):
        raise ValueError("the score sheet must not hold pounds")
    return cells


def markdown(rows: list[Row]) -> str:
    cells = table(rows)
    lines = ["| " + " | ".join(c.replace("|", "\\|") for c in row) + " |" for row in cells]
    lines.insert(1, "|" + "---|" * len(HEADER))
    return "\n".join(lines) + "\n"


def csv_text(rows: list[Row]) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(table(rows))
    return buf.getvalue()
