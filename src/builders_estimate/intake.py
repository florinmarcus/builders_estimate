"""Job intake: take a real past job into the evals without putting it in git (W2.11, code part of W2.5).

A person copies the firm's pack into a private store outside git (BE_JOB_STORE). This gives it a made-up ID
(J-101 upward), hashes every file, records the case and dates, splits it by date (tuning or held-out, ADR 0005)
and writes the next manifest evals/jobs.vN.json: IDs, case, months, split, file hashes, kinds and sizes; never a
name, a file name, an exact date or money (ADR 0014). The ID -> folder map and exact dates stay in the store, in
intake-private.json. Plain code, standard library only, no model.

  python3 -m builders_estimate.intake add PACK --case B --received 2026-10-02 --sent 2026-10-20 [--queue] [--dry-run]
  python3 -m builders_estimate.intake write [--dry-run]          # queued jobs as the next version
  python3 -m builders_estimate.intake burn J-102 [J-104 ...] [--dry-run]
  python3 -m builders_estimate.intake check FILE.json

Common: --store DIR (else BE_JOB_STORE), --evals DIR (default evals/), --held-out-share 1/3.
Design: architecture/design/intake.md.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

from builders_estimate.schema import check_shape, load_schema

REPO = Path(__file__).resolve().parents[2]
EVALS = REPO / "evals"
ENV = "BE_JOB_STORE"
SIDE = "intake-private.json"
FIRST_ID, LAST_ID = 101, 899          # real jobs; J-0nn are mock jobs, J-9nn test fixtures
DEFAULT_SHARE = Fraction(1, 3)        # ADR 0005: the newest third of each case is held out
KINDS = {".pdf": "pdf", ".dwg": "cad", ".dxf": "cad", ".xlsx": "sheet", ".xls": "sheet", ".xlsm": "sheet",
         ".csv": "sheet", ".docx": "word", ".doc": "word", ".eml": "email", ".msg": "email"}
SKIP = {"thumbs.db", "desktop.ini"}
NAME = re.compile(r"^jobs\.v(\d+)\.json$")
SIDE_NOTE = ("PRIVATE: never copy into git. Maps made-up job IDs to the firm's folders, with exact dates. "
             "Written by src/builders_estimate/intake.py.")


INPUT, REFUSED = 1, 2                 # ADR 0020: 1 an input has a problem, 2 the command is wrong or refused


class IntakeError(Exception):
    """A refusal, in plain English. Nothing has been written when it is raised. code (ADR 0020): REFUSED (2) when
    the command, an argument or a place is wrong; INPUT (1) when a file read has a problem."""

    def __init__(self, message: str, code: int = REFUSED):
        super().__init__(message)
        self.code = code


def inside_git(path: Path) -> Path | None:
    """The nearest folder at or above path that holds a .git (a git work tree), or None."""
    for p in (path, *path.parents):
        if (p / ".git").exists():
            return p
    return None


def store_path(arg: str | None = None, env: dict | None = None) -> Path:
    """The private store: --store, else BE_JOB_STORE. Refused inside this repo or any git work tree."""
    raw = arg or (os.environ if env is None else env).get(ENV)
    if not raw:
        raise IntakeError(f"no store: give --store DIR or set {ENV} to a folder outside git")
    path = Path(raw).expanduser().resolve()
    if not path.is_dir():
        raise IntakeError("the store is not an existing folder")
    if path == REPO or REPO in path.parents:
        raise IntakeError("the store is inside this repo: real jobs never go in git (rules 1-2)")
    if inside_git(path):
        raise IntakeError("the store is inside a git work tree: real jobs never go in git (rules 1-2)")
    return path


def file_kind(name: str) -> str:
    """pdf, cad, sheet, word, email or other, by the file's extension."""
    return KINDS.get(Path(name).suffix.lower(), "other")


def scan_pack(pack: Path) -> list[dict]:
    """Every file in the pack folder (sub-folders too): sha256, kind, bytes. Sorted by hash, so the order says
    nothing about the file names. Hidden files and Thumbs.db are skipped; a symbolic link is refused."""
    out = []
    for path in sorted(pack.rglob("*")):
        rel = path.relative_to(pack)
        if any(part.startswith(".") for part in rel.parts) or path.name.lower() in SKIP:
            continue
        if path.is_symlink():
            raise IntakeError("the pack holds a symbolic link; copy the real file in instead", INPUT)
        if path.is_file():
            data = path.read_bytes()
            out.append({"sha256": hashlib.sha256(data).hexdigest(), "kind": file_kind(path.name), "bytes": len(data)})
    return sorted(out, key=lambda f: (f["sha256"], f["bytes"], f["kind"]))


