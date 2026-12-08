# Decisions

`NNNN-short-title.md`: status, context, decision, options considered, consequences. An accepted ADR is never
rewritten; a change is a new ADR, and "Changed by" points from the old one to it. Next number:
`python3 tools/next_id.py adr`.

| ADR | Title | Status | Changed by |
|---|---|---|---|
| [0001](0001-public-repo-generic-content.md) | Public repo, generic content only | accepted | |
| [0002](0002-first-build-interiors-rate-build-ups.md) | First build: interiors rate build-ups from take-off quantities | proposed | [0006](0006-input-cases-and-priced-bill-first.md) (order: priced bill first), [0008](0008-rate-build-up-engine-in-our-own-code.md) (where the engine lives) |
| [0003](0003-evaluation-first.md) | Evaluation first: one harness scores all three directions | proposed (W2.2), waiting for Florin's review | |
| [0004](0004-sent-price-is-the-baseline.md) | The price the firm sent is the baseline; four scores per job | proposed (W2.2), waiting for Florin's review | |
| [0005](0005-tuning-and-held-out-split.md) | Tuning and held-out jobs: split by date at intake; real jobs outside git | proposed (W2.2), waiting for Florin's review | |
| [0006](0006-input-cases-and-priced-bill-first.md) | Three input cases; the priced bill (case B) first | proposed (W2.2), waiting for Florin's review | |
| [0007](0007-one-internal-form-for-all-input-cases.md) | One internal form for all input cases | proposed (W2.2), waiting for Florin's review | |
| [0008](0008-rate-build-up-engine-in-our-own-code.md) | The rate build-up engine lives in our own code (P13) | proposed (W2.2), waiting for Florin's review | |
| [0009](0009-draft-estimate-as-xlsx-with-a-json-twin.md) | The draft estimate is an Excel file with a JSON twin | proposed (W2.2), waiting for Florin's review | |
| [0010](0010-eval-harness-file-checks-and-score-definitions.md) | Eval harness: own checker for the v1 schemas; exact score definitions | proposed (W2.3), waiting for Florin's review | |
| [0011](0011-engine-v1-stdlib-xlsx-mock-library-in-evals.md) | Engine v1: xlsx by the standard library; mock library and prelims as eval files; markups in rates | proposed (W2.6), waiting for Florin's review | |
| [0012](0012-case-b-mapping-file-by-a-versioned-prompt.md) | Case B: Claude writes a mapping file by a versioned prompt; plain code checks it and writes a priced copy | proposed (W2.7), waiting for Florin's review | |
| [0013](0013-direction-2-erpnext-quotation-read-back.md) | Direction 2: the ERPNext agent writes a draft quotation; plain code reads it back into estimate.json | proposed (W2.8), waiting for Florin's review | |
| [0014](0014-job-intake-id-range-and-manifest-contents.md) | Job intake: real-job IDs J-101 to J-899; what the manifest may hold; sticky split rules | proposed (W2.11), waiting for Florin's review | |
| [0015](0015-eval-runner-runs-out-of-git-recorded-outputs-in-evals.md) | Eval runner: runs stay out of git; live options scored from recorded outputs in evals/; not-run rows | proposed (W2.12), waiting for Florin's review | |
| [0016](0016-case-c-scope-file-by-a-versioned-prompt.md) | Case C: Claude reads the schedule into a scope file by a versioned prompt; plain code checks each qty against the clause's own words | proposed (W2.13), waiting for Florin's review | |
| [0017](0017-take-off-bridge-reads-the-review-file.md) | Take-off bridge: plain code reads builders-takeoff's review file; Claude maps its lines as a mapping.v1 file; case C fills only an unshared "to measure" item | proposed (W2.14), waiting for Florin's review | |
| [0018](0018-draft-pack-job-folder-and-one-command.md) | Draft pack: a job folder with fixed file names; one plain-code command finds the case and writes the pack | proposed (W2.15), waiting for Florin's review | |
| [0019](0019-case-b-bill-workbook-layout-file-and-cell-edits.md) | Case B bill workbook: Claude writes a layout file; plain code reads the items and writes our rates into a copy of their workbook, cell by cell | proposed (W2.17), waiting for Florin's review | |
