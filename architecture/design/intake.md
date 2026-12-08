# Job intake

Takes a real past job into the evals without putting it in git. A person copies the firm's pack into a private
store outside git; one command gives it a made-up ID, hashes its files, records the case and dates, splits it
(tuning or held-out) and writes the next manifest `evals/jobs.vN.json`. Code part of W2.5, built in W2.11 and tested
on made-up packs only ([ADR 0005](../../decisions/0005-tuning-and-held-out-split.md) split,
[ADR 0014](../../decisions/0014-job-intake-id-range-and-manifest-contents.md) IDs and manifest contents).

```mermaid
flowchart LR
    subgraph priv["private store, outside git (BE_JOB_STORE)"]
        pack[("pack folder<br/>firm's files")]
        side[("intake-private.json<br/>ID -> folder name,<br/>exact dates")]
    end
    subgraph code["intake.py, plain code"]
        scan["scan: kind by extension,<br/>sha256, size"]
        id["next made-up ID<br/>J-101 .. J-899"]
        guess["case guess by kinds<br/>(sheet: B, else A)"]
        split{"per case: newest third<br/>by sent date,<br/>new or held-out only"}
    end
    p(["person: --case A/B/C,<br/>--received, --sent"])
    pack --> scan --> id --> guess --> p
    p --> split
    id --> side
    split -- "held-out" --> man
    split -- "tuning" --> man
    burn(["person: burn J-1nn<br/>(looked at after a change)"]) --> man
    man[("evals/jobs.vN+1.json in git<br/>ID, case, months, split, burnt,<br/>sha256 + kind + bytes per file<br/>no names, no file names, no £")]
    classDef human fill:#d6f5d6,stroke:#060,color:#111
    class p,burn human
```

- **Store.** From `--store` or the `BE_JOB_STORE` variable. Refused if it is inside this repo or inside any git
  work tree (a `.git` above it), so a real pack cannot be committed by mistake. The pack must be a folder inside
  the store. Where the store lives waits for the firm (P22, Q15).
