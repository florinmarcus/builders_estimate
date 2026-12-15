# Flow map

Which doc covers which code. One row per code path (a file or a folder ending in `/`). `tools/index.py --check`
fails when a Python file is not covered by a row, or a row's doc is missing.

| Code | Doc |
|---|---|
| tools/jobsync.py | architecture/design/job-context.md |
| tools/takeoff_lib.py | architecture/design/takeoff-lib.md |
| golden/key.py | architecture/design/golden.md |
| golden/quote_rows.py | architecture/design/golden.md |
| golden/judge.py | architecture/design/golden.md |
| golden/calibrate.py | architecture/design/golden.md |
| golden/storeys.py | architecture/design/golden.md |
| tools/ | architecture/design/loop.md |
| tests/ | architecture/design/loop.md |
| trial/ | architecture/design/trial.md |
| tools/house.py | architecture/design/house-client.md |
| estimate/ | architecture/design/draft-writer.md |
