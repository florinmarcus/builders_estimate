"""Job intake (W2.11): made-up packs built in temporary folders only. No real job, name or file is used."""
import datetime as dt
import hashlib
import json
from fractions import Fraction

import pytest

from builders_estimate import intake, schema
from builders_estimate.intake import IntakeError

TODAY = dt.date(2026, 12, 8)
SECRET = "Acme Interiors Tender Pack"          # a made-up folder name that must never reach the manifest
FILE = "Smith Street Level 2 BoQ.xlsx"         # a made-up file name that must never reach the manifest


def make_pack(store, name, files):
    folder = store / "packs" / name
    folder.mkdir(parents=True)
    for fname, text in files.items():
        (folder / fname).write_text(text)
    return folder


@pytest.fixture
def env(tmp_path):
    store, evals = tmp_path / "store", tmp_path / "evals"
    store.mkdir()
    evals.mkdir()
    (evals / "MANIFEST.json").write_text(json.dumps({"note": "test", "files": {}}))
    return store, evals


def run_add(store, evals, folder, case="B", received=None, sent="2026-09-20", **kw):
    return intake.add(folder, store=str(store), case=case, received=received or sent[:8] + "01", sent=sent,
                      evals=evals, today=TODAY, **kw)


def version(evals, n):
    return json.loads((evals / f"jobs.v{n}.json").read_text())


def test_file_kinds_and_case_guess():
    kinds = {n: intake.file_kind(n) for n in ["a.PDF", "b.dwg", "c.dxf", "d.xlsx", "e.csv", "f.docx", "g.msg",
                                               "h.eml", "i.zip", "j"]}
    assert kinds == {"a.PDF": "pdf", "b.dwg": "cad", "c.dxf": "cad", "d.xlsx": "sheet", "e.csv": "sheet",
                     "f.docx": "word", "g.msg": "email", "h.eml": "email", "i.zip": "other", "j": "other"}
    assert intake.guess_case([{"kind": "pdf"}, {"kind": "sheet"}]) == "B"
    assert intake.guess_case([{"kind": "pdf"}, {"kind": "cad"}]) == "A"


def test_next_id_range_skips_mock_and_fixture_ids():
    assert intake.next_id([]) == "J-101"
    assert intake.next_id(["J-002", "J-007", "J-901"]) == "J-101"
    assert intake.next_id(["J-101", "J-105", "J-103"]) == "J-106"
    with pytest.raises(IntakeError, match="no free"):
        intake.next_id(["J-899"])


def test_store_refused_inside_repo_or_git(tmp_path):
    with pytest.raises(IntakeError, match="no store"):
        intake.store_path(None, env={})
    with pytest.raises(IntakeError, match="inside this repo"):
        intake.store_path(str(intake.REPO / "evals"))
    repo = tmp_path / "other_repo"
    (repo / ".git").mkdir(parents=True)
    (repo / "jobs").mkdir()
    with pytest.raises(IntakeError, match="git work tree"):
        intake.store_path(str(repo / "jobs"))
    ok = tmp_path / "private"
    ok.mkdir()
    assert intake.store_path(None, env={intake.ENV: str(ok)}) == ok.resolve()


def test_pack_must_be_inside_store(env, tmp_path):
    store, evals = env
    outside = tmp_path / "loose"
    outside.mkdir()
    (outside / "a.pdf").write_text("x")
    with pytest.raises(IntakeError, match="inside the store"):
        run_add(store, evals, outside)


