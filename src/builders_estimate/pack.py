"""Draft pack: one command takes a job folder and writes the estimator's draft pack (W2.15, ADR 0018). Plain code,
standard library only, no model, no network.

Claude (on the firm's plan, rule 6) has already read the tender pack into the job folder by the prompt for its case:
case B request.json, or the main contractor's bill.xlsx + layout.json (read_bill_layout.v2), + mapping.json
(map_bill.v1); case C schedule.json + scope.json (read_schedule.v1), with a
take-off and mapping.json (map_takeoff.v1) to fill "to measure" items; case A a builders-takeoff review.vN.json or
review.xlsx + mapping.json (map_takeoff.v1) + job.json. This module finds the case from the files (or --case), checks
them and prices through the existing case code (bill.py, schedule.py, takeoff.py, engine.py), then writes
estimate.xlsx, estimate.json, priced-bill.xlsx (case B: a copy of their own bill.xlsx with our rates, or our own
layout when the bill came as request.json), questions.txt and quote.txt. Every file we lay out says DRAFT. It never
edits an input and never sends anything (rule 5).

  python3 -m builders_estimate.pack JOB_DIR --rates R.json [--prelims P.json] -o OUT_DIR [--case A|B|C] [--replace]

Exit codes (ADR 0020): 0 pack written, every item priced; 1 an input has a problem (nothing written); 2 the command
or folder is wrong (nothing written); 3 pack written, but some items are not priced (or, case B with their own
bill.xlsx, a rate of ours, or a prelims, overheads or profit amount its layout places, is not written in the copy):
the summary names them. Design:
architecture/design/draft-pack.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

from builders_estimate.bill import apply_mapping, price_with_mapping, write_priced_bill
from builders_estimate.bill_xlsx import BillXlsxError, load_bill, read_layout, write_rates
from builders_estimate.engine import EngineError, dumps
from builders_estimate.schedule import price_with_scope
from builders_estimate.schema import check_estimate, check_request, check_schedule, load_json
from builders_estimate.takeoff import TakeoffError, price_case_a, price_case_c, read_takeoff, to_request
from builders_estimate.xlsx import DRAFT, quote_text, write_xlsx

ROOT = Path(__file__).resolve().parents[2]
NOT_HERE = (ROOT / "evals", ROOT / "src")      # a pack never goes into the repo's eval files or code
OUT_FILES = ("estimate.xlsx", "estimate.json", "priced-bill.xlsx", "questions.txt", "quote.txt")
NEEDS = {"A": ("take-off (review.vN.json or review.xlsx)", "mapping.json", "job.json"),
         "B": ("request.json (or bill.xlsx + layout.json)", "mapping.json"),
         "C": ("schedule.json", "scope.json")}
_REVIEW = re.compile(r"^review\.v\d+\.json$")


class PackError(ValueError):
    """The job folder or the command is wrong (exit 2), or an input has a problem (exit 1)."""

    def __init__(self, text: str, code: int = 2):
        super().__init__(text)
        self.code = code


def _takeoff_files(job: Path) -> list[Path]:
    return sorted(p for p in job.iterdir() if p.is_file() and (_REVIEW.match(p.name) or p.name == "review.xlsx"))


def find_case(job: str | Path, case: str | None = None) -> tuple[str, dict[str, Path]]:
    """The case (A, B or C) and the input files it uses, from the files in the job folder; or the case named. Raises
    PackError (exit 2) when the folder is missing, no case or two cases fit, or a file the case needs is missing."""
    job = Path(job)
    if not job.is_dir():
        raise PackError(f"{job}: no such folder")
    has = {n: job / n for n in ("request.json", "mapping.json", "schedule.json", "scope.json", "job.json",
                                "layout.json", "bill.xlsx") if (job / n).is_file()}
    bill = "request.json" in has or "layout.json" in has          # case B: typed items, or the bill workbook
    tk = _takeoff_files(job)
    if case is None:
        found = [c for c, ok in (("A", tk and "schedule.json" not in has and not bill),
                                 ("B", bill and "schedule.json" not in has),
                                 ("C", "schedule.json" in has)) if ok]
        if bill and "schedule.json" in has:
            raise PackError(f"{job}: both a bill (case B: request.json or layout.json) and schedule.json (case C): "
                            f"give --case")
        if not found:
            need = "; ".join(f"case {c}: {', '.join(n)}" for c, n in NEEDS.items())
            hint = (" (bill.xlsx is here: follow read_bill_layout.v2 for its layout.json)" if "bill.xlsx" in has
                    else "")
            raise PackError(f"{job}: cannot tell the case from the files{hint}. A job folder holds {need}")
        case = found[0]
    files: dict[str, Path] = {}
    names = [n for n in NEEDS[case] if n.endswith(".json")]
    if case == "B":
        names = ["request.json", "mapping.json"]
    if case == "B" and "bill.xlsx" in has and "request.json" not in has and "layout.json" not in has:
        raise PackError(f"{job}: case B has bill.xlsx but no layout.json: follow read_bill_layout.v2 to write it "
                        f"(or type the items into request.json)")
    if case == "B" and "layout.json" in has:
        if "request.json" in has:
            raise PackError(f"{job}: both request.json and layout.json (the bill workbook's layout): keep one, so the "
                            f"bill items come from one place")
        names = ["layout.json", "bill.xlsx", "mapping.json"]
    if case == "C" and tk:
        names.append("mapping.json")             # a take-off fills "to measure" items: its mapping is needed
    missing = [n for n in names if n not in has]
    if case == "A" and not tk:
        missing.insert(0, NEEDS["A"][0])
    if missing:
        extra = " (a take-off is in the folder: run map_takeoff.v1 for its mapping.json)" if case == "C" and tk else ""
        raise PackError(f"{job}: case {case} needs {', '.join(missing)}{extra}")
    if case == "C" and not tk and "mapping.json" in has:
        raise PackError(f"{job}: case C has mapping.json but no take-off: a case C mapping maps take-off lines. "
                        f"Add the take-off or move mapping.json out")
    files.update({n: has[n] for n in names if n in has})
    if case in ("A", "C") and tk:
        files["take-off"] = job                  # read_takeoff takes the highest review.vN.json, else review.xlsx
        if not any(_REVIEW.match(p.name) for p in tk):
            files["take-off"] = job / "review.xlsx"
    return case, files


def load_job(case: str, files: dict[str, Path]) -> dict:
    """Read the case's input files. Raises PackError (exit 1) when one cannot be read or does not pass its shape
    check (request, schedule, job.json)."""
    try:
        job = {n.split(".")[0]: load_json(p) for n, p in files.items() if n.endswith(".json") and n != "layout.json"}
        if "layout.json" in files:            # case B from the bill workbook: items read by its layout
            job["layout"] = read_layout(files["layout.json"])
            job["request"], _ = load_bill(files["bill.xlsx"], job["layout"])
            job["bill.xlsx"] = files["bill.xlsx"]
        if "take-off" in files:
            job["takeoff"] = read_takeoff(files["take-off"])
    except TakeoffError as e:
        raise PackError(f"cannot read the take-off: {e}", 1) from None
    except BillXlsxError as e:
        raise PackError(f"bill.xlsx and layout.json: {e}", 1) from None
    except (OSError, ValueError) as e:
        raise PackError(f"cannot read: {e}", 1) from None
    if case == "B":
        problems = [f"request.json: {p}" for p in check_request(job["request"], mapped=False)]
    elif case == "C":
        problems = [f"schedule.json: {p}" for p in check_schedule(job["schedule"])]
    else:
        head = job["job"]
        if not isinstance(head, dict) or not head.get("id") or not head.get("return_by"):
            raise PackError("job.json: needs id (J-010) and return_by (YYYY-MM-DD); vat_treatment if known", 1)
        problems = [f"job.json: {p}" for p in check_request(to_request(job["takeoff"], head), mapped=False)
                    if p.startswith("request.")]
    if problems:
        raise PackError("; ".join(problems), 1)
    return job


def price_job(case: str, job: dict, library: dict, prelims: dict | None) -> tuple[dict, dict | None]:
    """Price through the case's own code. Returns (estimate as written, the mapped request for the priced bill in
    case B, else None). Raises PackError (exit 1) listing every problem."""
    try:
        bill_req = None
        if case == "B":
            est = price_with_mapping(job["request"], job["mapping"], library, prelims)
            bill_req = apply_mapping(job["request"], job["mapping"])
        elif case == "C" and "takeoff" in job:
            est, _ = price_case_c(job["schedule"], job["scope"], job["takeoff"], job["mapping"], library, prelims)
        elif case == "C":
            est = price_with_scope(job["schedule"], job["scope"], library, prelims)
        else:
            est = price_case_a(job["takeoff"], job["job"], job["mapping"], library, prelims)
        est = json.loads(dumps(est), parse_float=Decimal)
    except ValueError as e:                       # EngineError is a ValueError
        raise PackError(f"cannot price: {e}", 1) from None
    problems = check_estimate(est)
    if problems:
        raise PackError("estimate: " + "; ".join(problems), 1)
    return est, bill_req


def check_out(out: str | Path, job: str | Path, inputs: list[Path], replace: bool = False) -> Path:
    """The out folder, made safe: not the job folder, not inside this repo's evals/ or src/, no output over an
    input, no earlier pack overwritten unless replace. Raises PackError (exit 2). Makes nothing."""
    out = Path(out).resolve()
    if out == Path(job).resolve():
        raise PackError(f"{out}: the out folder is the job folder; give another (drafts and inputs stay apart)")
    for bad in NOT_HERE:
        if out == bad or bad in out.parents:
            raise PackError(f"{out}: inside this repo's {bad.name}/; a pack never goes there (real jobs stay out of "
                            f"git)")
    if out.exists() and not out.is_dir():
        raise PackError(f"{out}: is a file, not a folder")
    targets = {out / n for n in OUT_FILES}
    hit = sorted(str(p) for p in {Path(p).resolve() for p in inputs} & targets)
    if hit:
        raise PackError(f"an output would overwrite an input: {', '.join(hit)}")
    old = [n for n in OUT_FILES if (out / n).exists()]
    if old and not replace:
        raise PackError(f"{out}: already holds {', '.join(old)}; give --replace to write over them (an estimator's "
                        f"changes in them would be lost)")
    return out


def questions_text(est: dict) -> str:
    """The question list: tender queries for the main contractor, then questions for the estimator; in each group
    the items still to measure first. Plain text, marked DRAFT."""
    h, qs = est["estimate"], est.get("questions", [])
    out = [DRAFT, "", f"Questions for job {h['request']} (case {h['case']}): {len(qs)}", ""]
    groups = [("main contractor", "For the main contractor (tender queries: the estimator decides and sends them)")]
    groups += [(to, f"For the {to}") for to in sorted({q["to"] for q in qs} - {"main contractor"})]
    for to, title in groups:
        mine = [q for q in qs if q["to"] == to]
        mine.sort(key=lambda q: not q["text"].startswith("to measure:"))
        out += [f"{title}: {len(mine)}"]
        out += [f"- {q.get('item') or '-'}: {q['text']}" for q in mine] or ["- none"]
        out.append("")
    return "\n".join(out)


def write_pack(est: dict, out: Path, bill_req: dict | None = None, bill_book: tuple[Path, dict] | None = None,
               report: dict | None = None) -> list[str]:
    """Write the pack files into out (made if needed). Returns the names written. Case B: bill_book (the bill
    workbook and its layout) gives priced-bill.xlsx as a copy of their own bill (bill_xlsx.write_rates; written
    first, as it is the one that can still refuse, and its report goes into report); else bill_req gives our own
    layout (bill.write_priced_bill)."""
    out.mkdir(parents=True, exist_ok=True)
    if bill_book is not None:
        try:
            r = write_rates(bill_book[0], bill_book[1], est, out / "priced-bill.xlsx")
        except BillXlsxError as e:
            raise PackError(f"cannot write the priced bill: {e}", 1) from None
        if report is not None:
            report.update(r)
    write_xlsx(est, out / "estimate.xlsx")
    (out / "estimate.json").write_text(dumps(est))
    names = ["estimate.xlsx", "estimate.json"]
    if bill_book is not None:
        names.append("priced-bill.xlsx")
    elif bill_req is not None:
        write_priced_bill(bill_req, est, out / "priced-bill.xlsx")
        names.append("priced-bill.xlsx")
    (out / "questions.txt").write_text(questions_text(est))
    (out / "quote.txt").write_text(quote_text(est))
    return names + ["questions.txt", "quote.txt"]


def counts(est: dict, bill: dict | None = None) -> dict[str, int]:
    """priced (lines), not priced, to measure (still), excluded, questions. bill: write_rates' report; an item of
    their bill that holds our prelims, overheads or profit (its addition refs) is not counted as not priced."""
    held = set((bill or {}).get("addition refs", []))
    kinds = [a.get("kind") for a in est.get("assumptions", []) if a.get("item") not in held or not a.get("item")]
    qs = est.get("questions", [])
    return {"priced": len(est["lines"]), "not priced": kinds.count("not priced"),
            "to measure": sum(q["text"].startswith("to measure:") for q in qs),
            "excluded": kinds.count("exclusion"), "questions": len(qs)}


def summary(est: dict, case: str, out: Path, names: list[str], bill: dict | None = None) -> str:
    """The short plain summary the command prints. bill: write_rates' report, when priced-bill.xlsx is a copy of
    the main contractor's own workbook."""
    n, t = counts(est, bill), est["totals"]
    net = t["net_total"]
    exc = f", {n['excluded']} excluded" if n["excluded"] else ""
    q = "question" if n["questions"] == 1 else "questions"
    extra = ""
    if bill:
        extra = (f"  priced-bill.xlsx is a copy of their bill.xlsx: {bill['priced']} rates written, measured items "
                 f"£{bill['measured']:,.2f}. It has no DRAFT line (their layout is kept).\n")
        extra += "".join(f"  Our {part} (£{amount:,.2f}) written in {at}.\n" for part, at, amount in bill["added"])
        rest = bill["not added"]
        if rest:
            names = " and ".join(p for p, _ in rest).replace(" and ", ", ", len(rest) - 2)
            extra += (f"  Our {names} (£{sum(a for _, a in rest):,.2f}) are not in its totals: the estimator adds "
                      f"them where the bill asks.\n")
        extra += "".join(f"  - not written: {s}\n" for s in bill["skipped"])
    return (f"DRAFT pack for {est['estimate']['request']} (case {case}): net £{Decimal(net):,.2f}; {n['priced']} "
            f"priced, {n['not priced']} not priced ({n['to measure']} to measure){exc}; {n['questions']} {q}\n"
            f"  -> {out}/{', '.join(names)}\n{extra}"
            f"  Nothing is sent. An estimator checks every line, question and the quote text, and sends it himself.\n")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.pack", description=__doc__.split("\n")[0])
    ap.add_argument("job", help="the job folder (see architecture/design/draft-pack.md for the files per case)")
    ap.add_argument("--rates", required=True, help="rates.v1 library file")
    ap.add_argument("--prelims", help="prelims.v1 file")
    ap.add_argument("-o", "--out", required=True, help="the draft pack folder to write (made if needed)")
    ap.add_argument("--case", choices=("A", "B", "C"), help="the case, when the files do not tell it")
    ap.add_argument("--replace", action="store_true", help="write over an earlier pack in the out folder")
    a = ap.parse_args(argv)
    try:
        case, files = find_case(a.job, a.case)
        inputs = [p for p in files.values() if p.is_file()] + [Path(a.rates)] + ([Path(a.prelims)] if a.prelims
                                                                                    else [])
        if "take-off" in files and files["take-off"].is_dir():
            inputs += _takeoff_files(files["take-off"])
        out = check_out(a.out, a.job, inputs, a.replace)
        job = load_job(case, files)
        try:
            library = load_json(a.rates)
            prelims = load_json(a.prelims) if a.prelims else None
        except (OSError, ValueError) as e:
            raise PackError(f"cannot read: {e}", 1) from None
        est, bill_req = price_job(case, job, library, prelims)
        book = (job["bill.xlsx"], job["layout"]) if "layout" in job else None
        report: dict = {}
        names = write_pack(est, out, bill_req, book, report)
    except PackError as e:
        print(f"no pack written: {e}", file=sys.stderr)
        return e.code
    print(summary(est, case, out, names, report or None), end="")
    return exit_code(est, report or None)


def exit_code(est: dict, bill: dict | None = None) -> int:
    """0 when every item is priced (and, for a copy of their bill, every rate of ours and every prelims, overheads
    or profit amount its layout places is written in it); 3 when the pack is written but something is not priced or
    not written (ADR 0020: the same code as the engine)."""
    missing = counts(est, bill)["not priced"] or (bill is not None and (bill["priced"] < len(est["lines"])
                                                                         or bill.get("additions refused", 0)))
    return 3 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
