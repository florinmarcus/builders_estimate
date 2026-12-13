"""builders-takeoff as a read-only library, pinned at one commit (W1.15, ADR 0005).

    from takeoff_lib import use
    vectors = use("extract.vectors")

ensure() makes a snapshot of the pinned commit in .deps/ (git-ignored) with `git archive`, from a local clone of
builders-takeoff or a fresh one. Nothing is ever written to builders-takeoff. Only ALLOWED modules can be used.
"""
from __future__ import annotations

import importlib
import io
import subprocess
import sys
import tarfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# builders-takeoff tag takeoff-house-api-v1.0.0, 13 Dec 2026 (house API, their ADR 0062); tests check TAG names PIN
PIN = "4f1f2e7b760222e09a000af7f11cdac69442e0cc"
TAG = "takeoff-house-api-v1.0.0"
URL = "https://github.com/florinmarcus/builders-takeoff.git"
FOLDERS = ["extract", "evals"]   # takeoff/ (the public API) comes from uv at the tag, never from here (ADR 0006)
ALLOWED = {"extract.vectors", "extract.outline", "evals.pdftext", "evals.match"}
DEPS = ROOT / ".deps" / f"builders-takeoff-{PIN[:7]}"


def _git(*args: str, cwd: Path | None = None) -> bytes:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout


def _clone() -> Path:
    for p in (ROOT.parent / "builders-takeoff", ROOT.parent / "builders_takeoff", ROOT / ".deps" / "src"):
        if (p / ".git").exists():
            return p
    src = ROOT / ".deps" / "src"
    src.parent.mkdir(exist_ok=True)
    try:
        _git("clone", "--quiet", "--filter=blob:none", "--no-checkout", URL, str(src))
    except subprocess.CalledProcessError as e:
        raise RuntimeError("cannot reach builders-takeoff: attach the repo to this session, then run again "
                           f"({e.stderr.decode(errors='replace').strip()[:120]})") from None
    return src


def ensure(deps: Path = DEPS) -> Path:
    """The snapshot folder of the pinned commit, made once."""
    if (deps / "PIN").exists() and (deps / "PIN").read_text().strip() == PIN:
        return deps
    clone = _clone()
    try:
        _git("cat-file", "-e", f"{PIN}^{{commit}}", cwd=clone)
    except subprocess.CalledProcessError:
        _git("fetch", "--quiet", "origin", PIN, cwd=clone)
    tar = _git("archive", "--format=tar", PIN, *FOLDERS, cwd=clone)
    deps.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(tar)) as t:
        t.extractall(deps, filter="data")
    (deps / "PIN").write_text(PIN + "\n")
    return deps


def use(name: str):
    """Import one allowed module from the pinned snapshot."""
    if name not in ALLOWED:
        raise ValueError(f"{name} is not in ALLOWED (see architecture/design/takeoff-lib.md)")
    deps = str(ensure())
    if deps not in sys.path:
        sys.path.insert(0, deps)
    return importlib.import_module(name)


if __name__ == "__main__":
    print(ensure())
