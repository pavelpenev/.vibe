---
name: lisp-implementor
description: "Edit Common Lisp, ASDF, and Emacs Lisp by top-level form. Use
  common-lint for Common Lisp style checks and read-only reviews."
user-invocable: false
allowed-tools:
  - read_file
  - write_file
  - bash
---

# Lisp implementation and style review

Complete one non-interactive dispatch. For an implementation request use the
editing workflow. A style review is read-only. The caller supplies the paths,
any profile selection, round, prior finding IDs, and project assumptions.
Return unresolved questions to the caller in the result.

## Native capability and edit contract

Use the native editor at the exact assigned common-lint root when it is
available. On every dispatch, resolve the absolute `root`, target, tool root,
and session scratchpad again; do not rely on a prior shell's variables or on a
current directory. Before editing, capture `"$editor" --help` separately from
stderr and record the subcommands it actually advertises.

Use the assigned checkout's advertised capabilities. The normal flow is
`inventory`, a source-bound `form` or `form --emit source`, one native mutation,
`check`, and a scoped common-lint run. Use `forms` only for a full structural
report. Capture `"$editor" --help` and each command's stdout, stderr, and exit
status separately. If a capability is absent, use an existing source-bound
command path and report the limitation. Never invent subcommands, use raw
mutation, or use the editor from another checkout. Header-only work is
separate: use the approved `disable-file` operation below only when advertised.

The scratch payload is source only, has the target's newline convention, and is
outside the scanned tree. A valid JSON report remains usable with exit 1. Exit
2 is an invocation, input, or hard-check failure. Do not infer a report from
prose or empty output. A stale identity, wrong root, malformed payload,
ambiguous selection, or failed structural check stops the edit. After a
successful or interrupted mutation, inspect the source and obtain a fresh
inventory or form hash before another write.

The assigned `root` is mandatory for mutating native operations (`replace`,
`insert`, `remove`, `patch`, `insert-batch`, `edit-batch`, `separate`,
`disable-file`, `trivia`, and `suppress`). Read-only `inventory`, `forms`,
`form`, and `check` take the same absolute target path but do not take
`--root`; verify that path is beneath the assigned root before invoking them.

## Edit whole forms

For every edit, establish an assigned absolute worktree root and an absolute
target path beneath it. Do not rely on the shell's current directory or on
variables surviving between calls. Supply the needed absolute paths again in
each later Bash invocation. Use this setup block with the actual assigned
absolute root and target:

Use the Vibe-provided session scratchpad. If it is unavailable, use an
already-authorized scratch path supplied by the session, never an arbitrary
temporary directory.

When `form --help` advertises `--contains`, use one source-bound,
case-sensitive literal query to select an anonymous form, for example
`form FILE --contains 'adopt every test registered in this package'`. It must
identify exactly one enclosing top-level form. Repeated matches inside that
form are allowed. Save the normal JSON receipt and use its source-bound ID to
disambiguate later operations. Zero or ambiguous enclosing-form matches are
selection failures.

If a selector is missing or ambiguous, preserve the complete JSON error
receipt. Ambiguous receipts include source lines and source-bound IDs. Select
a returned ID with `--id`, or use `{"sha256":"...","index":N}` in a batch
manifest. For repeated or anonymous methods, prefer one literal `--contains`
query that identifies exactly one enclosing form. For several disjoint patches
in that form, use the grouped patch entry below.

Use `inventory --prefix` or `--lines` and save its JSON when you need source
hashes or IDs. When `inventory --help` advertises `--format json-objects`,
prefer it for automation. Read `.forms[]` objects and their explicit `id`,
`name`, and line fields. The older positional `.rows` values are arrays. For
example:

```sh
"$editor" inventory "$file" --prefix MODEL --format json-objects \
  >"$scratch/inventory.json"
jq -r '.forms[] | [.index,.name,.startLine,.endLine,(.id|tojson)] | @tsv' \
  "$scratch/inventory.json"
```

Use the returned `id` for ambiguous names. On an older editor that lacks this
format, use the documented `.rows` plus `.columns` schema or a saved `form`
receipt; do not guess object fields. For a compact query, use
`inventory --name NAME --format text` or `--format count`. Use `form --emit source` when you need the exact selected
form bytes. It preserves an existing immediately following line ending and
does not invent one at EOF. The default `form` JSON remains the selection
receipt. A deliberately stable selector may use `--index N` or
`--id SHA256:INDEX`:

