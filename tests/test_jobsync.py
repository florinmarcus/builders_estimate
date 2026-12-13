"""Tests for tools/jobsync.py with a fake S3 (no network, mock job names only)."""
import hashlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import jobsync  # noqa: E402

B = "test-bucket"


class FakeS3:
    def __init__(self):
        self.o = {}

    def add(self, key, data: bytes):
        self.o[key] = data

    def _etag(self, key):
        return '"' + hashlib.md5(self.o[key]).hexdigest() + '"'

    def list_objects_v2(self, Bucket, Prefix, ContinuationToken=None):
        keys = sorted(k for k in self.o if k.startswith(Prefix))
        return {"Contents": [{"Key": k, "Size": len(self.o[k]), "ETag": self._etag(k),
                              "LastModified": "2026-12-13 10:00:00"} for k in keys], "IsTruncated": False}

    def get_object(self, Bucket, Key):
        return {"Body": io.BytesIO(self.o[Key])}

    def put_object(self, Bucket, Key, Body, **kw):
        self.o[Key] = Body

    def head_object(self, Bucket, Key):
        return {"ETag": self._etag(Key)}


def _s3():
    s3 = FakeS3()
    s3.add("jobs/mock-a/incoming/pack.zip", b"zip")
    s3.add("jobs/mock-a/quote/quote.xlsx", b"xlsx")
    s3.add("jobs/mock-a/review/context.md", b"# A v1\n")
    s3.add("jobs/mock-b/incoming/pack.zip", b"zip2")
    return s3


def test_listing_roles_and_sources_name_input_and_output(tmp_path):
    s3 = _s3()
    rows = jobsync.listing(s3, B, "mock-a")
    assert {r["role"] for r in rows} == {"input", "output"}
    assert all("/review/" not in r["key"] for r in rows)
    md = jobsync.sources_md("mock-a", rows)
    assert "Input" in md and "jobs/mock-a/incoming/pack.zip" in md and "jobs/mock-a/quote/quote.xlsx" in md


def test_pull_then_edit_then_push(tmp_path):
    s3 = _s3()
    rep = jobsync.pull(s3, B, tmp_path)
    assert (tmp_path / "mock-a/context.md").read_text() == "# A v1\n"
    assert (tmp_path / "mock-b/sources.md").exists()
    assert any("never reviewed" in x for x in rep)
    (tmp_path / "mock-a/context.md").write_text("# A v2\n")
    rep = jobsync.push(s3, B, tmp_path)
    assert "mock-a: pushed context.md" in rep
    assert s3.o["jobs/mock-a/review/context.md"] == b"# A v2\n"
    assert not any("context.md" in x for x in jobsync.push(s3, B, tmp_path))  # nothing left to push


def test_s3_change_is_pulled_when_local_is_clean(tmp_path):
    s3 = _s3()
    jobsync.pull(s3, B, tmp_path)
    s3.add("jobs/mock-a/review/context.md", b"# A from other session\n")
    rep = jobsync.pull(s3, B, tmp_path)
    assert "mock-a: pulled context.md" in rep
    assert (tmp_path / "mock-a/context.md").read_text() == "# A from other session\n"


def test_both_changed_is_a_conflict_and_nothing_is_lost(tmp_path):
    s3 = _s3()
    jobsync.pull(s3, B, tmp_path)
    (tmp_path / "mock-a/context.md").write_text("# local edit\n")
    s3.add("jobs/mock-a/review/context.md", b"# remote edit\n")
    rep = jobsync.push(s3, B, tmp_path)
    assert any("CONFLICT" in x for x in rep)
    assert s3.o["jobs/mock-a/review/context.md"] == b"# remote edit\n"
    rep = jobsync.pull(s3, B, tmp_path)
    assert any("CONFLICT" in x for x in rep)
    assert (tmp_path / "mock-a/context.md").read_text() == "# local edit\n"
    assert (tmp_path / "mock-a/context.s3.md").read_text() == "# remote edit\n"
    (tmp_path / "mock-a/context.md").write_text("# merged\n")
    (tmp_path / "mock-a/context.s3.md").unlink()
    assert "mock-a: pushed context.md" in jobsync.push(s3, B, tmp_path)
    assert s3.o["jobs/mock-a/review/context.md"] == b"# merged\n"


def test_reviewed_then_new_firm_file_needs_review(tmp_path):
    s3 = _s3()
    jobsync.pull(s3, B, tmp_path)
    jobsync.reviewed(s3, B, "mock-a", tmp_path)
    assert json.loads(s3.o["jobs/mock-a/review/manifest.json"])
    assert not any("mock-a" in x and "REVIEW" in x for x in jobsync.pull(s3, B, tmp_path))
    s3.add("jobs/mock-a/incoming/addendum.pdf", b"pdf")
    rep = jobsync.pull(s3, B, tmp_path)
    assert any("mock-a: NEEDS REVIEW" in x and "1 added" in x for x in rep)


def test_new_session_recovers_everything(tmp_path):
    s3 = _s3()
    first, second = tmp_path / "one", tmp_path / "two"
    jobsync.pull(s3, B, first)
    (first / "mock-b").mkdir(exist_ok=True)
    (first / "mock-b/context.md").write_text("# B notes\n")
    jobsync.push(s3, B, first)
    jobsync.pull(s3, B, second)
    assert (second / "mock-b/context.md").read_text() == "# B notes\n"


def test_hooks_never_raise_and_edit_hook_pushes_only_job_files(tmp_path):
    s3 = _s3()
    assert "warning" in jobsync.hook("hook-start", {}, s3=object(), b=B, root=tmp_path)
    assert "pulled" in jobsync.hook("hook-start", {}, s3=s3, b=B, root=tmp_path) or (tmp_path / "mock-a").exists()
    f = tmp_path / "mock-a/context.md"
    f.write_text("# edited\n")
    assert jobsync.hook("hook-edit", {"tool_input": {"file_path": "/etc/hosts"}}, s3=s3, b=B, root=tmp_path) == ""
    out = jobsync.hook("hook-edit", {"tool_input": {"file_path": str(f)}}, s3=s3, b=B, root=tmp_path)
    assert "pushed context.md" in out
