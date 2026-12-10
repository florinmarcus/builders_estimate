"""Draft pack (src/builders_estimate/pack.py, W2.15): one command over a job folder writes the estimator's draft pack.
Job folders are built here in tmp folders from the mock eval files (J-002 case B with its mapping, J-008 case C with
its blind scope) and from the made-up take-offs of tests/test_takeoff.py (case A, case C fill). None is a real job."""
import hashlib
import json
from decimal import Decimal as D
from pathlib import Path

import pytest
from test_takeoff import HEAD_A, MAP_A, MAP_C, case_a_review, j008_review, to_xlsx

from builders_estimate import bill, pack, run, schedule, takeoff
from builders_estimate.engine import dumps
from builders_estimate.schema import load_json

ROOT = Path(__file__).resolve().parents[1]
EVALS = ROOT / "evals"
RATES = EVALS / "rates.mock.v1.json"
PRELIMS1, PRELIMS3 = EVALS / "prelims.mock.v1.json", EVALS / "prelims.mock.v3.json"


def _job(mock, job_id):
    return next(j for j in load_json(EVALS / mock)["jobs"] if j["id"] == job_id)


def _write(folder, files):
    folder.mkdir(parents=True, exist_ok=True)
    for name, doc in files.items():
        p = folder / name
        p.write_bytes(doc) if isinstance(doc, bytes) else p.write_text(dumps(doc))
    return folder


def job_b(tmp):
    return _write(tmp / "job-b", {"request.json": _job("mock.v1.json", "J-002")["request"],
                                  "mapping.json": load_json(EVALS / "mappings" / "J-002.mock.v1.json")})


def job_c(tmp, with_takeoff=False):
    files = {"schedule.json": _job("mock.v3.json", "J-008")["schedule"],
             "scope.json": load_json(EVALS / "scopes" / "J-008.blind.v1.json")}
    if with_takeoff:
        files |= {"review.v1.json": j008_review(), "mapping.json": MAP_C}
    return _write(tmp / ("job-ct" if with_takeoff else "job-c"), files)


def job_a(tmp, xlsx=False):
    files = {"mapping.json": MAP_A, "job.json": HEAD_A}
    files |= {"review.xlsx": to_xlsx(case_a_review())} if xlsx else {"review.v2.json": case_a_review()}
    return _write(tmp / ("job-ax" if xlsx else "job-a"), files)


def _hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.iterdir())}


def _run(job, out, prelims=None, *extra):
    argv = [str(job), "--rates", str(RATES), "-o", str(out), *extra]
    return pack.main(argv + (["--prelims", str(prelims)] if prelims else []))


def _net(path):
    return load_json(path)["totals"]["net_total"]


def _assert_pack(out, bill_copy=False):
    names = {p.name for p in out.iterdir()}
    want = {"estimate.xlsx", "estimate.json", "questions.txt", "quote.txt"} | ({"priced-bill.xlsx"} if bill_copy
                                                                                else set())
    assert names == want
    book = takeoff.read_workbook(out / "estimate.xlsx")
    assert all(rows[0][0].startswith("DRAFT") for rows in book.values())       # every sheet starts DRAFT
    assert (out / "quote.txt").read_text().startswith("DRAFT QUOTE - NOT SENT")
    assert (out / "questions.txt").read_text().startswith("DRAFT")
    if bill_copy:
        assert takeoff.read_workbook(out / "priced-bill.xlsx")["Priced bill"][0][0].startswith("DRAFT")


# ---- one per case: the pack exists, says DRAFT, and prices as the case's own command ---------------------------

def test_case_b_pack_equals_the_bill_command(tmp_path, capsys):
    job = job_b(tmp_path)
    before = _hashes(job)
    assert _run(job, tmp_path / "out", PRELIMS1) == 3  # ADR 0020: items not priced
    printed = capsys.readouterr().out
    _assert_pack(tmp_path / "out", bill_copy=True)
    assert _hashes(job) == before                                                # inputs never written
    assert bill.main([str(job / "request.json"), "--mapping", str(job / "mapping.json"), "--rates", str(RATES),
                      "--prelims", str(PRELIMS1), "-o", str(tmp_path / "b.json"), "--bill",
                      str(tmp_path / "b.xlsx")]) == 3  # same code as the pack
    assert _net(tmp_path / "out" / "estimate.json") == _net(tmp_path / "b.json") == D("36438.01")
    assert printed.startswith("DRAFT pack for J-002 (case B): net £36,438.01; 5 priced, 1 not priced "
                              "(0 to measure); 1 question")
    assert "Nothing is sent" in printed
    rows = takeoff.read_workbook(tmp_path / "out" / "priced-bill.xlsx")["Priced bill"]
    assert any(r and r[0] == "2/B/6" and str(r[-1]).startswith("NOT PRICED") for r in rows)