def pack_hash(files: list[dict]) -> str:
    """One sha256 for the whole pack: of the sorted `sha256:bytes` lines."""
    lines = sorted(f"{f['sha256']}:{f['bytes']}" for f in files)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def guess_case(files: list[dict]) -> str:
    """B if the pack has a spreadsheet (likely a bill), else A. C cannot be told from kinds: a person decides."""
    return "B" if any(f["kind"] == "sheet" for f in files) else "A"


def next_id(taken) -> str:
    """The next free made-up real-job ID: one above the highest J-101..J-899 taken, J-101 if none."""
    nums = [int(t[2:]) for t in taken if re.fullmatch(r"J-\d{3}", t) and FIRST_ID <= int(t[2:]) <= LAST_ID]
    n = max(nums, default=FIRST_ID - 1) + 1
    if n > LAST_ID:
        raise IntakeError(f"no free real-job ID left (J-{FIRST_ID}..J-{LAST_ID}); decide a new range in an ADR")
    return f"J-{n}"


def parse_share(text: str) -> Fraction:
    """A held-out share such as 1/3 or 0.25, between 0 and 1."""
    try:
        share = Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise IntakeError(f"held-out share {text!r} is not a number like 1/3 or 0.25") from None
    if not 0 < share < 1:
        raise IntakeError("held-out share must be between 0 and 1")
    return share


def held_out_count(n: int, share: Fraction) -> int:
    """How many of a case's n jobs to hold out: none below 2 jobs, else floor(n x share), at least 1."""
    return 0 if n < 2 else max(1, math.floor(n * share))


def assign_split(jobs: list[dict], sent: dict[str, str], new_ids: set[str], share: Fraction) -> dict[str, str]:
    """Per case, the newest k jobs by exact sent date (then ID) are held out, but only if new in this version or
    held out already: a tuning job may have been looked at, so it never becomes held-out. Burnt is tuning."""
    out = {}
    for case in sorted({j["case"] for j in jobs}):
        members = sorted((j for j in jobs if j["case"] == case), key=lambda j: (sent[j["id"]], j["id"]))
        k = held_out_count(len(members), share)
        newest = {j["id"] for j in members[len(members) - k:]} if k else set()
        for j in members:
            fresh = j["id"] in new_ids or j.get("split") == "held-out"
            out[j["id"]] = "held-out" if j["id"] in newest and fresh and not j["burnt"] else "tuning"
    return out


def check_manifest(doc: dict) -> list[str]:
    """All checks for one jobs.vN.json: shape, then IDs and packs unique, burnt is tuning, dates in order."""
    out = check_shape(doc, load_schema("jobs.v1"))
    if out:
        return out
    v = doc["version"]
    if (v == 1) != (doc["previous"] is None) or (doc["previous"] is None) != (doc["previous_sha256"] is None):
        out.append("previous and previous_sha256 are null for v1 only")
    elif doc["previous"] is not None and doc["previous"] != f"jobs.v{v - 1}.json":
        out.append(f"previous should be jobs.v{v - 1}.json, not {doc['previous']}")
    if not 0 < Fraction(doc["held_out_share"]) < 1:
        out.append("held_out_share must be between 0 and 1")
    ids = Counter(j["id"] for j in doc["jobs"])
    out += [f"jobs: {i} is used more than once" for i, c in ids.items() if c > 1]
    packs = Counter(j["pack_sha256"] for j in doc["jobs"])
    out += [f"jobs: two jobs have the same files ({p[:12]}..)" for p, c in packs.items() if c > 1]
    for j in doc["jobs"]:
        if j["burnt"] and j["split"] != "tuning":
            out.append(f"{j['id']}: burnt, so it must be tuning")
        if j["sent"] < j["received"]:
            out.append(f"{j['id']}: sent {j['sent']} is before received {j['received']}")
        if j["added_in"] > v:
            out.append(f"{j['id']}: added in v{j['added_in']}, after this file (v{v})")
        if pack_hash(j["files"]) != j["pack_sha256"]:
            out.append(f"{j['id']}: pack_sha256 does not match its files")
    return out


