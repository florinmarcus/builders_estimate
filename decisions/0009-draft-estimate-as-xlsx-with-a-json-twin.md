# 0009: The draft estimate is an Excel file with a JSON twin

Status: Proposed (decided by Claude in discovery W2.2, 8 Dec 2026); waiting for Florin's review

## Context

- The estimators likely work in Excel (not confirmed: Q3). Bills often come as xlsx.
- A draft must be easy for an estimator to check and change (rule 5), and the harness must score it by code.

## Decision

- Every option's result is `estimate.json` (ADR 0007). From it, plain code writes one .xlsx for the estimator:
  Summary, Lines, Materials, Labour, Assumptions, Questions.
- Case B also writes the rates into a copy of the main contractor's own bill, so it can be returned as is.
- The draft quote (cover text, price, inclusions, exclusions, qualifications, validity) is made from the same JSON.
  We never send it.
- The xlsx is output only: never read back. Layout follows the firm's own sheet once seen (P23).

## Options considered

- **xlsx plus JSON (chosen).** Estimators keep their tool; code keeps a clean record.
- **A web screen.** More work, a new habit for the estimators, and a server to run.
- **Straight into an ERP.** The ERP is not chosen; post-contract only for now.

## Consequences

- An xlsx writer is needed (a library choice for W2.6; plain code).
- Changes an estimator makes in the xlsx are not captured. Learning from their fixes is later (P26).