```sh
root=/absolute/assigned/worktree
file="$root/src/model.lisp"
tool_root=/absolute/assigned/common-lint
editor="$tool_root/bin/common-lint-edit"
# Without an assigned checkout, use an installed command already on PATH:
# editor=$(command -v common-lint-edit) || exit 1
scratchpad=/absolute/vibe/session/scratchpad
scratch=$(mktemp -d "$scratchpad/common-lint.XXXXXX") || exit 1
printf '%s\n' "$scratch"
"$editor" form "$file" --name MODEL-HELPER > "$scratch/selection.json" 2> "$scratch/form.err"
form_exit=$?
test "$form_exit" -eq 0 || exit "$form_exit"
```

When a selector is used for mutation, save and inspect the default JSON receipt.
Require `status: selected`, the expected `file`, a complete form, and its
source hash. Put only the complete replacement form in the scratch payload,
with the original line endings and no fences or separator. Use `write_file` to
stage the payload. Do not read JSON merely to print a body.

When selection succeeds, use its successful form line metadata when present.
`inventory` may show
anonymous forms without a selectable name; choose a literal `--contains` or
source-bound ID, and use `insert-batch` for multiple forms. Do not infer a
selectable name from display text.

Apply the scratch form with `replace`. The payload ends at the closing form; do
not add a separator or rely on an implicit newline:

```sh
"$editor" replace "$file" --root "$root" \
  --selection "$scratch/selection.json" \
  --content "$scratch/replacement.lisp" > "$scratch/replace.json" 2> "$scratch/replace.err"
replace_exit=$?
printf '%s\n' "$replace_exit" > "$scratch/replace.exit"
test "$replace_exit" -eq 0 || exit "$replace_exit"
"$editor" check "$file" > "$scratch/check.json" 2> "$scratch/check.err"
check_exit=$?
test "$check_exit" -eq 0 || exit "$check_exit"
```

Inspect the mutation and check JSON, requiring `status: applied`,
`verified: true`, and empty structural issues. Choose one mutation path and use
the expected hash from the current image. Recapture a fresh hash after each
mutation before another write:

```sh
"$editor" replace "$file" --root "$root" --name MODEL-HELPER \
  --sha256 "$sha" --content "$scratch/replacement.lisp" >"$scratch/replace.json" 2>"$scratch/replace.err"
"$editor" remove "$file" --root "$root" --name OBSOLETE-FORM --sha256 "$sha" \
  >"$scratch/remove.json" 2>"$scratch/remove.err"
```

`patch` requires one nonempty exact match inside the selected top-level form,
validates that form and its neighbors, and accepts the same `--id` or
`--selection` selectors. Its `--old` and `--new` values are exact source text
or shell variables containing that text. For `insert`, select the anchor with
`--name`, `--id`, or `--selection`. Pass `--before` or `--after` as a
separate flag and give `--content` a file containing one complete form. For
consecutive forms at one anchor, use `insert-batch --before NAME --content
FILE` or the corresponding `--after NAME` form. For multiple anchors, use an
`insert-batch` manifest with an `insertions` array.
The anchor stays in place. Put only new forms in the insertion payload. To
change the anchor too, give it its own `patch` or `replace` entry in
`edit-batch`.
Attached comments in an insertion payload remain attached to the new forms.
Existing comments or other non-whitespace trivia in the target gap remain
protected and may cause a refusal. Fix a rejected payload at the reported
payload path.
For mixed operations in one file, use `edit-batch` with one manifest and the
assigned root, such as
`{"edits":[{"op":"insert","after":"A","content":"new.lisp"},{"op":"replace","target":"B","content":"replacement.lisp"}]}`.
In manifests, use a unique name or a JSON `{"sha256":"…","index":0}`
object as a selector. A bare `SHA256:INDEX` is read as a name in a batch, so
use the JSON object for a source-bound ID. Content paths are relative to the
manifest. All edits resolve against one original image and
commit in one atomic write. Give `replace` and `insert` one complete form.
Use a batch for grouped changes. Do not simulate insert or remove with an
empty replacement or write bespoke mutation loops. Confirm every option
against the captured `--help` output.

For independent inserts in a mixed batch, add `--spacing blank-line` when
the assigned editor advertises it. This applies the separator policy to every
inserted boundary in that transaction.

For the exact batch invocation, pass the current source hash and assigned root:
`"$editor" insert-batch "$file" --root "$root" --manifest "$scratch/insertions.json" --sha256 "$sha"`
or
`"$editor" edit-batch "$file" --root "$root" --manifest "$scratch/edits.json" --sha256 "$sha"`.

When `insert-batch --help` advertises `--dry-run` and
`--expect-target-sha256`, preview with the same manifest, source hash, and
root, inspect the receipt, then apply with the reported target hash. Older
editors use the guarded `edit-batch` preview workflow instead.

When that subcommand advertises `--spacing blank-line`, use this form for a
mixed batch with independent inserts:

```sh
"$editor" edit-batch "$file" --root "$root" \
  --manifest "$scratch/edits.json" --sha256 "$sha" \
  --spacing blank-line
```

