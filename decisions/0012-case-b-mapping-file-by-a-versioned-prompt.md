# 0012: Case B: Claude writes a mapping file by a versioned prompt; plain code checks it and writes a priced copy

Status: Proposed (decided by Claude in W2.7, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0006](0006-input-cases-and-priced-bill-first.md) (case B first), [0007](0007-one-internal-form-for-all-input-cases.md)
(one internal form) and [0008](0008-rate-build-up-engine-in-our-own-code.md) (engine in our code). Design:
[priced bill](../architecture/design/priced-bill.md).

## Context

- In case B the quantities are given; the work is mapping each bill item to one of the firm's systems, then pricing.
- Rule 6: no model on our server. Claude reads, on the firm's plan; plain code must check what it wrote.
- `request.json` already has a `mapping` list, but it holds no record of who mapped, by which instructions, against
  which library version, or what to ask when an item cannot be mapped.
- The estimator returns the bill in the main contractor's layout; we must never change the file we were sent.

## Decision

- **Mapping is its own file**, `mapping.json` (`mapping.v1` schema, checked by `schema.py`'s own checker): one entry
  per bill item, mapped (system, unit as read, confidence, why, systems considered) or unmapped (reason, question,
  to the estimator or the main contractor); plus the job, the library name and version, the prompt version, who
  made it and when.
- **Claude follows a versioned prompt in the repo**, `src/builders_estimate/prompts/map_bill.v1.md`, never edited
  in place (a change is v2). Each mapping names the prompt version, so scores can be compared by prompt.
- **Plain code checks every mapping before pricing** (`src/builders_estimate/bill.py:check_mapping`): every bill
  item once, systems in the library, units agree (no conversion), no qty means unmapped, fields per status. Any
  problem: nothing is priced.
- **Plain code applies it**: the mapping file replaces the request's own `mapping` and `unpriced`, then the engine
  prices as usual. Unmapped items become "not priced" with Claude's question, to whom it says.
- **The priced bill is a new workbook** in the bill's own order, every row kept, our rate and total filled in,
  unpriced rows flagged; the input files are only read, and the run refuses an output path that is an input.
- Mock mappings are eval files (`evals/mappings/*.mock.vN.json`, hashed in the manifest). Real mappings stay in the
  private store.

## Options considered

- **Mapping inside request.json only (as W2.4).** No new file, but no record of prompt, library version or
  questions, and a remap would change the request.
- **Plain-code matching by description words.** No model at all, but bill wording varies by QS; it would need a
  synonym table per firm and still guess. Could be a second checker later (P20).
- **Write the rates into the main contractor's own xlsx.** What the estimator really returns, but needs the real
  bill's layout (cells, sheets, formulas), and no bill file exists yet (P35). Parked (P40).

## Consequences

- One more schema (`mapping.v1`) and one more eval file kind.
- Each case B run can be scored by prompt version and library version.
- The J-002 mapping is not a blind test: the mock request already held a mapping (P41).
- The estimator's confirmation of each mapping is not recorded yet (P42).
