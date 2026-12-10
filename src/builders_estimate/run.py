"""Eval runner: run each option over every mock job, score each against the mock sent estimate, write one score
sheet (W2.12). Plain code, standard library only, no model, no network.

  python3 -m builders_estimate.run [--option d3|d2|all] [--evals DIR] [--out DIR] [--csv]

Options (architecture/design/options.md):
- d3: our engine. Case B prices through bill.py with the job's mapping file (evals/mappings/<job>.<tag>.vN.json,
  highest N) if there is one, else with the request's own mapping. A case C job with a schedule (mock.v3) prices
  through schedule.py with its scope file (evals/scopes/<job>.<tag>.vN.json, highest N). Other case A and C jobs use
  the request's own mapping.
- d2: ERPNext. Plain code reads the recorded quotations (evals/recorded/erpnext.mock.vN.json, highest N) back into
  estimate.json; a case C job with a schedule is read against a request made from the schedule and the quotation
  (erpnext_read.schedule_request, W2.22). The runner never calls ERPNext: a job with no recorded read-back is
  "not run".

Inputs are the eval files: every evals/mock.vN.json, and the highest version of rates.mock, prelims.mock and
recorded/erpnext.mock. A job an option cannot run or score is a "not run" row with a short reason, never dropped.
Outputs go to --out (default runs/, git-ignored): <option>/<job>.estimate.json (pounds), run.json (inputs with
sha256, every job's status and full problems) and sheet.md or sheet.csv (% only, the same text as printed).
Same inputs, same bytes.

Exit codes: 0 the run is written (scores, and "not run" rows, are results, not failures: the runner does not use
ADR 0020's 3); 1 no job could be read (nothing written); 2 --out is inside the eval files. Design:
architecture/design/evals.md#runner.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from builders_estimate.bill import price_with_mapping
from builders_estimate.engine import EngineError, dumps, option_name, price
from builders_estimate.erpnext_read import quotation_to_estimate, schedule_request
from builders_estimate.evals import check_job
from builders_estimate.schedule import price_with_scope
from builders_estimate.schema import check_estimate, load_json
from builders_estimate.score import score
from builders_estimate.sheet import NotRun, Row, csv_text, markdown

ROOT = Path(__file__).resolve().parents[2]
EVALS = ROOT / "evals"
RUNS = ROOT / "runs"
OPTIONS = {key: option_name(key) for key in ("d3", "d2")}   # the one naming rule (engine.py)
SPLIT = "mock"
VERSIONED = re.compile(r"^(?P<stem>.+)\.v(?P<n>\d+)\.json$")


def versions(folder: Path, stem: str) -> list[Path]:
    """Files <stem>.vN.json in folder, oldest first (by N, not by name: v10 after v9)."""
    found = []
    for p in folder.glob(f"{stem}.v*.json") if folder.is_dir() else []:
        m = VERSIONED.match(p.name)
        if m and m["stem"] == stem:
            found.append((int(m["n"]), p))
    return [p for _, p in sorted(found)]


def latest(folder: Path, stem: str) -> Path | None:
    v = versions(folder, stem)
    return v[-1] if v else None


def mapping_file(folder: Path, job: str) -> tuple[Path | None, str]:
    """The mapping file for a job: <job>.<tag>.vN.json with the highest N. Returns (path, "") or (None, reason);
    (None, "") when there is none. Two tags at the same highest N is a problem, not a guess."""
    found: dict[int, list[Path]] = {}
    for p in folder.glob(f"{job}.*.v*.json") if folder.is_dir() else []:
        m = VERSIONED.match(p.name)
        if m and m["stem"].count(".") == 1:
            found.setdefault(int(m["n"]), []).append(p)
    if not found:
        return None, ""
    top = sorted(found[max(found)])
    if len(top) > 1:
        return None, f"more than one mapping file at v{max(found)}: {', '.join(p.name for p in top)}"
    return top[0], ""


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Inputs:
    """The eval files one run reads, and their sha256 (relative to the evals folder)."""

    def __init__(self, evals: Path):
        self.evals = evals
        self.read: dict[str, str] = {}
        self.problems: list[str] = []
        self.jobs: list[tuple[dict, str]] = []     # (job, the mock file it came from)
        self.bad_jobs: dict[str, str] = {}         # job id -> why it cannot run at all
        for p in versions(evals, "mock"):
            self._load_mock(p)
        if not versions(evals, "mock"):
            self.problems.append(f"no mock.vN.json in {evals}")
        self.rates_path = latest(evals, "rates.mock")
        self.prelims_path = latest(evals, "prelims.mock")
        self.recorded_path = latest(evals / "recorded", "erpnext.mock")
        self.rates = self._load(self.rates_path)
        self.prelims = self._load(self.prelims_path)
        self.recorded = self._load(self.recorded_path)

    def _rel(self, p: Path) -> str:
        return p.relative_to(self.evals).as_posix()

    def _load(self, p: Path | None) -> dict | None:
        if p is None:
            return None
        self.read[self._rel(p)] = sha256(p)
        try:
            return load_json(p)
        except (OSError, ValueError) as e:
            self.problems.append(f"{self._rel(p)}: cannot read ({e})")
            return None

    def _load_mock(self, p: Path) -> None:
        doc = self._load(p)
        jobs = doc.get("jobs") if isinstance(doc, dict) else None
        if not isinstance(jobs, list):
            self.problems.append(f"{self._rel(p)}: no jobs list")
            return
        for job in jobs:
            if not isinstance(job, dict) or "id" not in job:
                self.problems.append(f"{self._rel(p)}: a job with no id")
                continue
            first = next((src for j, src in self.jobs if j["id"] == job["id"]), None)
            if first is not None:  # never one job's estimate written over another's: neither runs
                why = f"job id {job['id']} is in {first} and in {self._rel(p)}: ids must be unique"
                self.problems.append(why)
                self.bad_jobs[job["id"]] = why
                continue
            self.jobs.append((job, self._rel(p)))
            problems = check_job(job)
            if problems:
                self.bad_jobs[job["id"]] = f"{len(problems)} problem(s) in {self._rel(p)}; see run.json"
                self.problems += problems

    def mapping(self, job: str, folder: str = "mappings") -> tuple[dict | None, str, str]:
        """(mapping, its file, "") or (None, "", reason); (None, "", "") when the job has no mapping file. folder
        "scopes" for a case C scope file."""
        path, why = mapping_file(self.evals / folder, job)
        if path is None:
            return None, "", why
        return self._load(path), self._rel(path), ""


def _checked(est: dict) -> tuple[dict | None, list[str]]:
    """Round-trip through JSON text (as written to disk) and check the estimate."""
    est = json.loads(dumps(est), parse_float=Decimal)
    problems = check_estimate(est)
    return (None, problems) if problems else (est, [])


def run_d3(job: dict, inp: Inputs) -> tuple[dict | None, str, list[str]]:
    """Price one job with the engine. Returns (estimate, how, []) or (None, short reason, problems)."""
    if inp.rates is None:
        return None, "no rate library rates.mock.vN.json", []
    if inp.prelims is None:
        return None, "no prelims file prelims.mock.vN.json", []
    if job["id"] not in (inp.prelims.get("jobs") or {}):
        return None, f"no prelims for {job['id']} in {inp._rel(inp.prelims_path)}", []
    if "schedule" in job:
        return _run_d3_schedule(job, inp)
    req, how = job["request"], "request's own mapping"
    try:
        if job["case"] == "B":
            mapping, where, why = inp.mapping(job["id"])
            if why:
                return None, why, []
            if mapping is not None:
                est = price_with_mapping(req, mapping, inp.rates, inp.prelims, OPTIONS["d3"])
                how = f"mapping file {where}"
            elif not req["mapping"] and not req["unpriced"]:
                return None, "no mapping file and the bill has no mapping", []
            else:
                est = price(req, inp.rates, inp.prelims, OPTIONS["d3"])
        else:
            est = price(req, inp.rates, inp.prelims, OPTIONS["d3"])
    except EngineError as e:
        return None, "engine or mapping problems; see run.json", [str(e)]
    est, problems = _checked(est)
    return (est, how, []) if est else (None, "estimate fails the checks; see run.json", problems)


def _run_d3_schedule(job: dict, inp: Inputs) -> tuple[dict | None, str, list[str]]:
    """A case C job with a schedule: price through its scope file, or not run if it has none."""
    scope, where, why = inp.mapping(job["id"], "scopes")
    if why:
        return None, why, []
    if scope is None:
        return None, "no scope file for the schedule (evals/scopes/)", []
    try:
        est = price_with_scope(job["schedule"], scope, inp.rates, inp.prelims, OPTIONS["d3"])
    except EngineError as e:
        return None, "engine or scope problems; see run.json", [str(e)]
    est, problems = _checked(est)
    return (est, f"scope file {where}", []) if est else (None, "estimate fails the checks; see run.json", problems)


def run_d2(job: dict, inp: Inputs) -> tuple[dict | None, str, list[str]]:
    """Read one job's recorded ERPNext quotation back into estimate.json."""
    rec = inp.recorded
    if rec is None:
        return None, "no recorded ERPNext read-backs (recorded/erpnext.mock.vN.json)", []
    q = (rec.get("jobs") or {}).get(job["id"])
    if q is None:
        return None, "no recorded ERPNext read-back for this job", []
    reader = rec.get("reader") or {}
    prefix, prelims_items = reader.get("prefix", ""), tuple(reader.get("prelims_items", ["PRELIMS"]))
    request = job.get("request")
    if "schedule" in job:
        request, problems = schedule_request(job["schedule"], q, prefix, prelims_items)
        if request is None:
            return None, "read-back problems; see run.json", problems
    est, problems = quotation_to_estimate(q, request, rec.get("option", OPTIONS["d2"]), prefix=prefix,
                                          prelims_items=prelims_items)
    if est is None:
        return None, "read-back problems; see run.json", problems
    est, problems = _checked(est)
    how = f"recorded read-back {inp._rel(inp.recorded_path)}" + (", blind" if job["id"] in rec.get("blind", []) else "")
    return (est, how, []) if est else (None, "estimate fails the checks; see run.json", problems)


