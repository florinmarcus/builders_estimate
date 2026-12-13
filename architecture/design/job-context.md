# Job context sync (W1.14)

Real past jobs from the firm sit in S3, never in git (ADR 0001, rule 1). Each job gets a context folder: our
notes on what the job's input and output are. Sessions are short-lived containers, so the notes live in S3 and every
session works on a local copy kept in step with S3. Decision: [ADR 0003](../../decisions/0003-job-context-in-s3.md).

## Where things are

```mermaid
flowchart LR
    subgraph s3["S3 bucket (name in Parameter Store /builders-lab/estimate/jobs-bucket)"]
        direction TB
        inc["jobs/JOB/incoming/<br/>INPUT: tender pack the firm got"]
        quo["jobs/JOB/quote/<br/>OUTPUT: the firm's priced quote"]
        der["jobs/JOB/derived/<br/>our own earlier tool output"]
        rev["jobs/JOB/review/<br/>CONTEXT: context.md, sources.md,<br/>inventory.md, inventory.json, manifest.json"]
    end
    subgraph local["session container (git-ignored)"]
        loc["private/jobs/JOB/<br/>same files as review/"]
        st[".sync.json<br/>S3 ETag + hash at last sync"]
    end
    rev <-->|"pull at session start<br/>push after each edit and at turn end"| loc
    inc & quo & der -->|"listed, never copied"| man["manifest.json + sources.md<br/>(made by code)"]
    inc & quo -->|"zip index read by ranged GETs,<br/>nested zips opened"| inv["inventory.md + inventory.json<br/>every file inside, by kind"]
    inv --> loc
    man --> loc
```

- `context.md`: the human summary of the job (written by Claude, checked by the manager).
- `sources.md`: made by code from the S3 listing. Lists every input, output and derived file with size and date.
- `inventory.md`: made by code. Every file inside the input and output, one line each, with its kind. Zips are
  read by their index only (ranged GETs, no download); nested zips are opened too. `inventory.json` caches it per
  S3 key and ETag, so a zip is read again only when it changes.
- Kinds: PDF (drawings, specs, reports), CAD (dwg, dxf, dwf, dgn), BIM model (rvt, rfa, ifc, nwd, nwc),
  spreadsheet, Word document, text, email (msg, eml), image, nested archive, CAD backup or lock, shortcut, other.
  `sources.md` shows a count per kind for each input and output file.
- Superseded: a file whose folder is named SS, `_SS`, Superseded, Superceded, Old, Archive or Previous. A guess from
  folder names, not from the drawings' revisions.
- `manifest.json`: the S3 listing as it was when the context was last reviewed. If S3 changes after that (new
  drawings, a new quote), pull reports the job as "needs review". `reviewed JOB` resets it.
- Job folder names come from the S3 listing. The code holds no job names.

## One file, three cases

```mermaid
flowchart TD
    a{"changed since<br/>last sync?"} -->|"only S3"| p["pull: download"]
    a -->|"only local"| u["push: upload"]
    a -->|"both"| c["CONFLICT: keep local,<br/>save S3 copy as NAME.s3.md,<br/>stop for that file"]
    a -->|"neither"| n["nothing"]
```

## Hooks (`.claude/settings.json`)

| Event | Runs | Effect |
|---|---|---|
| SessionStart | `jobsync.py hook-start` | pull all jobs, print a short status into the session |
| PostToolUse (Edit, Write) | `jobsync.py hook-edit` | push the file just edited, if it is under `private/jobs/` |
| Stop | `jobsync.py hook-stop` | push anything still changed (covers files written by scripts) |

Hooks never block work: on a failure (no network, no boto3, no AWS key) they print one warning line and exit 0.

## Commands

```
python3 tools/jobsync.py status          # per job: local vs S3, input/output changes since review
python3 tools/jobsync.py pull | push
python3 tools/jobsync.py reviewed JOB    # mark the job's current S3 listing as reviewed
```

## Where in the code

`tools/jobsync.py:pull`, `tools/jobsync.py:push`, `tools/jobsync.py:status`, `tools/jobsync.py:listing`,
`tools/jobsync.py:sources_md`, `tools/jobsync.py:inventory`, `tools/jobsync.py:inventory_md`,
`tools/jobsync.py:kind`, `tools/jobsync.py:superseded`, `tools/jobsync.py:changes`, `tools/jobsync.py:reviewed`, `tools/jobsync.py:hook`.
Tests: `tests/test_jobsync.py`.
