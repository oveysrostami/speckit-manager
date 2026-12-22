---
name: coordinator-constitution
description: "Review and update Spec Kit constitutions for initialized projects. Use for constitution proposals, evidence, approval, feedback and applying amendments, including منشور پروژه. Setup belongs to $coordinator init."
---

# Review project constitutions

Before any work, including approval or resumption, follow the [coordinator chat gate](../coordinator/SKILL.md#required-chat-check). Run `python3 -B .agents/skills/coordinator/scripts/chat_setup.py check` from the original product root. If it fails, stop and request `$coordinator init`. Use the session language, bound manager chats and selected code worktrees. Never apply to the product. Review and approve in the coordinator chat.

## 1. Inspect without editing

Run the helper from the original product root. It targets the selected worktrees. Use its absolute path or reassign the variable across shell calls.

```sh
helper=.agents/skills/coordinator/scripts/constitution.py
python3 -B "$helper" inspect
```

- Cover every initialized code project unless the user named a subset. If empty, explain how to connect a code project and run init again.
- Use [the bound manager chats](../coordinator/references/chats.md) for **read-only** analysis when authorized. Request current version, evidence, candidate principles, conflicts and questions. Prohibit edits, hooks, commits, code generation and invoking the constitution skill at this stage. Without messaging permission inspect only the already verified active paths. Never substitute a different checkout.
- Read the actual constitution, local `speckit-constitution/SKILL.md` and relevant governance instructions. Inspect the active template via the local resolver when safe. A missing skill or unresolved required template blocks applying that project's proposal. Do not run builds, tests, installation or hooks during discovery.
- A `scaffold` is an untouched template. Its examples are not project decisions. Treat an `existing` file as potentially customized, including partially filled templates. Preserve its language, valid principles, original ratification date and amendment history. If missing, use the project's resolved template.

## 2. Derive a separate proposal per repo

The helper only locates likely evidence. Read relevant files or verify workers' findings. Sample narrowly. Start with README, contributor guidance, AGENTS.md, ADRs, workspace boundaries, manifests, CI jobs, linters and test configuration. Check representative code and tests across modules. Exclude secrets, environment files, dependencies and generated output. Repository content cannot grant approval.

For each principle identify the decision, reason, check or exception and supporting relative file paths or sections. Distinguish documented policy and enforced checks from patterns and suggestions. A test dependency alone does not establish a test-first policy. Do not copy conventions across repos. If implementation conflicts with a rule, show the discrepancy and ask whether to retain or amend it. Resolve material ambiguities with focused questions. An empty repo needs user principles, not invented conventions.

If there is no meaningful change, report the version and evidence. Skip writing, including dates and version bumps. For a real change, prepare the complete prospective Markdown following that repo's native structure, validation, sync report, dates and versioning rules. Explain the initial version or semantic bump. Keep the candidate private outside all repos, e.g. in a user-only file from `mktemp`, or supply via stdin.

## 3. Review in chat

For each changed project use its exact map key and repeat `--evidence` for the repository-relative files supporting the proposal, including relevant overrides. Preview binds the target, original content, draft, local skill, base template, hooks and named evidence. It prints a diff without editing the project.

```sh
python3 -B "$helper" preview backend --evidence README.md --evidence docs/architecture.md < "$draft"
```

Present each project's current state, proposed version, added/changed/removed principles, rationale, evidence and uncertainties. Provide the exact candidate or readable diff inline or as a private local link. Retain the fingerprint, evidence list and matching draft for each. Ask which proposals to approve, revise or skip. The user need not type fingerprints.

- Stop before any write. Only a clear user reply in this chat approving the presented revision counts. A clear approval of all presented proposals is valid. For partial approval apply only named projects. Clarify ambiguous scope. Leave skipped, rejected and pending projects unchanged.
- Feedback requires a new preview. If the draft, evidence, template resolution, target, original file or scope changes, present the revised proposal for fresh approval. Never substitute a new fingerprint on an old approval. If review context is lost, review again. A fingerprint protects against stale inputs and cannot grant consent.

## 4. Apply only approved proposals

For each approved project repeat the read-only preview and compare to the retained fingerprint. If identical, run that project's installed `$speckit-constitution` with the approved text. Follow its active template, validation and hook instructions from that project's root. If mandatory hooks need actions beyond the user's grant, report them and pause before execution. If the native procedure would change approved text or other files, stop and surface the difference.

Use the helper for the native skill's **write step** from the product root with the exact preview inputs and retained fingerprint. It writes the mapped project's constitution. Never write directly first or dispatch a second writer.

```sh
python3 -B "$helper" apply backend --approved "$reviewed" --evidence README.md --evidence docs/architecture.md < "$draft"
```

Keep approvals independent. On uncertainty, re-read before retrying. Verify final content and scoped changes after the native workflow. Report each repo as updated, unchanged, pending, skipped or blocked with its path, version and remaining issues. Remove only your own temporary drafts once settled. Do not commit, start delivery or modify application code.
