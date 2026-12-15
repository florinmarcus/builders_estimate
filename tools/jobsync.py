"""Keep each real job's context folder in step between S3 and this session (W1.14, ADR 0003).

S3 holds jobs/JOB/{incoming,quote,derived}/ (the firm's files) and jobs/JOB/review/ (our notes). The notes are
copied to private/jobs/JOB/ (git-ignored). Pull at session start, push after edits. Never deletes anything in S3.

    python3 tools/jobsync.py status | pull | push
    python3 tools/jobsync.py reviewed JOB
    python3 tools/jobsync.py expand JOB     (unzip the pack into jobs/JOB/input/; the zip is kept)
    python3 tools/jobsync.py hook-start | hook-edit | hook-stop    (Claude Code hooks; never block)
"""
from __future__ import annotations

import hashlib
import io
import json
import mimetypes
import tempfile
from concurrent.futures import ThreadPoolExecutor
import os
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "private" / "jobs"
STATE = ".sync.json"
PARAM = "/builders-lab/estimate/jobs-bucket"
REGION = "eu-west-2"
ROLES = {"input": "input", "incoming": "pack", "quote": "output", "derived": "derived"}
OUR_RUNS = ("overnight/", "overnight2/")  # our own earlier tool runs, outside jobs/, files named after the job
GENERATED = ("sources.md", "inventory.md")  # made by code on every pull, never merged
KINDS = {  # file kind by extension; PDFs hold both drawings and documents, so they stay one kind
    "pdf": "PDF (drawings, specs, reports)",
    "dwg": "CAD", "dxf": "CAD", "dwf": "CAD", "dwfx": "CAD", "dgn": "CAD",
    "rvt": "BIM model", "rfa": "BIM model", "ifc": "BIM model", "nwd": "BIM model", "nwc": "BIM model",
    "xlsx": "spreadsheet", "xls": "spreadsheet", "xlsm": "spreadsheet", "csv": "spreadsheet",
    "docx": "Word document", "doc": "Word document", "rtf": "Word document", "txt": "text", "md": "text",
    "msg": "email", "eml": "email",
    "png": "image", "jpg": "image", "jpeg": "image", "tif": "image", "tiff": "image", "bmp": "image",
    "zip": "archive (nested)", "rar": "archive (nested)", "7z": "archive (nested)",
    "bak": "CAD backup or lock", "dwl": "CAD backup or lock", "dwl2": "CAD backup or lock", "lnk": "shortcut",
}
NESTED_MAX = 300_000_000  # nested zips up to this size are opened too


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bucket() -> str:
    """Bucket name: JOBS_BUCKET env var, else Parameter Store."""
    if os.environ.get("JOBS_BUCKET"):
        return os.environ["JOBS_BUCKET"]
    import boto3
    return boto3.client("ssm", region_name=REGION).get_parameter(Name=PARAM)["Parameter"]["Value"]


def client():
    import boto3
    return boto3.client("s3", region_name=REGION)


def _objects(s3, b: str, prefix: str) -> list[dict]:
    out, token = [], None
    while True:
        kw = {"Bucket": b, "Prefix": prefix, **({"ContinuationToken": token} if token else {})}
        r = s3.list_objects_v2(**kw)
        out += r.get("Contents", [])
        if not r.get("IsTruncated"):
            return out
        token = r["NextContinuationToken"]


def jobs(s3, b: str) -> list[str]:
    """Job folder names under jobs/, from S3 (the code holds no names)."""
    keys = _objects(s3, b, "jobs/")
    return sorted({k["Key"].split("/")[1] for k in keys if k["Key"].count("/") >= 2 and k["Key"].split("/")[1]})