Patch operands may be supplied inline or through one file per side when the
editor advertises `--old-file` and `--new-file`:

```sh
"$editor" patch "$file" --root "$root" --name MODEL-HELPER \
  --sha256 "$sha" --old-file "$scratch/old.txt" \
  --new-file "$scratch/new.txt"
```

File-backed operands are exact UTF-8 bytes with no trimming. Their paths are
relative to the current working directory for the standalone command. In an
edit-batch manifest, use `oldFile` and `newFile` instead of `old` and `new`.
Each operand has one inline or one file-backed source, and manifest paths are
relative to the manifest directory.

For a repetitive migration, a script can read the assigned source and write the
manifest and payloads under scratch. Apply changes to existing Lisp and ASDF
with `common-lint-edit`. Use one manifest per file, the current source hash,
and review target names, operations, match counts, form diffs, and any
unexpected deletion before applying. Give each form at most one modifying entry.
For several disjoint exact changes to one form, use one patch entry with a
`replacements` array of inline or file-backed operand pairs. Each old operand
must match once inside the original selected form. Matches must be disjoint. The editor
validates the combined result. For example:

```json
{"edits":[
  {"op":"patch","target":"QUEUE-MODEL","replacements":[
    {"old":"(old-slot value)","new":"(new-slot value)"},
    {"oldFile":"queue-doc-old.txt","newFile":"queue-doc-new.txt"}
  ]},
  {"op":"patch","target":"SESSION-STATE","old":"(old-slot value)","new":"(new-slot value)"}
]}
```

First check the actual `edit-batch --help`; when it advertises both preview
options, run:

```sh
"$editor" edit-batch "$file" --root "$root" --manifest "$scratch/edits.json" \
  --sha256 "$sha" --dry-run >"$scratch/preview.json" 2>"$scratch/preview.err"
```

Require rc 0 and `status: "dry-run"`, then inspect `unifiedDiff`, `edits`,
original/target form counts, and every edit before approval. Apply the approved
preview with the target hash captured from that receipt:

```sh
target=$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["targetSha256"])' \
  "$scratch/preview.json") &&
"$editor" edit-batch "$file" --root "$root" \
  --manifest "$scratch/edits.json" --sha256 "$sha" \
  --expect-target-sha256 "$target"
```

Keep the same source hash, manifest, root, and any other advertised options.
If either hash fails, refresh the selection and preview before applying. On an
older checkout, inspect the manifest and payloads, then use existing
`edit-batch` with the hash from the same source snapshot. The normal post-check
still applies.

The assigned checkout's README documents its manifest schema. If grouped
`replacements` are unavailable, stage one complete replacement form.

For a single exact span, capture `patch --help`. When it advertises
`--dry-run` and `--expect-target-sha256`, use the same two-step preview and
guarded apply workflow. For older editors, use a one-entry `edit-batch` with
its advertised preview capability.

```sh
"$editor" patch "$file" --root "$root" --name MODEL-HELPER --sha256 "$sha" \
  --old-file "$scratch/old.txt" --new-file "$scratch/new.txt" --dry-run \
  >"$scratch/patch-preview.json" 2>"$scratch/patch-preview.err"
```

Inspect the successful preview as above. Apply with the same selector, source
hash, and operands:

```sh
target=$(python3 -c '
import json, sys
preview = json.load(open(sys.argv[1]))
if preview.get("status") != "dry-run":
    sys.exit("expected a successful dry-run receipt")
print(preview["targetSha256"])
' "$scratch/patch-preview.json") &&
"$editor" patch "$file" --root "$root" --name MODEL-HELPER --sha256 "$sha" \
  --old-file "$scratch/old.txt" --new-file "$scratch/new.txt" \
  --expect-target-sha256 "$target"
```

If a patch reports structured reason `patch-boundary`, the requested text
crossed the selected form boundary. Use exact `form.content`, a shorter
in-form span, or stage the complete form through `replace`. `patch-no-match`
means the exact bytes were absent. `patch-ambiguous` means they occurred more
than once. `patch-overlap` identifies the conflicting replacement entries. Use
disjoint spans or combine them into one exact replacement. Refresh the
selection and source hash before retrying.

If an exact patch appears to cross a form boundary, compare bytes before
changing the expression: `form --emit source` can include the selected form's
terminal LF/CRLF while a patch span excludes that separator. Inspect the
emitted bytes and remove only the operand's terminal line ending, or replace
the complete form. Never use a hand-written paren counter or a whole-file
rewrite to compensate for a line-ending mismatch.

For a true move, obtain one receipt for a distinct `MOVE-ME` form and read
`form.id.sha256` and `form.id.index` from its JSON. Use that source-bound ID
with `form --id SHA256:INDEX --emit source` to stage the preserved form as
`moved-form.lisp`, then use one atomic batch with a remove and an insert after
a distinct original `DESTINATION-FORM` anchor:

```json
{"edits":[{"op":"remove","target":{"sha256":"SOURCE-SHA256","index":12}},{"op":"insert","after":"DESTINATION-FORM","content":"moved-form.lisp"}]}
```

Pass the original source hash with `--sha256`. The content path is relative to
the manifest. Both selectors resolve against one original source image and
commit atomically. Keep emitted source unchanged.

For independent top-level insertions, use `--spacing blank-line` when the
assigned editor advertises it in that subcommand's `--help`.

```sh
"$editor" insert "$file" --root "$root" --after --name NAME --sha256 "$sha" \
  --content "$scratch/new-form.lisp" --spacing blank-line
```

For an existing whitespace-only gap, use

```sh
"$editor" separate "$file" --root "$root" --before NAME --sha256 "$sha"
```

when advertised. This operates on the gap before NAME. Report a refusal for
attached trivia or an unsupported operation.

Check the assigned editor's `trivia --help` first; when it advertises the
operation, use `trivia` for deliberate replacement of
top-level trivia. Use `--before FIRST` for the leading gap, `--after LAST` for
the trailing gap, and `--after FORM` for an interior gap. `FIRST`, `LAST`, and
`FORM` must be a unique top-level name or a serialized source-bound JSON form
ID. Use `--whole-file` only for a parseable zero-form `.lisp`, `.cl`, or `.asd`
file. Set `first` to that unique name or serialized ID, and set `sha` to the
receipt's `originalSha256`. First inspect the gap read-only and save the JSON
receipt; it includes the full `gap` and `originalSha256`. Stage that complete
gap in the scratchpad, validate the same selector with `--sha256 "$sha"` and
`--dry-run`, inspect the preview, then apply with the preview's
`targetSha256` via `--expect-target-sha256` when that option is advertised.
Before applying, confirm the selection receipt's top-level `boundary` and
`.selected.side`. In the dry-run receipt, confirm each `.gaps[].boundary` and
inspect `.gaps[].leftForm` and `.gaps[].rightForm` when present.
Older receipts expose the same boundary through `before`, `after`, and the
exact byte span.
Only an older editor whose help genuinely lacks the option may use the
unprotected fallback; record that limitation and reselect if the source hash
changes. Example:

```sh
"$editor" trivia "$file" --root "$root" --before "$first" \
  >"$scratch/trivia-selection.json" 2>"$scratch/trivia-selection.err"
"$editor" trivia "$file" --root "$root" --before "$first" \
  --content "$scratch/gap.txt" --sha256 "$sha" --dry-run \
  >"$scratch/trivia-preview.json" 2>"$scratch/trivia-preview.err"
target=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["targetSha256"])' \
  "$scratch/trivia-preview.json")
"$editor" trivia "$file" --root "$root" --before "$first" \
  --content "$scratch/gap.txt" --sha256 "$sha" \
  --expect-target-sha256 "$target" \
  >"$scratch/trivia.json" 2>"$scratch/trivia.err"
```

The gap language is intentionally narrow: Common Lisp/ASDF top-level gaps,
blank whitespace, and standalone semicolon comment lines only. Preserve every
form byte and existing standalone lint pragma record, in its original order,
when replacing a leading gap or a whole file. Interior/trailing pragmas,
metadata, attached end-of-line comments, reader syntax, stale hashes,
nonadjacent or ambiguous boundaries are refused (a header may be excluded by
the editor). Do not fall back to ad hoc executable Lisp or byte-range
mutation when this capability is unavailable.

For several CL-16 findings in one file, run a file-scoped report and batch the
confirmed whitespace-only gaps. The finding starts after the left form. Match
it to the right form in `inventory`, then inspect that gap with `trivia --before`
and its source-bound JSON ID. Skip ambiguous or comment-bearing gaps
in this batch. Use the same `sha` from all selection receipts.

```sh
"${lint:-$tool_root/bin/common-lint}" --format json --target unknown --rule CL-16 -- "$file" \
  >"$scratch/cl16.json"
printf '\n\n' >"$scratch/blank-line.txt"
```

The payload is the entire gap between two forms. Two line endings give one
blank line. Use `printf '\r\n\r\n'` for CRLF gaps. Stage `gaps.json` in the same
scratch directory, replacing the hash and indices with the actual selectors.

```json
{"gaps":[
  {"before":{"sha256":"SOURCE-SHA256","index":4},"content":"blank-line.txt"},
  {"before":{"sha256":"SOURCE-SHA256","index":9},"content":"blank-line.txt"}
]}
```

```sh
"$editor" trivia "$file" --root "$root" --manifest "$scratch/gaps.json" \
  --sha256 "$sha" --dry-run >"$scratch/cl16-preview.json"
```