def check_successor(old: dict, new: dict) -> list[str]:
    """A new version keeps every job as it was (case, dates, files), never unburns, never moves tuning to held-out;
    new jobs are added in this version."""
    out = []
    if new["version"] != old["version"] + 1:
        out.append(f"version {new['version']} does not follow {old['version']}")
    now = {j["id"]: j for j in new["jobs"]}
    fixed = ("case", "case_guess", "received", "sent", "added_in", "pack_sha256", "files")
    for j in old["jobs"]:
        n = now.get(j["id"])
        if n is None:
            out.append(f"{j['id']}: dropped; a job is never removed")
            continue
        out += [f"{j['id']}: {k} changed" for k in fixed if n[k] != j[k]]
        if j["burnt"] and not n["burnt"]:
            out.append(f"{j['id']}: burnt cannot be undone")
        if j["split"] == "tuning" and n["split"] == "held-out":
            out.append(f"{j['id']}: tuning cannot become held-out (it may have been looked at)")
    old_ids = {j["id"] for j in old["jobs"]}
    out += [f"{i}: new, so added_in should be {new['version']}" for i, j in now.items()
            if i not in old_ids and j["added_in"] != new["version"]]
    return out


def build_next(prior: dict | None, prior_sha: str | None, new_jobs: list[dict], burn_ids: list[str],
               sent: dict[str, str], share: Fraction, today: dt.date) -> dict:
    """The next manifest: every prior job copied, new jobs added, burn_ids burnt, the split worked out again."""
    version = prior["version"] + 1 if prior else 1
    jobs = copy.deepcopy(prior["jobs"]) if prior else []
    by_id = {j["id"]: j for j in jobs}
    for b in burn_ids:
        if b not in by_id:
            raise IntakeError(f"{b} is not in the manifest")
        if by_id[b]["split"] != "held-out":
            raise IntakeError(f"{b} is {'burnt' if by_id[b]['burnt'] else 'tuning'}, not held-out: nothing to burn")
        by_id[b]["burnt"] = True
    for j in new_jobs:
        jobs.append({**j, "split": None, "burnt": False, "added_in": version})
    before = {j["id"]: j["split"] for j in jobs}
    splits = assign_split(jobs, sent, {j["id"] for j in new_jobs}, share)
    for j in jobs:
        j["split"] = splits[j["id"]]
    jobs.sort(key=lambda j: j["id"])
    parts = []
    if new_jobs:
        parts.append("added " + ", ".join(sorted(j["id"] for j in new_jobs)))
    if burn_ids:
        parts.append("burnt " + ", ".join(sorted(burn_ids)))
    moved = sorted(i for i, s in before.items() if s == "held-out" and splits[i] == "tuning" and i not in burn_ids)
    if moved:
        parts.append("held-out to tuning (newer jobs): " + ", ".join(moved))
    return {"schema": "jobs.v1", "version": version,
            "previous": f"jobs.v{version - 1}.json" if prior else None, "previous_sha256": prior_sha,
            "made_on": today.isoformat(), "held_out_share": f"{share.numerator}/{share.denominator}",
            "change": "; ".join(parts), "jobs": jobs}


def manifests(evals: Path) -> list[tuple[int, Path]]:
    """Every jobs.vN.json in the evals folder, oldest first."""
    found = [(int(m.group(1)), p) for p in evals.glob("jobs.v*.json") if (m := NAME.match(p.name))]
    return sorted(found)


def latest(evals: Path) -> tuple[dict | None, str | None]:
    """The newest manifest and its sha256, or (None, None)."""
    found = manifests(evals)
    if not found:
        return None, None
    data = found[-1][1].read_bytes()
    return json.loads(data), hashlib.sha256(data).hexdigest()


def write_manifest(evals: Path, doc: dict) -> Path:
    """Write jobs.vN.json once (never over an existing file) and add its sha256 to evals/MANIFEST.json."""
    problems = check_manifest(doc)
    if problems:
        raise IntakeError("the new manifest fails its checks: " + "; ".join(problems), INPUT)
    path = evals / f"jobs.v{doc['version']}.json"
    text = json.dumps(doc, indent=1) + "\n"
    try:
        with open(path, "x") as f:
            f.write(text)
    except FileExistsError:
        raise IntakeError(f"{path.name} exists; a manifest is never edited") from None
    index = evals / "MANIFEST.json"
    if index.exists():
        data = json.loads(index.read_text())
        data["files"][path.name] = hashlib.sha256(text.encode()).hexdigest()
        index.write_text(json.dumps(data, indent=1) + "\n")
    return path