def test_add_writes_ids_hashes_and_no_names(env):
    store, evals = env
    folder = make_pack(store, SECRET, {FILE: "made-up bill", "drawing.pdf": "made-up drawing", ".DS_Store": "x"})
    lines = run_add(store, evals, folder)
    text = (evals / "jobs.v1.json").read_text()
    doc = json.loads(text)
    assert intake.check_manifest(doc) == [] and schema.check_file(evals / "jobs.v1.json") == []
    job = doc["jobs"][0]
    assert job["id"] == "J-101" and job["case"] == "B" and job["case_guess"] == "B"
    assert (job["received"], job["sent"], job["split"], job["burnt"]) == ("2026-09", "2026-09", "tuning", False)
    shas = sorted(hashlib.sha256(t.encode()).hexdigest() for t in ("made-up bill", "made-up drawing"))
    assert [f["sha256"] for f in job["files"]] == shas            # hidden file skipped
    assert {f["kind"] for f in job["files"]} == {"sheet", "pdf"}
    for leak in (SECRET, "Acme", "Smith", FILE, "BoQ", "drawing", "2026-09-20", "packs"):
        assert leak not in text and not any(leak in ln for ln in lines)
    assert "£" not in text
    index = json.loads((evals / "MANIFEST.json").read_text())["files"]
    assert index["jobs.v1.json"] == hashlib.sha256(text.encode()).hexdigest()
    side = json.loads((store / intake.SIDE).read_text())
    assert side["jobs"]["J-101"]["folder"] == f"packs/{SECRET}" and side["jobs"]["J-101"]["sent"] == "2026-09-20"


def test_case_must_be_given_by_a_person(env):
    store, evals = env
    folder = make_pack(store, "p1", {"a.pdf": "1"})
    with pytest.raises(IntakeError, match="give --case.*guess .* is A"):
        run_add(store, evals, folder, case=None)
    assert not (evals / "jobs.v1.json").exists()


def test_dry_run_writes_nothing(env):
    store, evals = env
    folder = make_pack(store, "p1", {"a.pdf": "1"})
    before = (evals / "MANIFEST.json").read_text()
    lines = run_add(store, evals, folder, case=None, dry_run=True)
    assert lines[0] == "dry run: nothing written" and any("J-101" in ln for ln in lines)
    assert not (evals / "jobs.v1.json").exists() and not (store / intake.SIDE).exists()
    assert (evals / "MANIFEST.json").read_text() == before


def test_same_pack_or_folder_refused(env):
    store, evals = env
    a = make_pack(store, "p1", {"a.pdf": "1"})
    run_add(store, evals, a)
    with pytest.raises(IntakeError, match="already as J-101"):
        run_add(store, evals, a)
    b = make_pack(store, "p1 copy", {"renamed.pdf": "1"})
    with pytest.raises(IntakeError, match="same files.*J-101"):
        run_add(store, evals, b)


def test_bad_dates_refused(env):
    store, evals = env
    folder = make_pack(store, "p1", {"a.pdf": "1"})
    with pytest.raises(IntakeError, match="before received"):
        run_add(store, evals, folder, received="2026-09-20", sent="2026-09-01")
    with pytest.raises(IntakeError, match="future"):
        run_add(store, evals, folder, received="2026-12-01", sent="2026-12-20")
    with pytest.raises(IntakeError, match="not a date"):
        run_add(store, evals, folder, sent="20 Sept")


def test_new_version_copies_and_leaves_old_untouched(env):
    store, evals = env
    run_add(store, evals, make_pack(store, "p1", {"a.pdf": "1"}), sent="2026-08-10")
    v1 = (evals / "jobs.v1.json").read_bytes()
    run_add(store, evals, make_pack(store, "p2", {"b.xlsx": "2"}), sent="2026-09-10")
    assert (evals / "jobs.v1.json").read_bytes() == v1
    v2 = version(evals, 2)
    assert v2["previous"] == "jobs.v1.json" and v2["previous_sha256"] == hashlib.sha256(v1).hexdigest()
    assert [j["id"] for j in v2["jobs"]] == ["J-101", "J-102"]
    assert intake.check_successor(json.loads(v1), v2) == []
    assert set(json.loads((evals / "MANIFEST.json").read_text())["files"]) == {"jobs.v1.json", "jobs.v2.json"}
    with pytest.raises(IntakeError, match="never edited"):
        intake.write_manifest(evals, v2)


