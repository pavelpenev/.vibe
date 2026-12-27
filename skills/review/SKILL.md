---
name: review
description: "Minimal review: orchestrator direct-read plus verify-executor for code, one independent reviewer for semantic code deltas, secrets relay"
user-invocable: true
allowed-tools:
  - read_file
  - bash
  - agents_spawn
---

# Review

Every change gets two things before merge: the orchestrator's direct-read of the full diff, and — for code — a verify-executor run at committed HEAD with a clean tree.

Code with a semantic delta also gets one independent reviewer (`reviewer-ds`). Mechanical diffs skip the reviewer: whitespace-only (`git diff -w` empty), token-identical, or trivia-only deletion, proven by a one-line command recorded in the inform line. Direct-read + verify suffice for those.

Reviewer output is free-text findings, each citing `path:line` and marked blocking or non-blocking. The orchestrator verifies every cited finding by direct read before acting on it. Confirmed blockers get one fix brief and one re-review; zero findings is a blessed state.

Any secrets finding, from any source, is relayed to the captain verbatim immediately — never dropped or downgraded.

Read-only reports (exploration, audit, inspection) get direct-read spot-checks, never reviewer spawns.

Non-blocking nits are fixed if trivial, otherwise recorded once in notes — never re-parked across rounds.

Convene a panel — `reviewer-ds` plus `reviewer-m5f` — for: security-sensitive code (auth, crypto, secrets, trust-boundary input), cross-module or contract changes, and large, complex, or hairy code even outside those categories. Same free-text rules, same direct-read verification, same one-fix-brief cap.
