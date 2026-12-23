# Adjudication record formats — version pin `adjudication-formats=v1`

Single normative home of the D2/D3 adjudication record format, its parse
rule, and the D3 timing pin, extracted from `skills/review/SKILL.md` §3 rule 3
(duties D2 and D3) in chunk P6.1 (CP26) under design decision D7. Every block
below is byte-identical to the pre-extraction inline text (byte-compare
drift-checked at extraction). Operative rules — scope, investigation,
consequences, arming, terminal/at-cap carve-outs, record coverage, and
deviation clauses — remain inline in SKILL.md §3 rule 3. D2's own Timing
paragraph (the CP15 HOLD carve-out) also remains inline in SKILL.md §3 rule 3,
where §7 step 2a references it by section anchor; the D3 timing pin below
references that inline sentence.

## D2 adjudication record format and parse rule

**Format (one line, fixed field order):** `adjudication <round-dir> <judge>:<id>[, <judge>:<id>...] decision=<confirmed|refuted|inconclusive> evidence=<free text> rationale=<free text>`.

**Parse rule:** `decision=` is the first key=value field and takes a single token; `evidence` is everything between ` evidence=` and the FIRST ` rationale=` marker following it; `rationale` is everything after that marker to end of line; free text in both fields must not contain any of the marker strings ` decision=`, ` evidence=`, ` rationale=` (rephrase if needed).

## D3 application of the record format (CP16)

**using the D2 adjudication record format and parse rule verbatim**: `adjudication <round-dir> <judge>:<id>[, <judge>:<id>...] decision=<confirmed|refuted|inconclusive> evidence=<free text> rationale=<free text>`

## D3 timing pin (CP16)

**Timing (pinned, CP16):** D3 entries are due before the convergence view is issued in **every** fresh round, **including rounds that HOLD at rule 2 or otherwise do not run rule 3** — the CP15 HOLD carve-out (the §3 rule 3 — Pre-arm adjudication duty (D2, CP11): Timing carve-out sentence) excuses only the gate-line append and arming decisions, never D3 entries (D2's own carve-out text is untouched). An excluded-receipt blocking finding of a no-rule-3 round is therefore standing per D3 exactly as any other fresh-round excluded receipt: via its entry (step 2a clause (i)) if recorded, or via D3's deviation clause **and** step 2a clause (ii) if not — **both fail-closed; the two texts never give opposite outcomes**.