def listing(s3, b: str, job: str) -> list[dict]:
    """Every firm file of a job (not review/), with its role: input, output, derived or other."""
    rows = []
    for o in _objects(s3, b, f"jobs/{job}/"):
        part = o["Key"].split("/")[2] if o["Key"].count("/") >= 3 else ""
        if part == "review":
            continue
        rows.append({"key": o["Key"], "role": ROLES.get(part, "other"), "size": o["Size"],
                     "etag": o["ETag"].strip('"'), "modified": str(o["LastModified"])[:19]})
    word = max(job.replace("_", "-").split("-"), key=len).lower()  # most telling word of the job name
    for prefix in OUR_RUNS:
        for o in _objects(s3, b, prefix):
            if job in o["Key"] or (len(word) >= 4 and word in o["Key"].lower()):
                rows.append({"key": o["Key"], "role": "derived", "size": o["Size"],
                             "etag": o["ETag"].strip('"'), "modified": str(o["LastModified"])[:19]})
    return sorted(rows, key=lambda r: r["key"])


def kind(path: str) -> str:
    ext = path.rsplit(".", 1)[-1].lower() if "." in path.rsplit("/", 1)[-1] else ""
    return KINDS.get(ext, f"other (.{ext})" if ext else "other (no extension)")


OLD_FOLDERS = {"ss", "_ss", "superseded", "superceded", "old", "archive", "previous"}


def superseded(path: str) -> bool:
    """True when a folder on the path marks old issues (architects use SS, Superseded, Superceded, Old...)."""
    return any(p.strip().lower() in OLD_FOLDERS or "supers" in p.lower() or "superc" in p.lower()
               for p in path.split("/")[:-1])


class _S3File(io.RawIOBase):
    """Seekable read-only view of one S3 object, by ranged GETs (reads a zip's index without downloading it)."""

    def __init__(self, s3, b: str, key: str, size: int):
        self.s3, self.b, self.key, self.size, self.pos = s3, b, key, size, 0

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def readinto(self, buf):
        if self.pos >= self.size:
            return 0
        end = min(self.pos + len(buf), self.size) - 1
        data = self.s3.get_object(Bucket=self.b, Key=self.key, Range=f"bytes={self.pos}-{end}")["Body"].read()
        buf[:len(data)] = data
        self.pos += len(data)
        return len(data)


def _zip_entries(zf: zipfile.ZipFile, prefix: str = "", depth: int = 0) -> list[dict]:
    out = []
    for i in zf.infolist():
        if i.is_dir():
            continue
        path = prefix + i.filename
        out.append({"path": path, "size": i.file_size, "kind": kind(path), "superseded": superseded(path)})
        if kind(path) == "archive (nested)" and path.lower().endswith(".zip") and depth < 2 \
                and i.file_size <= NESTED_MAX:
            try:
                out += _zip_entries(zipfile.ZipFile(io.BytesIO(zf.read(i))), path + "!/", depth + 1)
            except (zipfile.BadZipFile, OSError) as e:
                out.append({"path": path + "!/", "size": 0, "kind": f"unreadable archive ({type(e).__name__})",
                            "superseded": False})
    return out


def target(path: str) -> str:
    """Where a file inside a pack goes under input/: nested zips become folders (a/b.zip!/c.pdf -> a/b/c.pdf)."""
    path = path.replace("\\", "/").lstrip("./").lstrip("/")
    parts = path.split("!/")
    return "/".join([p[:-4] if p.lower().endswith(".zip") else p for p in parts[:-1]] + [parts[-1]])


def _packs(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["role"] == "pack" and r["key"].lower().endswith(".zip")]


def _prefix(job: str, pack: dict, packs: list[dict]) -> str:
    """input/ for a job with one pack; input/PACKNAME/ when there are several."""
    stem = pack["key"].rsplit("/", 1)[-1][:-4]
    return f"jobs/{job}/input/" + (f"{stem}/" if len(packs) > 1 else "")


def zip_index(s3, b: str, pack: dict, cache: dict | None = None) -> list[dict]:
    """Every file inside a pack zip (nested zips opened), read by ranged GETs. Cached per ETag."""
    if cache and cache.get(pack["key"], {}).get("etag") == pack["etag"]:
        return cache[pack["key"]]["entries"]
    try:
        raw = io.BufferedReader(_S3File(s3, b, pack["key"], pack["size"]), 1 << 20)
        return _zip_entries(zipfile.ZipFile(raw))
    except (zipfile.BadZipFile, OSError) as e:
        return [{"path": "", "size": pack["size"], "kind": f"unreadable archive ({type(e).__name__})",
                 "superseded": False}]


