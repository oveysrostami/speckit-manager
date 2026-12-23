# Feature delivery

Use [the dispatch protocol](chats.md) and [dependency rules](dependencies.md) for all seven stages, even with one repository. Each project follows these stages independently, with a separate message for each stage or authorized task batch. Never paste this sequence into a manager assignment. A numbered product milestone starts its own run.

Select only initialized code worktrees that need changes. Keep specs, plans, tasks and code in those worktrees. For an assessed idea use the approved product-interview handoff for the selected feature IDs. Preserve the same product revision across workers. Keep the full interview in the product worktree. For a direct feature take the user's concrete request as input. Use each repository's constitution and local skills. If a constitution is missing or still a scaffold, request [`$coordinator-constitution`](../../coordinator-constitution/SKILL.md) for that project before delivery. A delivery request alone cannot approve constitution changes.

1. `$speckit-specify` in each involved project with its part of the user-visible outcome, current constraints, examples, exclusions and decision references. Keep the full resulting feature path per repo. They need not share numbers.
2. `$speckit-clarify` even if the outcome is no open issues. Require a coverage summary or an unanswered question, then a hard stop. Relay only unresolved decisions and resume this same stage for affected managers. If scope changes revisit the product definition.
3. `$speckit-plan` within each project. Agree on shared interfaces and one authoritative owner per agreement. Have consumers review the same version, including error cases. Escalate conflicts between constitutions before coding.
4. `$speckit-tasks` per project. Identify cross-project prerequisites and real integration checks, including negative scenarios. Keep task ownership local.
5. `$speckit-analyze` is read-only. Compare coverage against the selected F/BR IDs across repos and repeat the first review loop until clean.
6. `$speckit-implement` per ready project. Respect checklist gates. Parallelize only independent work, serialize conflicting edits, and allow one active writer per checkout. Record checks against the actual revision.
7. `$speckit-converge` per project. Repeat the second review loop until explicitly converged.

## Review loops

Each pass requires a fresh ticket, turn, verified model, evidence and full review. Add the following fields to the usual `record` JSON for a finished review turn with `status: done`. Match them to the actual report. A missing or inconsistent report needs clarification in the same stage. Never infer success from silence or from a recommendation to proceed.

| Review | Extra fields | Coordinator action |
| --- | --- | --- |
| Analyze with issues | `{"outcome":"findings","findingCount":2,"repairStage":"tasks"}` | Correct the earliest affected stage, then rerun all affected steps through Analyze. |
| Analyze with zero issues | `{"outcome":"clean","findingCount":0}` | Release eligible implementation work within scope. |
| Converge with new tasks | `{"outcome":"tasks_appended","findingCount":2}` | Review the new dependencies, implement ready batches and run Converge again. |
| Converge with zero gaps | `{"outcome":"converged","findingCount":0}` | Verify the explicit converged report, checked work and unchanged task file. |

**Analyze → correction → Analyze.** Count every outstanding finding, including low severity and overflow. Include actionable IDs, evidence and corrections in the review summary. The helper reopens the earliest owner (`specify`, `clarify`, `plan` or `tasks`) and dependent work. Do not reopen twice. Check `next[PROJECT].lastReviews.analyze`. Send the findings to the owner in a separate assignment, preserve existing feature paths, update only the affected content, and recheck contracts and task dependencies. A task correction must change the existing task definitions. Even if the manager says the issues are fixed, send a fresh read-only Analyze assignment. Keep going until a complete report shows zero findings.

**Implement → Converge → Implement.** When Converge identifies gaps, match one newly appended unchecked ID per actionable finding against the live task file. The helper reopens Implement while preserving verified IDs. Assign only remaining ready IDs. After every required batch is verified, send a new Converge assignment. Recheck the entire feature each time, including previous gaps. Require explicit convergence in every involved repository.

Neither loop has a pass limit. Continue automatically within authorized scope. Never combine review and editing in one turn. If a decision, permission, unresolvable conflict or repeated lack of progress prevents safe correction, report the precise blocker and keep the run open. Resume with the same run and model choices after resolution.

Verify the combined user journey against the original acceptance criteria on compatible revisions. Preserve evidence in the owning repo. Distinguish local completion, integration evidence and untested release conditions. Never claim that checking boxes alone proves end-to-end success.
