"""The hard gates (tools/gates.py): commit messages start with an item ID; a push runs the checks and is blocked on
failure; each attempt leaves one process line; the CI drift warning names code changed without its doc. No real
pytest run here: a fake runner. Ported from planning-harvest's tests."""
import importlib.util
import itertools
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("gates", ROOT / "tools" / "gates.py")
gates = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gates)


@pytest.fixture(autouse=True)
def process_log_in_tmp(monkeypatch, tmp_path):
    monkeypatch.setenv("BE_PROCESS_LOG", str(tmp_path / "process.jsonl"))
    monkeypatch.delenv("BE_GATES_SKIP", raising=False)
    monkeypatch.delenv("BE_GATES_CHILD", raising=False)


def call(command):
    return json.dumps({"tool_name": "Bash", "tool_input": {"command": command}})


def test_commit_messages():
    for ok in ("W1.2: add the trial", "P7, W1.1: fix", "ADR 0002: record the choice", "W1.2b: part two",
               "Merge branch 'x'", "Revert \"W1.1: x\"", "Work plan: W2.1"):
        assert gates.message_ok(ok)[0], ok
    for bad in ("fix stuff", "W1: no number", "W1.2 no colon", "ADR 2: short", "", "Progress: x", "W1.2bc: x"):
        assert not gates.message_ok(bad)[0], bad


def test_commit_message_is_read_from_the_command():
    assert gates.commit_message('git commit -qm "W1.2: x\n\nbody"') == "W1.2: x\n\nbody"
    assert gates.commit_message("cd a && git add -A && git commit -m 'W1.2: y' && git push") == "W1.2: y"
    assert gates.commit_message("git commit --message='W1.2: z'") == "W1.2: z"
    assert gates.commit_message("git commit -F msg.txt") is None                    # not readable: allowed


def test_hook_blocks_a_bad_commit_and_allows_others():
    code, _, err = gates.hook(call('git commit -qm "tidy up"'))
    assert code == 2 and "item ID" in err
    assert gates.hook(call('git commit -qm "W1.0: set up"'))[0] == 0
    assert gates.hook(call('grep -n "git push" AGENTS.md'))[0] == 0               # not a git command
    assert gates.hook(call("ls -la")) == (0, "", "")
    assert gates.hook(call('BE_GATES_SKIP=1 git commit -qm "tidy up"'))[0] == 0  # emergency bypass
    assert gates.hook(json.dumps({"tool_name": "Read", "tool_input": {}}))[0] == 0
    assert gates.hook("not json")[0] == 0


def test_hook_mode_end_to_end_with_json_on_stdin(tmp_path):
    """The command Claude Code runs: exit 2 and a reason on stderr for a bad message, 0 for a good one."""
    env = {"PATH": "/usr/bin:/bin", "BE_PROCESS_LOG": str(tmp_path / "p.jsonl")}
    bad = subprocess.run([sys.executable, str(ROOT / "tools" / "gates.py"), "hook"], input=call('git commit -m "x"'),
                         capture_output=True, text=True, env=env)
    assert bad.returncode == 2 and "item ID" in bad.stderr
    good = subprocess.run([sys.executable, str(ROOT / "tools" / "gates.py"), "hook"],
                          input=call('git commit -m "W2.1: gates"'), capture_output=True, text=True, env=env)
    assert good.returncode == 0 and good.stderr == ""


def test_commit_msg_hook_reads_the_file(tmp_path):
    f = tmp_path / "MSG"
    f.write_text("# a comment line\nW2.1: gates\n")
    assert gates.main(["commit-msg", str(f)]) == 0
    f.write_text("tidy\n")
    assert gates.main(["commit-msg", str(f)]) == 1


class Runner:
    def __init__(self, fail=None):
        self.fail, self.calls, self.status = fail, [], ""

    def __call__(self, cmd, **kw):
        if cmd[:2] == ["git", "status"]:
            return subprocess.CompletedProcess(cmd, 0, stdout=self.status, stderr="")
        if cmd[0] == "git":                                       # head, upstream, pushed commits
            out = {"rev-parse": "a" * 40, "log": "W2.1: gates\nP16: x\nADR 0010: y"}.get(cmd[1], "")
            return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
        self.calls.append(cmd)
        name = "tests" if "pytest" in cmd else ("diagrams" if "tools/render_diagrams.py" in cmd else "index")
        code = 1 if name == self.fail else 0
        return subprocess.CompletedProcess(cmd, code, stdout="1 failed" if code else "ok", stderr="")


