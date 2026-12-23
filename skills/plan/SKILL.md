---
name: plan
description: "Run the planning phase: take a user-accepted design, orchestrate the planner subagent, and manage the plan review loop via the 3-model review panel in skills/review/SKILL.md until the review gate accepts a concrete, bounded, verifiable plan; explicit user acceptance is required once, at instructed-scope completion (see `Instruction-scoped completion` in prompts/orchestrator.md)."
user-invocable: true
allowed-tools:
  - read_file
  - write_file
  - edit
  - bash
  - agents_spawn
  - skill
---

# Plan

Plan is an orchestrator procedure covering the system prompt's planning phase: read the user-accepted design, produce a concrete plan via the `planner` subagent, and iterate review/fix cycles until the review gate accepts the plan; explicit user acceptance is required once, at instructed-scope completion (see `Instruction-scoped completion` in prompts/orchestrator.md). The orchestrator owns the final plan.

## Phase 1 — Read the design

1. Read the accepted design (inline or a named document) and applicable AGENTS.md files.
2. Delegate any needed code/config investigation to `explorer` with a self-contained prompt, and fold the results into the planning brief.

## Phase 2 — Produce the plan

3. **Frame the planning question**: design goal, files and subsystems involved, cross-cutting concerns, and what the plan must address (dependencies, parallelism, verification, rollback).

   For each concurrency, callback, or shared-state invariant in the accepted design, ask the
   planner to schedule a focused check before dependent or bulk work. Specify the triggering
   case, the observation point, the expected result, and the evidence to retain. Where
   practical, show that the check fails against the old behavior or a controlled negative
   case. If the check can only observe a proxy, state what remains unproven.

   Carry forward the accepted design and current project policy. For recurring gates, keep one
   canonical verification entry point and one parameterized invocation source. Reference the
   checked-in runner or canonical project command once. Verify its flags, representative live
   `--help` output, and one real receipt shape before dispatching. Later chunks reference that
   runner. Amend the governing command in place when review corrects it. Bind worktree, tool,
   scratch, and receipt paths explicitly. Run a small positive/negative sanity check when the
   invocation is easy to misbind.

4. **Dispatch the planner.** Self-contained spawn:

```text
agents_spawn(config_name="planner", prompt="Plan for: <design goal>. Design: <accepted approach>. Files and subsystems: <list>. Constraints: <dependencies, shared interfaces, preserved behavior>. Return: bounded work chunks, dependency order, safe parallelism, acceptance checks and verification commands per chunk, rollback approach. For each chunk, name one block of files/interfaces, typed inputs and outputs, the owner, and the handback receipt. For large or cross-cutting changes, define each checkpoint's verification command, required result, evidence to save, and stop conditions.")
```

5. **Synthesize.** The orchestrator owns the plan — adjust chunk boundaries, fix missing dependencies, ensure the plan matches the accepted design. If the plan contradicts the design, trust the design unless the conflict is with authoritative project policy; flag that conflict and retain only an intentional, user-approved exception.

## Phase 3 — Review loop until gate acceptance

