# Gate-log grammar v2 (Synthesis) — version pin `gate-log-grammar=v2`

Single normative home of the project gate-log line grammars, extracted from
`skills/review/SKILL.md` §Synthesis in chunk P6.2 (CP26) under design
decision D7. The block below is byte-identical to the live Synthesis grammar
at extraction time (byte-compare drift-checked at extraction; the grammar
stays closed — this is an extraction, not a grammar change). The Synthesis
path pin and the `gate_log.py` append mechanics remain inline in SKILL.md
§Synthesis.

- `REVIEW-DISPATCH` — one per dispatch, every dispatch emits exactly one:
  `REVIEW-DISPATCH: target=<slug> ws=<ws> round_dir=<nNNN[-fix]> phase=<sweep|re-review|resolution-only> core=REVIEW-CORE-v1.5 classes=defect-classes-v1 overlay=<name> dir_precreated=true`
- `REVIEW-GATE` — exactly one per gate evaluation over an EXISTING round
  dir, HOLD outcomes included; resolution-only dirs emit no REVIEW-GATE line;
  the per-target REVIEW-GATE count equals the gated round dirs:
  `REVIEW-GATE: target=<slug> ws=<ws> round_dir=<nNNN[-fix]> n_collected=<k> n_valid=<j> verdict=<ACCEPT|NEEDS_WORK|HOLD|ESCALATE> corroborated_blockers=<n> uncorroborated_blockers=<m> classification_divergences=<d> armed=<fix|none> cap_used=<i>/2 relays=<r> escalations=<e>`
  Field note: `cap_used=<i>/2` — count of session `-fix` round dirs on this
  slug (population unchanged: derived from disk + SESSION marker);
  **normative since CP21: arming is prohibited when this count is already
  ≥2** — the session fix-round cap (§8 step 4); `i` may exceed 2 only via
  recorded captain-direction overrides; a terminal round (§8 step 7) always
  emits `armed=none`; otherwise `armed=` follows the gate's arming decision,
  except that at the session fix-round cap (§8 step 4) arming is prohibited
  unless a standing recorded captain-direction override with
  `kind=further-round-directed` exists — a standing override PERMITS the arm
  notwithstanding the cap, which is what makes the cap_used clause above
  coherent (`i` may exceed 2 only via recorded captain-direction overrides).
  Field note (CP16): `uncorroborated_blockers=<m>` is a **per-round, post-D2 count over this round's VALID sweep receipts only**: non-corroborated `blocking: true` findings whose D2 decision is `confirmed` or `inconclusive` (`refuted` not counted); HOLD-carve-out lines appended without D2 coverage count all non-corroborated `blocking: true` findings from valid receipts. **m is not the §7 step 2a standing-blocker count**: m covers one round's valid receipts, while the standing-blocker test spans all fresh gated rounds of the slug and includes D3-class and unverified findings; the two numbers are not expected to agree. Blocking findings in excluded or stale receipts are never counted in m. Applicability: rounds whose earliest dispatch record carries `cp=CP16` or later; earlier lines keep their as-emitted counts (never recomputed).
  Field note (CP16): `verdict=ESCALATE` is emitted only per the §3 Escalation triggers gate-line emission rule (CP16, Cii) — that rule is the normative emission condition for `verdict=ESCALATE`.
  Field note (CP23): for rounds whose earliest dispatch record carries `cp=<CP23>` or later, the count fields (`n_collected`, `n_valid`, `classification_divergences`) may be sourced from `gate_compute.py` output per §4 step 3, with the orchestrator's direct read prevailing and any mismatch a deviation; `corroborated_blockers` and `uncorroborated_blockers` are never script output — they remain orchestrator computations (`corroborated_blockers` by direct read of the persisted receipts; `uncorroborated_blockers` remains the CP16 post-D2 count, HOLD-carve-out branch included; never script output); the line grammar is unchanged.
- `REVIEW-HOLD` — one per pre-dispatch missing-dir HOLD, excluded from the
  REVIEW-GATE count identity:
  `REVIEW-HOLD: target=<slug> ws=<ws> round_dir=<nNNN[-fix]> reason=<missing-dir> mkdir_verified=<true|false> rearmed=<nNNN> core=REVIEW-CORE-v1.5`
- Log-line grammar is closed and versioned: **grammar v1** (pre-CP14, as-emitted, never rewritten) and **grammar v2** (CP14 — adds `ws=<ws>` immediately after `target=<slug>` on REVIEW-DISPATCH/REVIEW-GATE/REVIEW-HOLD and the `phase=` enum `<sweep|re-review|resolution-only>`). Each log line ends at the final field shown (REVIEW-GATE ends at `escalations=<e>`); no additional fields, no parenthetical or contextual annotations after any value, no extra line types; finding detail, warning lists, and phase markers go to notes.md and captain surface lines, never into the log line. Consumers MUST accept both grammars, and verification greps must use version-invariant field anchors (e.g. `target=<slug>` followed by any `ws=` value), since exact-substring greps break on inserted text between fields. `ws` is parsed from the round-dir path (`workspaces/<project>/…`, the same rule as `validate_receipt.py`'s `parse_project`); unparseable ⇒ `ws=unknown` + one deviation line.
