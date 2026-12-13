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


def test_pin_is_the_commit_the_tag_names():
    """PIN is the commit builders-takeoff's tag (TAG, takeoff-house-api-v1.0.0) names. Read-only: the local
    clone's tag, else `git ls-remote` (writes nothing). Skipped when neither can be read."""
    import subprocess
    try:
        clone = takeoff_lib._clone()
    except RuntimeError:
        pytest.skip("no builders-takeoff clone")
    try:
        got = takeoff_lib._git("rev-parse", "--verify", "--quiet", f"refs/tags/{takeoff_lib.TAG}^{{commit}}",
                               cwd=clone).decode().strip()
    except subprocess.CalledProcessError:
        try:
            out = takeoff_lib._git("ls-remote", "origin", f"refs/tags/{takeoff_lib.TAG}",
                                   f"refs/tags/{takeoff_lib.TAG}^{{}}", cwd=clone).decode().split("\n")
        except subprocess.CalledProcessError:
            pytest.skip("cannot read builders-takeoff's tags")
        refs = dict(reversed(ln.split("\t")) for ln in out if ln.strip())
        got = refs.get(f"refs/tags/{takeoff_lib.TAG}^{{}}") or refs.get(f"refs/tags/{takeoff_lib.TAG}")
        if not got:
            pytest.skip(f"builders-takeoff has no tag {takeoff_lib.TAG}")
    assert got == takeoff_lib.PIN


def test_uv_lock_pins_the_same_commit_as_the_snapshot():
    # ADR 0006: the house API (uv, at the tag) and the research snapshot (git archive) must be the same commit
    lock = (Path(__file__).resolve().parents[1] / "uv.lock").read_text()
    assert f"rev=takeoff-house-api-v1.0.0#{takeoff_lib.PIN}" in lock or takeoff_lib.PIN in lock
    assert takeoff_lib.TAG == "takeoff-house-api-v1.0.0"
