# Initialize this Codex chat

Use only for explicit init and its setup replies. No feature, assessment, constitution, bug or status work until setup succeeds for **all** repositories. The installer configures repositories. This procedure binds a single chat to the user's chosen team and checkouts.

## Collect choices

1. From the original product root read `speckit-manager.json`. Include `@product` and every `projects` entry. Ask for the conversation language explicitly, then use it throughout setup and in worker instructions. Accept preferences already stated for this init.
2. Ask the user to identify one responsible Codex chat **per repo**, including product, and choose current checkout or new Codex worktree for each. Allow one answer for all modes or individual choices. Offer this coordinator chat for the current product. For code repos never choose the first chat automatically. Use `list_projects` and `list_threads` to offer matching titles, and `read_thread` with `includeTurns:false` to verify the selected host, project and directory. Resolve ambiguity before sending. Never show private thread IDs.
3. For a fresh worktree, explain that branch-based native creation starts a new sidebar chat. Ask the user to designate that new chat as the manager and explicitly authorize its creation. If they require keeping a particular existing chat, never replace or interrupt it silently. Offer to use a matching already-attached checkout or ask them to choose the new manager. Obtain explicit permission to send each existing chat the setup probe. This grants no permission for later assignments.
4. Use the helper below from the original product root. Use real values with safe argument quoting. Keep the original root and absolute helper path for messages. Do not log private identifiers in tracked files.

```sh
helper=.agents/skills/coordinator/scripts/chat_setup.py
python3 -B "$helper" begin --language "$language"
```

`begin` starts a fresh attempt and disables old access in this chat. On later turns run `pending` to continue it. Never replay a completed begin or silently reuse another chat's state.

## Select each checkout

For the current directory run `python3 -B "$helper" select "$key" --current`. No branch switch, worktree creation, handoff or stash. If the user explicitly requests a new manager chat in that checkout, use `create_thread` on the exact project with `environment: {"type":"local"}` and the setup probe below as its initial prompt.

For new worktrees:

1. Run `python3 -B "$helper" branches "$key"` for **each** applicable repo. Present all local and remote branches separately with remote names and short commits. Report unreachable remotes, do not treat them as empty. Ask for a base per repo. If there are no commits, explain the need for a base and offer the current checkout. Never guess a default.
2. Run `python3 -B "$helper" select "$key" --branch "$full_ref" --commit "$full_oid"` with the exact selected listing. If the branch moved, refresh and ask again. Keep the returned `challenge` for this selection. The current mode also returns one.
3. Use Codex Desktop `create_thread` with the verified project ID, an explicit title and the setup probe below as its initial prompt. For `refs/heads/main` use this target. For a remote branch use the remote-qualified revision such as `origin/main`. Keep `onMissing` set to `error`.

```json
{"type":"project","projectId":"<verified project ID>","environment":{"type":"worktree","startingState":{"type":"branch","branchName":"main","onMissing":"error"}}}
```

Use only Codex's native worktree creation. Never create or move a checkout via shell, infer a Codex worktree directory, switch an existing chat with `handoff_thread` or use `attach_worktree` as a creator. If native creation is unavailable, stop with the dependency. If the result is uncertain, reconcile the original operation and exact thread before any retry. Verify the resulting worktree and base, including for product. Never substitute the main checkout. Do not copy uncommitted changes, move commits or remove worktrees.

## Verify the manager in each chat

Use `send_message_to_thread` for explicitly authorized existing chats. Use the creation prompt for a new one. Adapt this request with the exact language, role, absolute helper path and selection challenge.

> Repository manager init only. Initialize your assigned role for this coordinator. Use the selected language. Verify that your actual chat directory is the requested project and that you have read and intended write access. From your actual working directory run `python3 -B "<absolute helper>" probe "<challenge>"` with the original host environment. Return its JSON verbatim, or report a blocker including any sandbox restrictions. Do not change directory to make it pass. No files, hooks or project tasks. Wait for a verified assignment.

Read the matching fresh reply via `wait_threads` and `read_thread`. Use the exact thread ID provided by Codex and pass only its returned JSON via stdin to `python3 -B "$helper" bind "$key" --thread "$thread"`. Never synthesize a reply. For this coordinator as current product manager only, `bind @product --thread @self` probes directly. The helper checks thread identity, challenge, path, Git ownership, access and selected starting commit. A sent message, timeout or mismatched response is a blocker. Re-select only failed targets. Preserve successful bindings.

## Finish together

Run `python3 -B "$helper" finish` only after every manager has acknowledged access. Before finishing, re-read each selected thread's metadata and verify its ID, active host and cwd against the binding. If a selected branch lacks Spec Kit, preview `speckit-manager --product "$original_product" --setup-session`, then append `--apply` for the authorized setup and retry `finish`. A source install can use `python3 install.py` from the Manager clone with the same arguments. This prepares native files in the selected paths without rewriting the shared map. Never overwrite local conflicts or copy documents from a different branch.

Require `check` to succeed before reporting ready. Summarize language, responsible chat titles, active worktree paths and bases. Stop there. Offer `$coordinator-constitution` separately. If a step fails, keep the setup pending. No silent partial setup, fallback to local work or automatic constitution edits.
