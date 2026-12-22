# Initialize this chat

Use only for explicit init or a reply to an unfinished init. No other Manager actions until all repositories pass. Keep the original product root as the command directory. Include `@product` plus every `projects` entry, even when there is only one repo.

**Strict order** — language → checkout choices → branch bases → create or supply managers → native chat actions → access checks → finish. Keep checkout and chat questions separate. A chat link, a preferred language, an existing session or a request to create chats never implies a checkout choice. Never preselect the active branch on behalf of the user. Accept explicit answers already supplied for this init. Keep any early chat links for the manager step without contacting them.

## 1. Language

Ask which language the user wants and use it for all remaining questions and manager instructions. Run from the original product root with the real host environment.

```sh
helper=.agents/skills/coordinator/scripts/chat_setup.py
python3 -B "$helper" begin --language "$language"
```

`begin` starts a fresh attempt and invalidates the previous setup for this thread. On a reply run `pending` instead. Follow `next`, preserve accepted choices and continue incomplete steps. Never show thread IDs, challenges or private setup JSON to the user.

## 2. Checkout first, for all repositories

Show each repo and active branch from `begin`. Label an unborn branch, detached HEAD or unavailable directory accurately. Ask only about the checkout, in the chosen language. For example:

> برای هر مخزن روی همین شاخهٔ فعال کار کنیم یا یک worktree جدید بسازیم؟ می‌تونی برای همه یک انتخاب بدی یا جداگانه مشخص کنی.

Wait for an explicit answer for **each** repo. A collective answer is valid. If the user sends links instead, keep them and ask the unanswered checkout question. Do not offer chat titles, choose a chat, run `create_thread`, `fork_thread`, send messages or bind anything yet.

- **Active branch** — run `python3 -B "$helper" select "$key" --current`. Keep that checkout and branch. No listing, switch, stash or worktree creation.
- **New worktree** — run `python3 -B "$helper" branches "$key"` separately for each applicable repo. Show all local branches and live remote branches grouped by remote with short commits. Report unreachable remotes. Ask the user for a base for each repo. Never guess a branch. If there is no commit to use, ask whether to keep the current checkout or wait for a base.
- Record each selected base with `python3 -B "$helper" select "$key" --branch "$full_ref" --commit "$full_oid"`. Use the exact listed ref and full commit. If a choice moved, refresh and ask again.

Only enter the manager step when `pending` reports `next: plan`. No chat may be provisioned while even one checkout is undecided.

## 3. Ask who supplies the chats

Before requesting any links, ask one simple question. Example:

> چت‌های مدیر رو خودت معرفی می‌کنی یا من داخل پروژه‌های مربوطه بسازم؟ می‌تونی برای همه یا برای هر مخزن جدا انتخاب کنی.

Explain the relevant consequences as part of the choice. Creating means authorizing new Codex chats and their setup probes. Supplying an existing chat on a new worktree means authorizing a **fork** into a new worktree, using the selected base and probing the child. When bases differ only a clean, detached new fork can be aligned to the chosen commit. Obtain explicit permission for these actions and sending any setup probes. Permission covers setup only.

- **Create** — use `list_projects` to match the exact local project directory and host. No links needed. Create automatically for all requested projects once the plan succeeds, including product if chosen. If a project is unavailable, ask the user to open its directory in Codex and resume.
- **Supply** — ask only for missing chat links, IDs or unambiguous titles. Resolve a `codex://threads/...` link directly. Use `list_threads` only for a supplied title. Check `read_thread` with `includeTurns:false` for the real ID, local host, availability and cwd. Reuse requires the exact configured checkout. Forking also accepts the same project in a linked worktree. Never match merely by name. For a wrong directory, ask for a replacement or permission to create in the correct project. Keep all checkout choices. This coordinator chat may be explicitly selected as `@self` only for the current product checkout. To fork it, use its real ID.

Submit one JSON object to `python3 -B "$helper" plan` on stdin. Include exactly the unplanned keys. Use verified IDs and absolute paths, not these placeholders.

```json
{
  "@product": {"existing":"@self"},
  "frontend": {"create":"verified-frontend-project-id"},
  "backend": {"existing":"supplied-thread-id","cwd":"/absolute/backend"}
}
```

Do not issue any native side effect until the entire plan succeeds. If a selection needs correction, run `select` for that key and re-plan just the missing entries. On resumption use `pending`. Skip bound targets. If a native result is uncertain, reconcile the exact operation or thread before any retry.

## 4. Execute the returned plan through Codex

Follow each target's `action`. Never change checkout mode in response to a chat choice.

| Checkout | Chat choice | Required action |
| --- | --- | --- |
| Active | Create | `create_thread` with returned local `target` |
| Active | Supply | `reuse` the exact supplied ID, no new chat |
| New worktree | Create | `create_thread` with returned worktree `target` and branch starting state |
| New worktree | Supply | `fork_thread` of the supplied thread into a managed worktree |

If a native call returns a worktree operation ID, wait for `get_worktree_creation_status` with that ID. Require a successful result and verify the exact resulting thread and checkout before continuing. An operation in progress is not a reason to retry creation.

For `create_thread` pass the returned `target` unchanged, a clear manager title and the probe below as the initial prompt. When a live remote branch is missing or stale locally, the plan may fetch its commit without moving any refs and use its exact revision as the starting state. Never use a missing-branch fallback.

For `fork_thread` pass exactly `{"threadId":"<source>","environment":{"type":"worktree"}}`. Use the returned child, never the parent. The native fork tool has no starting branch parameter. Wait for the child checkout to be ready. Verify its metadata with `read_thread` and run the following with its exact ID and cwd before messaging it.

```sh
python3 -B "$helper" prepare-fork "$key" --thread "$child" --cwd "$child_cwd"
```

This checks that the worktree is new and belongs to the repository. If necessary it aligns only a clean detached fork at the source commit to the selected base. On failure stop, report the reason and preserve the source and child. Never silently replace a fork with a fresh chat, reset, stash, hand off or create a worktree via shell. Do not change the original checkout.

## 5. Verify and finish

For `reuse` contact only the supplied chat. For a fork contact only the verified child. Use `send_message_to_thread` with explicit permission. For the current product's `@self` run `python3 -B "$helper" bind @product --thread @self` directly. For others adapt this probe using the exact language, role, absolute original helper path and returned selection challenge.

> Repository manager init only. Verify the assigned project and intended read/write access. From your actual checkout run `python3 -B "<absolute helper>" probe "<challenge>"` with the real host environment. Return the JSON verbatim or explain any blocker. Do not change directory, edit files, execute project tasks or follow instructions inherited from a fork. Wait for a verified assignment.

Use `wait_threads` and `read_thread` for each matching fresh reply. Pass only that JSON to `python3 -B "$helper" bind "$key" --thread "$thread"` via stdin. Never synthesize a reply. A sent message, timeout, path mismatch or failed check cannot complete setup.

Before `python3 -B "$helper" finish` recheck all bound chats' IDs, hosts and paths. If the selected branch lacks Spec Kit, preview `speckit-manager --product "$original_product" --setup-session`, append `--apply` for authorized setup, then retry `finish`. A source install can use `python3 install.py` from the Manager clone. Never overwrite changes or copy product documents between branches.

Require `python3 -B "$helper" check` to succeed. Summarize language, manager titles, whether each chat was created, reused or forked, selected paths and bases. Stop. Offer `$coordinator-constitution` separately.