def test_split_by_date_newest_third_per_case(env):
    store, evals = env
    dates = ["2026-03-01", "2026-01-01", "2026-06-01", "2026-02-01", "2026-05-01", "2026-04-01"]
    for n, d in enumerate(dates):
        run_add(store, evals, make_pack(store, f"b{n}", {"x.xlsx": f"b{n}"}), sent=d, queue=True)
    run_add(store, evals, make_pack(store, "a0", {"x.pdf": "a0"}), case="A", sent="2026-07-01")
    doc = version(evals, 1)
    split = {j["id"]: j["split"] for j in doc["jobs"]}
    # case B: 6 jobs, k = 2: the two newest by sent date (J-103 June, J-105 May); case A: one job, tuning only
    assert [i for i, s in split.items() if s == "held-out"] == ["J-103", "J-105"]
    assert split["J-107"] == "tuning"
    # stable: the same jobs and dates give the same split, whatever the queue order
    jobs = [{**j, "split": None} for j in doc["jobs"]]
    sent = {f"J-{101 + n}": d for n, d in enumerate(dates)} | {"J-107": "2026-07-01"}
    again = intake.assign_split(list(reversed(jobs)), sent, {j["id"] for j in jobs}, Fraction(1, 3))
    assert again == split


def test_tuning_never_becomes_held_out_and_held_out_can_drop(env):
    store, evals = env
    run_add(store, evals, make_pack(store, "p1", {"a.xlsx": "1"}), sent="2026-05-01")   # single: tuning
    run_add(store, evals, make_pack(store, "p2", {"a.xlsx": "2"}), sent="2026-04-01")   # older new job
    v2 = {j["id"]: j["split"] for j in version(evals, 2)["jobs"]}
    assert v2 == {"J-101": "tuning", "J-102": "tuning"}       # newest is J-101, which was tuning: falls short
    run_add(store, evals, make_pack(store, "p3", {"a.xlsx": "3"}), sent="2026-06-01")
    assert {j["id"]: j["split"] for j in version(evals, 3)["jobs"]}["J-103"] == "held-out"
    run_add(store, evals, make_pack(store, "p4", {"a.xlsx": "4"}), sent="2026-07-01")
    v4 = version(evals, 4)
    assert {j["id"]: j["split"] for j in v4["jobs"]} == {"J-101": "tuning", "J-102": "tuning", "J-103": "tuning",
                                                          "J-104": "held-out"}
    assert "held-out to tuning (newer jobs): J-103" in v4["change"]


def test_burnt_sticks(env):
    store, evals = env
    run_add(store, evals, make_pack(store, "p1", {"a.xlsx": "1"}), sent="2026-05-01", queue=True)
    run_add(store, evals, make_pack(store, "p2", {"a.xlsx": "2"}), sent="2026-06-01")
    assert {j["id"]: j["split"] for j in version(evals, 1)["jobs"]}["J-102"] == "held-out"
    with pytest.raises(IntakeError, match="not held-out"):
        intake.burn(["J-101"], store=str(store), evals=evals, today=TODAY)
    intake.burn(["J-102"], store=str(store), evals=evals, today=TODAY)
    v2 = {j["id"]: j for j in version(evals, 2)["jobs"]}
    assert v2["J-102"]["burnt"] and v2["J-102"]["split"] == "tuning" and version(evals, 2)["change"] == "burnt J-102"
    run_add(store, evals, make_pack(store, "p3", {"a.xlsx": "3"}), sent="2026-07-01")
    v3 = {j["id"]: j for j in version(evals, 3)["jobs"]}
    assert v3["J-102"]["burnt"] and v3["J-102"]["split"] == "tuning" and v3["J-103"]["split"] == "held-out"
    with pytest.raises(IntakeError, match="not held-out"):
        intake.burn(["J-102"], store=str(store), evals=evals, today=TODAY)
    old, new = version(evals, 2), version(evals, 3)
    unburnt = json.loads(json.dumps(new))
    unburnt["jobs"][1]["burnt"] = False
    assert "J-102: burnt cannot be undone" in intake.check_successor(old, unburnt)


