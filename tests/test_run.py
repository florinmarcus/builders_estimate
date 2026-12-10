"""Tests for the eval runner (W2.12): mock files in, one score sheet out, % only; not-run rows; same bytes twice."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from builders_estimate import run as runner
from builders_estimate.sheet import NotRun, Row

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"

# d3 rate deltas moved with ADR 0026 (3 dp rates vs the sent 2 dp rates).
# Recorded in architecture/design/engine.md, priced-bill.md (blind test), schedule.md (blind test) and direction2.md,
# % to two places:
# (price delta, matched, missed, extra, missed value, rate delta, qty delta)
RECORDED = {
    ("d3", "J-002"): ("0.00", 5, 0, 0, "0.00", "0.01", None),
    ("d3", "J-003"): ("-0.75", 5, 0, 0, "0.00", "0.01", "0.00"),
    ("d3", "J-004"): ("-5.16", 5, 0, 0, "0.00", "0.02", "0.00"),
    ("d3", "J-005"): ("-12.65", 5, 2, 0, "14.12", "0.02", None),
    ("d3", "J-006"): ("-30.94", 5, 3, 0, "36.14", "0.00", None),
    ("d3", "J-007"): ("-0.37", 6, 0, 0, "0.00", "0.01", None),
    ("d3", "J-008"): ("-45.07", 4, 4, 0, "51.92", "0.00", "0.00"),
    ("d3", "J-009"): ("-25.29", 6, 2, 0, "32.10", "0.01", "0.00"),
    ("d2", "J-002"): ("0.05", 5, 0, 0, "0.00", "0.03", None),
    ("d2", "J-003"): ("-0.75", 5, 0, 0, "0.00", "0.03", "0.00"),
    ("d2", "J-004"): ("-5.15", 5, 0, 0, "0.00", "0.03", "0.00"),
    # W2.22 blind ERPNext run (direction2.md#blind-run)
    ("d2", "J-005"): ("-16.41", 4, 3, 0, "19.42", "0.02", None),
    ("d2", "J-006"): ("-30.95", 5, 3, 0, "36.14", "0.00", None),
    ("d2", "J-007"): ("-3.71", 5, 1, 0, "4.40", "0.00", None),
    ("d2", "J-008"): ("-45.07", 4, 4, 0, "51.92", "0.01", "0.00"),
    ("d2", "J-009"): ("-25.29", 6, 2, 0, "32.10", "0.00", "0.00"),
}


@pytest.fixture(scope="module")
def result():
    return runner.run(EVALS)


def scores(log):
    key = {v: k for k, v in runner.OPTIONS.items()}
    return {(key[e["option"]], e["job"]): e for e in log}


def test_runner_reproduces_the_recorded_scores(result):
    _, log, _, inp = result
    assert inp.problems == []
    got = scores(log)
    for k, (price, matched, missed, extra, missed_v, rate, qty) in RECORDED.items():
        s = got[k]["score"]
        assert (s["price_delta_pct"], s["matched"], s["missed"], s["extra"], s["missed_value_pct"],
                s["rate_delta_pct"], s["qty_delta_pct"]) == (price, matched, missed, extra, missed_v, rate, qty), k
    # which input priced each d3 job
    assert got[("d3", "J-005")]["how"] == "mapping file mappings/J-005.blind.v1.json"
    assert got[("d3", "J-002")]["how"] == "mapping file mappings/J-002.mock.v1.json"
    assert got[("d3", "J-003")]["how"] == "request's own mapping"
    assert got[("d3", "J-008")]["how"] == "scope file scopes/J-008.blind.v1.json"
    assert got[("d2", "J-002")]["how"] == "recorded read-back recorded/erpnext.mock.v2.json"
    assert got[("d2", "J-008")]["how"] == "recorded read-back recorded/erpnext.mock.v2.json, blind"


def test_every_job_has_a_row_per_option(result):
    rows, log, estimates, _ = result
    jobs = {"J-002", "J-003", "J-004", "J-005", "J-006", "J-007", "J-008", "J-009"}
    assert len(rows) == len(log) == 16
    got = scores(log)
    assert {j for (_, j) in got} == jobs
    assert sum(isinstance(r, NotRun) for r in rows) == 0 and sum(isinstance(r, Row) for r in rows) == 16
    assert len(estimates) == 16
    assert {got[("d3", j)]["from"] for j in ("J-008", "J-009")} == {"mock.v3.json"}


def test_d2_without_a_recording_for_a_job_is_not_run(tmp_path):
    ev = copy_evals(tmp_path)
    rec = json.loads((ev / "recorded" / "erpnext.mock.v2.json").read_text())
    del rec["jobs"]["J-009"]
    (ev / "recorded" / "erpnext.mock.v3.json").write_text(json.dumps(rec))
    got = scores(runner.run(ev, ("d2",))[1])
    assert got[("d2", "J-009")]["status"] == "not run"
    assert got[("d2", "J-009")]["reason"] == "no recorded ERPNext read-back for this job"
    assert got[("d2", "J-008")]["status"] == "scored"


def test_sheet_is_percent_only(tmp_path):
    assert runner.main(["--out", str(tmp_path)]) == 0
    sheet = (tmp_path / "sheet.md").read_text()
    assert "£" not in sheet and "not run" not in sheet
    assert "| d3 v1 | J-006 | B | mock | -30.9% | 3, 36.1% | 0, 0.0% | 0.0% | n/a |  |" in sheet
    run_json = (tmp_path / "run.json").read_text()
    assert "£" not in run_json
    for line in sheet.splitlines()[2:]:  # no money: every number cell is a %, a count or n/a
        cells = [c.strip() for c in line.strip("|").split("|")]
        assert cells[4] in ("not run",) or cells[4].endswith("%")
    assert runner.main(["--out", str(tmp_path / "c"), "--csv"]) == 0
    assert "£" not in (tmp_path / "c" / "sheet.csv").read_text()


def test_output_is_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert runner.main(["--out", str(a)]) == 0
    assert runner.main(["--out", str(b)]) == 0
    files = sorted(p.relative_to(a) for p in a.rglob("*") if p.is_file())
    assert files == sorted(p.relative_to(b) for p in b.rglob("*") if p.is_file())
    assert len(files) == 18  # 16 estimates, run.json, sheet.md
    for f in files:
        assert (a / f).read_bytes() == (b / f).read_bytes(), f


def copy_evals(tmp_path):
    dst = tmp_path / "evals"
    shutil.copytree(EVALS, dst, ignore=shutil.ignore_patterns("results"))
    return dst


def test_missing_inputs_give_not_run_rows(tmp_path):
    ev = copy_evals(tmp_path)
    (ev / "mappings" / "J-006.blind.v1.json").unlink()  # blind bill, no mapping: d3 cannot price it
    for p in (ev / "recorded").glob("erpnext.mock.v*.json"):  # no recordings: every d2 job not run
        p.unlink()
    _, log, _, _ = runner.run(ev)
    got = scores(log)
    assert got[("d3", "J-006")]["status"] == "not run"
    assert got[("d3", "J-006")]["reason"] == "no mapping file and the bill has no mapping"
    assert all(got[("d2", j)]["status"] == "not run" for j in ("J-002", "J-003", "J-004"))
    assert "recorded/erpnext.mock.vN.json" in got[("d2", "J-002")]["reason"]
    assert got[("d3", "J-005")]["status"] == "scored"


def test_schedule_job_without_a_scope_file_or_with_a_bad_one_is_not_run(tmp_path):
    ev = copy_evals(tmp_path)
    (ev / "scopes" / "J-008.blind.v1.json").unlink()
    m = json.loads((ev / "scopes" / "J-009.blind.v1.json").read_text())
    m["items"][1]["qty"] = 54
    (ev / "scopes" / "J-009.blind.v2.json").write_text(json.dumps(m))
    _, log, _, _ = runner.run(ev, ("d3",))
    got = scores(log)
    assert got[("d3", "J-008")]["reason"] == "no scope file for the schedule (evals/scopes/)"
    assert got[("d3", "J-009")]["status"] == "not run"
    assert any("reads as 45, qty is 54" in p for p in got[("d3", "J-009")]["problems"])


def test_no_rates_and_a_bad_mapping_are_not_run_with_the_problems_kept(tmp_path):
    ev = copy_evals(tmp_path)
    m = json.loads((ev / "mappings" / "J-005.blind.v1.json").read_text())
    m["items"][0]["system"] = "EST-NOPE"
    (ev / "mappings" / "J-005.blind.v2.json").write_text(json.dumps(m))
    _, log, _, _ = runner.run(ev, ("d3",))
    got = scores(log)
    assert got[("d3", "J-005")]["status"] == "not run"
    assert any("EST-NOPE" in p for p in got[("d3", "J-005")]["problems"])
    (ev / "rates.mock.v1.json").unlink()
    _, log, _, _ = runner.run(ev, ("d3",))
    assert {e["reason"] for e in log} == {"no rate library rates.mock.vN.json"}


def test_two_mapping_files_at_the_same_version_are_a_problem_not_a_guess(tmp_path):
    folder = tmp_path / "mappings"
    folder.mkdir()
    for name in ("J-005.blind.v1.json", "J-005.blind.v2.json", "J-005.other.v2.json", "J-0050.x.v9.json"):
        (folder / name).write_text("{}")
    path, why = runner.mapping_file(folder, "J-005")
    assert path is None and "more than one mapping file at v2" in why
    (folder / "J-005.other.v2.json").unlink()
    assert runner.mapping_file(folder, "J-005") == (folder / "J-005.blind.v2.json", "")
    assert runner.mapping_file(folder, "J-009") == (None, "")


def test_not_run_rows_stay_out_of_held_out_summaries(result):
    from builders_estimate.sheet import table
    rows = [Row(r.score, "held-out") if isinstance(r, Row) else NotRun(r.option, r.job, r.case, "held-out", r.reason)
            for r in result[0]]
    summary = [c for c in table(rows) if c[1].startswith("all (")]
    d2_b = [c for c in summary if c[0] == "d2 erpnext v1" and c[2] == "B"]
    assert d2_b and d2_b[0][1] == "all (4 jobs)"  # J-002, J-005..J-007
    d2_c = [c for c in summary if c[0] == "d2 erpnext v1" and c[2] == "C"]
    assert d2_c and d2_c[0][1] == "all (3 jobs)"  # J-004, J-008, J-009
    rows = [r for r in result[0] if not (isinstance(r, Row) and r.score.job == "J-009")]
    rows.append(NotRun("d2 erpnext v1", "J-009", "C", "held-out", "not run: test"))
    rows = [Row(r.score, "held-out") if isinstance(r, Row) else NotRun(r.option, r.job, r.case, "held-out", r.reason)
            for r in rows]
    d2_c = [c for c in table(rows) if c[1].startswith("all (") and c[0] == "d2 erpnext v1" and c[2] == "C"]
    assert d2_c and d2_c[0][1] == "all (2 jobs)"  # the not-run row stays out


def test_versions_sort_by_number(tmp_path):
    for n in (1, 2, 10):
        (tmp_path / f"rates.mock.v{n}.json").write_text("{}")
    assert runner.latest(tmp_path, "rates.mock").name == "rates.mock.v10.json"


def test_out_inside_evals_is_refused():
    assert runner.main(["--out", str(EVALS / "x")]) == 2
    assert not (EVALS / "x").exists()


def test_exit_codes_scores_written_0_no_jobs_1(tmp_path, capsys):
    """The runner's own rule (evals.md, W2.20): 0 when it ran and wrote the sheet, even with "not run" rows or
    items not priced (they are scores, not a failure); 1 when no job could be read, nothing written."""
    empty = tmp_path / "evals"
    empty.mkdir()
    assert runner.main(["--evals", str(empty), "--out", str(tmp_path / "out")]) == 1
    assert "no mock.vN.json" in capsys.readouterr().err and not (tmp_path / "out").exists()


def test_command_line_runs_one_option(tmp_path):
    p = subprocess.run([sys.executable, "-m", "builders_estimate.run", "--option", "d2", "--out", str(tmp_path)],
                       capture_output=True, text=True, cwd=ROOT, env={"PYTHONPATH": str(ROOT / "src"),
                                                                       "PATH": "/usr/bin:/bin"})
    assert p.returncode == 0, p.stderr
    assert "d3 v1" not in p.stdout and p.stdout.count("d2 erpnext v1") == 8
    assert "8 scored, 0 not run" in p.stderr


def test_a_job_id_in_two_mock_files_is_refused_not_overwritten(tmp_path):
    """W2.16: a job id in mock.v1 and mock.v2 gave two rows and one estimate file written over the other."""
    ev = copy_evals(tmp_path)
    v1, v2 = ev / "mock.v1.json", ev / "mock.v2.json"
    doc = json.loads(v2.read_text())
    doc["jobs"].append(json.loads(v1.read_text())["jobs"][0])
    jid = doc["jobs"][-1]["id"]
    v2.write_text(json.dumps(doc))
    _, log, estimates, inp = runner.run(ev)
    why = f"job id {jid} is in mock.v1.json and in mock.v2.json: ids must be unique"
    assert why in inp.problems
    rows = [e for e in log if e["job"] == jid]
    assert len(rows) == len(runner.OPTIONS) and all(e["status"] == "not run" and e["reason"] == why for e in rows)
    assert not any(j == jid for _, j in estimates)
