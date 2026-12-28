---
name: specgraph-bootstrap
description: Plan, route or resume SpecGraph’s own Python-to-Swift bootstrap (RFC 0242), including model and subagent selection. Excludes routine Supervisor use and consumer projects.
---

Use the last accepted SpecGraph to develop its successor. Keep one graph, one mainline and one reviewable operation per short-lived PR. Respect the requested phase. A draft or experiment grants no implementation or release authority.

## Budget first

For a fresh coding session suggest Sol 6.2 Medium. Default to one agent. Run deterministic checks directly. For model selection, escalation or authorized delegation use [task routing](references/routing.md). Keep the current session when handoff would cost more than the work.

## Resume cheaply

Start from the latest handoff in the task or PR. Verify checkout, revision, relevant spec and current permissions. Reuse evidence only for matching inputs, engine and rules. If context is missing, recover the smallest relevant section of RFC 0242 or the linked artifact. Follow required repo instructions. Prefer focused queries and failing excerpts over full transcripts, graphs, logs or Supervisor source.

## One operation

1. Name the user outcome, spec ID, criterion and observable result. Capture new intent through SpecDraft. Resolve design gaps through proposals and refine to an implementable leaf before coding.
2. Characterize the public Python behavior and consumers. Record preserve, change, retire or unresolved. Derive expected results independently from the reviewed contract.
3. Use [stage checks](references/stages.md) only for the current milestone. Compare on identical inputs, including a negative case. Keep required gates. Summarize deltas and point to local evidence.
4. Rules may evolve. Keep the predecessor reproducible. Identify effective rule sources and digests, show affected decisions and explain intentional differences. Human review adopts policy changes. A candidate cannot authorize itself.

## Close or resume

Leave this compact handoff in the existing record or reply. Update it instead of repeating the plan. Never invent missing evidence.

```text
Stage | operation | spec#criterion | PR/head
Engine + rule set | input | comparison + evidence ref
Decision or gap | next single action
```
