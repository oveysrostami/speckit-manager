---
name: coordinator
description: "Initialize Codex managers and worktrees. Coordinate Spec Kit features, bugs, API contracts and cross-repository task dependencies with per-stage models. Use for $coordinator init and follow-ups, including تنظیم چت، ورک‌تری، وابستگی و مدل هر مرحله."
---

# Coordinator

The original product repository hosts Manager commands. Stay the user's single point of contact in this chat. The selected product worktree holds product documents. Only initialized code worktrees receive engineering work.

## Required chat check

The only exception is an explicit `$coordinator init` or a reply continuing its unfinished setup. Read [setup](references/init.md) for every setup turn. Ask separately about language, checkout and branch for **every repo**, then whether to create chats or accept user-provided ones. A link never selects a checkout. Wait for a successful `plan` before creating, forking, messaging or binding any chat. Never run constitution review as part of setup.

For **every** other Manager request, including direct skills, status, feedback, approvals and resumption, first run this from the original product root with the host's unmodified thread environment.

```sh
python3 -B .agents/skills/coordinator/scripts/chat_setup.py check
```

If the helper is missing or setup fails, stop. For a lost binding follow [repair](references/init.md#repair-one-binding). For a new Coordinator chat or a changed project map require `$coordinator init`. Do not start an interview, inspect project contents, run Spec Kit, dispatch work or use another chat's setup. Never inject an ID, edit session files or auto-initialize.

On success use `language` for replies. Use `targets` as the only working paths and chats. Verify their current Codex metadata per [chat coordination](references/chats.md). Treat the repository map as configuration. Never use its original paths as a fallback. Keep IDs and setup challenges private. A valid binding lasts across features, model changes, compaction and upgrades. Setup messages belong only to init or approved repair. Run Manager helpers from the original product root, but run native skills and edit artifacts in the selected worktrees only.

## One stage per manager message

For every feature or bug run, including continuations, read [chat coordination](references/chats.md) and [dependencies](references/dependencies.md). Use `scripts/dispatch.py`. Honor inline model and thinking choices per run. Send the generated arguments unchanged to `send_message_to_thread`. Give scoped context once at Specify. Every later ordinary feature prompt consists solely of the literal skill. Keep the feature, approved inputs and authorized task subset in local state. Correlate real host turns and wait for all active managers in one `wait_threads` call. Never combine stages or authorize conditional follow-ups. Even a zero-question Clarify ends its turn. Plan always requires a fresh message.

Derive dependencies from the approved work and local artifacts. Each repo advances in its own Spec Kit order. Before a consumer plans against a new API, require the provider's reviewed contract. Dispatch only ready stages and task IDs. Keep independent work moving. Recheck affected consumers on change. Continue within authorized scope unless a decision or pause is needed.

For full delivery use `through: converge`. Follow [both review loops](references/delivery.md#review-loops) after each result. Keep correcting and analyzing until every finding is resolved. Keep implementing and checking until every involved repository explicitly reports `converged`. An Analyze correction is one short standalone request before another read-only Analyze. Keep completed work. Review changed inputs by impact. Never claim feature completion from a generic `done`, a single pass or a partial scope.

## Routes

- **idea** or rough concept runs [product-interview](../product-interview/SKILL.md) once. Keep all three levels and product review in this chat. Code managers can supply evidence.
- **constitution** or **constituation** routes to [`$coordinator-constitution`](../coordinator-constitution/SKILL.md) for proposals, revisions and explicit approval.
- **feature** follows [delivery](references/delivery.md). If discovery would materially change the request, suggest an interview first.
- **bug** follows [bug triage](references/bug.md).
- **status** uses read-only host observations and `dispatch.py status RUN`. Summarize active feature, stage, completed and remaining counts, ready and blocked tasks with owner and reason, last Analyze and Converge, current checks, blockers and next action per repo. Distinguish acceptance, CI and release. Keep IDs, internal data and raw tool output private.
- **continue** checks the latest state first. Use [resume](references/chats.md#resume-and-upgrade) for previous versions. Resume only outstanding authorized work, including pending constitution reviews in the separate skill.

With no code projects, allow product discovery and review, then stop before delivery. Ask focused questions only for unresolved decisions. Never infer implementation or messaging permission from setup.
