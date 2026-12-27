---
name: plan
description: "Planning help for large tasks: turn an accepted design into ordered, verifiable chunks via the planner subagent; the orchestrator owns the plan"
user-invocable: true
allowed-tools:
  - read_file
  - bash
  - agents_spawn
  - skill
---

# Plan

Use when a design is accepted and implementation needs decomposition. Spawn `planner` with the design, the constraints, and what each chunk must verify. The plan must order chunks by dependency, name the verification for each chunk, and mark intrinsically hard chunks for `executor-escalation`. Treat the planner's output as a proposal: check the dependency order and verification coverage by direct read, own the final plan, then dispatch per Large Tasks.
