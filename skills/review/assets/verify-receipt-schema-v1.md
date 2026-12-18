# verify-receipt-v1 — empirical verification receipt schema (frozen asset)

version: 1
status: frozen — field changes require a version bump

The empirical reviewer emits exactly one fenced `verify-receipt-v1` JSON receipt
per verification round.

## Fields

| field | type | required | notes |
|---|---|---|---|
| `target` | string | yes | what was verified (files, claims, chunk) |
| `commands` | array | yes | executed commands, in order |
| `claims` | array | yes | per-claim verdicts; may be empty |
| `execution_order` | array of strings | yes | labels of `commands` in the order actually executed |
| `verdict` | enum | yes | overall: `CONFIRMED` \| `REFUTED` \| `PARTIAL` |

## Command object

| field | type | required | notes |
|---|---|---|---|
| `label` | string | yes | short unique label, referenced by `execution_order` |
| `command` | string | yes | the command as run |
| `cwd` | string | yes | working directory |
| `timeout_s` | integer | yes | timeout applied |
| `exit_status` | integer \| string | yes | numeric exit code, or `null` when not applicable |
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
