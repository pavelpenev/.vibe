---
name: design
description: "Run the design phase: scope and brainstorm with the user, delegate research to explorer/researcher subagents, orchestrate the designer subagent, and manage the design review loop until the review gate accepts, with user acceptance once at instructed-scope completion (see `Instruction-scoped completion` in prompts/orchestrator.md)."
user-invocable: true
allowed-tools:
  - read_file
  - write_file
  - edit
  - bash
  - agents_spawn
  - skill
---

# Design

Design is an orchestrator procedure covering the system prompt's research and design phases: scope and brainstorm with the user, consolidate research, propose a design via the `designer` subagent, and iterate review/fix cycles until the review gate accepts, with explicit user acceptance once at instructed-scope completion (see `Instruction-scoped completion` in prompts/orchestrator.md). The orchestrator owns the final design.

## Phase 1 — Scope, brainstorm, research

1. **Scope with the user.** Establish the goal, constraints, and preserved behavior in conversation. Ask only what is genuinely unresolved; do not use `ask_user_question` for design topics.
2. **Delegate research.** Spawn `explorer` (codebase mapping: interfaces, contracts, existing implementations) and `researcher` (external knowledge, web) in parallel, each with a self-contained prompt. For wide scopes, spawn `advisor` for a second opinion on the framing.
3. **Consolidate.** Merge the findings into a short research brief: what exists, what constrains the solution, what is unknown. This brief is the input to the designer.

## Phase 2 — Propose the design

4. **Frame the design question.** From the brief, define the problem, constraints, and what a good design must address.

   When correctness depends on concurrency, callbacks, or shared mutable state, ask the
   designer to state what must remain coherent, who owns that state, and when it is captured
   or published. Where relevant, specify what may run under a lock and which state a nested
   call may use. Include a concrete interleaving or callback that would violate the contract.

   Trace repository-wide limits and conventions to the applicable project AGENTS.md or current
   project configuration. When retained comments or earlier artifacts disagree, record the
   source and use the current policy unless the user approves an exception.

   For build or ASDF designs, distinguish scheduled operations (`COMPILE-OP`, dependency
   planning, or cache lookup) from materialized files. State the ASDF implementation/version,
   cache and output-translation controls, expected output paths, and the baseline used to
   compare observed files and timestamps. Do not treat a successful scheduled action as proof
   that an artifact was produced.

5. **Dispatch the designer.** Self-contained spawn:

```text
agents_spawn(config_name="designer", prompt="Design proposal for: <goal>. Research brief: <consolidated findings>. Constraints: <list>. Non-goals: <list>. Return a high-level design: approach, components and responsibilities, trade-offs, alternatives rejected with reasons, risks, assumptions.")
```

6. **Synthesize.** The orchestrator owns the design — accept, adjust, or reject the proposal. Fix anything that misses what the user asked for. Keep one governing source for commands and policy. When review corrects it, update that source and regenerate dependent briefs.

## Phase 3 — Review loop until gate acceptance (user acceptance once, at instructed-scope completion)

7. Run a review round via the panel protocol in `skills/review/SKILL.md`: spawn `reviewer-ds` + `reviewer-m5f` + `reviewer-nano` in parallel (one parallel block, artifact_type `design`, overlay skill `overlay-design`), passing the design, the research brief, and any prior round's findings. Collect the three `review-v1.1` receipts and apply the manual corroboration gate (rules 1-4, skills/review/SKILL.md section 3); verification rounds go to `verify-executor` (verify-receipt-v1). Design artifacts are markdown, so every round dispatch first runs the pre-dispatch citation check defined normatively in `skills/review/SKILL.md` §4 step 1 sub-step (0a).
8. If the gate accepts the round, present the design inline to the user with one inform line, and wait for acceptance only when the instructed scope ends at design (user acceptance is required once, at instructed-scope completion — see `Instruction-scoped completion` in prompts/orchestrator.md); if the scope continues to planning, proceed to the plan phase via the transition-gate routes (skills/review/SKILL.md §8 step 2, line 698) without waiting. If the round fails, dispatch a fix brief to the designer, which re-derives the design per the review skill's revision-authorship rule (section 8 step 5: re-derived, not patched), and re-review the re-derived artifact as a gated round.
9. **Stopping conditions** (per the review skill's section 8 loop contract - there is no hard round cap): stop when the corroboration gate accepts the round with no armed fix, or when a terminal round records `residual-accept` per review skill §8 step 7. The orchestrator judges done-ness and diminishing returns itself. The orchestrator stops the turn and surfaces to the captain as a retained turn-stop ONLY on E1 (the E1 relay, skills/review/SKILL.md line 384: relay verbatim to the captain before anything else, never dropped or downgraded). The E2, E3, and E4 escalations, HOLD, the mandatory soft stop-and-think non-convergence judgment (at 2 session fix-rounds and every 2 further fix-rounds), and genuine undecidability are park-and-surface events: the recorded loop-decision line is unchanged, one inform-only captain line is surfaced, and the session turn continues on other in-scope workstreams. On churn (section 8 step 6), the design is re-derived off-loop from the invariants the recurring findings cascade into, then re-enters a gated round.

## Design content

The design covers:
- goal and user-visible outcome
- current context and assumptions (from the research brief)
- constraints and preserved behavior
- chosen approach and rationale
- alternatives rejected and why
- explicit non-goals
- acceptance criteria and unresolved risks

### Process clause 1 — required "State added / replaced" section

Every design must include a section titled **"State added / replaced"**.
"Persistent state" = any file or schema field that outlives the round
directory. A design that adds NEW persistent state (not edits to existing
receipts/schema) must state the concrete failure mode the receipts cannot
serve. The gate-acceptance step (step 8, presenting the design to the user)
REFUSES to present a design lacking the "State added / replaced" section.

For most tasks the design is inline in the conversation. For large or cross-cutting changes, write it to a markdown file in the project (or the scratchpad) and reference it.

## Constraints

- Do not implement code while designing.
- The orchestrator owns the design — the designer advises, the orchestrator decides; user acceptance is required once, at instructed-scope completion (see `Instruction-scoped completion` in prompts/orchestrator.md).
- Reviewers are read-only; fixes between rounds are re-derived by the designer via a fix brief (review skill section 8 step 5) - the orchestrator dispatches the brief, it does not patch the design.