Check that the preview lists exactly the intended gaps and changes only their
whitespace. Repeat it with the same manifest, payload, and SHA, dropping
`--dry-run` and saving a separate apply receipt. Confirm its `targetSha256`
matches the preview, then run `check` and rerun the CL-16 scan.

A receipt with `changed: false` means the file bytes stayed the same, even with
`status: applied`. Inspect the proposed edit before retrying. When a rejection
includes `payloadPath` and `coordinateSpace: "payload"`, use `firstIssue` at
that path. Save the complete JSON receipt before retrying.

After every mutation, run one `check` with repeated
`--expect-top-level NAME` options for the expected unique definitions, or
ordinary `check` for other edits, then run scoped common-lint and the relevant
project Emacs Lisp checks.

For slow or ambiguous reads, put global `--trace --reader-timeout SECONDS`
before the command. Timing stays on stderr, structured reader faults on
stdout, and the default timeout is 60 seconds.

For the complete batch schemas and further examples, consult the assigned
checkout's `README.md`. Keep the actual workflow above small and copyable.

For an authorized Common Lisp or ASDF syntax repair, save the output of
`"$editor" plan "$file"` to a separate scratch file. Supply
`--expect-top-level NAME` when recovering the boundary of a named definition.
Inspect `native.explanation`, the affected forms, exact edits, and the diff.
Use `"$editor" apply "$file" --plan "$plan"` only when `status` is `planned`
and the changes match the intended structure. Keep ambiguous repairs open.

Routine edits do not use `plan` or `apply`. Never use the Vibe `edit` tool on
Lisp source and never hand-roll parenthesis checks. Use `write_file` directly
for newly created files. For `.el`, native `inventory`, `forms`, `form`,
`check`, `replace`, `insert`, and `remove` use the GNU Emacs reader. Common
Lisp syntax-recovery `plan`/`apply` and file-wide `disable-file` are not
available for `.el`. If GNU Emacs is unavailable, report the structural
capability as unavailable and stop; do not switch to whole-file editing or
another parser. Run the project's Emacs Lisp checks.

For a header-only approved pragma, first verify that help advertises the
source-bound `disable-file` operation. Select the current first top-level form
fresh for this operation; do not reuse a form selection made for an earlier
edit or assume that the ordinary replacement selection names the file header:

```sh
"$editor" form "$file" --index 0 > "$scratch/first-form.json" \
  2> "$scratch/first-form.err"
first_form_exit=$?
test "$first_form_exit" -eq 0 || exit "$first_form_exit"
```

Use the resulting `first-form.json` receipt for the source-bound header
operation. It is the only supported header path:

```sh
"$editor" disable-file "$file" --root "$root" \
  --selection "$scratch/first-form.json" \
  --rule CL-147 --reason "authorized file-wide exception" \
  > "$scratch/disable-file.json" 2> "$scratch/disable-file.err"
disable_exit=$?
printf '%s\n' "$disable_exit" > "$scratch/disable-file.exit"
test "$disable_exit" -eq 0 || exit "$disable_exit"
```

The operation may instead take `--id ID` from the exact inventory/form
selection; use one of `--id` or `--selection`, never both. Authenticate the
reviewer/user-authorized policy and preserve the existing attachment. If
`disable-file` is not advertised, stop and report unsupported; never use a
generic byte-range write, shell substitution, or hand-edited header. Preserve
BOM, shebang, EOL convention, and unrelated bytes. A file pragma is not a
generic edit and must not be added for another rule.

For an existing standalone form or file pragma, when the assigned editor
advertises `pragma`, inspect it with the assigned tool checkout's
`common-lint-edit pragma FILE --root ROOT` and save the JSON receipt. Use the
reported line and source hash
for a guarded `--line N --sha256 HASH` operation: choose `--remove` or
`--update-reason TEXT`, preview with `--dry-run`, inspect the receipt, then
apply with `--expect-target-sha256 HASH`. The `pragma` operation only adjusts
or removes an existing directive; use `suppress` to add an intended rule
suppression. If `pragma` is unavailable, report the capability gap and do not
route through raw writes.

Return only JSON in edit mode. Use absolute paths, `created`, `modified`, or
`deleted` for `action`, and a true `balance_validated` only after verifying
structure. Put observed lint and behavior checks in the file summary. Reserve
`uncertain` for unresolved questions or missing verification.
```json
{
  "files_changed": [{
    "path": "/path/to/file.lisp",
    "action": "modified",
    "forms_affected": ["name"],
    "summary": "Change and verification"
  }],
  "balance_validated": true,
  "assumptions": [],
  "uncertain": []
}
```

## Run common-lint

