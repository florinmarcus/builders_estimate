"""Tests for tools/takeoff_lib.py (no network)."""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import takeoff_lib  # noqa: E402


def test_pin_is_a_full_commit_id_and_folder_names_it():
    assert re.fullmatch(r"[0-9a-f]{40}", takeoff_lib.PIN)
    assert takeoff_lib.DEPS.name.endswith(takeoff_lib.PIN[:7])


def test_only_allowed_modules_can_be_used():
    with pytest.raises(ValueError):
        takeoff_lib.use("extract.house")  # model-based route, not allowed
    assert all(m.split(".")[0] in takeoff_lib.FOLDERS for m in takeoff_lib.ALLOWED)


def test_ensure_reuses_a_snapshot_of_the_same_pin(tmp_path):
    (tmp_path / "PIN").write_text(takeoff_lib.PIN + "\n")
    assert takeoff_lib.ensure(tmp_path) == tmp_path  # no git call needed
