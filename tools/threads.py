"""Open threads of a session: sessions/<role>.json, overwritten at an item's end, after a message that makes or
answers a promise, and before compaction. Checked against sessions/schema.v1.json. Ported from planning-harvest.

  python3 tools/threads.py show [--summary]   # print this session's threads (hooks: SessionStart compact, PreCompact)
  python3 tools/threads.py check [FILE ...]   # schema check (all sessions/*.json when no file is named)

The role: BE_SESSION_ROLE, else the untracked file sessions/.role (one line, e.g. "manager"; each cloud session has
its own clone). No role or no file: prints nothing, exits 0 (a hook must never stop a session). Plain code; the
validator covers the parts of JSON Schema the schema file uses."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "sessions"
SCHEMA = FOLDER / "schema.v1.json"
TYPES = {"object": dict, "array": list, "string": str}


def errors(value, schema: dict, where: str = "$") -> list[str]:
    """The ways value breaks schema (type, required, additionalProperties, enum, pattern, lengths, maxItems)."""
    out = []
    t = schema.get("type")
    if t and not isinstance(value, TYPES[t]):
        return [f"{where}: expected {t}"]
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{where}: {value!r} not one of {schema['enum']}")
    if isinstance(value, str):
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(f"{where}: {value!r} does not match {schema['pattern']}")
        if len(value) < schema.get("minLength", 0) or len(value) > schema.get("maxLength", 10**9):
            out.append(f"{where}: length {len(value)} outside {schema.get('minLength', 0)}-{schema.get('maxLength')}")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        out += [f"{where}: missing {k}" for k in schema.get("required", []) if k not in value]
        if schema.get("additionalProperties") is False:
            out += [f"{where}: unknown field {k}" for k in value if k not in props]
        for k, v in value.items():
            if k in props:
                out += errors(v, props[k], f"{where}.{k}")
    if isinstance(value, list):
        if len(value) > schema.get("maxItems", 10**9):
            out.append(f"{where}: {len(value)} items, at most {schema['maxItems']}")
        for i, v in enumerate(value):
            out += errors(v, schema.get("items", {}), f"{where}[{i}]")
    return out


def check_file(path: Path, schema: Path = SCHEMA) -> list[str]:
    """Problems with one threads file, each prefixed with its name; empty when it passes."""
    try:
        data = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        return [f"{path.name}: not readable JSON ({e})"]
    got = errors(data, json.loads(schema.read_text()))
    if not got and data["role"] != path.stem:
        got.append(f"$.role: {data['role']!r} but the file is {path.name}")
    if not got and len({i["id"] for i in data["items"]}) != len(data["items"]):
        got.append("$.items: ids repeat")
    return [f"{path.name} {e}" for e in got]


def thread_files(folder: Path = FOLDER) -> list[Path]:
    return sorted(p for p in folder.glob("*.json") if p.name != SCHEMA.name)


def role(folder: Path = FOLDER) -> str:
    r = os.environ.get("BE_SESSION_ROLE", "").strip()
    if not r and (folder / ".role").exists():
        r = (folder / ".role").read_text().strip()
    return r


def show(summary: bool = False, folder: Path = FOLDER) -> str:
    """This session's open threads as short lines, or "" when there is no role or no file."""
    r = role(folder)
    f = folder / f"{r}.json"
    if not r or not f.exists():
        return ""
    try:
        data = json.loads(f.read_text())
    except (OSError, json.JSONDecodeError):
        return f"Open threads: {f.name} is not readable JSON; read it and fix it."
    head = ("Keep every open item below in the summary, word for word:" if summary else
            f"Open threads of {r} (sessions/{f.name}, updated {data.get('updated')}); carry them on:")
    lines = [head] + [f"- [{i.get('kind')}] {i.get('id')} with {i.get('with')}: {i.get('next')} "
                      f"(since {i.get('since')}, {i.get('ref') or '-'})" for i in data.get("items", [])]
    return "\n".join(lines)[:9000]                     # PreCompact stdout: under 10,000 characters


def main(argv: list[str]) -> int:
    if argv[:1] == ["show"]:
        out = show("--summary" in argv)
        if out:
            print(out)
        return 0
    if argv[:1] == ["check"]:
        files = [Path(a) for a in argv[1:]] or thread_files()
        bad = [e for f in files for e in check_file(f)]
        print("\n".join(bad) if bad else f"threads: {len(files)} file(s) pass the schema")
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
