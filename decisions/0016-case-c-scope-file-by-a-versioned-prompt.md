# 0016: Case C: Claude reads the schedule into a scope file by a versioned prompt; plain code checks each qty against the clause's own words

Status: Proposed (decided by Claude in W2.13, 8 Dec 2026); waiting for Florin's review

Follows [ADR 0006](0006-input-cases-and-priced-bill-first.md) (order B, C, A), [0007](0007-one-internal-form-for-all-input-cases.md)
(one internal form) and [0012](0012-case-b-mapping-file-by-a-versioned-prompt.md) (case B mapping file). Design:
[schedule](../architecture/design/schedule.md).

## Context

- In case C the main contractor sends its own schedule of works, scope email or tender letter: prose, some
  quantities, many missing, lump sums, things by others. Unlike a bill there is no item list to map: the items
  themselves must be read out of the prose.
- Rule 6: no model on our server. Claude reads, on the firm's plan; plain code must check what it wrote.
- The worst case C mistake is a quantity Claude made up or worked out (a unit converted, an area guessed), or a
  priced item the main contractor excluded. Both look like a normal priced line.
- The mock case C job of W2.4 (J-004) holds a request already split into items by hand, so it cannot test reading.

## Decision

- **The schedule is an input file of its own kind**, `schedule.v1`: the main contractor's numbered clauses with
  their own words, nothing added. A mock blind case C job (`evals/mock.v3.json`) holds a schedule instead of a
  request.
- **Claude writes a scope file**, `scope.v1`, following a versioned prompt
  (`src/builders_estimate/prompts/read_schedule.v1.md`, never edited in place). One item per thing to price, ref =
  the clause ref (or `clause/a`, `/b`), with one of five statuses: `priced`, `to measure`, `unmapped`, `excluded`,
  `provisional`. Every clause has an item or a note; notes of kind exclusion or assumption go into the draft quote.
- **A priced qty must be grounded**: the item carries `qty_text`, the clause's own words for the qty; plain code
  (`src/builders_estimate/schedule.py:check_scope`) checks they are in the clause, reads them (digits or number
  words) and they must equal the qty, in the item's unit. No unit conversion: a qty in another unit is "to measure".
- **Plain code makes the request**: excluded items are left out (they become quote exclusions), priced items are
  mapped, the rest are unpriced with Claude's question; the engine prices as usual.
- **Scored two ways, as case B**: against the setter's answer key (status, system, qty per item;
  `src/builders_estimate/schedule.py:compare_to_key`) and against the made-up sent estimate
  (`src/builders_estimate/score.py:score`, sent lines by clause ref, no matching table). Mock scope files are eval files in `evals/scopes/`; the runner prices a schedule job through its
  highest-version scope file.

## Options considered

- **Claude writes request.json directly.** No new schema, but no record of exclusions, "to measure", the words a
  qty came from, the prompt or library version; a made-up qty could not be caught.
- **A matching table per job (as J-004).** Works when a person splits the items; here the reader's refs are not
  known in advance. Clause refs make the sent lines and the scope items meet without a table.
- **Plain code reads quantities out of the prose itself.** No model for numbers, but it cannot tell which number in
  a clause is the qty (heights, board sizes, fire ratings, dates). It is used as a check on Claude's choice instead.
- **Price "to measure" items at a guessed qty.** A fuller price, but a guess that looks like a measure (rule 3).

## Consequences

- Two more schemas (`schedule.v1`, `scope.v1`) and one more eval file kind (`evals/scopes/`).
- Case C drafts are short of the sent price by every item to measure until take-off exists (P24, P54): the score
  shows it as missed lines.
- Copying a real schedule's clauses into `schedule.v1` is by hand for now (P53).