def load_side(store: Path) -> dict:
    """The private side file in the store: {"note", "jobs": {ID: {folder, received, sent, ...}}}."""
    path = store / SIDE
    return json.loads(path.read_text()) if path.exists() else {"note": SIDE_NOTE, "jobs": {}}


def save_side(store: Path, side: dict) -> None:
    tmp = store / (SIDE + ".tmp")
    tmp.write_text(json.dumps(side, indent=1) + "\n")
    tmp.replace(store / SIDE)


def _date(text: str, what: str) -> dt.date:
    try:
        return dt.date.fromisoformat(text)
    except (TypeError, ValueError):
        raise IntakeError(f"{what} {text!r} is not a date like 2026-10-20") from None


def _kinds(files: list[dict]) -> str:
    return ", ".join(f"{n} {k}" for k, n in sorted(Counter(f["kind"] for f in files).items()))


def _next_version(store: Path, side: dict, evals: Path, burn_ids: list[str], share: Fraction | None,
                  dry_run: bool, today: dt.date) -> list[str]:
    """Build, check and (unless dry_run) write the next manifest from the prior one, the queued jobs and burns."""
    prior, prior_sha = latest(evals)
    pending = sorted((i for i, j in side["jobs"].items() if j["manifest"] is None))
    if not pending and not burn_ids:
        raise IntakeError("nothing to write: no queued job and nothing to burn")
    for i in pending:
        rec = side["jobs"][i]
        folder = store / rec["folder"]
        if not folder.is_dir() or pack_hash(scan_pack(folder)) != rec["pack_sha256"]:
            raise IntakeError(f"{i}: its pack is missing or changed since it was taken in; take it in again", INPUT)
    missing = [j["id"] for j in (prior or {}).get("jobs", []) if j["id"] not in side["jobs"]]
    if missing:
        raise IntakeError(f"this store does not hold {', '.join(missing)} of the manifest: wrong store?")
    if share is None:
        share = Fraction(prior["held_out_share"]) if prior else DEFAULT_SHARE
    new = [{"id": i, **{k: side["jobs"][i][k] for k in ("case", "case_guess", "pack_sha256", "files")},
            "received": side["jobs"][i]["received"][:7], "sent": side["jobs"][i]["sent"][:7]} for i in pending]
    doc = build_next(prior, prior_sha, new, burn_ids, {i: j["sent"] for i, j in side["jobs"].items()}, share, today)
    problems = (check_successor(prior, doc) if prior else []) + check_manifest(doc)
    if problems:
        raise IntakeError("the new manifest fails its checks: " + "; ".join(problems), INPUT)
    name = f"jobs.v{doc['version']}.json"
    lines = [f"{name}: {len(doc['jobs'])} job(s); {doc['change']}"]
    lines += [f"  {j['id']} case {j['case']} sent {j['sent']}: {j['split']}{' (burnt)' if j['burnt'] else ''}"
              for j in doc["jobs"]]
    if not dry_run:
        write_manifest(evals, doc)
        for i in pending:
            side["jobs"][i]["manifest"] = doc["version"]
        save_side(store, side)
    return lines


def add(pack: str | Path, *, store: str | None = None, case: str | None = None, received: str, sent: str,
        evals: Path = EVALS, queue: bool = False, share: str | None = None, dry_run: bool = False,
        today: dt.date | None = None, env: dict | None = None) -> list[str]:
    """Take one pack in: ID, hashes, case, dates; then write the next manifest (or only queue it)."""
    today = today or dt.date.today()
    root = store_path(store, env)
    folder = Path(pack).expanduser().resolve()
    if folder == root or root not in folder.parents:
        raise IntakeError("the pack must be a folder inside the store")
    if not folder.is_dir():
        raise IntakeError("the pack is not an existing folder")
    side = load_side(root)
    rel = folder.relative_to(root).as_posix()
    for i, j in side["jobs"].items():
        if j["folder"] == rel:
            raise IntakeError(f"this folder was taken in already as {i}")
    files = scan_pack(folder)
    if not files:
        raise IntakeError("the pack has no files", INPUT)
    ph = pack_hash(files)
    for i, j in side["jobs"].items():
        if j["pack_sha256"] == ph:
            raise IntakeError(f"the same files were taken in already as {i}")
    got, out = _date(received, "received"), _date(sent, "sent")
    if out < got:
        raise IntakeError("sent is before received")
    if out > today:
        raise IntakeError("sent is in the future; intake is for past jobs")
    guess = guess_case(files)
    lines = []
    if case is None:
        if not dry_run:
            raise IntakeError(f"give --case A, B or C: a person confirms it (the guess from file kinds is {guess})")
        lines.append(f"case not given: the guess {guess} is used for this dry run only")
    elif case not in ("A", "B", "C"):
        raise IntakeError("case must be A, B or C")
    taken = list(side["jobs"]) + [j["id"] for _, p in manifests(evals) for j in json.loads(p.read_text())["jobs"]]
    jid = next_id(taken)
    side["jobs"][jid] = {"folder": rel, "received": got.isoformat(), "sent": out.isoformat(), "case": case or guess,
                         "case_guess": guess, "pack_sha256": ph, "files": files, "added_on": today.isoformat(),
                         "manifest": None}
    lines.append(f"{jid}: {len(files)} file(s) ({_kinds(files)}); case {case or guess} (guess {guess}); "
                 f"sent {out.isoformat()[:7]}")
    if queue:
        lines.append(f"{jid}: queued; written with the next version (intake write)")
        if not dry_run:
            save_side(root, side)
    else:
        lines += _next_version(root, side, evals, [], parse_share(share) if share else None, dry_run, today)
    return (["dry run: nothing written"] if dry_run else []) + lines


