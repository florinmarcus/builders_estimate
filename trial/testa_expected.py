"""Test A re-score against builders-takeoff's approved expected sets (W1.21; its ADR 0085/0086, plain judge).

Run with a read-only builders-takeoff checkout's Python, from that checkout:

  cd BT && uv run python /path/to/trial/testa_expected.py --expected EXP --memo MEMO.json \
      --run F-007:bidwright-r1:RUN/takeoff.csv --run F-012:oce-r1:RUN2/takeoff.csv ... [--control F-007:x:CSV@F-012]

EXP/F-0xx/expected.json (and expected-set.json, its approval marker) are copies from S3, outside git. The plain
judge joins on dictionary node + building + storey and bands the quantity (evals.expected_judge.join). A tool's
take-off is free text, so each line is first placed on dictionary nodes by builders-takeoff's own node placer
(evals.judge_node.place: the model, 3 votes, majority), on every node of the dictionary. The placements are kept
in MEMO (one file for every run and both tools): a line text is placed once and never again, so the mapping is
frozen and the same for every run. Building: the job's one building. Storey: none (building level), so the judge
sums over storeys on both sides. Prints counts only.
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path


def lines_of(csv_path: Path) -> list[dict]:
    rows = []
    for n, r in enumerate(csv.DictReader(open(csv_path, newline="")), start=2):
        try:
            q = float(r.get("quantity") or "")
        except ValueError:
            q = None
        rows.append({"ref": f"R{n}", "description": (r.get("description") or "")[:400], "unit": r.get("unit") or "",
                     "quantity": q, "section": r.get("section") or ""})
    return rows


def approved(exp_dir: Path, job: str) -> dict:
    """The job's expected set, refused unless its marker approves exactly this file."""
    exp_file = exp_dir / job / "expected.json"
    mark = json.loads((exp_dir / job / "expected-set.json").read_text())["jobs"][job]
    sha = hashlib.sha256(exp_file.read_bytes()).hexdigest()
    ok = mark.get("approved") and mark["approved"].get("expected_sha256") == sha == mark.get("expected_sha256")
    if not ok:
        raise SystemExit(f"{job}: expected set not approved for this file")
    return json.loads(exp_file.read_text()) | {"approved_by": mark["approved"]["by"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--expected", type=Path, required=True)
    ap.add_argument("--memo", type=Path, required=True)
    ap.add_argument("--run", action="append", default=[], help="JOB:LABEL:CSV  (score CSV against JOB)")
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args(argv)
    sys.path.insert(0, str(Path.cwd()))
    from evals import expected_judge as X
    from evals import expected_set as E
    from evals import judge as J
    from evals import judge_node as JN
    call = J.claude_call(a.model, 2.0, 300)
    memo = json.loads(a.memo.read_text()) if a.memo.exists() else {}
    for spec in a.run:
        job, label, path = spec.split(":", 2)
        exp = approved(a.expected, job)
        building = next(b for b in exp["buildings"] if b != "site")
        ours = lines_of(Path(path))
        places, memo, cost = JN.place(ours, call, memo, votes=3, firm=False)
        a.memo.write_text(json.dumps(memo, indent=0))            # frozen as soon as placed
        from evals import judge_nrm as N
        q = []
        for ln in ours:
            nodes = (places.get(N._key(ln)) or {}).get("nodes") or []
            node = nodes[0] if len(nodes) == 1 else None      # a line on two nodes cannot be split: left out
            if ln["quantity"] is None or not node or node.endswith("other"):
                continue
            q.append({"id": ln["ref"], "node": node, "building": building, "storey": None,
                      "unit": E.unit(ln["unit"]), "value": ln["quantity"]})
        res = X.join(exp, q)
        lc = res["line_counts"]
        print(json.dumps({"job": job, "run": label, "expected": f"approved by {exp['approved_by']}",
                          "firm_lines": res["firm_lines"], "rows": res["rows_n"], "bands_lines": lc,
                          "within_lines": res["lines"]["cum"], "ours_on_a_node": len(q), "ours_lines": len(ours),
                          "placing_cost_usd": cost}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
