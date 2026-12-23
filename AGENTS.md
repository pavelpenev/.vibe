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

Records are append-only. In-place mutation of notes.md or gate logs is a
protocol deviation (kind=record-mutated). Re-derive-don't-recall: any record
field computable from disk (sha256, HEAD, counts, exit codes) is computed at
write time, never recalled from conversation or compaction summary — compaction
summaries are never a record source. Carried/STEP 2/STEP 3 id lists are
re-derived at dispatch time from the prior round dir's receipts and RELAY-NOTE
carried lines; resolved: dispositions are validated against persisted carried
lines.

## Skill loading

Skills are loaded via the skill tool. Direct reads via bash/read_file of
skills/*/SKILL.md normative files outside the standing exemptions are recorded
as kind=skill-file-read deviations. Exempt and permitted (not deviations), per
prompts/orchestrator.md:83: mechanical extraction and verification reads, and
reads of asset/support files referenced by a loaded skill. prompts/orchestrator.md:83
is referenced only; that file is not edited.

## Degraded mode

When python3 is unavailable: record once per session a notes.md line
"helpers unavailable reason=interpreter-unavailable" plus one inform-only
captain line; for the rest of the session:
(a) receipts are persisted via write_file with the exact fenced-extraction
bytes as content — never shell re-typing — then read back and byte-compared;
mismatch => the existing kind=claimed-persisted-but-absent deviation and
treated-as-missing;
(b) the byte-identical-from-emission requirement and kind=receipt-content-not-emission
apply unchanged — degraded mode changes the mechanism, never the provenance
requirement;
(c) notes.md lines, gate-log lines, and RELAY-NOTE persist lines alike are
appended via shell append redirection (>> only; >, echo, heredoc, sed -i,
in-place editors remain banned), with the gate-log path derived by applying parse_project
manually and the derived path recorded in the dispatch record;
(d) hash fields: sha256=<h> is recorded when sha256sum exists; when no hash
tool exists, a session line "no hash tool reason=hash-tool-unavailable" is
recorded once and persist lines carry sha256=- with compare= carrying the
integrity evidence; all other hash fields in records follow the same rule
(computed when a tool exists, else - with reason — never recalled).

Cross-reference: these degraded-mode mechanisms are the sanctioned
interpreter-unavailable fallback for the review skill's Helper mandate
(CP20) in `skills/review/SKILL.md` (Constraints); the byte-identical
provenance requirement is unchanged (per (b) above).
