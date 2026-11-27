---
name: codex-efficiency-router
description: Route substantial Codex coding, diagnosis and review with bounded workers and quality checks. Skip simple questions and tiny edits; do not stack active routers.
---

<!-- CER version: 0.8.5 -->

Installation: fixed; automatic low: disabled.

Use official Codex agent configuration, roles and available tools. Keep the parent model unchanged. Simple authorized parent operations stay local. Actual sandbox, read-only roles and user permissions prevail; missing model metadata adds no restriction. Preserve existing edits. No classifier call, nested model CLI/API or self model changes. Honor disable, no-subagent and no-escalation requests.

## Completion

Requirements win. Read [quality.md](references/quality.md) before planning/delegating failure-handling work, before the first parent wait or final engineering answer, and for complex lifecycle or disputed evidence. Children follow their role and repository rules, not the whole Router.

## Routing

Read [effort.md](references/effort.md) before selecting a worker; [routing.md](references/routing.md) before selecting Astra. Sol61/high is the default for engineering and review. Report requested settings honestly; do not claim host guarantees that cannot be observed.

## Delegate

Read [dispatch.md](references/dispatch.md) once before delegation. Reuse the owner within the scoped unit. Send deltas to loaded owners; never copy full history or preload every reference. Batch targeted native reads; use Reader only for large output. Recheck changed scope or evidence, not every call.

Scoped children use their role and task packet; do not reload Router references or run parent orchestration.