- **What goes in git.** Per job: made-up ID, case (and the code's guess), received and sent month, split, burnt,
  the version it was added in, a sha256 of the whole pack and, per file, sha256, kind and size in bytes. Never the
  folder name, a file name, a firm or client name, an exact date or any money. The schema allows no other field.
- **What stays private.** `intake-private.json` in the store: ID to original folder name, exact dates, files.
  The command never prints a folder or file name, only IDs and counts.
- **Made-up ID.** Next free `J-1nn` upward (J-101 first). Mock jobs are `J-0nn`, test fixtures `J-9nn`, so real
  and made-up never clash and are told apart at a glance. An ID is never reused.
- **Case.** The code guesses from file kinds (a spreadsheet: B, a bill; else A). C (a schedule or scope) cannot be
  told from kinds. A person must give `--case`; nothing is written without it.
- **Kinds by extension.** pdf; cad (dwg, dxf); sheet (xlsx, xls, xlsm, csv); word (docx, doc); email (eml, msg);
  other. Hidden files (a name starting with `.`) and `Thumbs.db` are skipped.

## Split

```mermaid
flowchart TB
    all["jobs of one case,<br/>sorted by sent date (then ID)"] --> k["k = 0 if fewer than 2 jobs,<br/>else max(1, floor(n x share)),<br/>share 1/3 by default"]
    k --> top["newest k jobs"]
    top --> el{"new in this version,<br/>or held-out already?"}
    el -- yes --> ho["held-out"]
    el -- "no (tuning or burnt)" --> tu["stays tuning<br/>(held-out falls short)"]
    rest["held-out, no longer<br/>in the newest k"] --> tu2["moves to tuning<br/>(never looked at: safe)"]
```

- Tuning never becomes held-out: a tuning job may have been looked at. Burnt is tuning for good.
- A held-out job that newer jobs push out of the newest k moves to tuning. It was never looked at, so it is safe.
- The rule is a function of the jobs and dates, not of the run: the same jobs give the same split. Take in a batch
  of past jobs together (`add --queue` for all but the last), or the order of intake decides which were "new".
- `burn ID ...`: a held-out job someone looked at after changing an option (ADR 0005). It becomes tuning and
  burnt; burnt is never undone. New jobs make the next held-out set.

## Versions

- A manifest is never edited. Each change writes `jobs.vN+1.json` (exclusive create: an existing file is never
  overwritten), names the previous file and its sha256, and copies every prior job.
- `check_successor` refuses a new version that drops a job, changes a job's case, dates or files, unburns a job,
  or moves a tuning job to held-out.
- The new file's sha256 is added to `evals/MANIFEST.json`, so `tests/test_evals_manifest.py` guards it.

## Run

```
export BE_JOB_STORE=/path/outside/git
python3 -m builders_estimate.intake add PACK --case B --received 2026-10-02 --sent 2026-10-20 --dry-run
python3 -m builders_estimate.intake add PACK --case B --received 2026-10-02 --sent 2026-10-20
python3 -m builders_estimate.intake add PACK2 ... --queue     # register only; written with the next version
python3 -m builders_estimate.intake write                    # write queued jobs as the next version
python3 -m builders_estimate.intake burn J-102 J-104         # held-out looked at: new version, burnt
python3 -m builders_estimate.intake check evals/jobs.v2.json
```

`--dry-run` prints what it would do and writes nothing. `--evals DIR` writes elsewhere (tests).
`--held-out-share 1/4` changes the share; it is kept in the manifest and carried to the next version.

## Exit codes

The same scheme as the estimating commands ([ADR 0020](../../decisions/0020-command-exit-codes.md); W2.25). A
refusal prints `refused: <reason>`; nothing is written.

| Code | Means | Examples |
|---|---|---|
| 0 | done (or, with `--dry-run`, what would be done) | `J-101: 3 file(s) ...`; `check` finds no problem |
| 1 | a file it reads has a problem | a pack missing or changed since `add`; a pack with no files or a symbolic link; a new manifest that fails its checks; `check` finds problems; a manifest or `intake-private.json` that is missing or not JSON (`cannot read: ...`, never a traceback) |
| 2 | the command, an argument or a place is wrong, or the step is refused | no store, store not a folder, inside this repo or a git work tree; the pack not a folder inside the store; `--case` missing; a bad date or share; sent before received or in the future; a folder or files taken in already; nothing to write; a burn of a job not held-out or not in the manifest; a manifest version that exists; a store that does not hold the manifest's jobs; no free ID |

`src/builders_estimate/intake.py:IntakeError` carries the code (`INPUT` 1, `REFUSED` 2, the default).

## Where in the code

- Store and pack: `src/builders_estimate/intake.py:store_path`, `src/builders_estimate/intake.py:inside_git`,
  `src/builders_estimate/intake.py:scan_pack`, `src/builders_estimate/intake.py:file_kind`,
  `src/builders_estimate/intake.py:guess_case`.
- IDs: `src/builders_estimate/intake.py:next_id`.
- Split and versions: `src/builders_estimate/intake.py:assign_split`,
  `src/builders_estimate/intake.py:build_next`, `src/builders_estimate/intake.py:check_successor`,
  `src/builders_estimate/intake.py:write_manifest`.
- Checks: `src/builders_estimate/intake.py:check_manifest`, `src/builders_estimate/schema.py:check_file`
  (`jobs.v1`); schema `src/builders_estimate/schemas/jobs.v1.json`.
- Commands: `src/builders_estimate/intake.py:add`, `src/builders_estimate/intake.py:write`,
  `src/builders_estimate/intake.py:burn`, `src/builders_estimate/intake.py:main`.
- Tests: `tests/test_intake.py` (made-up packs in temporary folders only).

## Open points

P22 (where the store lives), P47, P48, P49. Questions Q7, Q15, Q16. The code is ready; W2.5 waits for the first
real job and the store.
