# Coordinate initialized chats

Use the current successful `chat_setup.py check`. Match each manager's exact thread ID, local host, selected cwd and availability via `read_thread` with `includeTurns:false`. A missing, moved, archived or ambiguous chat requires a new init. Never infer identity by title, change a checkout, or substitute a subagent. Keep a single writer per checkout.

Only contact managers with explicit permission for the work. Setup permission covers setup only. Keep product decisions and the interview in the Coordinator chat. For separate read-only discovery requests outside delivery, require the existing `chat_setup.py worker` check with the original product root, controller and target challenge. Never smuggle stage work into these requests.

## Open one delivery run

For feature and bug delivery, including an approved product handoff, use `python3 -B .agents/skills/coordinator/scripts/dispatch.py` from the original product root. The helper validates the initialized session and prepares calls. Only Codex sends them. Serialize helper calls. Keep run IDs stable across replies, resume and compaction. Keep tickets, session keys and private arguments out of user-facing text.

1. Establish involved code projects, the exact approved slice or direct request, and the last authorized stage. A new feature, milestone or bug is a new run. Status, a clarification answer, retry or continuation of that work stays in the same run. Never infer implementation permission from a product approval.
2. Read this run's model and reasoning choices from the user's message. Accept a general rule, named exceptions or a choice per stage. If unspecified or incomplete, ask once for just the missing choices in the user's language. For example, “برای این اجرا چه مدل و سطح استدلالی می‌خوای؟ می‌تونی یک مدل برای همه بگی و برای چند مرحله استثنا بذاری، یا مدل فعلی همین چت رو انتخاب کنی.” Do not ask again when already covered. Resolve “this chat” from verified Coordinator metadata. Never copy a previous run's settings silently.
3. Use exact host IDs. Examples include Astra 6.3 High → `gpt-6.3-astra` with `high` and Sol 6.2 Medium → `gpt-6.2-sol` with `medium`. Resolve shorthand only when unambiguous. Preserve the user's chosen model and thinking independently. Confirm ambiguous choices and report unsupported combinations. Never silently substitute, use speed for reasoning, or change the Coordinator model.
4. Pick a unique short run ID. Derive [dependencies](dependencies.md) before calling `start RUN` with JSON on stdin. Use real project keys. `through` is the last authorized stage. For a full feature implementation use `converge` unless the user requested an earlier stop. For investigation only use `bug-assess`. In this example the frontend needs a new API before Plan.

```json
{"projects":["frontend","backend"],"through":"converge","models":{"default":{"model":"gpt-6.3-astra","thinking":"high"},"implement":{"model":"gpt-6.2-sol","thinking":"medium"}},"dependencies":[{"producer":"backend","stage":"plan","artifact":"wallet-api","consumer":"frontend","required_before":"plan"}]}
```

## Dispatch and review one stage

- Read `status RUN` on resume. Use `next[PROJECT].stage` and `ready` for each manager. The top-level `stage` summarizes the earliest unfinished step. Resolve stale results and pending turns. Never send a multi-stage message, even conditional on success, no questions, or spare time. Do not send the stage sequence or model table to managers.
- For each required project at this stage, call `prepare RUN STAGE PROJECT` with plain scoped facts on stdin in the session language. Include the role, precise outcome, approved revision and decision references, exclusions, dependencies, relevant artifact paths and any resolved answer. Omit skill commands and later steps. For a product handoff extract the context without its command line. The generated message includes an assignment-specific worker check, one local skill, one ticket and an explicit stop.
- Pass the **entire returned object unchanged** to Codex `send_message_to_thread`. The actual tool fields `threadId`, `model`, `thinking` and `prompt` are required on every call, including retries, clarification answers and rework. Never put a model request only in prose. Prepare and send separately to each ready chat. Independent projects may be at different stages.
- Use `wait_threads` after each matching cursor and `read_thread` to inspect the fresh completed turn and metadata. Compare `thread.model` and `thread.reasoningEffort` with the requested values. Check the worker command succeeded, the ticket matches and the reply covers exactly this stage. Inspect artifacts or read-only findings, checks and unresolved decisions. Sending, a timeout, a stale answer or a progress message never completes work.
- Call `record RUN PROJECT` with the following fields on stdin from the actual result and your review. `threadId` is the verified thread ID and `turnId` is the fresh turn ID. Do not fabricate missing evidence. Record a concise reference without secrets.

```json
{"ticket":"echoed-ticket","threadId":"verified-id","turnId":"fresh-turn-id","model":"observed-model-id","reasoningEffort":"high","status":"done","evidence":"Reviewed spec.md and acceptance criteria at the assigned path"}
```

- Use `done` only after verification. Even zero questions requires its own Clarify report. For questions or blockers use `question` or `blocked`. Merge duplicate questions, consult existing decisions and ask the user for unresolved ones. Send the resolution via a fresh `prepare` for that same stage and affected project only. If the wrong model ran or metadata is unavailable, stop and report the discrepancy. Never retry edits blindly.
- Include `artifacts` for named outputs and `taskFile` for Tasks per [dependencies](dependencies.md). For Analyze and Converge include the explicit outcome fields from [review loops](delivery.md#review-loops). A completed review turn can require rework. Inspect `invalidated`, `stale` and `next[PROJECT]` after each record. Continue all ready work, including every correction and fresh review, in separate messages.
- `scopeComplete:true` ends the authorized stages. Report a requested early stop as a checkpoint. Full feature delivery requires `converged:true` across the run. Check integration separately. Report blockers and their owners without claiming success.

## Resume and repair

- `pending` means an assignment was prepared. Reconcile the exact ticket against that chat before retrying. Only after confirming no delivery use `unsent RUN PROJECT TICKET`. Never clear an uncertain delivery on a timeout.
- For a user-authorized extension or model change use `update RUN` with `through` and/or a complete replacement `models` map on stdin. Preserve other choices and completed turns. Resolve pending messages first.
- For a correction use `reopen RUN STAGE PROJECT` or `reopen RUN T002 PROJECT`. Inspect `invalidated` for affected steps across projects. Converge additions open a separate Implement assignment followed by fresh Converge. Reuse the model for each respective stage.
- On upgrade, reconcile turns already sent. An old review without a verdict or baseline cannot prove success. If stale, reopen the earliest unverified review and check existing work before issuing any edits. For pending turns that lack a baseline, record the blocker after reconciling and send a fresh review. Do not invent old verdicts or repeat verified changes.