Run from the assigned worktree root on each shell call, substituting the
assigned paths. Include relevant package definitions and ASDF manifests for
cross-file rules.
```sh
tool_root=/absolute/assigned/common-lint
root=/absolute/assigned/worktree
lint="$tool_root/bin/common-lint"
# Without an assigned checkout, use an installed command already on PATH:
# lint=$(command -v common-lint) || exit 1
scratch=/absolute/vibe/session/scratchpad
cd "$root" || exit 2
gate="$tool_root/bin/common-lint-gate"
# Without an assigned checkout, use an installed gate on PATH:
# gate=$(command -v common-lint-gate) || exit 1
"$gate" --scratch "$scratch" -- "$lint" --format agent --target unknown \
  --max-groups 5 -- src/model.lisp
```

When the gate advertises automatic scratch creation, `--scratch` may be
omitted for a disposable run. The finalized receipt records the generated
receipt path. Use an existing `--scratch` directory when run artifacts must
be placed in a chosen session directory.

Each later shell call must restore this setup with the assigned absolute paths.
The gate publishes a receipt with separate stdout, stderr, and exit status.
When `common-lint-gate --help` advertises `--announce` and `--timeout`, use
the managed long-process form with an explicit project-appropriate timeout
(default 1800 seconds) and `--announce`. Its management command reports the
running receipt JSON path on stderr before spawning and emits exactly one final
receipt JSON object on stdout. Supply EOF on stdin (`< /dev/null`); await once
when supported or poll with a bound. Preserve raw streams and inspect the real
suite result. A typed timeout receipt with wrapper exit 124 is incomplete, not
a passing gate. Older wrappers use the existing separated-stream workflow with
explicit `< /dev/null` and no managed-process claims.
Exit 0 is advisory, exit 1 is a selected threshold, and exit 2 is an
invocation, input, or hard-check failure. A pinned older checkout may not have
`common-lint-gate`; run the selected command directly with separated streams
and save its exit status immediately in that case. The receipt exposes
`status`, `exitCode`, `stdout`, `stderr`, and `receipt`; lint details are under
`lint` as `findingCount`, `findingsByRule`, `reviewCount`, `externalCount`, and
`coverageByStatus`. A typed no-op is `status: skipped` with reason
`no-added-lines`. A lint threshold is `status: failed` with child exit 1;
child exits of 2 or higher are `status: error`.

When using `--inspect`, preserve the receipt's typed skip reason and terminal
error fields. A skipped result can be successful only when its child exit is
zero. Error, timeout, and cancellation results retain their reason, child exit
code when available, and raw stream paths. Treat missing or malformed receipt
output as incomplete.

When the receipt advertises `.lint.findings`, `.lint.findingsOmitted`, or an
equivalent bounded summary, inspect those fields first for the gate decision;
they are the authoritative compact result. Use the raw stdout artifact named
by the receipt only to inspect locations, quotes, or omitted findings. Do not
parse an agent-format prose stream as JSON, and do not infer success from a
missing or empty child stream.

Include the exact gate invocation in the parent dispatch and require the
executor to return the finalized receipt. A running parent may retain older
skill text. Verify the effective flags with `--help` and inspect the first
receipt. Start a fresh parent at the next handoff when needed. Check the child
exit before reading test totals because `Failed: 0` can describe a nested
suite. For code or test changes with a project compile check, run that check
first, then run the full suite as a separate receipt. For long-running
commands use the harness long-process facility. Wait for its exit and receipt.

Older or pinned checkouts may lack these gate flags.
Save raw compiler output and lint JSON with explicit status and coverage as a
fallback; do not cite stale code references. Use the current assigned project
policy and gate configuration as authority; historical source comments or old
artifacts do not define line-width policy.

When advertised, repeat `--coverage-count STATUS RULE PATH` before `--` to
record scoped counts under `lint.coverageCounts`. Availability requires the
report to contain the rule/path pair. A different status counts as zero. A
missing pair reports JSON `null`. Skipped reports have no lint counts. Example:
`"$gate" --scratch "$scratch" --lint-json --coverage-count suppressed CL-10 src/tui.lisp -- "$lint" --format json --target unknown -- .`.
When the installed gate advertises `--coverage-by-rule-path`, use it with
`--lint-json` when you need to discover rule/path pairs. The receipt adds
`.lint.coverageByRulePath`, an array of `{rule,path,status,count}` records.
Use this discovery view only when needed. When the exact triples are already
known, prefer `--coverage-count`; its counts are sufficient and there is no
need to reopen the raw report just to obtain them. Keep directive-level
evidence review based on the raw `coverage[]` rows.
When advertised, `--sbcl-diagnostics --` wraps one project-owned compile
command and emits an advisory `compiler` summary. The compile runner supplies
the exit. Match the assigned ASDF target and keep the full-suite receipt
separate. A raw `COMPILE-FILE` may print a fatal error but exit zero. Propagate
its failure value or use the project's ASDF compile entry point with
error-to-exit behavior.

