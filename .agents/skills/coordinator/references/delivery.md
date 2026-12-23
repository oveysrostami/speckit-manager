# Feature delivery

Use [the dispatch protocol](chats.md) and [dependency rules](dependencies.md) for all seven stages, even with one repository. Each project follows these stages independently, with a separate message for each stage or authorized task batch. Never paste this sequence into a manager assignment. A numbered product milestone starts its own run.

Select only initialized code worktrees that need changes. Keep specs, plans, tasks and code in those worktrees. For an assessed idea use the approved product-interview handoff for the selected feature IDs. Preserve the same product revision across workers. Keep the full interview in the product worktree. For a direct feature take the user's concrete request as input. Use each repository's constitution and local skills. If a constitution is missing or still a scaffold, request [`$coordinator-constitution`](../../coordinator-constitution/SKILL.md) for that project before delivery. A delivery request alone cannot approve constitution changes.

Only Specify uses `text` in ordinary delivery. Send the approved goal, observable behavior, project scope, product requirements and decisions, relevant files, documentation, known contracts and dependencies, exclusions and acceptance criteria. Omit unrelated interview history. Record the resulting real `feature` directory separately per repository. Keep the local Spec Kit marker authoritative when present.

Every subsequent ordinary prompt is exactly `$speckit-clarify`, `$speckit-plan`, `$speckit-tasks`, `$speckit-analyze`, `$speckit-implement` or `$speckit-converge`, one per turn, without any other text.

- In Clarify consult approved decisions first. Merge equivalent questions across projects before asking the user once. Never invent product decisions. Use `prepare` on that same stage with `text` containing only the answer and indispensable context. Repeat until explicit clarity. Do not restart Specify or Clarify. A real scope change goes back to the product owner.
- Plan assigns each shared contract to one owner. Verify that consumers review that version. Handle conflicting constitutions first. Tasks must cover cross-project acceptance including negative cases.
- For Implement authorize all ready work by default. Narrow only for real dependencies or conflicting writers. Respect local order and checklist gates. Preserve checked work and confirm actual evidence. A partial result with reviewed completions includes `completedTasks`. Investigate why other independent work stopped and continue those IDs when safe.

## Review loops

Normalize the manager's explicit report into these fields on `record`. Do not require specific phrasing. A full successful review requires zero unresolved items, including minor and overflow findings. Incomplete checks are blockers.

| Stage | Observed outcome | Next action |
| --- | --- | --- |
| Analyze | `{"outcome":"findings","findingCount":5}` | Separate correction then fresh Analyze |
| Analyze | `{"outcome":"clean","findingCount":0}` | Release eligible implementation |
| Converge | `{"outcome":"tasks_appended","findingCount":3}` | Verify new tasks then Implement |
| Converge | `{"outcome":"converged","findingCount":0}` | Verify actual acceptance |

Analyze is read-only. When action is `correction` use `prepare RUN analyze PROJECT` with `files` listing only affected feature files and `text` a short standalone instruction in the session language, e.g. “مشکلاتی که در تحلیل قبلی پیدا کردی رو برطرف کن.” No skill call. Check actual edits and resolve contract or product changes separately. Then prepare a fresh Analyze with no text. Preserve all unrelated stages.

Converge can append one new unchecked task per actionable gap. Verify the unchanged prior checklist, new IDs and dependencies. Implement only the remaining work, then run a new Converge. Never reopen earlier stages just for new tasks. Honor any requested earlier checkpoint. Full delivery requires explicit convergence across all projects.

No pass limit. If findings repeat, a correction changed nothing relevant, old tasks reappear or the same environment failure recurs, pause that assignment. Inspect the precise cause and change the approach before continuing. Ask for a decision only when required. Never treat a stalled loop as success.

## Recovery and checks

After compaction compare the actual checkout, `.specify/feature.json` (`feature_directory`), active feature path, current pending stage, allowed IDs, reviewed inputs and assignment in the worktree's private Git metadata. Never follow a conflicting summary or environment override. On unrelated file changes, wrong skill, wrong feature or task IDs, withhold success and inspect the live turn. Use an official stop action only if explicitly available and authorized. This host exposes no reliable arbitrary-turn interrupt. Preserve evidence, record a terminal blocker, resolve the conflict and recover only the affected assignment. Never silently switch chat or worktree.

During development use targeted module, regression and quality checks. At acceptance verify the actual joint journey and every constitution gate against the delivered revisions. Reuse checks only for the same inputs, scope, environment and relevant revision, including uncommitted edits. A documentation-only link needs only a link check. On failure diagnose, repair in scope, rerun the failed and related checks, then perform the required final verification. No weakened thresholds or unauthorized unrelated fixes.

Include `checks` in `record`, `resume` or `checks RUN PROJECT`. Each entry contains `scope`, exact `revision`, `gate` (development, acceptance, ci or release), `result` (passed, feature, pre-existing, environment, dependency, incomplete or release) and `evidence`. A pre-existing failure requires `baseline` proof. On relevant changes mark only affected prior checks incomplete until verified. Report outstanding CI and release conditions separately. Absence of recorded failures never proves readiness. Report timings as observations between dispatch and review, including host waits. Repeated stages may include useful further batches.
