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
