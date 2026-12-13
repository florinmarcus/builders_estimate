# 0004: Job input is stored unzipped in S3

Status: accepted (13 Dec 2026, Florin: "zip makes no sense, you can't use it at runtime, expand it and use its
contents")

## Context

Each real job's tender pack arrived as one zip in `jobs/JOB/incoming/`. A tool at runtime needs plain files (a
drawing, a CAD file, a schedule), not a zip. ADR 0003 left the input as the zip.

## Decision

- Every pack is unzipped into `jobs/JOB/input/`, one S3 object per file, with the pack's own folder paths.
  Nested zips are opened and become folders. This is the input to use.
- The zip stays in `incoming/` as received (proof of what the firm got; our IAM user cannot delete anyway).
- `tools/jobsync.py expand JOB` does it; `sources.md` checks every zip file is present in `input/`.

## Options considered

- Keep the zip and read it by index at runtime: every tool would need zip code and ranged reads. Rejected.
- Unzip into each session's container: 2+ GB per session start, lost at the end. Rejected.

## Consequences

- S3 holds each pack twice (zip and files), about 2.5 GB more for the four jobs.
- Removing a job (builders-takeoff ADR 0051) must remove `input/` too; it is inside the job folder, so a folder
  delete covers it.