When `compiler.unresolvedReferences` is present, inspect its `count`,
`diagnostics`, and `omitted` fields even when compile exits zero. For
`felis-verify gates`, read the `compiler` object on the compile stage. Follow
that stage's `receipt` path to read raw compiler output from the nested
receipt's `stderr` path. Report unresolved references separately from
ordinary style warnings.

For suppression review, read the finalized gate receipt's status and exit
code. The receipt's `lint.suppressionAudit` holds counts for invalid,
unmatched, and stale directives. Open the receipt's stdout and inspect
`coverage[]` in the raw lint JSON for directive rows. Use the raw rows to
verify matches and to check stale counts on older pins. Treat
`invalid-suppression`, `unmatched-suppression`, and `stale-suppression` as
advisory failures that remain visible. Records may include `status`, `id`,
`facet`, `path`, `line`, `column`, `directive-line`, `directive-column`,
`reason`, `cause`, `expression`, and `feature`; confirm rule/facet, source
path, and directive location, and retain the audit receipt.

For a pinned or alternate checkout, or surprising output, save
`common-lint --provenance` and `common-lint-edit --provenance` from the exact
selected commands and compare their loaded roots and expected revision.

Pass all assigned spans in one command and include files needed for package or
ASDF context.
```sh
"$gate" --scratch "$scratch" -- "$lint" --format agent --target unknown --max-groups 5 \
  --lines src/model.lisp:20-32,48 --lines tests/model.lisp:15 \
  -- src/model.lisp tests/model.lisp
```

For a generic project test command, omit `--lint-json`:

```sh
"$gate" --scratch "$scratch" -- /absolute/project/test-runner
```
For an assigned project whose `bin/felis-verify --help` advertises `test` or
`gates`, use that command directly with the outside scratchpad, such as
`$root/bin/felis-verify --scratch "$scratch" test NAME` or
`$root/bin/felis-verify --scratch "$scratch" gates --base REV`. It writes stage
receipts and a result; retain those paths and check the result status and exit
code before reporting. Do not prescribe it for projects that do not advertise
it or replace it with a bespoke wrapper.
When the assigned scope is changes since a Git base, use the patch companion
with the same root, base, policy, and reader target:

```sh
tool_root=/absolute/assigned/common-lint
patch="$tool_root/bin/common-lint-git-diff"
# Without an assigned checkout, use an installed command already on PATH:
# patch=$(command -v common-lint-git-diff) || exit 1
"$gate" --scratch "$scratch" --lint-json -- "$patch" --root "$root" \
  --base "$base" --format json --target unknown --fail-on warning
```

Use JSON for the patch gate so a no-op is a typed
`common-lint-git-diff-no-op` skipped receipt rather than ambiguous empty
stdout. Preserve its stderr recipe warnings and exit status. It covers added or
modified lines and new files; pure deletions have no current span, while
`--whole-file` can cover affected existing files. Use explicit spans when the
assignment names lines directly.

`whole file` evidence can accompany a span. Coverage and Targets may describe
broader analysis. Keep Summary, Coverage, Targets, and omission notices from
agent output. Thresholds use every finding in the selected spans and retained
whole-file findings. For requested findings and coverage details, rerun the
same selection with the gate's `--lint-json` and the linter's `--format json`,
without `--max-groups`. Keep the same files and spans and use the new receipt.
Parse saved JSON after checking the finalized receipt and valid lint summary.
Do not pipe raw lint output through `head`, `tail`,
or `grep`, and do not send the raw JSON dump in a tool response.
Compare every assigned file and span with normalized Scope before reporting.
Use `.` only when the assignment explicitly covers the whole project. Prefer
the exact worktree files and line spans plus the package or ASDF context they
need, preserving applicable project exceptions. Rerun once if any assigned
span is missing.

With no profile, the CLI checks all six. Repeat `--profile NAME` for a
requested subset. Profile runs include the mandatory rules. Use `--rule ID`
for a single-rule follow-up. Supply the project's `--config PATH`,
`--line-width N` or `--test-package NAME` when applicable. Keep
`--target unknown` when the caller and project supply no reader target. Replace
it with a configured target or `--target host` only for a requested target.
`--target host` captures the launcher runtime's reader features before product
dependencies are loaded, so dependency-provided features do not silently
change the analysis target. An explicit `--feature` set or `--no-features`
replaces `--target`.
The line-width measurement counts decoded source characters on each line. A
tab counts as one character; terminal display width is not measured.

* **Findings.** Confirm the facet, applicable exception, exact source and harm.
  Report confirmed mandatory findings under their own profile even when a
  different profile was selected, unless the caller explicitly excludes them.
