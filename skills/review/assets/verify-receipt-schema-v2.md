# verify-receipt-v2 — empirical verification receipt schema (frozen asset)

version: 2
status: frozen — mandate revertible, asset never deleted on revert

The verify-executor emits exactly one fenced JSON receipt per verification
round conforming to this v2 schema.

Version detection is by fields, never by a `schema_version` literal: the
presence of the required `git` object (below) identifies a v2 receipt; no
`schema_version` field is defined or required by this schema.

Rollback mandate: reverting the v2 mandate (the `skills/review/SKILL.md` §5
pin, the validator verify mode, the dispatch-prompt git commands) is
mandate-only. This asset is never deleted on revert — unconditionally; there
is no zero-receipt exception anywhere in the package. The asset stays frozen
and resolvable so already-emitted v2 receipts remain valid.

## Fields

| field | type | required | notes |
|---|---|---|---|
| `target` | string | yes | what was verified (files, claims, chunk) |
| `commands` | array | yes | executed commands, in order |
| `claims` | array | yes | per-claim verdicts; may be empty |
| `execution_order` | array of strings | yes | labels of `commands` in the order actually executed |
| `verdict` | enum | yes | overall: `CONFIRMED` \| `REFUTED` \| `PARTIAL` |

## Git object (required in v2)

| field | type | required | notes |
|---|---|---|---|
| `git` | object | yes | present in every v2 receipt; its presence identifies the receipt as v2 |
| `git.head` | string | yes | full sha from `git rev-parse HEAD` at verification time |
| `git.tree` | enum | yes | `clean` \| `dirty` per `git status --porcelain` on the target paths |

## Command object

| field | type | required | notes |
|---|---|---|---|
| `label` | string | yes | short unique label, referenced by `execution_order` |
| `command` | string | yes | the command as run |
| `cwd` | string | yes | working directory |
| `timeout_s` | integer | yes | timeout applied |
| `exit_status` | integer \| string \| null | yes | numeric exit code, or `null` when not applicable |
| `classification` | enum | yes | `PASS` \| `FAIL` \| `TIMEOUT` \| `ERROR` |
| `log_excerpt` | string | yes | tail of output, <= 20 lines |
| `log_path` | string | yes | path to the full log |

## Claim object

| field | type | required | notes |
|---|---|---|---|
| `claim` | string | yes | the claim under test, as stated |
| `verdict` | enum | yes | `CONFIRMED` \| `REFUTED` |
| `evidence` | string | yes | command label(s) + observed output supporting the verdict |

## Constraints

- `execution_order` must list every `commands[].label` exactly once, in execution order.
- A claim may only be `CONFIRMED` if at least one executed command classified `PASS` supports it.
- `log_excerpt` is capped at 20 lines; the full log lives at `log_path`.
- `git.head` is the full sha output of `git rev-parse HEAD`; `git.tree` reflects `git status --porcelain` on the target paths at receipt time.
