"""Load and check the mock eval jobs, evals/mock.vN.json (W2.4). Plain code, standard library only, no model.

One file holds every mock job in full: the request (request.v1), the estimate the firm "sent" (estimate.v1, made
up) and, for cases A and C, the matching table {"request item ref": "sent line ref"} (P20). Every check returns a
list of plain-English problems; an empty list means the file passed.

  python3 -m builders_estimate.evals [FILE.json]   # default evals/mock.v1.json; exit 1 on a problem

Design: architecture/design/evals.md.
"""
from __future__ import annotations

import sys
from pathlib import Path

from builders_estimate.schema import check_estimate, check_estimate_against_request, check_request, load_json

MOCK = Path(__file__).resolve().parents[2] / "evals" / "mock.v1.json"
JOB_KEYS = {"id", "case", "title", "request", "sent", "matches"}


def load_mock(path: str | Path = MOCK) -> dict:
    """Read a mock.vN.json file (numbers as Decimal). Check it with check_mock before use."""
    return load_json(path)


def check_job(job: dict) -> list[str]:
    """One mock job: request and sent pass their checks; id and case agree; the matching table resolves.
    Case B: the sent lines use the bill item refs, so they must match the request directly (no table). A blind
    case B job (mock.v2, W2.10) has an empty mapping and unpriced list: the bill as the main contractor sent it."""
    at = job.get("id", "?")
    if not isinstance(job, dict) or set(job) != JOB_KEYS:
        return [f"{at}: a job needs exactly the fields {', '.join(sorted(JOB_KEYS))}"]
    req = job["request"]
    blind = job["case"] == "B" and isinstance(req, dict) and req.get("mapping") == [] and req.get("unpriced") == []
    out = [f"{at} request: {p}" for p in check_request(req, mapped=not blind)]
    out += [f"{at} sent: {p}" for p in check_estimate(job["sent"])]
    if out:
        return out
    if job["sent"]["estimate"]["option"] != "sent":
        out.append(f"{at} sent: option should be 'sent'")
    head = job["request"]["request"]
    if (head["id"], head["case"]) != (job["id"], job["case"]):
        out.append(f"{at}: request says {head['id']} case {head['case']}, job says {job['id']} case {job['case']}")
    table = job["matches"]
    if not isinstance(table, dict) or not all(isinstance(v, str) for v in table.values()):
        return out + [f'{at} matches: should be one JSON object {{"item ref": "sent ref"}}']
    if job["case"] == "B":
        if table:
            out.append(f"{at} matches: case B matches by bill item number; leave the table empty")
        return out + [f"{at} sent: {p}" for p in check_estimate_against_request(job["sent"], job["request"])]
    if job["sent"]["estimate"]["case"] != job["case"]:
        out.append(f"{at} sent: case {job['sent']['estimate']['case']}, job says {job['case']}")
    items = {it["ref"] for it in job["request"]["items"]}
    lines = {ln["ref"] for ln in job["sent"]["lines"]}
    out += [f"{at} matches: {k} is not a request item" for k in table if k not in items]
    out += [f"{at} matches: {v} is not a sent line" for v in table.values() if v not in lines]
    if len(set(table.values())) != len(table):
        out.append(f"{at} matches: a sent line is matched more than once")
    return out


def check_mock(data: dict) -> list[str]:
    """The whole file: schema field, a note, unique job ids, every job checked."""
    if not isinstance(data, dict) or not str(data.get("schema", "")).startswith("mock.v"):
        return ["schema field should be mock.vN"]
    out = [] if data.get("note") else ["note: say the data is made up"]
    jobs = data.get("jobs")
    if not isinstance(jobs, list) or not jobs:
        return out + ["jobs: needs at least one job"]
    ids = [j.get("id") for j in jobs if isinstance(j, dict)]
    out += [f"jobs: id {i} is used more than once" for i in sorted({i for i in ids if ids.count(i) > 1})]
    for job in jobs:
        out += check_job(job) if isinstance(job, dict) else ["jobs: each job should be an object"]
    return out


def compare_to_key(mapping: dict, key: list[dict]) -> dict:
    """A mapping.v1 against the setter's answer key for one job (W2.10). Each key entry: item, expect (a system code
    or "unmapped"), also_ok (other answers taken as right), trap (why the item is hard, or null). Counts:
    right (mapped to an expected system), wrong (mapped, but not as expected), unmapped_right, unmapped_wrong (left
    unmapped where a system was expected), and per trap item whether it was caught."""
    got = {e["item"]: (e.get("system") if e["status"] == "mapped" else "unmapped") for e in mapping["items"]}
    out = {"right": 0, "wrong": 0, "unmapped_right": 0, "unmapped_wrong": 0, "misses": [], "traps": {}}
    for k in key:
        ans, ok = got.get(k["item"], "missing"), {k["expect"], *k.get("also_ok", [])}
        if ans == "unmapped":
            kind = "unmapped_right" if ans in ok else "unmapped_wrong"
        else:
            kind = "right" if ans in ok else "wrong"
        out[kind] += 1
        if ans not in ok:
            out["misses"].append({"item": k["item"], "expect": k["expect"], "got": ans})
        if k.get("trap"):
            out["traps"][k["item"]] = ans in ok
    return out


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    path = args[0] if args else MOCK
    try:
        problems = check_mock(load_mock(path))
    except (OSError, ValueError) as e:
        problems = [f"cannot read: {e}"]
    print(f"{path}: {'ok' if not problems else f'{len(problems)} problem(s)'}")
    for p in problems:
        print(f"  - {p}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
