# SpecKit Manager

[راهنمای فارسی](README.fa.md) · [Installation](#install) · [Chat setup](#initialize-every-chat) · [MIT](LICENSE)

Use one Codex chat to turn an idea into a product definition, review each project's development rules, and coordinate delivery across repositories.

The **product repository** holds your interview, decisions and approval. The **code projects** keep their own Spec Kit constitutions, specs, plans, tasks and bug reports. You can start with just the product repo.

SpecKit Manager is an independent set of Codex skills and an installer built on [GitHub Spec Kit](https://github.com/github/spec-kit).

## Install

You need Git, [uv](https://docs.astral.sh/uv/getting-started/installation/), Python 3.11+ and Codex. The packaged command brings [Specify CLI](https://github.github.io/spec-kit/installation.html) 1.4.8 into its isolated tool environment. Initial setup needs network access. The examples below use a POSIX shell.

```bash
uv tool install git+https://github.com/oveysrostami/speckit-manager.git@v0.5.0
speckit-manager --version
```

If the command is missing from your shell, run `uv tool update-shell` and open a new terminal.

### Connect your repositories

Run these commands from the parent directory of your projects. Replace `frontend` and `backend` with existing directories. Create a Git repo for product documents only if you do not already have one.

```bash
git init product
speckit-manager --product ./product ./frontend ./backend
speckit-manager --product ./product ./frontend ./backend --apply
```

The first manager command previews file changes. Only `--apply` writes to the selected repositories. The product path must be a dedicated Git root. It cannot overlap a code project or share its Git worktree history. Code project directory names must be distinct.

For product discovery before development, start with `speckit-manager --product ./product --apply`. Add projects later with the same `--product` and their paths. Omitting an existing project keeps its mapping.

| Location | Fresh installation | Work kept here |
| --- | --- | --- |
| `product/` | Spec Kit, Idea Assessment, Coordinator, Product Interview | `speckit-manager.json` and `.specify/assessments/<idea>/` |
| Each code project | Spec Kit and the bug extension | `.specify/memory/constitution.md`, `specs/` and `.specify/bugs/` |

### Initialize every chat

Open the **original product repository** in Codex Desktop. Begin every new Coordinator chat with

```text
$coordinator init
```

1. Choose a conversation language.
2. Choose **active branch or new worktree** for every repository, including product. Give one answer for all or choose separately. Sending chat links leaves this question open.
3. For each new worktree, select a base from the list of local and live remote branches. If there is no commit to start from, choose the current checkout or wait for a base.
4. Decide whether Coordinator should **create manager chats** or you will **supply existing chats**. You can mix the two. Only the second option needs a link, ID or unambiguous title. You can select the Coordinator itself for the current product checkout.
5. Authorize the requested chat operations and access checks. Each manager replies from its assigned checkout. Coordinator verifies the chat, path, access and starting commit before preparing any missing Spec Kit files.

| Checkout | Create a manager | Supply an existing chat |
| --- | --- | --- |
| Active branch | Open a new chat in the project | Use that chat in the current checkout |
| New worktree | Create a chat and a [Codex worktree](https://developers.openai.com/codex/app/worktrees/) from the selected branch | Fork the supplied chat into a Codex worktree and use the child |

The Codex fork action has no branch selector. If needed, Coordinator switches only the clean, detached new worktree from the source commit to your chosen revision. The original checkout stays untouched. If the requested setup cannot be verified, init stops and explains why.

The original chat coordinates the session. Work goes to the selected paths. A new worktree starts from the chosen revision, so uncommitted product documents or local settings may be absent. Commit the documents you need before selecting a branch. Setup does not copy them between checkouts.

Manager commands, including status, product interviews and constitution changes, require a completed init in the current thread. Repair a lost chat or checkout individually. A new Coordinator thread or project map requires init. The local session is stored in the product repository's Git metadata, outside tracked files. Individual thread IDs are never placed in `speckit-manager.json`. Standalone upstream Spec Kit commands are independent of this guard.

### Review each project's constitution

After setup, run the separate skill when you want to review the code repositories.

```text
$coordinator-constitution
```

The alternate spelling `$cordinator-constituation` also works. The skill checks the selected projects' rules, architecture decisions, CI, code and tests. It presents proposed principles with evidence and exact changes.

Approve all proposals or respond per project, for example

```text
Approve frontend. For backend, limit the contract-test rule to public APIs and show me the revision.
```

The local `$speckit-constitution` workflow updates only approved projects. A changed draft, source document or cited evidence requires another review. Running `init` never reviews or amends a constitution.

### Explore an idea

```text
$coordinator idea
I want a wallet. Help me decide whether rewards belong in the same module.
```

The interview combines the five [Idea Assessment](https://github.github.io/spec-kit/reference/agentic-assessment.html) steps with feature discovery and module boundary decisions. The resulting `product-definition.md` records the original questions and answers, business rules, exclusions and testable outcomes. Review it before sharing. Omit secrets and unnecessary personal data.

Resume with `$product-interview Resume the wallet interview`. See the [fictional Persian wallet example](examples/wallet.fa.md) for a complete record.

### Hand off a feature or investigate a bug

```text
$coordinator feature Send only approved wallet F-001 to Specify. Stop after the specs.
$coordinator bug A cancelled order is still listed as active. Investigate only.
$coordinator status
```

Product approval and permission to implement are separate. Each affected project follows `specify → clarify → plan → tasks → analyze → implement → converge`. Bugs use [assess → fix → test](https://github.github.io/spec-kit/guides/bugfix.html).

### Choose models for a delivery

Describe your choices in the Coordinator chat when you start work. For example

```text
$coordinator feature Deliver the approved wallet F-001 across frontend and backend.
Send both managers the assignments through Converge.
Use Astra 6.3 High for all stages except Implement. Use Sol 6.2 Medium for Implement.
```

Each manager receives one stage or one ready implementation batch per message. Even with no questions, Clarify stops and Plan starts in a separate message. Answers go back to the affected manager in the same stage. Ask to stop after a particular stage if you want a review break.

Give a default and exceptions or choose a model and reasoning effort for each stage. Coordinator asks once for missing choices at the start of a run. It passes `model` and `thinking` directly to Codex on each message, including retries. Converge uses its own selection after Implement. If the requested combination is unavailable or the observed settings disagree, Coordinator pauses. A new delivery gets fresh choices. Resuming the same run keeps its choices unless you change them.

### Review loops

Full delivery includes two repeated checks in every participating project.

- After Tasks, Analyze reports outstanding findings without editing files. Coordinator asks the same manager to fix just the affected files in place, then requests a fresh analysis. Implementation waits for an explicit `clean` report with zero findings, including low-severity items.
- After Implement, Converge checks the full feature. If it appends work, Coordinator schedules those new tasks and requests another Converge pass. Every project must explicitly report `converged` with zero gaps and an unchanged task file.

Each pass uses its own message and the chosen model for that stage. There is no fixed pass limit. Unresolved decisions or a lack of progress leave the delivery open. Use `$coordinator status` to see the latest round, verdict and remaining work. A requested stop after an earlier stage is a checkpoint. Integration evidence still needs separate verification.

### Dependencies across repositories

Describe the outcome and any constraints in ordinary language.

```text
$coordinator feature Add wallet top-ups in the API and the web app.
Wait for the API contract before planning the client. Build the UI with mocks.
Run the live test once the top-up endpoint is ready.
```

Coordinator identifies dependencies from the approved scope and each project's Spec Kit documents. It keeps each project's stage order and lets independent work advance. For a new API, the backend owns the contract. Coordinator reviews the request, response and error cases, then passes the exact artifact path and version to the frontend. If the contract changes, affected results need review. Circular dependencies are reported before dispatch.

For example, frontend `T003` can build the form while frontend `T006` waits for backend `T002`. A reviewed result and the matching task checkbox release the live test, even if the backend has other tasks open. Use `$coordinator status` to see who is waiting for what. The [dependency guide](.agents/skills/coordinator/references/dependencies.md) covers handoff and rework.

The helper stores dependencies, progress and model choices in the original product repository's Git metadata for the initialized chat. The Coordinator derives the rules and verifies content and test evidence. The helper checks the recorded rules, file versions and task IDs when preparing calls and recording results. Specs, contracts and tasks stay in the owning worktrees.

Setup uses the host-provided `CODEX_THREAD_ID` and Codex Desktop chat tools. Each chat needs access to its selected checkout and the setup helper in the original product repository. If a required host capability is unavailable, setup stays incomplete. Sending assignments requires permission beyond the setup check. There is no background service.

## 0.5.0 changes and upgrade

Setup runs once per binding. Specify carries the feature context. The other six ordinary messages are literal skill calls. Answers and analysis corrections are standalone turns. The Coordinator checks the actual thread, checkout, turn and model. One combined wait covers active chats. The worktree's private Git directory holds `speckit-manager/active.json` for scope recovery. The native feature marker stays under Spec Kit control.

Review changed inputs by impact. An editorial change keeps the previous results. Only affected work needs a recheck after a behavioral change. Distinguish feature acceptance from CI and release blockers. See [delivery](.agents/skills/coordinator/references/delivery.md). Reconcile any in-flight turns sent by 0.4.x before issuing new work.

Update the CLI, then refresh the installed skills in the original product repo. Existing project mappings are preserved. Review the preview before applying.

```bash
uv tool install --force git+https://github.com/oveysrostami/speckit-manager.git@v0.5.0
speckit-manager --product ./product
speckit-manager --product ./product --apply
```

Keep the existing initialized Coordinator chat and ask it to read the updated skill and continue the same run. It checks outstanding turns and reconciles prior evidence per [resume and upgrade](.agents/skills/coordinator/references/chats.md#resume-and-upgrade). Only a new or uninitialized chat needs `$coordinator init`. Local edits are preserved and reported as conflicts.

## Configuration and existing projects

The installer creates `product/speckit-manager.json`. Paths are relative to the product root. Edit roles to describe each team's responsibility. Roles grant no access by themselves.

```json
{
  "product": {"path": "."},
  "projects": {
    "frontend": {"path": "../frontend", "role": "Web client"},
    "backend": {"path": "../backend", "role": "Orders API"}
  }
}
```

- Preview changes before applying. Setup stages Specify in a temporary directory, keeps existing project content, and stops on conflicting skill files or incomplete integrations.
- Adding a missing extension can update `.specify/extensions.yml` and `.specify/extensions/.registry`. Review local edits to these files first.
- If an earlier setup used a code repo as the product owner, back up your files. Set up a dedicated product repo first, copy the assessments there and verify them. Archive the old manager map and the two old manager skills outside the code projects before connecting them. The installer does not migrate documents.

## Run from a clone

```bash
git clone https://github.com/oveysrostami/speckit-manager.git
cd speckit-manager
uv run --no-project --with specify-cli==1.4.8 python install.py --product ../product ../frontend ../backend
```

Append `--apply` after reviewing the preview. If `specify` is already on your PATH, you can also use `python3 install.py` with the same arguments.

## Tests

```bash
uv run --no-project --with specify-cli==1.4.8 python -B -m unittest discover -s tests -v
```

Tests use temporary repositories. They do not invoke a model or message live chats. Running with plain Python and no Specify CLI skips the integration cases.

## License

SpecKit Manager is distributed under the [MIT License](LICENSE). GitHub Spec Kit and its extensions are maintained separately.
