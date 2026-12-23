# Coordinate dependencies

Derive the rules yourself from the approved scope, repository roles, local specs, interfaces, task lists and manager replies. The user can describe constraints in ordinary language. Ask only about unresolved ownership or product choices. Do not ask them to write a dependency file. Keep the rules in this delivery run. Keep contracts, specs and tasks in the owning worktrees.

## Before dispatch

Use `dispatch.py` as in [chat coordination](chats.md). For multiple projects, `start RUN` requires a `dependencies` list. Use `[]` only after determining the projects are independent within the authorized stages. Include only stages within `through`. Reassess when extending scope, after Clarify or Tasks, and when inputs change. Call `update RUN` with the complete replacement list on stdin, preserving existing rules. Reconcile pending messages before updates.

Every rule connects one producer's `stage` or `task` to one consumer's `required_before` or `required_before_task`. Use exact map keys and local task IDs. Multiple prerequisites must all pass. The helper includes each repo's own stage order and rejects cycles. If there is a cycle, identify the conflicting edges and agree on an earlier deliverable or split scope before proceeding. Never drop a real prerequisite just to advance.

For a new API, identify the provider and all consumers. Allow independent Specify and Clarify. Hold consumer Plan for a reviewed contract. When design depends on consumer feedback, hold provider Tasks for the consumer's Plan review. For example

```json
{"dependencies":[
  {"producer":"backend","stage":"plan","artifact":"wallet-api","consumer":"frontend","required_before":"plan"},
  {"producer":"frontend","stage":"plan","consumer":"backend","required_before":"tasks"}
]}
```

If the provider needs consumer decisions first, add a rule from consumer Clarify to provider Plan. For a stable existing contract, establish its owner and reviewed version in the earliest relevant producer stage. Never infer a dependency solely from directory names.

## Pass a reviewed artifact

1. Include each required output name and expectations in the provider's scoped input. For an HTTP API inspect endpoints, request and response fields, types, validation, nullability, authorization, errors and examples against the approved behavior. Use the project's contract format, such as OpenAPI. Check external references too. Register separate named files for schemas that can change independently.
2. On a successful producer `record` include `"artifacts":{"wallet-api":"specs/001-wallet/contracts/wallet.yaml"}` alongside the normal reply fields. Supply exactly the named files for this stage, relative to that project's selected directory. The helper checks the files and records their hashes. Review semantics yourself.
3. Consumer messages include the reviewed paths and hashes. Require the consumer to check the same revision and report gaps before coding. Relay corrections to the owner. Never silently create a competing contract or guess missing fields.
4. Read `stale` on every status. A changed or missing input blocks dependent results, even if a message was already issued. Resolve outstanding turns, record blockers truthfully, then `reopen RUN plan backend` for a changed provider Plan. Reopening clears dependent receipts transitively. Inspect `invalidated` and review existing work before reissuing affected assignments. Never reset files or repeat edits blindly.

## Schedule implementation work

When recording Tasks, include `"taskFile":"specs/002-wallet/tasks.md"` with the actual repo-relative path. Confirm unique checkbox IDs, local ordering, integration cases and dependencies. Before issuing dependent work, update the rule list with the real IDs. If a prerequisite is unknown, defer that assignment until resolved. Add the following entries to the earlier example only if they match the actual tasks.

```json
[
  {"producer":"backend","task":"T002","consumer":"frontend","required_before_task":"T006"},
  {"producer":"frontend","task":"T005","consumer":"frontend","required_before_task":"T006"}
]
```

- Consult `next[PROJECT]` for `stage`, `ready`, `waiting`, `readyTasks` and `blockedTasks`. A pending turn needs reconciliation. Resume a question or blocker only with its resolution. Independent work can continue. For instance the UI may use a mock while the live integration task waits for the provider endpoint.
- Use `prepare RUN implement PROJECT --tasks T003 T004` to assign a safe subset of ready IDs. Omitting `--tasks` selects all currently ready IDs. Respect native phase order, checklist gates, tests and local prerequisites. The worker must stop at the batch boundary. If local rules conflict, report a blocker.
- Review code and checks for the assigned IDs. A `done` reply applies only to this batch. The helper also checks the actual task markers and rejects extra completions. A checkbox alone never releases dependent work. Partial batches leave the project in Implement. Other projects can consume a verified task immediately.
- Reopening a task invalidates its consumers. Reopening an entire Implement stage requires reviewing all its task IDs again. Changed task definitions require a Tasks review. For new unchecked IDs appended by Converge, the helper preserves earlier completions and returns to Implement. Review new dependencies before dispatch. Verify the actual cross-project journey before reporting integrated success.
