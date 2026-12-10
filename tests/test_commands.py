"""Every command in src/builders_estimate/ (W2.25, P82): a missing input file gives a plain message and exit 1
(ADR 0020: an input has a problem), never a Python traceback. Mock eval files only."""
from pathlib import Path

import pytest
from test_pack import RATES, job_b

from builders_estimate import (app_client, bill, bill_xlsx, engine, erpnext_read, evals, intake, pack, run, schedule,
                               schema, score, takeoff, transcribe, xlsx)

ROOT = Path(__file__).resolve().parents[1]
MOCK1, MOCK3 = ROOT / "evals" / "mock.v1.json", ROOT / "evals" / "mock.v3.json"


def _cases(tmp: Path, m: str) -> dict:
    """Command -> (main, argv) with one missing input file m; every other input is a real mock file."""
    return {
        "score": (score.main, [m, m]),
        "score --matches": (score.main, [m, m, "--matches", m]),
        "erpnext_read": (erpnext_read.main, [m, str(MOCK1)]),
        "xlsx": (xlsx.main, [m, "-o", str(tmp / "o.xlsx")]),
        "engine": (engine.main, [str(MOCK1), "--job", "J-002", "--rates", m, "-o", str(tmp / "o.json")]),
        "bill": (bill.main, [str(MOCK1), "--job", "J-002", "--mapping", m, "--rates", str(RATES), "--check"]),
        "schedule": (schedule.main, [str(MOCK3), "--job", "J-008", "--scope", m, "--rates", str(RATES), "--check"]),
        "takeoff": (takeoff.main, ["lines", m]),
        "transcribe": (transcribe.main, ["check", m]),
        "bill_xlsx": (bill_xlsx.main, ["dump", m]),
        "evals": (evals.main, [m]),
        "schema": (schema.main, [m]),
        "intake": (intake.main, ["check", m]),
        "run": (run.main, ["--evals", m, "--out", str(tmp / "runs")]),
        "pack": (pack.main, lambda: [str(job_b(tmp)), "--rates", m, "-o", str(tmp / "out")]),
        "app_client": (app_client.main, ["lines", "J-1-R0", m]),
    }


NAMES = ["score", "score --matches", "erpnext_read", "xlsx", "engine", "bill", "schedule", "takeoff", "transcribe",
         "bill_xlsx", "evals", "schema", "intake", "run", "pack", "app_client"]


def test_every_command_is_swept(tmp_path):
    """A new command in src/builders_estimate/ (a file with def main) must join the sweep."""
    commands = {p.stem for p in (ROOT / "src" / "builders_estimate").glob("*.py") if "\ndef main(" in p.read_text()}
    assert sorted(NAMES) == sorted(_cases(tmp_path, "x"))
    assert {main.__module__.rsplit(".", 1)[1] for main, _ in _cases(tmp_path, "x").values()} == commands


@pytest.mark.parametrize("name", NAMES)
def test_missing_input_file_is_a_plain_message_and_exit_1(tmp_path, capsys, name):
    missing = str(tmp_path / "nope.json")
    main, argv = _cases(tmp_path, missing)[name]
    assert main(argv() if callable(argv) else argv) == 1
    got = capsys.readouterr()
    text = got.out + got.err
    assert "Traceback" not in text and "nope.json" in text
