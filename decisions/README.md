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
| [0008](0008-rate-build-up-engine-in-our-own-code.md) | The rate build-up engine lives in our own code (P13) | proposed (W2.2), waiting for Florin's review | [0024](0024-build-our-own-small-estimating-app-inside-erpnext.md) (build-up may live in our own ERPNext app) |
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
| [0020](0020-command-exit-codes.md) | Command exit codes: 0 done, 1 input problem, 2 command wrong or refused, 3 draft written with items not priced | proposed (W2.19), waiting for Florin's review | |
| [0021](0021-bill-layout-v2-our-prelims-overheads-and-profit-into-their-bill.md) | Bill layout v2: our prelims, overheads and profit go into their bill where the layout names an item or a cell | proposed (W2.20), waiting for Florin's review | |
| [0022](0022-direction-2-blind-reader-chooses-items-plain-code-types-rates.md) | Direction 2 blind: the reader chooses ERPNext items through a small tool; items not quoted ride in the quotation terms | proposed (W2.22), waiting for Florin's review | |
| [0023](0023-source-documents-transcribed-by-a-versioned-prompt-checked-against-a-text-export.md) | Source documents to JSON: Claude transcribes by a versioned prompt; plain code checks the copy against a text export | proposed (W2.24), waiting for Florin's review | |
| [0024](0024-build-our-own-small-estimating-app-inside-erpnext.md) | Build our own small estimating app inside ERPNext: Claude fills Draft lines, plain code recomputes | accepted (W2.33, Florin 9 Dec 2026) | |
| [0025](0025-closed-licence-all-rights-reserved.md) | Closed licence: all rights reserved (P90) | accepted (Florin 10 Dec 2026) | |
| [0026](0026-app-pricing-rules-and-a-narrow-role-for-claude.md) | App pricing rules (3 dp rates, half up, provisional sums, GBP) and a narrow role for Claude | accepted (Florin 10 Dec 2026) | |
| [0027](0027-real-data-runs-on-its-own-small-aws-server.md) | Real data runs on its own small AWS server | accepted (Florin 10 Dec 2026) | |

## For Florin's review

All ADRs from 0003 were written by Claude on 8 Dec 2026 and are proposed. Each needs a yes, a no, or a change. A
change is a new ADR; the proposed text is not rewritten. Read in this order: each builds on the ones above it.