def test_push_runs_the_checks_and_blocks_on_failure():
    r = Runner()
    code, out, _ = gates.hook(call("git push -u origin x"), runner=r, advisory=lambda: "doc check: match")
    assert code == 0 and len(r.calls) == 3
    assert "pytest" in r.calls[0] and "tools/render_diagrams.py" in r.calls[1] and "tools/index.py" in r.calls[2]
    assert json.loads(out)["systemMessage"] == "doc check: match"                  # advisory, never blocks
    code, _, err = gates.hook(call("cd x && git push"), runner=Runner(fail="diagrams"), advisory=lambda: "")
    assert code == 2 and "diagrams failed" in err


def test_child_runs_never_recurse(monkeypatch):
    monkeypatch.setenv("BE_GATES_CHILD", "1")
    assert gates.hook(call('git commit -qm "bad"'))[0] == 0


def test_fails_closed_on_timeout_and_errors():
    def slow(cmd, **kw):
        if cmd[:2] == ["git", "status"]:
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        if cmd[0] == "git":
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        assert kw["timeout"] <= gates.BUDGET < 900                              # below the hook's own limit
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    ok, why = gates.run_checks({}, slow)
    assert not ok and "did not finish" in why

    def broken(cmd, **kw):
        if cmd[0] == "git":
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        raise OSError("no python")
    ok, why = gates.run_checks({}, broken)
    assert not ok and "could not run" in why
    t = itertools.chain([0] * 4, itertools.repeat(700))       # the budget runs out between steps
    ok, why = gates.run_checks({}, Runner(), clock=lambda: next(t))
    assert not ok and "longer than 600 s" in why
    code, _, err = gates.guarded_failure(call("git push origin x"), RuntimeError("boom"))
    assert code == 2 and "boom" in err
    assert gates.guarded_failure(call("ls -la"), RuntimeError("boom"))[0] == 0  # other commands never blocked


def test_no_tests_collected_is_not_a_failure():
    class Five(Runner):
        def __call__(self, cmd, **kw):
            got = super().__call__(cmd, **kw)
            return subprocess.CompletedProcess(cmd, 5, "no tests ran", "") if "pytest" in cmd else got
    assert gates.run_checks({}, Five())[0]


def test_dirty_tree_blocks_the_push():
    r = Runner()
    r.status = " M tools/index.py\n?? notes.txt\n"
    ok, why = gates.run_checks({}, r)
    assert not ok and "uncommitted changes (tools/index.py)" in why and r.calls == []
    r.status = "?? tests/test_new.py\n"
    assert "tests/test_new.py" in gates.run_checks({}, r)[1]
    r.status = "?? src/builders_estimate/new.py\n"
    assert not gates.run_checks({}, r)[0]
    r.status = "?? notes.txt\n"                                               # outside the code folders: fine
    assert gates.run_checks({}, r)[0]


def test_the_gate_logs_never_make_the_tree_dirty():
    r = Runner()
    r.status = " M process/session_x.jsonl\n M evals/results/doccheck.jsonl\n?? process/new.jsonl\n"
    assert gates.run_checks({}, r)[0]


def test_gate_logs_are_not_tracked():
    for f in ("evals/results/doccheck.jsonl", "process/.spool/x.jsonl", "sessions/.role"):
        out = subprocess.run(["git", "check-ignore", f], cwd=ROOT, capture_output=True, text=True)
        assert out.returncode == 0, f                                         # ignored: a push leaves the tree clean


