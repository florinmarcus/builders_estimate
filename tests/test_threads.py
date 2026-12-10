"""Each session's open threads, sessions/<role>.json, checked against sessions/schema.v1.json and printed by the
compaction hooks (tools/threads.py). Ported from planning-harvest's tests."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("threads", ROOT / "tools" / "threads.py")
threads = importlib.util.module_from_spec(spec)
spec.loader.exec_module(threads)
ITEM = {"id": "w2-1", "kind": "pending_review", "with": "manager", "next": "review the gates", "since": "2026-12-08",
        "ref": "W2.1"}


def write(folder, role, items):
    f = folder / f"{role}.json"
    f.write_text(json.dumps({"role": role, "updated": "2026-12-08T08:00Z", "items": items}))
    return f


def test_every_committed_threads_file_passes_the_schema():
    for f in threads.thread_files():
        assert threads.check_file(f) == [], f


def test_the_schema_catches_kinds_fields_size_and_repeats(tmp_path):
    assert threads.check_file(write(tmp_path, "worker-a", [ITEM])) == []
    assert any("not one of" in e for e in threads.check_file(write(tmp_path, "worker-a", [dict(ITEM, kind="x")])))
    assert any("missing next" in e for e in threads.check_file(
        write(tmp_path, "worker-a", [{k: v for k, v in ITEM.items() if k != "next"}])))
    assert any("unknown field" in e for e in threads.check_file(write(tmp_path, "worker-a", [dict(ITEM, note="x")])))
    many = [dict(ITEM, id=f"i{n}") for n in range(41)]
    assert any("at most 40" in e for e in threads.check_file(write(tmp_path, "worker-a", many)))
    assert any("ids repeat" in e for e in threads.check_file(write(tmp_path, "worker-a", [ITEM, ITEM])))
    f = write(tmp_path, "worker-a", [ITEM])
    f.rename(tmp_path / "manager.json")
    assert any("but the file is" in e for e in threads.check_file(tmp_path / "manager.json"))
    (tmp_path / "broken.json").write_text("{")
    assert "not readable JSON" in threads.check_file(tmp_path / "broken.json")[0]


def test_show_prints_this_sessions_threads_or_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("BE_SESSION_ROLE", raising=False)
    assert threads.show(folder=tmp_path) == ""                          # no role: nothing, never an error
    (tmp_path / ".role").write_text("worker-a\n")
    assert threads.show(folder=tmp_path) == ""                          # no file yet
    write(tmp_path, "worker-a", [ITEM])
    out = threads.show(folder=tmp_path)
    assert "Open threads of worker-a" in out and "[pending_review] w2-1 with manager: review the gates" in out
    assert threads.show(summary=True, folder=tmp_path).startswith("Keep every open item below in the summary")
    monkeypatch.setenv("BE_SESSION_ROLE", "manager")
    assert threads.show(folder=tmp_path) == ""                          # the environment wins over sessions/.role


def test_settings_wire_the_window_and_the_compaction_hooks():
    s = json.loads((ROOT / ".claude" / "settings.json").read_text())
    assert s["autoCompactWindow"] == 200000
    start = s["hooks"]["SessionStart"]
    assert [h["matcher"] for h in start] == ["compact"] and "threads.py\" show" in start[0]["hooks"][0]["command"]
    pre = s["hooks"]["PreCompact"]
    assert {h["matcher"] for h in pre} == {"auto", "manual"}
    assert all("show --summary" in h["hooks"][0]["command"] for h in pre)
