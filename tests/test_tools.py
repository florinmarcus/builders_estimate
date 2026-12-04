"""Tests for the repo tools: item-ID gate, push hook, index check, where."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import gates  # noqa: E402
import index  # noqa: E402
import where  # noqa: E402


def test_commit_needs_an_item_id():
    assert gates.commit_ok("W1.2: add the trial")
    assert gates.commit_ok("P7, W1.1: fix")
    assert gates.commit_ok("ADR 0002: record the choice")
    assert gates.commit_ok("Merge branch 'x'")
    assert not gates.commit_ok("fix stuff")
    assert not gates.commit_ok("W1: no number")


def test_hook_blocks_a_commit_without_an_id_and_passes_other_commands():
    code, why = gates.hook({"tool_input": {"command": 'git commit -m "tidy up"'}})
    assert code == 2 and "item ID" in why
    assert gates.hook({"tool_input": {"command": 'git commit -m "W1.0: set up"'}}) == (0, "")
    assert gates.hook({"tool_input": {"command": "ls -la"}}) == (0, "")


def _repo(tmp_path, doc_text):
    (tmp_path / "architecture/design").mkdir(parents=True)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/a.py").write_text('"""A."""\ndef run():\n    """Run it."""\n')
    (tmp_path / "architecture/flows.md").write_text("| Code | Doc |\n|---|---|\n| tools/ | architecture/design/x.md |\n")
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
    index.write(root)
    problems = index.check(root)
    assert any("tools/a.py:gone" in p for p in problems)
    assert any("lib/b.py: no row" in p for p in problems)


def test_where_finds_the_flow_doc_for_code(tmp_path):
    root = _repo(tmp_path, "# X design\n\n## Running\n")
    found = where.find(index.build(root), "run")
    assert any("tools/a.py" in c for c in found["Code"])
    assert any("architecture/design/x.md" in d for d in found["Flow docs"])