def test_process_log_line_per_push_attempt(tmp_path):
    log = tmp_path / "process.jsonl"
    code, _, _ = gates.hook(call("git push"), runner=Runner(),
                            advisory=lambda: ("doc check: x", [{"flow": "a.md", "status": "ok", "match": False,
                                                                 "issues": ["one", "two"]}]))
    assert code == 0
    code, _, _ = gates.hook(call("git push"), runner=Runner(fail="index"), advisory=lambda: "")
    assert code == 2
    first, second = [json.loads(l) for l in log.read_text().splitlines()]
    assert first["blocked"] is None and first["items"] == ["W2.1", "P16", "ADR 0010"] and first["head"] == "a" * 40
    assert [c["check"] for c in first["checks"]] == ["uncommitted", "tests", "diagrams", "index"]
    assert all(c["ok"] for c in first["checks"]) and first["doccheck"]["flags"] == 1
    assert first["doccheck"]["flows"] == [{"flow": "a.md", "issues": 2, "status": "ok"}]
    assert second["blocked"].startswith("push blocked: index failed") and second["checks"][-1]["ok"] is False
    assert "gate_seconds" in second and second["session"]


def test_spool_keeps_the_tree_clean_and_the_next_commit_carries_it(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    g = lambda *a: subprocess.run(["git", *a], cwd=repo, check=True, capture_output=True, text=True).stdout
    g("init", "-q")
    (repo / ".gitignore").write_text("process/.spool/\n")
    (repo / "process").mkdir()
    (repo / "process" / "s1.jsonl").write_text('{"time": "earlier"}\n')
    g("add", "-A")
    g("-c", "user.email=t@example.invalid", "-c", "user.name=t", "commit", "-qm", "W2.1: start")
    monkeypatch.delenv("BE_PROCESS_LOG", raising=False)
    monkeypatch.setenv("BE_PROCESS_DIR", str(repo / "process"))
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "s1")
    gates.append_process({"time": "push 1", "blocked": None})                 # what a push attempt writes
    assert (repo / "process" / ".spool" / "s1.jsonl").exists()
    assert g("status", "--porcelain") == ""                                     # clean: nothing to commit or push
    assert gates.flush_spool(cwd=repo) == 1                                      # the commit hook moves it
    assert g("status", "--porcelain").strip() == "M  process/s1.jsonl"          # staged for that commit
    assert (repo / "process" / "s1.jsonl").read_text().splitlines()[-1] == '{"blocked": null, "time": "push 1"}'
    assert gates.flush_spool(cwd=repo) == 0                                      # nothing spooled twice


def test_no_spool_move_when_the_same_call_merges():
    assert gates.MOVES_TREE.search("git fetch -q origin x && git merge --no-edit FETCH_HEAD; git commit -q --no-edit")
    assert not gates.MOVES_TREE.search('git add -A && git commit -qm "W2.1: x"')


class FilesRunner(Runner):
    """The pushed range's files (git log --name-only)."""
    def __init__(self, files, fail=None):
        super().__init__(fail)
        self.files = files

    def __call__(self, cmd, **kw):
        if cmd[:2] == ["git", "log"] and "--name-only" in cmd:
            return subprocess.CompletedProcess(cmd, 0, stdout="\n".join(self.files), stderr="")
        return super().__call__(cmd, **kw)


def test_threads_files_must_pass_the_schema(tmp_path):
    (tmp_path / "sessions").mkdir()
    (tmp_path / "tools").mkdir()
    for f in ("sessions/schema.v1.json", "tools/threads.py"):
        (tmp_path / f).write_text((ROOT / f).read_text())
    good = {"role": "worker-a", "updated": "2026-12-08T08:00Z", "items": [
        {"id": "a", "kind": "promise", "with": "manager", "next": "report", "since": "2026-12-08", "ref": "W2.1"}]}
    (tmp_path / "sessions" / "worker-a.json").write_text(json.dumps(good))
    r = FilesRunner(["sessions/worker-a.json"])
    assert gates.threads_check(r, tmp_path) == (True, "")
    bad = dict(good, items=[dict(good["items"][0], kind="maybe")])
    (tmp_path / "sessions" / "worker-a.json").write_text(json.dumps(bad))
    triggered, why = gates.threads_check(r, tmp_path)
    assert triggered and "push blocked: a threads file breaks" in why and "maybe" in why
    assert gates.threads_check(FilesRunner(["src/x.py"]), tmp_path) == (False, "")


