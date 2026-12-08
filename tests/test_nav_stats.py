"""Navigation counts (tools/nav_stats.py) from transcripts. Counts only: no message text, file names, commands, keys or links
reach the CSV or the summary. Windows paths work. Synthetic transcript lines only. Ported from planning-harvest's tests."""
import importlib.util
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("nav_stats", ROOT / "tools" / "nav_stats.py")
nav = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nav)

SECRET = "sk-ant-DO-NOT-LEAK https://claude.ai/secret-link private-name"


def line(t, kind, content, usage=None, mid="m"):
    msg = {"role": kind, "content": content}
    if usage:
        msg.update(usage=usage, id=mid)
    return json.dumps({"type": kind, "timestamp": f"2026-11-30T10:00:{t:02d}Z", "message": msg})


def tool(name, **inp):
    return {"type": "tool_use", "name": name, "input": inp}


U = {"input_tokens": 10, "output_tokens": 5, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 20}
TRANSCRIPT = "\n".join([
    line(0, "user", f"Please fix it {SECRET}"),
    line(5, "assistant", [tool("Read", file_path=r"C:\Users\x\builders_estimate\AGENTS.md")], U, "a1"),
    line(6, "assistant", [tool("Grep", pattern="secret")], U, "a1"),                       # same call id: once
    line(9, "assistant", [tool("Bash", command=f"sed -n 1,20p trial/estimate_model.py # {SECRET}")], U, "a2"),
    line(20, "assistant", [tool("Edit", file_path="/repo/src/x.py", old_string=SECRET, new_string="y")], U, "a3"),
    line(25, "assistant", [tool("Read", file_path="/repo/docs/a.md")], U, "a4"),
    line(30, "user", [{"type": "tool_result", "content": SECRET}]),
    line(40, "user", "Now the second task"),
    line(45, "assistant", [tool("Bash", command="grep -rn x src")], U, "a5"),
    "not json at all",
])


def test_counts_per_session_and_task():
    [s] = nav.rows_for(io.StringIO(TRANSCRIPT), "abc12345", per_task=False)
    assert s["reads"] == 3 and s["searches"] == 2 and s["edits"] == 1 and s["before_first_edit"] == 3
    assert s["reads_doc"] == 2 and s["reads_code"] == 1 and s["seconds_to_first_edit"] == 20
    assert s["model_calls"] == 5 and s["cache_read_tokens"] == 500 and s["tokens_per_call"] == 135
    t1, t2 = nav.rows_for(io.StringIO(TRANSCRIPT), "abc12345", per_task=True)
    assert (t1["task"], t2["task"]) == (1, 2) and t2["searches"] == 1 and t2["seconds_to_first_edit"] == ""


def test_nothing_but_counts_leaves(tmp_path):
    folder = tmp_path / "C--Users-x-builders-estimate"
    folder.mkdir()
    (folder / "session-private-name.jsonl").write_text(TRANSCRIPT, encoding="utf-8")
    rows = nav.collect([folder], per_task=True)
    out = io.StringIO()
    nav.write_csv(rows, out)
    text = out.getvalue() + nav.summary(rows)
    for bad in ("sk-ant", "claude.ai", "private-name", "AGENTS", "estimate_model", "fix it", "secret"):
        assert bad not in text, bad
    assert rows[0]["session"] == nav.session_name(folder / "session-private-name.jsonl") and len(rows[0]["session"]) == 8


def test_windows_paths_and_defaults():
    assert nav.file_kind(r"C:\Users\x\repo\architecture\design\loop.md") == "doc"
    assert nav.file_kind(r"C:\Users\x\repo\tools\gates.py") == "code"
    assert nav.file_kind("") == "other"
    assert all("estimate" in str(p) for p in nav.default_folders())
    assert nav.summary([]) == "no transcripts found"