RUNNERS = {"d2": run_d2, "d3": run_d3}
HUNDREDTH = Decimal("0.01")


def score_record(s) -> dict:
    """A JobScore as % to two places and counts (the sheet shows one place): for run.json and tests."""
    def p(x):
        return None if x is None else str(x.quantize(HUNDREDTH, rounding=ROUND_HALF_UP))
    return {"price_delta_pct": p(s.price_delta_pct), "matched": s.matched, "missed": s.missed,
            "missed_value_pct": p(s.missed_value_pct), "extra": s.extra, "extra_value_pct": p(s.extra_value_pct),
            "rate_delta_pct": p(s.rate_delta_pct), "qty_delta_pct": p(s.qty_delta_pct),
            "unit_mismatch": list(s.unit_mismatch)}


def run(evals: Path = EVALS, options: tuple[str, ...] = ("d2", "d3")) -> tuple[list, list[dict], dict, Inputs]:
    """Run the options over every mock job. Returns (sheet rows, per-job log, {(option, job): estimate}, inputs).
    Writes nothing."""
    inp = Inputs(evals)
    rows, log, estimates = [], [], {}
    for key in options:
        option = OPTIONS[key]
        for job, source in sorted(inp.jobs, key=lambda js: js[0]["id"]):
            jid, case = job["id"], job.get("case", "?")
            entry = {"option": option, "job": jid, "case": case, "from": source}
            if jid in inp.bad_jobs:
                est, how, problems = None, inp.bad_jobs[jid], []
            else:
                est, how, problems = RUNNERS[key](job, inp)
            if est is not None:
                try:
                    s = score(est, job["sent"], job.get("matches") or None)
                except ValueError as e:
                    est, how, problems = None, "cannot score; see run.json", [str(e)]
            if est is None:
                rows.append(NotRun(option, jid, case, SPLIT, how))
                log.append(entry | {"status": "not run", "reason": how, "problems": problems})
                continue
            rows.append(Row(s, SPLIT))
            estimates[(key, jid)] = est
            log.append(entry | {"status": "scored", "how": how, "estimate": f"{key}/{jid}.estimate.json",
                                "score": score_record(s)})
    return rows, log, estimates, inp


