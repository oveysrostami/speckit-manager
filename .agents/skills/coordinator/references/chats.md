# Coordinate initialized chats

Use the original product root and the successful binding from [setup](init.md). Only contact a manager with permission for this work. For read-only discovery ask just the scoped question. Never repeat the setup probe, environment checks, language, role, checkout instructions or internal identifiers in delivery prompts. Interview and product decisions stay in the Coordinator chat.

## Open one run

Use `python3 -B .agents/skills/coordinator/scripts/dispatch.py` followed by the commands below. JSON inputs go to the local helper on stdin. Workers respond naturally. Never ask them to print internal metadata, a receipt or JSON.

1. Confirm the authorized scope, projects and final stage. A new feature, milestone or bug uses a unique short run ID. Questions, upgrades, retries and continuations keep that ID.
2. Capture the user's exact model and effort rule once per run. Confirm only ambiguous or missing choices against the host's offered models and levels. An unsupported combination blocks that assignment. Never silently substitute a model. Use `default` plus stage overrides or an explicit pair per stage. Optional `correction` overrides Analyze for its fixes.
3. Derive [dependencies](dependencies.md). Use `start RUN` once, for example

```json
{"projects":["server","web"],"through":"converge","models":{"default":{"model":"selected-model","thinking":"high"},"implement":{"model":"implementation-model","thinking":"medium"}},"dependencies":[]}
```

`update RUN` accepts a longer `through`, replacement `models` or replacement `dependencies`. Preserve choices the user did not change. Already issued turns keep their original model. Keep helper writes serial. Manager turns may run concurrently.

## Send one message

- Read `status RUN`. For every ready project use `read_thread` on its bound ID. Check local host, live availability, archive state and exact cwd. Fetch only the latest turn boundary, without command output. Copy the observed metadata. For a missing or moved manager see [repair](init.md#repair-one-binding).
- `prepare RUN STAGE PROJECT` takes `{"thread":{"id":"…","cwd":"/actual/path","hostId":"local","status":{"type":"idle"}},"lastTurnId":"…"}`. Include archive/deletion flags when present. Use null only for a verified empty thread. Add `text` only for [Specify, answers, corrections](delivery.md) or [bugs](bug.md). Optional `--tasks T003 T004` narrows an Implement batch. Local state holds the actual scope. Before sending, check that a manager can recover the active assignment, especially a restricted batch.
- Pass the whole returned object unchanged to Codex `send_message_to_thread`. Never concatenate stages. The fields are `threadId`, `model`, `thinking` and `prompt`.
- `sent RUN PROJECT` takes `thread`, `stage`, `previousTurnId` (the observed pre-send boundary), `turnId` and `receiptTurnId` when Codex returns the turn ID. Otherwise read the single new matching turn after that boundary and supply its exact observed `prompt` instead of `receiptTurnId`. Use `cursor` only for an actual wait cursor that will not skip the result. If ambiguous, keep pending. Never dispatch again to discover the result.
- `sent` and `wait RUN` return the combined arguments for **one** `wait_threads` call. Dispatch independent work first. Skip empty targets. On new events save only changed wait cursors via `cursor RUN PROJECT` with `threadId`, `turnId`, previous `afterCursor` if present, and new `cursor`. A timeout without changes simply repeats the same wait. Never use a history pagination cursor as a wait cursor. Never send status pings. Read only the changed turn, paging if needed. Address attention requests before waiting again.
- Verify the actual completed turn, correct stage, feature and evidence. Use turn-specific model and effort when available. Use `thread.model` and `thread.reasoningEffort` only when demonstrably tied to this latest turn with no intervening switch. If attribution is ambiguous, keep the receipt pending for review or record a verified terminal blocker. Never invent a field. The helper validates observations supplied by the Coordinator and cannot independently query Codex.

For `record RUN PROJECT` supply the observed `thread` as above and these local review fields

```json
{"turnId":"…","turnStatus":"completed","stage":"clarify","model":"observed-model","reasoningEffort":"high","feature":"specs/017-shop","status":"done","evidence":"Reviewed spec and coverage. No open decisions."}
```

Use the observed stage and repo-relative feature directory. Keep references short, without secrets. Include required [outputs](dependencies.md) and [review outcomes](delivery.md#review-loops). A question uses `status: question` and the actual question in evidence. A verified blocker, failed or interrupted turn uses `blocked`. Never mark drift, missing checks or a partial review done. Preserve a valid result even when another project is pending. Resolve `changed`, `stale` or deferred reviews before claiming completion. Re-evaluate each project's next action immediately. If no result was sent, use the unsent recovery below.

## Resume and upgrade

Stay in the initialized chat. Read the current installed skill and `status RUN`. Inspect only relevant actual turns, active Spec Kit marker, feature documents, checked tasks, contracts and test reports. Never use a file, checkbox or missing new-format receipt alone to decide completion or replay.

- A pending turn takes precedence. Reconcile it with the exact outbound message and observed turn before sending anything. For an older unbound pending record use `sent` with `legacyEvidence` identifying the verified prior message and null pre-send boundary if the old format stored none. A missing review baseline requires checking the original report and task versions. If still unverified, record a blocker and repeat only that review. For confirmed non-delivery only, `unsent RUN PROJECT` takes `thread`, the unchanged `lastTurnId` and `evidence`. A timeout proves nothing.
- For an older delivery without a pinned feature use `resume RUN PROJECT` with `thread`, `feature` and `evidence` identifying the checked files and turn history. Keep every verified receipt. Set `uncertain` to a concise blocker when needed. To clear a blocked result supply a verified `resolution` after checking side effects. If no record exists, recreate the authorized run configuration from evidence first and import verified results before any dispatch.
- For missing receipts include `proofs` keyed by stage. Each proof has `threadId`, real `turnId`, `turnStatus`, `stage`, `model`, `reasoningEffort`, `feature` and `evidence` as observed. Add the explicit outcome and count for reviews, `completedTasks` for Implement, and named `artifacts` with `path` and reviewed `sha256` where needed. Import only confirmed steps. Repeat with the same evidence safely. Use `reopen RUN STAGE PROJECT --reason "…"` only for a genuinely unverified existing result. Check existing work in place.
- A changed model or upgrade never warrants reinitialization. Use the local feature marker and compare the worktree path before relying on a compacted summary. On older chats without the one-time scope agreement, verify the actual local feature and scope before relying on them. If necessary pause and resolve the specific ambiguity with permission. Do not assume a legacy manager reads a new file.
- A verified checkout change requires rechecking that project's evidence. Use the original binding and request ID whenever possible. Resume at the first truly outstanding action. Never echo internal IDs, raw metadata, state files or host tool logs to the user.