def test_check_successor_and_manifest_catch_bad_edits(env):
    store, evals = env
    run_add(store, evals, make_pack(store, "p1", {"a.xlsx": "1"}), sent="2026-05-01", queue=True)
    run_add(store, evals, make_pack(store, "p2", {"a.xlsx": "2"}), sent="2026-06-01")
    old = version(evals, 1)
    new = json.loads(json.dumps(old))
    new.update(version=2, previous="jobs.v1.json", previous_sha256="0" * 64)
    new["jobs"][0].update(split="held-out", case="C")
    new["jobs"].pop()
    problems = intake.check_successor(old, new)
    assert "J-101: case changed" in problems and "J-102: dropped; a job is never removed" in problems
    assert "J-101: tuning cannot become held-out (it may have been looked at)" in problems
    bad = json.loads(json.dumps(old))
    bad["jobs"][0]["burnt"] = True
    bad["jobs"][1]["files"][0]["bytes"] = 99
    bad["jobs"][1]["folder"] = "Acme"
    assert any("unknown field 'folder'" in p for p in intake.check_manifest(bad))
    del bad["jobs"][1]["folder"]
    bad["jobs"][0]["split"] = "held-out"
    problems = intake.check_manifest(bad)
    assert "J-101: burnt, so it must be tuning" in problems and "J-102: pack_sha256 does not match its files" in problems


def test_changed_pack_refused_at_write(env):
    store, evals = env
    folder = make_pack(store, "p1", {"a.pdf": "1"})
    run_add(store, evals, folder, queue=True)
    (folder / "a.pdf").write_text("changed")
    with pytest.raises(IntakeError, match="missing or changed"):
        intake.write(store=str(store), evals=evals, today=TODAY)
    assert not (evals / "jobs.v1.json").exists()


def test_cli_add_and_check(env, capsys):
    store, evals = env
    folder = make_pack(store, SECRET, {FILE: "bill"})
    args = ["--store", str(store), "--evals", str(evals), "--received", "2026-09-01", "--sent", "2026-09-02"]
    assert intake.main(["add", str(folder), *args]) == 2
    assert "give --case" in capsys.readouterr().err
    assert intake.main(["add", str(folder), *args, "--case", "B", "--held-out-share", "1/4"]) == 0
    out = capsys.readouterr().out
    assert "J-101" in out and SECRET not in out and FILE not in out
    assert version(evals, 1)["held_out_share"] == "1/4"
    assert intake.main(["check", str(evals / "jobs.v1.json")]) == 0
    with pytest.raises(IntakeError, match="between 0 and 1"):
        intake.parse_share("3/2")


def test_cli_exit_codes_follow_adr_0020(env, capsys):
    """2: the command, an argument or a place is wrong; 1: a file read has a problem. Never a traceback."""
    store, evals = env
    folder = make_pack(store, "p1", {"a.pdf": "1"})
    common = ["--store", str(store), "--evals", str(evals)]
    dates = ["--received", "2026-09-01", "--sent", "2026-09-02"]
    assert intake.main(["add", str(folder), "--store", str(intake.REPO), "--evals", str(evals), "--case", "B",
                        *dates]) == 2
    assert "inside this repo" in capsys.readouterr().err
    assert intake.main(["add", str(store / "packs" / "nope"), *common, "--case", "B", *dates]) == 2
    assert "not an existing folder" in capsys.readouterr().err
    assert intake.main(["add", str(folder), *common, "--case", "B", "--received", "2026-9-1", "--sent",
                        "2026-09-02"]) == 2
    assert intake.main(["add", str(folder), *common, "--case", "B", *dates, "--queue"]) == 0
    (folder / "a.pdf").write_text("changed")
    capsys.readouterr()
    assert intake.main(["write", *common]) == 1
    assert "missing or changed" in capsys.readouterr().err
    assert intake.main(["check", str(evals / "jobs.v9.json")]) == 1
    err = capsys.readouterr().err
    assert err.startswith("cannot read:") and "Traceback" not in err
    (evals / "bad.json").write_text("{not json")
    assert intake.main(["check", str(evals / "bad.json")]) == 1
    assert capsys.readouterr().err.startswith("cannot read:")