def inventory(s3, b: str, rows: list[dict], cache: dict | None = None) -> dict:
    """What the job holds, file by file: the expanded input/ files, the pack zips' own indexes (to check the
    expansion is complete) and the output files."""
    job = rows[0]["key"].split("/")[1] if rows else ""
    inv: dict = {}
    files = [r for r in rows if r["role"] == "input"]
    if files:
        base = f"jobs/{job}/input/"
        inv[base] = {"etag": "", "entries": [{"path": r["key"][len(base):], "size": r["size"],
                                             "kind": kind(r["key"]), "superseded": superseded(r["key"])}
                                            for r in files]}
    packs = _packs(rows)
    have = {r["key"] for r in files}
    for p in packs:
        entries = zip_index(s3, b, p, cache)
        pre = _prefix(job, p, packs)
        want = [pre + target(e["path"]) for e in entries if e["kind"] != "archive (nested)" and e["path"]]
        inv[p["key"]] = {"etag": p["etag"], "entries": entries,
                         "expanded": sum(k in have for k in want), "expected": len(want),
                         "missing": sorted(k for k in want if k not in have)[:20]}
    for r in rows:
        if r["role"] == "output":
            name = r["key"].rsplit("/", 1)[-1]
            inv[r["key"]] = {"etag": r["etag"], "entries": [{"path": name, "size": r["size"], "kind": kind(name),
                                                             "superseded": False}]}
    return inv


def _upload(s3, b: str, key: str, fileobj) -> None:
    ctype = mimetypes.guess_type(key)[0] or "application/octet-stream"
    s3.upload_fileobj(fileobj, b, key, ExtraArgs={"ContentType": ctype, "ServerSideEncryption": "AES256"})


def _expand_zip(s3, b: str, zpath, prefix: str, existing: dict, done: list, inner: str = "") -> None:
    with zipfile.ZipFile(zpath) as z:
        todo = []
        for i in z.infolist():
            if i.is_dir():
                continue
            path = inner + i.filename
            if i.filename.lower().endswith(".zip") and i.file_size <= NESTED_MAX:
                try:
                    _expand_zip(s3, b, io.BytesIO(z.read(i)), prefix, existing, done, path + "!/")
                    continue
                except zipfile.BadZipFile:
                    pass  # not a real zip: upload it as it is
            key = prefix + target(path)
            if existing.get(key) == i.file_size:
                continue
            todo.append((i, key))
    if not todo:
        return

    def one(item):
        info, key = item
        with zipfile.ZipFile(zpath) if not isinstance(zpath, io.BytesIO) else \
                zipfile.ZipFile(io.BytesIO(zpath.getvalue())) as z2, z2.open(info) as f:
            _upload(s3, b, key, f)
        return key

    with ThreadPoolExecutor(8) as pool:
        done += list(pool.map(one, todo))


def expand(s3, b: str, job: str) -> list[str]:
    """Unzip each pack in incoming/ into jobs/JOB/input/ (nested zips become folders). The zip stays as received.
    Files already there with the same size are skipped, so a re-run only fills gaps."""
    rows = listing(s3, b, job)
    packs = _packs(rows)
    existing = {r["key"]: r["size"] for r in rows if r["role"] == "input"}
    report = []
    for p in packs:
        done: list = []
        with tempfile.TemporaryDirectory() as tmp:
            local = Path(tmp) / "pack.zip"
            s3.download_file(b, p["key"], str(local))
            _expand_zip(s3, b, local, _prefix(job, p, packs), existing, done)
        report.append(f"{job}: expanded {p['key'].rsplit('/', 1)[-1]}: {len(done)} files uploaded to input/")
    return report or [f"{job}: no pack zip in incoming/"]