def test_case_c_pack_equals_the_schedule_command(tmp_path, capsys):
    job = job_c(tmp_path)
    assert _run(job, tmp_path / "out", PRELIMS3) == 3  # ADR 0020: items not priced
    printed = capsys.readouterr().out
    _assert_pack(tmp_path / "out")
    assert schedule.main([str(job / "schedule.json"), "--scope", str(job / "scope.json"), "--rates", str(RATES),
                          "--prelims", str(PRELIMS3), "-o", str(tmp_path / "c.json")]) == 3
    assert _net(tmp_path / "out" / "estimate.json") == _net(tmp_path / "c.json")
    assert "(case C)" in printed and "(3 to measure), 3 excluded" in printed
    qs = (tmp_path / "out" / "questions.txt").read_text()
    est = qs.split("For the estimator")[1]
    assert est.index("2.3: to measure:") < est.index("5.1: provisional:")      # to measure first


def test_case_c_with_a_takeoff_equals_the_takeoff_fill_command(tmp_path, capsys):
    job = job_c(tmp_path, with_takeoff=True)
    assert _run(job, tmp_path / "out", PRELIMS3) == 3  # ADR 0020: items not priced
    printed = capsys.readouterr().out
    _assert_pack(tmp_path / "out")
    assert takeoff.main(["fill", str(job / "review.v1.json"), "--schedule", str(job / "schedule.json"), "--scope",
                         str(job / "scope.json"), "--mapping", str(job / "mapping.json"), "--rates", str(RATES),
                         "--prelims", str(PRELIMS3), "-o", str(tmp_path / "t.json")]) == 3
    assert _net(tmp_path / "out" / "estimate.json") == _net(tmp_path / "t.json")
    assert "(0 to measure)" in printed                                           # 2.3, 3.2, 4.2 filled


@pytest.mark.parametrize("xlsx", [False, True])
def test_case_a_pack_equals_the_takeoff_price_command(tmp_path, capsys, xlsx):
    job = job_a(tmp_path, xlsx)
    assert _run(job, tmp_path / "out") == 3  # ADR 0020: items not priced
    printed = capsys.readouterr().out
    _assert_pack(tmp_path / "out")
    tk = job / ("review.xlsx" if xlsx else "review.v2.json")
    assert takeoff.main(["price", str(tk), "--job", "J-010", "--return-by", "2026-12-22", "--vat",
                         "domestic reverse charge", "--mapping", str(job / "mapping.json"), "--rates", str(RATES),
                         "-o", str(tmp_path / "a.json")]) == 3
    assert _net(tmp_path / "out" / "estimate.json") == _net(tmp_path / "a.json") == D("19519.74")
    assert printed.startswith("DRAFT pack for J-010 (case A): net £19,519.74; 6 priced, 2 not priced")


# ---- the case from the files ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("build", [job_b, job_c, lambda t: job_c(t, True), job_a])
def test_option_name_is_the_runners_in_every_case(tmp_path, capsys, build):
    """P83: a real job's row (from the pack) and the mock rows (from the runner) name the option the same way."""
    assert _run(build(tmp_path), tmp_path / "out") in (0, 3)
    assert load_json(tmp_path / "out" / "estimate.json")["estimate"]["option"] == run.OPTIONS["d3"] == "d3 v1"


def test_find_case(tmp_path):
    assert pack.find_case(job_b(tmp_path))[0] == "B"
    assert pack.find_case(job_c(tmp_path))[0] == "C"
    assert pack.find_case(job_a(tmp_path))[0] == "A"
    case, files = pack.find_case(job_c(tmp_path, with_takeoff=True))
    assert case == "C" and {"mapping.json", "take-off"} <= set(files)
    both = job_b(tmp_path)
    (both / "schedule.json").write_text((tmp_path / "job-c" / "schedule.json").read_text())
    (both / "scope.json").write_text((tmp_path / "job-c" / "scope.json").read_text())
    with pytest.raises(pack.PackError, match="give --case"):
        pack.find_case(both)
    assert pack.find_case(both, "B")[0] == "B"
    with pytest.raises(pack.PackError, match="but no take-off"):                 # B's mapping.json is not C's
        pack.find_case(both, "C")


