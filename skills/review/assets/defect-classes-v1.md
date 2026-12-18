# defect-classes v1 — closed versioned enum (frozen asset)

version: 1
status: frozen — adding, removing, or renaming a class is a schema bump (v2)

Closed enum of corroborable defect classes. Every DEFECT finding must carry
exactly one of these. `readability-blocker` is style-reserved and non-gating.

1. correctness
2. error-handling
3. secrets-security
4. concurrency-race
5. resource-lifecycle
6. data-loss
7. boundary-validation
8. interface-contract
9. state-consistency
10. performance
11. portability
12. dependency
13. factual-accuracy
14. missing-requirement
15. readability-blocker

## Semantics

- `secrets-security` findings are ESCALATE-class: blocking, never dropped,
  never downgraded (see REVIEW-CORE v1.4 must-not-fail rules).
- `readability-blocker` is style-reserved: used only with kind
  `STYLE_READABILITY`, counts toward the <= 5 style cap, and is non-gating.
- All other classes are corroborable: each must cite file:line (or GLOBAL)
  plus a verbatim quote per the per-type contract.

## Disambiguation guidance (guidance v2)

The 15-token enum above is unchanged (membership stays byte-identical, still
v1); this section only adds guidance for picking one class when several seem
applicable. Rules:

- Pick the MOST SPECIFIC applicable class, per the precedence table below.
- `secrets-security` always wins over every other class when any secret,
  credential, key, or token exposure is involved, regardless of specificity.
- `readability-blocker` never appears in `findings[]` as a DEFECT; it is
  style-reserved (kind `STYLE_READABILITY`, non-gating, <= 5 style cap).

Precedence for overlapping labels (most specific first):

| Situation                                                       | Class               |
|---|---|
| Self-contradiction inside an artifact (two statements disagree) | `factual-accuracy` / `state-consistency` — prefer `factual-accuracy` when the conflict is about what is true of the world, `state-consistency` when it is about inconsistent state/version/transition descriptions |
| Wrong computation, bad logic, incorrect result                   | `correctness`       |
| Unhandled edge case / out-of-range input not validated          | `boundary-validation` |
| Required element absent from the artifact (no required spec step, missing field, dropped case) | `missing-requirement` |
| Error path mishandled (swallowed exception, wrong fallback)      | `error-handling`    |
| Contract between components violated                          | `interface-contract` |
| Resource leak / premature close / use-after-free                | `resource-lifecycle` |
| Lost write, dropped message, truncated data                      | `data-loss`         |
| Data race / TOCTOU / unsynchronized shared state               | `concurrency-race`  |
| Wrong or fragile environment assumption                         | `portability`       |
| Vulnerable or unpinned dependency                              | `dependency`        |
| Measurable hotspot / algorithmic blowup                         | `performance`       |
| Secret, credential, key, or token exposed                     | `secrets-security` (always wins) |

Tie-breakers: when both a broad and a specific class apply, report the
specific one (e.g. a wrong computation that also contradicts a stated
invariant is `correctness`, not `state-consistency`). When a defect fits
two specific classes equally, prefer the one whose fix the artifact's own
contract names first.
