"""Score test A take-offs (W1.21, ADR 0007). One judge per job, the same for every tool on that job.

  # first firm's jobs (F-0xx): builders-takeoff's pair judge, run with that repo's Python
  cd BT && uv run python /path/to/trial/testa_score.py --golden DRAWN --runs RUN [RUN ...]
  # second firm's jobs: our answer key v3 and golden/judge.py (plain code, no model)
  python3 trial/testa_score.py --key answer_key.v3.json --takeoff OUT/tool/takeoff.csv

BT is a read-only checkout of github.com/florinmarcus/builders_takeoff (never changed). DRAWN holds copies of the
jobs' drawings-only answer keys (S3 takeoff/bt-cloud/drawn-set-v2/F-0xx: takeoff.csv, columns.json, nrm-tags.json,
judge-memo.json), outside git. Each run folder holds F-0xx/plain/takeoff.csv (trial/testa.py writes takeoff.csv in
that shape). The judge refuses a golden folder without the approval marker of the drawings-only set (ADR 0073
there), which lives only on Florin's laptop. Here the check is skipped and the score says so
("approval_check": "skipped"). It calls Claude through `claude -p` (pair judge, 3 votes, plain counting).

The second firm's jobs have no drawings-only take-off; their answer keys (answer_key.v0 schema, version 3) are
scored by golden/judge.py: found = coverage count, quantity right = within 10%, on fit-a lines.
Prints counts only.
"""
import argparse
import csv
import json
import sys
from pathlib import Path


G_UNITS = {"m2", "m", "nr", "item", "sum", "week", "hr", "%"}   # golden/key.py UNITS; other units become None


def draft_from_csv(path: Path, job: str) -> dict:
    """A take-off CSV (section, description, quantity, unit) as a draft.v0 for golden/judge.py. No rates. Lump-sum
    spellings become "sum"; a unit the judge does not know becomes None (the line can still be found, not measured)."""
    unit = {"m²": "m2", "sqm": "m2", "m2": "m2", "lm": "m", "m": "m", "pcs": "nr", "nr": "nr", "no": "nr",
            "ea": "nr", "each": "nr", "item": "item", "sum": "sum", "m3": "m3", "wk": "week", "weeks": "week",
            "hrs": "hr", "hour": "hr", "hours": "hr", "sq m": "m2", "lin m": "m"}
    lines = []
    with open(path, newline="") as f:
        for n, r in enumerate(csv.DictReader(f), start=1):
            u = (r.get("unit") or "").strip().lower().replace(".", "")
            u = unit.get(u, u)
            if u in ("ls", "lsum", "lump", "lump sum", "ps", "prov"):
                u = "sum"
            lines.append({"line_id": f"L{n}", "section": r.get("section") or "", "storey": None, "type_code": None,
                          "description": r.get("description") or "", "unit": u if u in G_UNITS else None,
                          "qty": r.get("quantity") or None, "rate": None, "amount": None, "kind": "measured"})
    return {"schema": "draft.v0", "job": job, "lines": lines}


def score_key(key_path: Path, takeoff: Path) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "golden"))
    import judge as G
    key = json.loads(key_path.read_text())
    s = G.judge(key, draft_from_csv(takeoff, key["job"]))
    return {"judge": "golden/judge.py", "key_version": s["key_version"],
            "found": s["coverage"]["count"], "qty_right": s["qty_right"]["count"],
            "draft_lines": len(json.loads(json.dumps(draft_from_csv(takeoff, key["job"])))["lines"])}


def score_drawn(golden: Path, runs: list, model: str) -> None:
    sys.path.insert(0, str(Path.cwd()))
    from evals import drawn_set
    from evals import judge as J
    from evals import judge_flow as F
    drawn_set.require = lambda golden, job: None       # the approval marker is laptop-only (see above)
    call = J.claude_call(model, 2.0, 300)
    for run in runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and p.name.startswith("F-")):
            s = F.judge_job(golden, jd, call, 3, True)
            keep = {k: v for k, v in s.items() if isinstance(v, (int, float, str)) or v is None}
            print(json.dumps({"run": run.name, "job": jd.name, "approval_check": "skipped"} | keep), flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", type=Path)
    ap.add_argument("--runs", nargs="+", type=Path)
    ap.add_argument("--key", type=Path)
    ap.add_argument("--takeoff", type=Path)
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args(argv)
    if a.key:
        print(json.dumps(score_key(a.key, a.takeoff)))
    else:
        score_drawn(a.golden, a.runs, a.model)
    return 0


if __name__ == "__main__":
    sys.exit(main())