@pytest.mark.parametrize("build, problem", [
    (lambda t: t / "nothing-here", "no such folder"),
    (lambda t: _write(t / "empty", {"notes.json": {}}), "cannot tell the case"),
    (lambda t: _write(t / "b", {"request.json": {}}), "case B needs mapping.json"),
    (lambda t: _write(t / "c", {"schedule.json": {}}), "case C needs scope.json"),
    (lambda t: _write(t / "a", {"review.v1.json": {}, "mapping.json": {}}), "case A needs job.json"),
    (lambda t: _write(t / "ct", {"schedule.json": {}, "scope.json": {}, "review.v1.json": {}}),
     "run map_takeoff.v1"),
    (lambda t: _write(t / "cm", {"schedule.json": {}, "scope.json": {}, "mapping.json": {}}), "but no take-off"),
])
def test_bad_folder_exit_2_and_nothing_written(tmp_path, capsys, build, problem):
    assert _run(build(tmp_path), tmp_path / "out") == 2
    assert problem in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("change, problem", [
    (lambda j: (j / "mapping.json").write_text(dumps({**load_json(j / "mapping.json"), "request": "J-099"})),
     "mapping is for J-099"),
    (lambda j: (j / "mapping.json").write_text("{not json"), "cannot read"),
    (lambda j: (j / "request.json").write_text(json.dumps({"schema": "request.v1"})), "request.json:"),
])
def test_bad_input_exit_1_and_nothing_written(tmp_path, capsys, change, problem):
    job = job_b(tmp_path)
    change(job)
    assert _run(job, tmp_path / "out", PRELIMS1) == 1
    err = capsys.readouterr().err
    assert err.startswith("no pack written") and problem in err
    assert not (tmp_path / "out").exists()


def test_bad_job_json_exit_1(tmp_path, capsys):
    job = job_a(tmp_path)
    (job / "job.json").write_text(json.dumps({"id": "J-010"}))
    assert _run(job, tmp_path / "out") == 1
    assert "job.json: needs id" in capsys.readouterr().err
    (job / "job.json").write_text(json.dumps({"id": "job ten", "return_by": "2026-13-40"}))
    assert _run(job, tmp_path / "out") == 1
    assert "job.json:" in capsys.readouterr().err


# ---- where the pack may go ------------------------------------------------------------------------------------------

def test_out_folder_rules(tmp_path, capsys):
    job = job_b(tmp_path)
    assert _run(job, job) == 2                                                   # the job folder itself
    assert "is the job folder" in capsys.readouterr().err
    for inside in (ROOT / "evals" / "pack-test", ROOT / "src" / "pack-test"):
        assert _run(job, inside) == 2
        assert "inside this repo's" in capsys.readouterr().err
        assert not inside.exists()
    rates_in_out = tmp_path / "rates-here"
    _write(rates_in_out, {"estimate.json": load_json(RATES)})
    assert pack.main([str(job), "--rates", str(rates_in_out / "estimate.json"), "-o", str(rates_in_out)]) == 2
    assert "would overwrite an input" in capsys.readouterr().err
    out = job / "pack"                                                           # a sub-folder of the job is fine
    assert _run(job, out, PRELIMS1) == 3  # ADR 0020: items not priced
    first = _hashes(out)
    assert _run(job, out, PRELIMS1) == 2                                         # an earlier pack is kept
    assert "--replace" in capsys.readouterr().err
    assert _run(job, out, PRELIMS1, "--replace") == 3  # ADR 0020: items not priced
    assert _hashes(out) == first                                                 # same inputs, same bytes


def test_questions_text_groups_main_contractor_first():
    est = {"estimate": {"request": "J-001", "case": "C"},
           "questions": [{"item": "1", "to": "estimator", "text": "provisional: x"},
                         {"item": "2", "to": "estimator", "text": "to measure: y"},
                         {"to": "main contractor", "text": "VAT?"}]}
    text = pack.questions_text(est)
    assert text.startswith("DRAFT")
    assert text.index("For the main contractor") < text.index("For the estimator")
    assert text.index("2: to measure") < text.index("1: provisional")
    assert pack.questions_text({**est, "questions": []}).count("- none") == 1


def test_exit_code_3_when_anything_is_not_priced():
    """ADR 0020 (W2.19): the pack exited 0 with items not priced; the engine exits 3. Now both do."""
    est = {"lines": [{"ref": "1"}, {"ref": "2"}], "assumptions": [], "questions": []}
    assert pack.exit_code(est) == 0
    assert pack.exit_code(est, {"priced": 2}) == 0
    assert pack.exit_code(est, {"priced": 1}) == 3                     # a rate of ours not written in their copy
    est["assumptions"] = [{"kind": "not priced", "item": "3", "text": "x"}]
    assert pack.exit_code(est) == 3
