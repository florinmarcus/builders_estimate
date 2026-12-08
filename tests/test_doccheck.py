"""The advisory model check (tools/doccheck.py). Never blocks; logs counts and short issues only; skips without
claude or on timeout; the child run has hooks off and no tools. A fake runner stands in for `claude -p`. Ported from
planning-harvest's tests."""
import importlib.util
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("doccheck", ROOT / "tools" / "doccheck.py")
doccheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(doccheck)

INDEX = {"docs": {"architecture/design/trial.md": {"modules": ["trial/estimate_model.py"],
                                                   "refs": [["trial/estimate_model.py", "total"]]},
                  "architecture/design/loop.md": {"modules": ["tools/gates.py", "trial/estimate_model.py"]},
                  "architecture/design/other.md": {"modules": ["tools/index.py"]},
                  "requirements/status.md": {"modules": ["tools/gates.py"]}}}


def test_flows_for_changed_code_strongest_first():
    got = doccheck.flows_for(["trial/estimate_model.py", "tools/gates.py", "README.md"], INDEX)
    assert [d for d, _ in got] == ["architecture/design/loop.md", "architecture/design/trial.md"]   # 2 each; ties by name
    assert doccheck.flows_for(["README.md", "tests/test_x.py"], INDEX) == []
    assert len(doccheck.flows_for(["trial/estimate_model.py", "tools/gates.py", "tools/index.py"], INDEX)) == 2


def test_parse_keeps_three_short_issues():
    match, issues = doccheck.parse('noise {"match": false, "issues": ["a", "b", "c", "d"]} tail')
    assert match is False and issues == ["a", "b", "c"]
    assert doccheck.parse("no json") == (None, [])
    assert doccheck.parse('{"match": "yes"}')[0] is None


def test_ask_runs_claude_without_hooks_or_tools():
    seen = {}

    def runner(cmd, **kw):
        seen.update(cmd=cmd, env=kw["env"], timeout=kw["timeout"], cwd=kw["cwd"])
        return subprocess.CompletedProcess(cmd, 0, stdout='{"match": true, "issues": []}', stderr="")
    status, out = doccheck.ask("p", runner=runner, which=lambda n: "/usr/bin/claude")
    assert status == "ok" and seen["env"]["BE_GATES_CHILD"] == "1" and seen["timeout"] == doccheck.TIMEOUT
    assert '"disableAllHooks": true' in seen["cmd"][seen["cmd"].index("--settings") + 1]
    assert "Bash" in seen["cmd"] and seen["cmd"][seen["cmd"].index("--model") + 1] == "haiku"
    assert str(ROOT) != seen["cwd"]                                          # not in the repo: no repo settings
    assert doccheck.ask("p", which=lambda n: None) == ("skipped", "claude not installed")

    def slow(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    assert doccheck.ask("p", runner=slow, which=lambda n: "/x")[0] == "timeout"


def test_check_logs_each_flow_and_summary_never_blocks(tmp_path, monkeypatch):
    def fake_git(*args):
        if args[:2] == ("diff", "--name-only"):
            return "tools/index.py\n"
        if args[0] == "diff":
            return "+ new line\n"
        if args[0] == "log":
            return "W2.1: model check\n"
        return ""
    monkeypatch.setattr(doccheck, "git", fake_git)
    monkeypatch.setattr(doccheck, "first_mermaid", lambda doc: "flowchart LR\n a --> b")

    def runner(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 0, stdout='{"match": false, "issues": ["step 3 is gone"]}', stderr="")
    log = tmp_path / "doccheck.jsonl"
    got = doccheck.check("a..b", runner=runner, which=lambda n: "/x", log=log, index=INDEX)
    assert len(got) == 1 and got[0]["flow"] == "architecture/design/other.md" and got[0]["item"] == "W2.1"
    row = json.loads(log.read_text().splitlines()[0])
    assert row["match"] is False and row["issues"] == ["step 3 is gone"] and row["model"] == "haiku"
    assert set(row) == {"date", "item", "flow", "match", "issues", "model", "seconds", "status", "prompt"}
    assert "may not match: step 3 is gone" in doccheck.summary(got)
    assert doccheck.summary([]) == ""


def test_prompt_is_a_versioned_file_with_the_three_slots():
    text = doccheck.PROMPT.read_text()
    assert doccheck.PROMPT.name.endswith(".v1.md")
    assert all(s in text for s in ("{flow}", "{diagram}", "{diff}"))
    text.format(flow="f", diagram="d", diff="x")                              # braces escaped


def test_tests_never_write_the_local_log(monkeypatch):
    """Only real pushes append to evals/results/doccheck.jsonl."""
    monkeypatch.delenv("BE_DOCCHECK_LOG", raising=False)
    assert doccheck.log_path() != doccheck.LOG                               # under pytest: a temp file
    before = doccheck.LOG.read_text() if doccheck.LOG.exists() else ""
    doccheck.record({"flow": "x"})
    assert (doccheck.LOG.read_text() if doccheck.LOG.exists() else "") == before
