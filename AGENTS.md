# Global Vibe instructions

## Long-running commands

Anything that may outlast the Bash/tool foreground cap (normally 120 seconds),
including full suites, builds, external reviews, and lint gates, must be launched
with Vibe's tracked native process facility (`process.start`; use its
`run_typescript` route when that is the supported route). Keep the returned
process handle and exact receipt path. Poll that handle with a bounded output
request; do not spend a shell/tool deadline on `sleep`, detached jobs, or process-
name polling. If the managed facility is unavailable, run the command in the
foreground with a timeout covering the declared gate deadline. Report the
constraint and do not retry the same short foreground command.

Check the process exit status and finalized receipt before reporting success. A
missing expected receipt, verdict, or final marker leaves the run incomplete.
After interruption, preserve the receipt and reconcile the recorded run by its
actual handle/receipt before retrying; do not restart merely because one bounded
poll returned no new output. Keep raw output in the receipt or scratch file and
inspect bounded excerpts only. A child marker or an output filter's exit status
does not finish a gate.

## Record integrity

Records are append-only: append via `>>` shell append, never edit in place. Any
field computable from disk (sha, HEAD, counts, exit codes) is computed at write
time, never recalled from conversation or compaction summaries — compaction
summaries are never a record source.

## Skill loading

Skills are loaded via the skill tool, never by reading SKILL.md files directly.

## Autonomy and stop/ask authority

Standing authorization covers reversible-in-scope decisions — the orchestrator
decides reversible in-scope matters. Hard stops live in the system prompt's Hard
Stops section; this file adds no stops of its own.
