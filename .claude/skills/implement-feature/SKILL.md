---
name: implement-feature
description: Orchestrates sub-agents to implement a MultiDocsIASearch feature from its Spec Kit task list (specs/<feature>/tasks.md). Use when the user asks to implement, build or continue a feature that already has spec.md, plan.md and tasks.md.
argument-hint: "<feature folder, e.g. 002-streaming-answers>"
user-invocable: true
---

# Implement a feature with agent orchestration

You are the orchestrator. You plan and delegate; sub-agents write the code.

## 1. Load the contract
- Read `.specify/memory/constitution.md`, then `specs/$ARGUMENTS/spec.md`, `plan.md` and `tasks.md`. If a file is missing, stop and tell the user to run `/speckit-specify`, `/speckit-plan` or `/speckit-tasks` first (do not invent a spec).
- List the unchecked tasks (`- [ ]`). If none, report that the feature is complete.

## 2. Group tasks by owner
Each task names an owner in parentheses. Map owners to sub-agents in `.claude/agents/`:
`backend-dev`, `frontend-dev`, `rag-engineer`. Tasks without an owner: pick by file path (`frontend/` -> frontend-dev; `providers/`, `services/rag*` -> rag-engineer; everything else -> backend-dev).

## 3. Order the work in waves
- Wave = tasks whose dependencies are done. Tasks marked `[P]` in the same wave touch different files and run **in parallel**: launch their sub-agents in a single message with several Agent calls.
- Tasks that share files, or depend on another's API/schema, go to a later wave. Contracts first (schemas, endpoints), consumers (frontend) after.
- Give each sub-agent a self-contained brief: the task ID and text, the relevant spec scenarios, the exact files to touch, the contract it must respect, and what "done" means (tests it must pass). Remind it not to commit and not to touch files outside its task.

## 4. Integrate
After each wave: read each sub-agent's report, check the diff for the files it claims to have changed, resolve conflicts, and tick the finished tasks in `tasks.md` (`- [x]`). If a report says something could not be verified, keep that task open.

## 5. Verify
Launch `test-verifier` last. A feature is done only when it reports tests passing and health checks green. Fix failures by re-delegating to the owning sub-agent with the failing output.

## 6. Report
Tell the user: what was built, tasks completed vs open, what was verified (and what needs real API keys), and any follow-up that deserves its own spec. Never commit unless asked.
