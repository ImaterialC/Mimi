# ADR-0013: Orthogonal Statuses and Category Policy

- Status: Accepted by Architecture Recovery ratification, 2026-12-14
- Amends: ADR-0006, ADR-0009
- Decision records: DR-03, DR-04

## Decision
Stewardship records five independent status axes: `mapping_status`, `migration_status`, `quality_status`, `runtime_status`, and `provenance_status`. A value on one axis cannot imply another. A byte-preserving `MOVE_ATOMIC` may move an `UNAUDITED` line when mapping, parity, cutover, and approval requirements pass. `quality_status = PASS` is not a move precondition.

Adopt `category-policy-v1`. Guessed Gate 6 UI limits of 120, 180, and 300 characters are `BUDGET_NOT_TESTED` or `LEGACY_HEURISTIC` warnings until observed in game for the relevant client and UI conditions. Route `skill_action.level_up_disp` to `SKILL` with `MECHANIC_AUDIT_REQUIRED`. Preserve field-specific newline decoding, including the 550 retained literal `\n` cases. Never normalize all fields universally.

Category rules record their source domain and field, client build or snapshot, rule kind, severity, evidence, confidence, reviewer, and effective version. Unknown visual/runtime behavior remains explicitly unknown. Structural integrity, placeholder, codec, and terminology checks remain governed by their existing contracts.

## Consequences
Language quality does not establish migration safety. Mapping does not establish translation quality. Unobserved UI budgets cannot hard-fail stewardship. Skill display fields require mechanics-aware review.
