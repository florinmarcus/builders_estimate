"""Tests for tools/jobsync.py with a fake S3 (no network, mock job names only)."""
import hashlib
import io
import json
import sys
import zipfile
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

    def get_object(self, Bucket, Key, Range=None):
        data = self.o[Key]
        if Range:
            lo, hi = Range.split("=")[1].split("-")
            data = data[int(lo):int(hi) + 1]
        return {"Body": io.BytesIO(data)}

    def put_object(self, Bucket, Key, Body, **kw):
        self.o[Key] = Body

    def upload_fileobj(self, f, Bucket, Key, ExtraArgs=None):
        self.o[Key] = f.read()

    def download_file(self, Bucket, Key, Filename):
        Path(Filename).write_bytes(self.o[Key])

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
    assert {r["role"] for r in rows} == {"pack", "output"}
    assert all("/review/" not in r["key"] for r in rows)
    md = jobsync.sources_md("mock-a", rows)
    assert "Not expanded yet" in md and "jobs/mock-a/incoming/pack.zip" in md and "jobs/mock-a/quote/quote.xlsx" in md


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


def _zip(files: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)
    return buf.getvalue()


def test_expand_unzips_every_file_and_sources_point_to_input(tmp_path):
    s3 = _s3()
    inner = _zip({"sketch-01.pdf": b"%PDF"})
    s3.add("jobs/mock-a/incoming/pack.zip", _zip({
        "drawings/A-100.pdf": b"%PDF", "drawings/A-100.dwg": b"AC1032", "SS/A-100-P01.dwg": b"AC1032",
        "model/arch.rvt": b"rvt", "pricing/CSA.xlsx": b"x", "ITT.docx": b"d", "mail/tender.msg": b"m",
        "photos/site.jpg": b"j", "extra/sketches.zip": inner, "odd.xyz": b"?"}))
    rep = jobsync.expand(s3, B, "mock-a")
    assert rep == ["mock-a: expanded pack.zip: 10 files uploaded to input/"]
    assert s3.o["jobs/mock-a/input/drawings/A-100.dwg"] == b"AC1032"
    assert s3.o["jobs/mock-a/input/extra/sketches/sketch-01.pdf"] == b"%PDF"  # nested zip became a folder
    assert "jobs/mock-a/input/extra/sketches.zip" not in s3.o
    assert s3.o["jobs/mock-a/incoming/pack.zip"]  # original kept
    assert jobsync.expand(s3, B, "mock-a") == ["mock-a: expanded pack.zip: 0 files uploaded to input/"]
    jobsync.pull(s3, B, tmp_path)
    src = (tmp_path / "mock-a/sources.md").read_text()
    for k in ["| CAD | 2 | 1 |", "| BIM model | 1 |", "| spreadsheet | 1 |", "| Word document | 1 |",
              "| email | 1 |", "| image | 1 |", "| other (.xyz) | 1 |", "| PDF (drawings, specs, reports) | 2 |",
              "10 of 10 files present in input/ (complete)"]:
        assert k in src, k
    assert "archive (nested)" not in src.split("## Output")[0].split("Check against")[0]
    inv = (tmp_path / "mock-a/inventory.md").read_text()
    assert "extra/sketches/sketch-01.pdf" in inv and "quote.xlsx" in inv
    del s3.o["jobs/mock-a/input/ITT.docx"]
    jobsync.pull(s3, B, tmp_path)
    src = (tmp_path / "mock-a/sources.md").read_text()
    assert "9 of 10" in src and "INCOMPLETE" in src and "ITT.docx" in src


def test_target_maps_nested_zips_to_folders():
    assert jobsync.target("a/b.zip!/c/d.pdf") == "a/b/c/d.pdf"
    assert jobsync.target("x\\y.pdf") == "x/y.pdf"


def test_inventory_is_read_again_only_when_the_zip_changes(tmp_path):
    s3 = _s3()
    s3.add("jobs/mock-a/incoming/pack.zip", _zip({"a.pdf": b"1"}))
    rows = jobsync.listing(s3, B, "mock-a")
    first = jobsync.inventory(s3, B, rows)
    assert first["jobs/mock-a/incoming/pack.zip"]["expected"] == 1
    calls = []
    s3.get_object = lambda **kw: calls.append(kw)  # any read now would fail the test
    assert jobsync.inventory(s3, B, rows, first) == first and not calls


def test_superseded_folders_by_common_names():
    assert jobsync.superseded("Arch/SS/A-100 P01.pdf") and jobsync.superseded("x/_SS/a.dwg")
    assert jobsync.superseded("x/Superceded/a.pdf") and jobsync.superseded("x/old/a.pdf")
    assert not jobsync.superseded("x/SS-plans.pdf") and not jobsync.superseded("Assessment/a.pdf")


def test_our_earlier_runs_outside_jobs_are_listed_as_derived():
    s3 = _s3()
    s3.add("overnight2/mock-a_score.json", b"{}")
    s3.add("overnight2/other_score.json", b"{}")
    s3.add("overnight/C/mock_walls.json", b"{}")
    rows = jobsync.listing(s3, B, "mock-a")
    assert [r["key"] for r in rows if r["role"] == "derived"] == ["overnight/C/mock_walls.json",
                                                                  "overnight2/mock-a_score.json"]


def test_eval_runs_get_no_job_notes(tmp_path, monkeypatch):
    s3 = _s3()
    monkeypatch.setenv("EVAL_RUN", "1")
    assert "no job notes" in jobsync.hook("hook-start", {}, s3=s3, b=B, root=tmp_path)
    assert not (tmp_path / "mock-a").exists()
