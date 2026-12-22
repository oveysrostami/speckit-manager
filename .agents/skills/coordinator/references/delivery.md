# Feature delivery

Select only initialized code worktrees that need changes. Keep specs, plans, tasks and code in those worktrees. For an assessed idea use the approved product-interview handoff for the selected feature IDs. Preserve the same product revision across workers. Keep the full interview in the product worktree. For a direct feature take the user's concrete request as input. Use each repository's constitution and local skills. If a constitution is missing or still a scaffold, request [`$coordinator-constitution`](../../coordinator-constitution/SKILL.md) for that project before delivery. A delivery request alone cannot approve constitution changes.

1. `$speckit-specify` in each involved project with its part of the user-visible outcome, current constraints, examples, exclusions and decision references. Keep the full resulting feature path per repo. They need not share numbers.
2. `$speckit-clarify` even if the outcome is no open issues. Relay only unanswered questions. Avoid overriding a documented decision by guessing. If scope changes revisit the product definition.
3. `$speckit-plan` within each project. Agree on shared interfaces and one authoritative owner per agreement. Have consumers review the same version, including error cases. Escalate conflicts between constitutions before coding.
4. `$speckit-tasks` per project. Identify cross-project prerequisites and real integration checks, including negative scenarios. Keep task ownership local.
5. `$speckit-analyze` is read-only. Compare coverage against the selected F/BR IDs across repos. Resolve blockers in the owning stage with the necessary user input and rerun affected stages.
6. `$speckit-implement` per ready project. Respect checklist gates. Parallelize only independent work, serialize conflicting edits, and allow one active writer per checkout. Record checks against the actual revision.
7. `$speckit-converge` per project. When new tasks are appended, implement them and rerun converge. Surface recurring blockers and inconsistent contracts. Re-check affected consumers after a contract change.

Verify the combined user journey against the original acceptance criteria on compatible revisions. Preserve evidence in the owning repo. Distinguish local completion, integration evidence and untested release conditions. Never claim that checking boxes alone proves end-to-end success.