def _kind_table(entries: list[dict]) -> list[str]:
    tally: dict[str, list] = {}
    for e in entries:
        t = tally.setdefault(e["kind"], [0, 0, 0, set()])
        t[0] += 1
        t[1] += e["superseded"]
        t[2] += e["size"]
        t[3].add(e["path"].rsplit(".", 1)[-1].lower() if "." in e["path"].rsplit("/", 1)[-1] else "-")
    lines = ["| Kind | Files | In superseded folders | MB | Extensions |", "|---|---|---|---|---|"]
    for k, (n, old, size, exts) in sorted(tally.items(), key=lambda x: -x[1][0]):
        lines.append(f"| {k} | {n} | {old} | {size / 1e6:.1f} | {', '.join(sorted(exts))} |")
    lines.append(f"| **total** | **{len(entries)}** | {sum(e['superseded'] for e in entries)} | "
                 f"{sum(e['size'] for e in entries) / 1e6:.1f} | |")
    return lines


def inventory_md(job: str, inv: dict) -> str:
    """Every file inside the input and output, one line each."""
    lines = [f"# Inventory: {job}", "", "Made by tools/jobsync.py from S3. Do not edit by hand.",
             "First the input files to use (input/), then each original zip's own index (`!/` = inside a nested "
             "zip), then the output. Superseded = its folder name says so.", ""]
    for key, v in inv.items():
        lines += [f"## `{key}`", "", "| File | Kind | MB | Superseded |", "|---|---|---|---|"]
        lines += [f"| {e['path'] or '(whole file)'} | {e['kind']} | {e['size'] / 1e6:.2f} | "
                  f"{'yes' if e['superseded'] else ''} |" for e in v["entries"]]
        lines.append("")
    return "\n".join(lines)


def sources_md(job: str, rows: list[dict], inv: dict | None = None) -> str:
    """Where the job's input and output are, made from the S3 listing."""
    inv = inv or {}
    lines = [f"# Sources: {job}", "", "Made by tools/jobsync.py from the S3 listing. Do not edit by hand.", ""]
    base = f"jobs/{job}/input/"
    lines += ["## Input: use these files", "",
              f"Every file of the tender pack, unzipped, under `{base}`. Full list in inventory.md.", ""]
    if base in inv:
        lines += _kind_table(inv[base]["entries"]) + [""]
    else:
        lines += ["Not expanded yet: run `python3 tools/jobsync.py expand JOB`.", ""]
    for p in _packs(rows):
        v = inv.get(p["key"], {})
        ok = v.get("expected") and v.get("expanded") == v.get("expected")
        lines += [f"Check against `{p['key'].rsplit('/', 1)[-1]}`: {v.get('expanded', 0)} of {v.get('expected', '?')} "
                  f"files present in input/" + (" (complete)" if ok else " (INCOMPLETE)"), ""]
        if not ok and v.get("missing"):
            lines += ["Missing (first 20): " + ", ".join(f"`{m}`" for m in v["missing"]), ""]
    for role, title in [("output", "Output: the firm's priced quote"), ("pack", "Original pack as received (zip, not for use)"),
                        ("derived", "Derived: our own earlier tool output"), ("other", "Other")]:
        part = [r for r in rows if r["role"] == role]
        if not part and role != "output":
            continue
        lines += [f"## {title}", "", "| S3 key | MB | Modified |", "|---|---|---|"]
        lines += [f"| `{r['key']}` | {r['size'] / 1e6:.1f} | {r['modified']} |" for r in part] or ["| none | | |"]
        lines.append("")
    return "\n".join(lines)


def changes(live: list[dict], reviewed_rows: list[dict] | None) -> dict:
    """Firm files added, removed or changed since the context was last reviewed."""
    if reviewed_rows is None:
        return {"never_reviewed": True, "added": [], "removed": [], "changed": []}
    old = {r["key"]: r["etag"] for r in reviewed_rows}
    new = {r["key"]: r["etag"] for r in live}
    return {"never_reviewed": False, "added": sorted(set(new) - set(old)), "removed": sorted(set(old) - set(new)),
            "changed": sorted(k for k in set(new) & set(old) if new[k] != old[k])}


def _state(root: Path) -> dict:
    p = root / STATE
    return json.loads(p.read_text()) if p.exists() else {}


def _save_state(root: Path, st: dict) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / STATE).write_text(json.dumps(st, indent=1, sort_keys=True))