def write(out: Path, sheet: str, name: str, log: list[dict], estimates: dict, inp: Inputs) -> None:
    """Write the run folder: estimates (pounds), run.json, the sheet. Same inputs, same bytes."""
    for (key, jid), est in sorted(estimates.items()):
        (out / key).mkdir(parents=True, exist_ok=True)
        (out / key / f"{jid}.estimate.json").write_text(dumps(est))
    record = {"schema": "run.v1", "note": "eval runner output (W2.12); the estimates in this folder hold pounds: "
                                          "keep the folder out of git",
              "evals": {k: inp.read[k] for k in sorted(inp.read)}, "input_problems": inp.problems, "jobs": log}
    (out / "run.json").write_text(json.dumps(record, indent=1, ensure_ascii=False) + "\n")
    (out / name).write_text(sheet)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.run", description=__doc__.split("\n")[0])
    ap.add_argument("--option", default="all", choices=["d3", "d2", "all"])
    ap.add_argument("--evals", default=str(EVALS), help="the eval files folder (default: evals/)")
    ap.add_argument("--out", default=str(RUNS), help="where to write the run (default: runs/, git-ignored)")
    ap.add_argument("--csv", action="store_true", help="CSV instead of a Markdown table")
    a = ap.parse_args(argv)
    evals, out = Path(a.evals).resolve(), Path(a.out).resolve()
    if out == evals or evals in out.parents:
        print("--out is inside the eval files folder: inputs are never written", file=sys.stderr)
        return 2
    rows, log, estimates, inp = run(evals, ("d2", "d3") if a.option == "all" else (a.option,))
    if not rows:
        for p in inp.problems or ["no jobs found"]:
            print(f"- {p}", file=sys.stderr)
        return 1
    sheet = csv_text(rows) if a.csv else markdown(rows)
    out.mkdir(parents=True, exist_ok=True)
    write(out, sheet, "sheet.csv" if a.csv else "sheet.md", log, estimates, inp)
    print(sheet, end="")
    n = sum(e["status"] == "not run" for e in log)
    print(f"{len(log) - n} scored, {n} not run; run written to {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
