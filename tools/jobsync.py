"""Keep each real job's context folder in step between S3 and this session (W1.14, ADR 0003).

S3 holds jobs/JOB/{incoming,quote,derived}/ (the firm's files) and jobs/JOB/review/ (our notes). The notes are
copied to private/jobs/JOB/ (git-ignored). Pull at session start, push after edits. Never deletes anything in S3.

    python3 tools/jobsync.py status | pull | push
    python3 tools/jobsync.py reviewed JOB
    python3 tools/jobsync.py hook-start | hook-edit | hook-stop    (Claude Code hooks; never block)
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCAL = ROOT / "private" / "jobs"
STATE = ".sync.json"
PARAM = "/builders-lab/estimate/jobs-bucket"
REGION = "eu-west-2"
ROLES = {"incoming": "input", "quote": "output", "derived": "derived"}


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
    return sorted(rows, key=lambda r: r["key"])


def sources_md(job: str, rows: list[dict]) -> str:
    """Where the job's input and output are, made from the S3 listing."""
    lines = [f"# Sources: {job}", "", "Made by tools/jobsync.py from the S3 listing. Do not edit by hand.", ""]
    for role, title in [("input", "Input (tender pack the firm got)"), ("output", "Output (the firm's priced quote)"),
                        ("derived", "Derived (our own earlier tool output)"), ("other", "Other")]:
        part = [r for r in rows if r["role"] == role]
        if not part and role in ("derived", "other"):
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
            if name == "sources.md":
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
        (d / "sources.md").write_text(sources_md(job, live))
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
    """Claude Code hooks. Returns text for the session; never raises."""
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
    elif cmd == "reviewed" and len(argv) > 2:
        lines = reviewed(s3, b, argv[2])
    else:
        print(__doc__)
        return 2
    print("\n".join(lines) or "nothing to do")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