def test_checks_run_in_the_uv_environment_when_the_clone_has_one(tmp_path):
    has_uv = lambda name: "/usr/bin/uv"
    assert gates.python_cmd(tmp_path, has_uv) == [gates.sys.executable]          # no lock, no venv
    (tmp_path / "uv.lock").write_text("")
    assert gates.python_cmd(tmp_path, has_uv) == [gates.sys.executable]          # no venv yet
    (tmp_path / ".venv").mkdir()
    assert gates.python_cmd(tmp_path, has_uv) == ["uv", "run", "--frozen", "python"]
    assert gates.python_cmd(tmp_path, lambda name: None) == [gates.sys.executable]   # no uv on this machine


def test_drift_names_code_changed_without_its_doc():
    index = {"docs": {"architecture/design/trial.md": {"modules": ["trial/estimate_model.py"],
                                                       "refs": [["trial/erpnext_aws.py", "launch"]]},
                      "architecture/design/loop.md": {"modules": ["tools/gates.py"]},
                      "requirements/status.md": {"modules": ["tools/index.py"]}}}
    files = ["tools/gates.py", "architecture/design/loop.md", "trial/lonely.py", "tools/index.py"]
    assert gates.drift(files, index) == []         # gates: its doc changed; lonely: no doc; index: not an arch doc
    found = gates.drift(["trial/erpnext_aws.py", "tests/test_x.py"], index)
    assert found == [("trial/erpnext_aws.py", ["architecture/design/trial.md"])]


def test_install_writes_both_git_hooks(tmp_path):
    made = gates.install(tmp_path)
    assert [p.name for p in made] == ["commit-msg", "pre-push"]
    assert 'tools/gates.py" commit-msg "$1"' in made[0].read_text() and made[1].stat().st_mode & 0o111


def test_settings_wire_the_hook():
    s = json.loads((ROOT / ".claude" / "settings.json").read_text())
    hook = s["hooks"]["PreToolUse"][0]
    assert hook["matcher"] == "Bash" and "tools/gates.py\" hook" in hook["hooks"][0]["command"]
    assert hook["hooks"][0]["timeout"] > gates.BUDGET


def test_process_stats_sums_sessions(tmp_path):
    spec2 = importlib.util.spec_from_file_location("process_stats", ROOT / "tools" / "process_stats.py")
    ps = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(ps)
    a = [{"time": "2026-12-08T10:00", "head": "h1", "upstream": "u0", "items": ["W2.1"], "blocked": None,
          "gate_seconds": 17, "doccheck": {"flows": [{"flow": "m.md", "status": "ok", "issues": 2}]}},
         {"time": "2026-12-08T10:05", "head": "h2", "upstream": "u1", "items": ["W2.1"], "blocked": None,
          "gate_seconds": 18, "doccheck": {"flows": [{"flow": "m.md", "status": "ok", "issues": 0}]}},
         {"time": "2026-12-08T10:20", "head": "h3", "upstream": "u2", "items": ["W2.2"],
          "blocked": "push blocked: index failed (1 s): out of date", "gate_seconds": 2}]
    b = [{"time": "2026-12-08T11:00", "head": "x", "upstream": "y", "items": ["P16"],
          "blocked": "push blocked: uncommitted changes (tools/x.py)", "gate_seconds": 1},
         {"time": "2026-12-08T11:10", "head": "x2", "upstream": "y", "items": ["P16"], "blocked": None,
          "gate_seconds": 19, "doccheck": {"flows": [{"flow": "d.md", "status": "ok", "issues": 1}]}}]
    folder = tmp_path / "process"
    folder.mkdir()
    (folder / "s1.jsonl").write_text("\n".join(json.dumps(r) for r in a) + "\nnot json\n")
    (folder / "s2.jsonl").write_text("\n".join(json.dumps(r) for r in b) + "\n")
    s = ps.summary(ps.load(folder), ancestor=lambda up, head: not (head == "h1" and up == "u1"))
    assert s["push_attempts"] == 5 and s["passed"] == 3 and s["sessions"] == 2
    assert s["blocked"] == {"index": 1, "uncommitted changes": 1} and s["median_gate_seconds"] == 18
    assert s["retries_remote_moved"] == 1                     # h1 passed but did not reach the remote
    assert s["doccheck_flags"] == {"flagged": 2, "fixed_in_item": 1, "left": 1}
    assert "5 push attempts" in ps.text(s)
    assert ps.summary(ps.load(folder, since="2026-12-08T11:00"))["push_attempts"] == 2