| ADR | What it decides | The question |
|---|---|---|
| [0002](0002-first-build-interiors-rate-build-ups.md) | First build: interiors rate build-ups from take-off quantities (4 Dec; order narrowed by 0006, place by 0008) | Still right as the base, read with 0006 and 0008? |
| [0003](0003-evaluation-first.md) | Build the eval harness first; every direction scored on one sheet; set up on tuning jobs, one frozen run on held-out jobs | Pick the direction by score, with you and the firm, not by demo? |
| [0004](0004-sent-price-is-the-baseline.md) | Baseline is the net total and lines the firm sent; scores: price delta, missed and extra lines, rate delta, time saved; won or lost recorded, not scored | Is "what the firm sent" the yardstick, lost bids too? |
| [0005](0005-tuning-and-held-out-split.md) | Split by date at intake: per case the newest third is held out, never tuned on; real jobs outside git | Newest third per case held out: yes? |
| [0006](0006-input-cases-and-priced-bill-first.md) | Three input cases A, B, C; build and score B first, then C, then A | B first, before the firm's case mix is known (Q14)? (All three now run on mock data.) |
| [0007](0007-one-internal-form-for-all-input-cases.md) | One internal form: `request.json` in, `estimate.json` out, for every case and direction | One form for all: yes? |
| [0008](0008-rate-build-up-engine-in-our-own-code.md) | The build-up engine is our own plain Python; an ERP later gets only sell rates and budgets (closes P13) | Build-ups stay in our code, not in an ERP? |
| [0009](0009-draft-estimate-as-xlsx-with-a-json-twin.md) | The draft is an xlsx made from `estimate.json`, never read back; draft quote from the same JSON; case B also fills their bill | xlsx plus JSON twin until we see the firm's sheet (Q9)? |
| [0010](0010-eval-harness-file-checks-and-score-definitions.md) | Own small schema checker; exact score rules: missed and extra as % of sent line value, medians for rate and qty delta, sheet in % to one place, no £ | These score rules? One decimal place or two (P50)? |
| [0011](0011-engine-v1-stdlib-xlsx-mock-library-in-evals.md) | xlsx written with the standard library (no openpyxl); mock rates and prelims as versioned eval files; markups inside rates by default | No xlsx library: yes? Markups inside rates by default? |
| [0012](0012-case-b-mapping-file-by-a-versioned-prompt.md) | Case B: Claude writes `mapping.json` by prompt `map_bill.v1`; plain code checks every item before pricing; any problem, nothing priced | Claude maps, plain code checks: yes? |
| [0013](0013-direction-2-erpnext-quotation-read-back.md) | Direction 2: the agent writes a draft ERPNext quotation (never submitted); plain code reads it back; bill ref at the start of each line; records prefixed per run | A fair test of ERPNext? |
| [0014](0014-job-intake-id-range-and-manifest-contents.md) | Real-job IDs J-101 to J-899; git holds only ID, case, months, split, hashes, file kind and size; the ID-to-folder map stays in the store; sticky split | Is that little enough for a public repo? |
| [0015](0015-eval-runner-runs-out-of-git-recorded-outputs-in-evals.md) | Runs (with £) stay out of git, mock too; live options scored from recorded outputs in `evals/recorded/`; a job not run is a row | Score ERPNext from a recording, not a live call: yes? |
| [0016](0016-case-c-scope-file-by-a-versioned-prompt.md) | Case C: Claude reads the schedule into `scope.json` by `read_schedule.v1`; a priced qty must be the clause's own words; else a question | Price only qtys the clause states: yes? |
| [0017](0017-take-off-bridge-reads-the-review-file.md) | Take-off bridge: plain code reads builders-takeoff's review file; Claude maps lines by `map_takeoff.v1`; case C fills only an unshared "to measure" item, never a stated qty | Map NRM 1 take-off lines by Claude's judgement before the firm answers Q5, Q6 (P8)? |
| [0018](0018-draft-pack-job-folder-and-one-command.md) | Draft pack: a job folder with fixed file names per case; one plain-code command finds the case and writes the pack; exit 0, 1, 2 | Fixed file names, untried by an estimator (P61): yes? |
| [0019](0019-case-b-bill-workbook-layout-file-and-cell-edits.md) | Case B workbook: Claude writes `layout.json`; plain code reads the items and writes our rates into a copy of their workbook, cell by cell | Return their own workbook with our rates, with our prelims and OH&P outside their totals unless the layout places them (ADR 0021)? |
| [0020](0020-command-exit-codes.md) | One exit-code scheme for the estimating commands; the pack now exits 3, as the engine, when items are not priced; `tools/` keep their own | Exit 3 = "draft written, items not priced": yes? (W2.20: bill, schedule, take-off and bill_xlsx write follow it; the eval runner keeps 0 when it ran, P74) |
| [0021](0021-bill-layout-v2-our-prelims-overheads-and-profit-into-their-bill.md) | Layout v2 may name an item or cell for our prelims, overheads and profit; written by the rate rules; not named, as before (closes P67) | Write them into their bill where the layout says, never over their figures: yes? |
| [0022](0022-direction-2-blind-reader-chooses-items-plain-code-types-rates.md) | Direction 2 blind: a fresh reader picks the ERPNext item and qty per bill item or clause; plain code checks the lines and types the rates; items not quoted as `Not priced:` paragraphs in the quotation terms; one recording file holds W2.8's and the blind read-backs | A fair blind test of ERPNext, with our checks in the tool (P77)? |
| [0023](0023-source-documents-transcribed-by-a-versioned-prompt-checked-against-a-text-export.md) | A schedule (PDF, Word, email) or a non-workbook bill is copied by Claude by `transcribe_schedule.v1` / `transcribe_bill.v1` into `schedule.v2` / `request.v2` (v1 plus a source block); plain code checks every clause word for word, in order, on its page, against a pdftotext export (Word and email read by plain code); NOT CHECKED without one | pdftotext on the firm's machine as the independent text, rather than a PDF library in our code? |

Two choices made in W2.16 (fixes from a code review) with no ADR of their own, to confirm:

1. **The engine command exits 3** when a mapped item cannot be priced (no system in the library, or another unit). It
   still writes the draft, with a "not priced" entry and a question. Now ADR 0020 (W2.19): the pack exits 3 too.
2. **Flow-map folder rows only for `tests/` and `trial/`**: every other code file needs its own row in
   [flows.md](../architecture/flows.md), or `tools/index.py --check` fails. Keep?
