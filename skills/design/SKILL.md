---
name: design
description: "Design help for large tasks: frame the problem, gather constraints, spawn the designer subagent; the orchestrator owns the design"
user-invocable: true
allowed-tools:
  - read_file
  - bash
  - agents_spawn
  - skill
---

# Design

Use when the work needs a design before implementation. Frame the design question: what must the solution do, what constrains it, what must a good design address. Spawn `explorer` or `researcher` if facts are missing. Spawn `designer` with a self-contained brief — problem, constraints, research findings, success criterion. Treat the designer's output as a proposal: verify consequential claims by direct read, reconcile contradictions, own the final design. Present it to the captain, then proceed per the autonomy directive.
