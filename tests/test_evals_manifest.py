"""evals/MANIFEST.json lists every eval file with its sha256; files are never edited (a new version instead)."""
import hashlib
import json
import re
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1] / "evals"


def test_every_listed_file_exists_unchanged():
    files = json.loads((EVALS / "MANIFEST.json").read_text())["files"]
    for name, sha in files.items():
        assert re.search(r"\.v\d+\.(json|md)$", name), f"{name}: name it name.vN.json"
        assert hashlib.sha256((EVALS / name).read_bytes()).hexdigest() == sha, f"{name} changed: add a new version"


def test_every_versioned_file_is_listed():
    files = json.loads((EVALS / "MANIFEST.json").read_text())["files"]
    found = {str(p.relative_to(EVALS)) for p in EVALS.rglob("*.v[0-9]*.*") if "results" not in p.parts}
    assert found <= set(files), f"add to MANIFEST.json: {sorted(found - set(files))}"
