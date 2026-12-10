"""Tests for the repo tools: the index check, where, next_id, and the project set-up (pyproject, src/ package).
The gates have their own file: tests/test_gates.py."""
import importlib
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import index  # noqa: E402
import next_id  # noqa: E402
import where  # noqa: E402


def _repo(tmp_path, doc_text):
    (tmp_path / "architecture/design").mkdir(parents=True)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/a.py").write_text('"""A."""\ndef run():\n    """Run it."""\n')
    (tmp_path / "architecture/flows.md").write_text("| Code | Doc |\n|---|---|\n| tools/a.py | architecture/design/x.md |\n")
    (tmp_path / "architecture/design/x.md").write_text(doc_text)
    index.write(tmp_path)
    return tmp_path


def test_index_check_passes_when_docs_name_real_functions(tmp_path):
    root = _repo(tmp_path, "# X\n\n`tools/a.py:run`\n")
    assert index.check(root) == []


def test_index_check_finds_a_missing_function_and_an_uncovered_file(tmp_path):
    root = _repo(tmp_path, "# X\n\n`tools/a.py:gone`\n")
    (root / "lib").mkdir()
    (root / "lib/b.py").write_text("x = 1\n")
    (root / "lib/c.sh").write_text("echo hi\n")
    index.write(root)
    problems = index.check(root)
    assert any("tools/a.py:gone" in p for p in problems)
    assert any("lib/b.py: no row" in p for p in problems)
    assert any("lib/c.sh: no row" in p for p in problems)                     # shell scripts are code too


def test_index_check_finds_a_new_code_file_with_no_row_of_its_own(tmp_path):
    """W2.16: catch-all rows (src/, tools/) made "every code file is in the flow map" never fail. Only tests/ and
    trial/ may have a folder row; a new file elsewhere fails, and so does any other folder row."""
    root = _repo(tmp_path, "# X\n")
    (root / "src/pkg").mkdir(parents=True)
    (root / "src/pkg/new.py").write_text("x = 1\n")
    (root / "trial").mkdir()
    (root / "trial/t.py").write_text("x = 1\n")
    (root / "architecture/flows.md").write_text("| Code | Doc |\n|---|---|\n| tools/a.py | architecture/design/x.md |\n"
                                                "| src/ | architecture/design/x.md |\n"
                                                "| trial/ | architecture/design/x.md |\n")
    index.write(root)
    problems = index.check(root)
    assert "src/pkg/new.py: no row in architecture/flows.md" in problems
    assert any("folder row src/ is not allowed" in p for p in problems)
    assert not any("trial/t.py" in p or "trial/ is not" in p for p in problems)


def test_index_check_finds_a_stale_map_and_a_missing_doc(tmp_path):
    root = _repo(tmp_path, "# X\n")
    (root / "tools/a.py").write_text('"""A, changed."""\n')
    assert any("out of date" in p for p in index.check(root))
    (root / "architecture/flows.md").write_text("| Code | Doc |\n|---|---|\n| tools/a.py | architecture/design/gone.md |\n")
    index.write(root)
    assert any("gone.md for tools/a.py does not exist" in p for p in index.check(root))


def test_index_records_mentions_adrs_and_what_tests_use(tmp_path):
    root = _repo(tmp_path, "# X\n\nSee tools/a.py and [0003](../../decisions/0003-x.md).\n")
    (root / "tests").mkdir()
    (root / "tests/test_a.py").write_text("import a\n\ndef test_run():\n    pass\n")
    idx = index.build(root)
    assert idx["docs"]["architecture/design/x.md"]["modules"] == ["tools/a.py"]
    assert idx["docs"]["architecture/design/x.md"]["adrs"] == ["0003"]
    assert idx["tests"]["tests/test_a.py"]["uses"] == ["tools/a.py"]
    assert index.dump(idx) == index.dump(index.build(root))                    # deterministic


def test_where_finds_the_flow_doc_for_code(tmp_path):
    root = _repo(tmp_path, "# X design\n\n## Running\n")
    found = where.find(index.build(root), "run", root)
    assert any("tools/a.py" in c for c in found["Code"])
    assert any("architecture/design/x.md" in d for d in found["Flow docs"])


def test_where_file_map_and_phrase(tmp_path):
    root = _repo(tmp_path, "# X\n\nThe push gate runs the checks.\n")
    m = where.file_map(index.build(root), "a.py")
    assert m[0].startswith("tools/a.py (3 lines)") and "run 2-3" in m[1]
    assert where.file_map(index.build(root), "nope.py") == ["no code file nope.py in the map"]
    assert where.phrase("push gate", root) == ["architecture/design/x.md:3: The push gate runs the checks."]
    assert where.phrase("ab", root) == []                                       # too short to search


def test_where_answers_for_this_repo():
    out = where.render(where.find(index.build(), "gates"))
    assert "architecture/design/loop.md" in out and "tools/gates.py" in out


def test_next_ids():
    assert re.fullmatch(r"\d{4}", next_id.next_adr())
    assert not list((ROOT / "decisions").glob(f"{next_id.next_adr()}-*.md"))
    p = next_id.next_p(history=False)
    assert re.fullmatch(r"P\d+", p) and f"| {p} |" not in (ROOT / "requirements" / "parking-lot.md").read_text()
    assert re.fullmatch(r"W1\.\d+", next_id.next_w("1", history=False))
    assert "(new area: W" in next_id.next_w(history=False)


def test_next_id_counts_removed_rows_from_history(tmp_path):
    (tmp_path / "requirements").mkdir()
    (tmp_path / "decisions").mkdir()
    lot = tmp_path / "requirements" / "parking-lot.md"
    g = lambda *a: subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q")
    lot.write_text("Next free: P3\n\n| P7 | old |\n")
    g("add", "-A")
    g("-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "P7: x")
    lot.write_text("Next free: P3\n")                                           # the row is gone, the number is not
    assert next_id.next_p(root=tmp_path) == "P8" and next_id.next_p(history=False, root=tmp_path) == "P3"
    assert next_id.next_adr(tmp_path) == "0001"


def test_pyproject_src_layout_and_dev_extras_match():
    cfg = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert cfg["tool"]["pytest"]["ini_options"]["pythonpath"] == ["src", "."]
    assert cfg["project"]["optional-dependencies"]["dev"] == cfg["dependency-groups"]["dev"]
    assert cfg["tool"]["uv"]["required-version"].lstrip("=") in (ROOT / ".github/workflows/ci.yml").read_text()
    pkg = importlib.import_module("builders_estimate")
    assert pkg.__doc__ and Path(pkg.__file__).parent == ROOT / "src" / "builders_estimate"