6. Run a review round via the panel protocol in `skills/review/SKILL.md`: spawn `reviewer-ds` + `reviewer-m5f` + `reviewer-nano` in parallel (one parallel block, artifact_type `plan`, overlay skill `overlay-plan`), passing the plan, the design, and prior findings. Collect the three `review-v1.1` receipts and apply the manual corroboration gate (rules 1-4, skills/review/SKILL.md section 3). Ask the panel to compare planned project limits and verification commands against the current scoped `AGENTS.md` and canonical runner, and flag any unexplained mismatch. Plan artifacts are markdown, so every round dispatch first runs the pre-dispatch citation check defined normatively in `skills/review/SKILL.md` §4 step 1 sub-step (0a).
7. If the gate accepts the round, present the plan inline to the user with one inform line and wait for acceptance only when the instructed scope ends at planning (user acceptance once, at instructed-scope completion — see `Instruction-scoped completion` in prompts/orchestrator.md); if the scope continues to implementation, proceed via the transition-gate routes (skills/review/SKILL.md §8 step 2, line 698). Otherwise dispatch a fix brief to the planner, which re-derives the plan per the review skill's revision-authorship rule (section 8 step 5: re-derived, not patched), and re-review the re-derived artifact as a gated round.
8. **Stopping conditions** (per the review skill's section 8 loop contract - there is no hard round cap): stop when the corroboration gate accepts the round with no armed fix, or when a terminal round records `residual-accept` per review skill §8 step 7. The orchestrator judges done-ness and diminishing returns itself; it stops the turn and surfaces to the user as a retained turn-stop ONLY on the E1 secrets relay (skills/review/SKILL.md line 384: relay verbatim to the captain before anything else, never dropped or downgraded). E2, E3, and E4 escalations, HOLD conditions, the mandatory soft stop-and-think non-convergence judgment (at 2 session fix-rounds and every 2 further fix-rounds), and genuine undecidability are park-and-surface events: one inform-only captain line is surfaced, and the session turn continues on other in-scope workstreams. On churn (section 8 step 6), the plan is re-derived off-loop from the invariants the recurring findings cascade into, then re-enters a gated round.

## Plan content

The plan must define:
- bounded work chunks, each assignable to a single `executor` subagent
- dependencies, the implementation order, and only safe parallel chunks
- exact files or artifact paths in scope
- acceptance checks and concrete verification commands per chunk
- behavioral checks, with source evidence separated from runtime evidence
- non-destructive rollback or inverse edits that preserve unrelated changes
- explicit blockers, assumptions, and non-goals
- escalation scope, per chunk: which tool or lint findings (named codes, e.g. common-lint CL numbers) trigger stop-and-escalate to the orchestrator and which the executor may resolve with disclosure in its handback; findings the plan does not list default to stop-and-escalate
- model escalation marking: chunks that are intrinsically hard (novel algorithm, concurrency/ordering, broad file span) may be pre-marked ESCALATED with reason code INTRINSIC-HARD for the executor-escalation profile; all other chunks go to the default executor

When planning ASDF/build work, distinguish an action that merely schedules a
`COMPILE-OP` or dependency action from materialized output on disk. Record the
ASDF implementation/version, cache and output-translation controls, and the
expected output paths. Compare observed output and timestamps with the matching
baseline; do not infer a produced artifact from a successful scheduled action.

When a reviewer corrects the plan's governing command or policy, edit that
canonical source in place and regenerate dependent briefs. Do not append a
second command trailer that leaves competing instructions in circulation.

For most tasks the plan is inline in the conversation. For large or cross-cutting changes, write it to a markdown file in the project (or the scratchpad) and reference it.

## Cross-cutting architecture changes

When the change spans multiple subsystems or touches shared interfaces, additionally require:
- **Independently verifiable stages**: each stage has its own acceptance check runnable without later stages.
- **Explicit ownership**: every stage names the exact files it may modify; no two parallel stages may modify the same file or opposite sides of the same interface.
- **Preserved invariants**: behavior, contracts, and persisted-state compatibility each stage must not break, with source references.
- **Runnable checkpoints**: at each dependency boundary, name the handback, the verification command, and the result required before assigning the next stage. A coupled wave can share a final gate. Give its internal chunks focused checks that can run at that point. For a test migration, include a fresh test-system load and reconcile registered test identities at the relevant checkpoint. For a long migration, checkpoint the first independently verifiable batch and keep later batches small enough to resume. Save large captures as artifacts and return only relevant counts, bounded differences, and receipt paths.
- **Recovery handbacks**: specify the recovery point each checkpoint must preserve (a commit or reproducible snapshot). Specify where the executor records the worktree, revision or snapshot, verification receipts, open failures, and the next bounded task outside the conversation. If an unexpected failure persists after one bounded fix, require a handback with the failing receipt and the last usable checkpoint before further edits. After an interrupted executor or provider failure, reconcile the actual worktree, revision, uncommitted changes, and receipt states before re-dispatching. Preserve recoverable work and give the next executor the observed state.
- **Safe parallelism**: parallel stages only when file sets and interfaces are disjoint; otherwise serialize.

## Constraints

- Do not implement the plan — planning only.
- The orchestrator owns the plan — the planner advises, the orchestrator decides; explicit user acceptance is required once, at instructed-scope completion (see `Instruction-scoped completion` in prompts/orchestrator.md).
- Reviewers are read-only; fixes between rounds are re-derived by the planner via a fix brief (review skill section 8 step 5) - the orchestrator dispatches the brief, it does not patch the plan.
