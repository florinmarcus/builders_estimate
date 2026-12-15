# 0003: Each real job's context lives in S3, synced to every session

Status: accepted (13 Dec 2026, Florin: "yes, build the sync")

## Context

The firm's past jobs (tender pack in, priced quote out) sit in S3 under `jobs/JOB/`. They can never go in git
(ADR 0001). Our notes on each job (what the input is, where the output is) were written in a session container,
which is wiped when the session ends. Florin asked for proper context engineering: one file set per job, kept in
step with S3 on every change, so a new session recovers everything.

## Decision

- Per job, S3 `jobs/JOB/review/` holds `context.md` (the summary, written by Claude), `sources.md` (made by code
  from the S3 listing: input, output, derived files) and `manifest.json` (the listing at last review).
- Sessions keep a copy in `private/jobs/JOB/` (git-ignored). `tools/jobsync.py` pulls at session start, pushes
  after each edit and at the end of each turn (Claude Code hooks).
- A file changed on both sides is a conflict: nothing is overwritten; the S3 copy is saved next to it.
- New or changed firm files since the last review flag the job "needs review".
- The bucket name is in Parameter Store (`/builders-lab/estimate/jobs-bucket`); the code holds no job names.
- Context sits inside each job's folder, so removing a job's folder (builders-takeoff ADR 0051) removes its notes.

## Options considered

- Notes in git: not allowed (public repo, ADR 0001).
- Notes only on the laptop: lost to cloud sessions.
- A separate S3 prefix for notes: survives a job's removal; rejected.

## Consequences

- Every session needs boto3 and the AWS key; without them the hooks print a warning and do nothing.
- Our IAM user cannot delete in S3, so a moved file is replaced by a one-line note (P17).