def write(*, store: str | None = None, evals: Path = EVALS, share: str | None = None, dry_run: bool = False,
          today: dt.date | None = None, env: dict | None = None) -> list[str]:
    """Write every queued job as the next manifest version."""
    root = store_path(store, env)
    lines = _next_version(root, load_side(root), evals, [], parse_share(share) if share else None, dry_run,
                          today or dt.date.today())
    return (["dry run: nothing written"] if dry_run else []) + lines


def burn(ids: list[str], *, store: str | None = None, evals: Path = EVALS, dry_run: bool = False,
         today: dt.date | None = None, env: dict | None = None) -> list[str]:
    """Held-out jobs looked at after a change (ADR 0005): a new version where they are tuning and burnt."""
    if not ids:
        raise IntakeError("name the held-out jobs to burn")
    root = store_path(store, env)
    lines = _next_version(root, load_side(root), evals, sorted(set(ids)), None, dry_run, today or dt.date.today())
    return (["dry run: nothing written"] if dry_run else []) + lines


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m builders_estimate.intake", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--store", help=f"private store outside git (else ${ENV})")
    common.add_argument("--evals", type=Path, default=EVALS, help="where jobs.vN.json go (default evals/)")
    common.add_argument("--dry-run", action="store_true", help="print what would happen, write nothing")
    a = sub.add_parser("add", parents=[common], help="take one pack in")
    a.add_argument("pack")
    a.add_argument("--case", choices=["A", "B", "C"])
    a.add_argument("--received", required=True, help="date the pack came, YYYY-MM-DD")
    a.add_argument("--sent", required=True, help="date the firm sent its price, YYYY-MM-DD")
    a.add_argument("--queue", action="store_true", help="register only; written with the next version")
    a.add_argument("--held-out-share", help="e.g. 1/3 (default: the prior manifest's, else 1/3)")
    w = sub.add_parser("write", parents=[common], help="write queued jobs as the next version")
    w.add_argument("--held-out-share")
    b = sub.add_parser("burn", parents=[common], help="burn held-out jobs (looked at after a change)")
    b.add_argument("ids", nargs="+")
    c = sub.add_parser("check", help="check a jobs.vN.json")
    c.add_argument("file", type=Path)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "check":
            problems = check_manifest(json.loads(args.file.read_text()))
            print(f"{args.file}: {'ok' if not problems else f'{len(problems)} problem(s)'}")
            for p in problems:
                print(f"  - {p}")
            return 1 if problems else 0
        if args.cmd == "add":
            lines = add(args.pack, store=args.store, case=args.case, received=args.received, sent=args.sent,
                        evals=args.evals, queue=args.queue, share=args.held_out_share, dry_run=args.dry_run)
        elif args.cmd == "write":
            lines = write(store=args.store, evals=args.evals, share=args.held_out_share, dry_run=args.dry_run)
        else:
            lines = burn(args.ids, store=args.store, evals=args.evals, dry_run=args.dry_run)
    except IntakeError as e:
        print(f"refused: {e}", file=sys.stderr)
        return e.code
    except (OSError, ValueError) as e:               # a file that cannot be read, or is not JSON: never a traceback
        print(f"cannot read: {e}", file=sys.stderr)
        return INPUT
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