def _remote(s3, b: str, job: str) -> dict:
    return {o["Key"].split("/review/", 1)[1]: o["ETag"].strip('"') for o in _objects(s3, b, f"jobs/{job}/review/")
            if not o["Key"].endswith("/")}


def _get(s3, b: str, key: str) -> bytes:
    return s3.get_object(Bucket=b, Key=key)["Body"].read()


def _put(s3, b: str, key: str, data: bytes) -> str:
    ctype = "application/json" if key.endswith(".json") else "text/markdown"
    s3.put_object(Bucket=b, Key=key, Body=data, ContentType=ctype, ServerSideEncryption="AES256")
    return s3.head_object(Bucket=b, Key=key)["ETag"].strip('"')


def pull(s3, b: str, root: Path = LOCAL) -> list[str]:
    """Bring S3 review/ files down; refresh sources.md; report conflicts and jobs needing review."""
    st, report = _state(root), []
    for job in jobs(s3, b):
        d = root / job
        d.mkdir(parents=True, exist_ok=True)
        for name, etag in _remote(s3, b, job).items():
            if name in GENERATED:
                continue  # made from the live listing below, never merged
            sk, path = f"{job}/{name}", d / name
            seen = st.get(sk, {})
            local = path.read_bytes() if path.exists() else None
            if seen.get("etag") == etag and local is not None:
                continue  # S3 unchanged since last sync; local edits (if any) wait for push
            data = _get(s3, b, f"jobs/{job}/review/{name}")
            if local is None or local == data or (seen and sha(local) == seen.get("sha")):
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
                st[sk] = {"etag": etag, "sha": sha(data)}
                if local != data:
                    report.append(f"{job}: pulled {name}")
            else:
                path.with_name(path.stem + ".s3" + path.suffix).write_bytes(data)
                st.setdefault(sk, {})["seen_s3"] = etag  # push is allowed once this copy is merged
                report.append(f"{job}: CONFLICT {name} changed here and in S3; S3 copy saved as "
                              f"{path.stem}.s3{path.suffix}, merge by hand then push")
        live = listing(s3, b, job)
        cache_p = d / "inventory.json"
        cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
        inv = inventory(s3, b, live, cache)
        if inv != cache:
            cache_p.write_text(json.dumps(inv, indent=1, sort_keys=True))
        (d / "sources.md").write_text(sources_md(job, live, inv))
        (d / "inventory.md").write_text(inventory_md(job, inv))
        man = d / "manifest.json"
        ch = changes(live, json.loads(man.read_text()) if man.exists() else None)
        if ch["never_reviewed"]:
            report.append(f"{job}: never reviewed (run: jobsync.py reviewed {job} once context.md is checked)")
        elif ch["added"] or ch["removed"] or ch["changed"]:
            report.append(f"{job}: NEEDS REVIEW, firm files changed since last review: "
                          f"{len(ch['added'])} added, {len(ch['removed'])} removed, {len(ch['changed'])} changed")
    _save_state(root, st)
    return report


def push(s3, b: str, root: Path = LOCAL, only: Path | None = None) -> list[str]:
    """Send changed local files up. Refuses when S3 also changed since the last sync."""
    st, report = _state(root), []
    if not root.exists():
        return report
    for path in sorted(p for p in root.glob("*/*") if p.is_file()):
        if path.name.startswith(".") or ".s3." in path.name or (only and path.resolve() != only.resolve()):
            continue
        job, name = path.parent.name, path.name
        sk, key, data = f"{job}/{name}", f"jobs/{job}/review/{name}", path.read_bytes()
        seen = st.get(sk, {})
        if seen.get("sha") == sha(data):
            continue
        remote = _remote(s3, b, job).get(name)
        if remote and remote not in (seen.get("etag"), seen.get("seen_s3")) and sha(_get(s3, b, key)) != sha(data):
            report.append(f"{job}: CONFLICT {name} also changed in S3; not pushed. Run pull, merge, push")
            continue
        st[sk] = {"etag": _put(s3, b, key, data), "sha": sha(data)}
        report.append(f"{job}: pushed {name}")
    _save_state(root, st)
    return report