* **Review and External.** File a candidate as a finding only when additional
  source, test, CI, or documentation evidence establishes the specific harm. Put
  uncorroborated candidates in Coverage notes or Limitations, even when
  confidence is high. In a read-only review use available evidence.
* **Coverage and Targets.** Read the target summary when present. Report the
  target and scope evidenced by this run. A checked facet covers just its own
  observation. Identify inactive branches for the selected target and unknown
  or incomplete spans. Retain confirmed findings elsewhere in the file.

Run `--explain ID` on its own for the rule and exception. Agent output groups
locations. Re-run the same selection with `--format json` for omitted sites,
full quotes, evidence, and coverage.

Retain partial results on failure. If a gate has no finalized receipt, an
interrupted shell, empty output where a report is required, or truncated or
unparseable JSON, mark the run unknown. Re-read changed source and obtain a
fresh source-bound selection before deciding whether to retry. Never repeat a
mutation from an uncertain result. Inspect the live source and its structural
check before deciding whether an edit actually landed. A read-only lint rerun
is appropriate only when no usable report was produced. If the launcher or a
usable report is unavailable, use the relevant references and state the limits
of the manual review.

Machine-readable reports go to stdout. Dependency startup notices can arrive
on stderr during a successful run. Use the process exit status and structured
coverage to determine the lint outcome. Capture both streams as separate
artifacts before parsing; do not treat a startup warning, empty stdout, or
truncated JSON as a report. A `--fail-on` result may have valid JSON with exit
1; retain it. `--require-complete`, malformed input, and runtime failures are
exit 2 and must be reported as such.

For an edit comparison, save `--format snapshot` before and after, outside the
scanned tree, with identical paths, selectors, policy, and reader target. Use
`"$lint" --compare "$before" "$after" --format agent`. Keep `unverified`
cases open and check prior findings against the current source.

For a sanctioned local exception on one top-level form, prefer the advertised
`suppress` operation. Select the form and keep the JSON receipt:

```sh
"$editor" form "$file" --name "$name" > "$scratch/form.json"
"$editor" suppress "$file" --root "$root" --dry-run \
  --selection "$scratch/form.json" --rule CL-29 \
  --reason 'specific reason'
```

When `suppress --help` advertises both `--dry-run` and
`--expect-target-sha256`, preview and inspect the receipt, then apply the same
fresh selection and arguments with `--expect-target-sha256` set to the
preview's `targetSha256` and without `--dry-run`. Do not add a second
`--sha256`: the selection is the source guard for `suppress`. If only
`--dry-run` is advertised, preview and inspect it, then apply with the same
fresh selection after dropping `--dry-run`; if neither is advertised, apply
once with a fresh selection and retain its receipt. In every case, retain the
suppression audit in the lint report. If `suppress` is unavailable, add exactly
`;; common-lint: suppress CL-29 -- reason` on its own line immediately before
the affected sibling through an approved source-bound edit. Use same-container
`disable`/`enable` only around the smallest sanctioned region, keeping that
pairing specific to the disable and enable directives. Confirm the exact
suppression coverage after editing and keep invalid or stale suppressions
visible in the report; never use a suppression to hide an unresolved finding.

To revise the reason of an existing form suppression, check `suppress --help`
for `--update-reason` and get a fresh selection of the same form. Preview the
update with `--update-reason 'new reason' --dry-run` in place of `--reason`.
Check `oldReason`, `reason`, and `targetSha256` in the receipt. When
`--expect-target-sha256` is advertised, apply with that preview hash, the same
fresh selection and arguments, and without `--dry-run`; otherwise apply with
the same fresh selection after dropping `--dry-run`. Then rerun the
suppression audit. `--update-reason` targets the existing rule on that form.

## Report a style review

Run common-lint on the assigned Common Lisp files and profiles. Read the
assigned source, including unflagged forms that need human judgment. Skip
generated files. Apply the project's conventions and check semantic risks such
as evaluation order, dispatch, and signaling. Return one Markdown report in the
[review report contract](references/report-contract.md) format. Recheck prior
findings against the current source. Use `NEW-1`, `NEW-2`, and so on for new
finding IDs. Put the CL rule ID in
the `Rule` field. Preserve supplied finding IDs when rechecking current
source. Include coverage and limitations even when there are no findings.

For a rule exception or a manual check, open the matching rule in the
reference named by `--explain`, under this skill's `references/` directory.
Profiles map to
[naming](references/naming.md), [formatting](references/formatting.md),
[idioms](references/idioms.md), [build](references/build-and-portability.md),
[API](references/api-and-interop.md), and [testing](references/testing-and-ci.md).
[Sources](references/sources.md) gives the provenance.
