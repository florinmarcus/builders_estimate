"""Score test A take-offs with builders-takeoff's judge as it is today (W1.21). Run with that repo's Python:

  cd BT && uv run python /path/to/trial/testa_score.py --golden DRAWN --runs OUT/bidwright-run OUT/oce-run

BT is a read-only checkout of github.com/florinmarcus/builders_takeoff (never changed). DRAWN is a copy of the
job's drawings-only answer key (S3 takeoff/bt-cloud/drawn-set-v2/F-0xx: takeoff.csv, columns.json, nrm-tags.json,
judge-memo.json), outside git. Each run folder holds F-0xx/plain/takeoff.csv (trial/testa.py writes takeoff.csv in
that shape).

The judge refuses a golden folder without the approval marker of the drawings-only set (ADR 0073 there), which
lives only on Florin's laptop. Here the check is skipped and the score says so ("approval_check": "skipped").
The judge calls Claude through `claude -p` (pair judge, 3 votes, plain counting), as in builders-takeoff.
Prints counts only: firm lines, found, quantity right.
"""
import argparse
import json
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--golden", required=True, type=Path)
    ap.add_argument("--runs", required=True, nargs="+", type=Path)
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(Path.cwd()))
    from evals import drawn_set
    from evals import judge as J
    from evals import judge_flow as F
    drawn_set.require = lambda golden, job: None       # the approval marker is laptop-only (see above)
    call = J.claude_call(a.model, 2.0, 300)
    for run in a.runs:
        for jd in sorted(p for p in run.iterdir() if p.is_dir() and p.name.startswith("F-")):
            s = F.judge_job(a.golden, jd, call, 3, True)
            keep = {k: v for k, v in s.items() if isinstance(v, (int, float, str)) or v is None}
            print(json.dumps({"run": run.name, "job": jd.name, "approval_check": "skipped"} | keep), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
