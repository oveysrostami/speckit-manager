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

1. Identify the required outputs in Specify and the assignment state. For an HTTP API inspect endpoints, request and response fields, types, validation, nullability, authorization, errors and examples against the approved behavior. Use the project's contract format, such as OpenAPI. Check external references too. Register separate named files for schemas that can change independently.
2. On a successful producer `record` include `"artifacts":{"wallet-api":"specs/001-wallet/contracts/wallet.yaml"}` alongside the normal reply fields. Supply exactly the named files for this stage, relative to that project's selected directory. The helper checks the files and records their hashes. Review semantics yourself.
3. The consumer's local assignment contains reviewed paths and hashes. Verify the same version before use. A reviewed API can release the consumer immediately while producer tests continue. Gate a live test separately on the actual service or environment. Split local preparation, joint execution and acceptance to avoid cycles.
4. A changed checksum requests a focused diff review. While undecided, hold new work requiring that input. Preserve all existing receipts and collect in-flight results.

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
- For a confirmed invalid task use `reopen RUN T002 PROJECT --reason "…"`. This follows explicit task dependencies and schedules fresh implementation and convergence where needed. Never reset a completed batch as a shortcut.

## Review the change

Check `changed` and `stale`. Compare the actual diff against approved behavior, consulting the producer and affected consumers only as needed. Use `impact RUN PRODUCER` with `kind`, `evidence` and the smallest `affected` list. Leave uncertain changes pending. Do not infer behavior from file extensions or a hash.

- `editorial` with no affected steps for nonbehavioral typos, references, links, formatting, report evidence or descriptions. A checkbox alone never proves completion. For changed task definitions include the original `taskFile` for review, retaining existing IDs.
- `local` for a local test, implementation, internal model or task correction. Name only affected steps in that project.
- `contract` for changed endpoints, inputs, required fields, types, events, validation, errors, permissions or observable behavior. Identify actual consumers via the named dependency and inspect which tasks use the changed part. For any reviewed artifact change including editorial edits, supply `stage`, `artifact` and the exact new `sha256`. For example

```json
{"kind":"contract","stage":"plan","artifact":"wallet-api","sha256":"<reviewed hash>","evidence":"Response now requires currency. Only the client adapter consumes it.","affected":[{"project":"frontend","step":"T006"}]}
```

- `product` only for a changed approved decision. Name the actual changed stages or IDs. Keep the existing feature, files, numbers and prior evidence. Do not regenerate unrelated output.

For tests affected by a behavioral change include `retest` with just the previously passing checks that need fresh evidence, e.g. `[{"project":"frontend","scope":"adapter","gate":"acceptance","revision":"<new input revision>"}]`. Their result becomes incomplete until replacement evidence arrives. Keep unrelated checks.

Pending assignments are reconciled before applying their targeted rechecks. Record both terminal results independently. If a checked task must be revisited, verify the necessary change and its tests in place. Do not treat the existing checkbox as new evidence.