def reviewed(s3, b: str, job: str, root: Path = LOCAL) -> list[str]:
    """Mark the job's current firm-file listing as reviewed (manifest.json), then push it."""
    if job not in jobs(s3, b):
        raise SystemExit(f"no job folder {job!r} in S3")
    (root / job).mkdir(parents=True, exist_ok=True)
    (root / job / "manifest.json").write_text(json.dumps(listing(s3, b, job), indent=1))
    return push(s3, b, root, only=root / job / "manifest.json")


def status(s3, b: str, root: Path = LOCAL) -> list[str]:
    """One line per job: unpushed local edits, S3 edits not pulled, firm files changed since review."""
    st, out = _state(root), []
    for job in jobs(s3, b):
        remote, d = _remote(s3, b, job), root / job
        local = {p.name for p in d.glob("*") if p.is_file() and not p.name.startswith(".") and ".s3." not in p.name} \
            if d.exists() else set()
        ahead = sorted(n for n in local if st.get(f"{job}/{n}", {}).get("sha") != sha((d / n).read_bytes()))
        behind = sorted(n for n, e in remote.items() if st.get(f"{job}/{n}", {}).get("etag") != e)
        man = d / "manifest.json"
        ch = changes(listing(s3, b, job), json.loads(man.read_text()) if man.exists() else None)
        firm = "never reviewed" if ch["never_reviewed"] else \
            ("firm files changed since review" if ch["added"] or ch["removed"] or ch["changed"] else "reviewed, firm files unchanged")
        out.append(f"{job}: to push {ahead or '-'}; to pull {behind or '-'}; {firm}")
    return out


def hook(event: str, payload: dict, s3=None, b: str | None = None, root: Path = LOCAL) -> str:
    """Claude Code hooks. Returns text for the session; never raises.
    With EVAL_RUN=1 (a tool under test) nothing is synced: job notes hold answers."""
    if os.environ.get("EVAL_RUN") == "1":
        return "[jobsync] EVAL_RUN=1: no job notes synced (they hold answers)" if event == "hook-start" else ""
    try:
        s3, b = s3 or client(), b or bucket()
        if event == "hook-start":
            lines = pull(s3, b, root)
            n, got = len(jobs(s3, b)), sum(": pulled " in x for x in lines)
            return "\n".join([f"[jobsync] {n} job context folders in private/jobs/ ({got} files pulled from S3). "
                              "Read private/jobs/JOB/context.md and sources.md before job work."] +
                             [f"[jobsync] {x}" for x in lines if ": pulled " not in x])
        if event == "hook-edit":
            fp = Path((payload.get("tool_input") or {}).get("file_path") or "")
            if fp.is_absolute() and root.resolve() in fp.resolve().parents:
                return "\n".join(f"[jobsync] {x}" for x in push(s3, b, root, only=fp))
            return ""
        if event == "hook-stop":
            return "\n".join(f"[jobsync] {x}" for x in push(s3, b, root))
    except Exception as e:  # hooks must never block work
        return f"[jobsync] warning: sync skipped ({type(e).__name__}: {str(e)[:120]})"
    return ""


def main(argv: list[str]) -> int:
    cmd = argv[1] if len(argv) > 1 else "status"
    if cmd.startswith("hook-"):
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        try:
            payload = json.loads(raw) if raw.strip() else {}
        except ValueError:
            payload = {}
        msg = hook(cmd, payload)
        if msg:
            print(msg, file=sys.stdout if cmd == "hook-start" else sys.stderr)
        return 0
    s3, b = client(), bucket()
    if cmd == "pull":
        lines = pull(s3, b)
    elif cmd == "push":
        lines = push(s3, b)
    elif cmd == "status":
        lines = status(s3, b)
    elif cmd == "expand" and len(argv) > 2:
        lines = expand(s3, b, argv[2]) + pull(s3, b)
    elif cmd == "reviewed" and len(argv) > 2:
        lines = reviewed(s3, b, argv[2])
    else:
        print(__doc__)
        return 2
    print("\n".join(lines) or "nothing to do")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
