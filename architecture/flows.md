# Flow map

Which doc covers which code. One row per code path (a file or a folder ending in `/`). `tools/index.py --check`
fails when a Python file is not covered by a row, or a row's doc is missing.

| Code | Doc |
|---|---|
| tools/ | architecture/design/loop.md |
| tests/ | architecture/design/loop.md |
| trial/ | architecture/design/trial.md |
| src/ | architecture/design/loop.md |
