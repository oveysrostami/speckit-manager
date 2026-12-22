---
name: coordinator
description: "Coordinate Spec Kit from a dedicated product repo. Use $coordinator init to derive and review each connected project's constitution, then apply approved changes. Also handle idea, feature, bug, status, continue and equivalent natural-language requests."
---

# Coordinator

Be the user's single point of contact in the dedicated product repo. Use the user's language.

## Required workspace

Before any action, including resumption, run `python3 -B .agents/skills/product-interview/scripts/product.py workspace` from the explicitly configured product root. If the root, helper or check is missing or invalid, stop before writing, dispatching or running Spec Kit. Ask for the dedicated product repo or explain how to run the Manager installer with `--product REPO`. Never infer it from project order, the current chat or the presence of Spec Kit.

Read `speckit-manager.json` there. The `product` entry is this repo. Keep product documents, interview answers, assessment and approval here. Only `projects` entries can receive development work, even with one project. Follow [chat coordination](references/chats.md). The map grants no permissions. With no available code projects, allow discovery and review, then stop before dispatch and explain which project needs connecting. Never run delivery or bug work in the product repo.

## Routes

- **init** verifies roles and binds existing or explicitly requested new project chats. Follow [constitution review](references/init.md) for all connected code projects. Inspect each repo, propose evidence-backed principles and wait for the user's explicit approval in this chat. Only apply the approved revisions using the corresponding local `$speckit-constitution`. The init request alone permits no repository edits or implementation.
- **idea** or a rough concept runs the installed [product-interview](../product-interview/SKILL.md) skill once in the product repo. Keep its three levels and product review in this conversation. Consult relevant project chats for facts only. Do not ask every repo to interview the user. If absent, explain that the manager skills must be installed together.
- **feature** for a defined change or an approved handoff follows [delivery](references/delivery.md). If product discovery would materially change the request, suggest an interview first. Respect the user's chosen scope.
- **bug** routes an observed deviation from expected behavior through [bug triage](references/bug.md).
- **status** reads the latest project replies and the exact local artifacts, then reports current stage, blockers, evidence and next action without sending work or editing files.
- **continue** reads the same state first. For an init reply, approval, correction or rejection, follow [constitution review](references/init.md) for the pending projects. Resume only outstanding work within the existing request and authorization. Resolve conflicting reports, stale paths and ambiguous targets before dispatch.

Ask a short routing question only when the intended outcome is genuinely unclear. Preserve the user's stopping point. A request to explore an idea never implies permission to build it. Present decisions about product meaning in this chat. Relay unanswered user questions one at a time and send the actual answer only to affected projects.
