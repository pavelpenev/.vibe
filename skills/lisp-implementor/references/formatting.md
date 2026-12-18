# Common Lisp Formatting, Comments, and Docstrings

## CL-14 — Two-Space Indentation Base
**Signal:** Indentation uses tab characters or advances by a width other than two spaces as the default nesting increment.
**Problem:** Inconsistent horizontal structure makes Lisp forms harder to scan and edits render differently across tools.
**Exception:** Semantic indentation (CL-18) overrides the two-space default for standard forms where editor convention dictates wider alignment — `let` binding pairs aligned under the first binding, `cond` clauses on their own lines, etc. The two-space rule is the baseline; SLIME/SLY semantic indentation is authoritative for standard forms.
**Example:**
```lisp
;; Two-space baseline for ordinary calls:
(foo bar
  (baz qux))
;; Semantic override for let — bindings at four, body at two:
(let ((total 0))
  (incf total))
```

## CL-15 — Tight Parentheses and Stacked Closures
**Signal:** Forms contain padding next to parentheses, or a closing parenthesis occupies a line by itself.
**Problem:** Spaced parentheses obscure form boundaries, while isolated closers make nesting needlessly difficult to follow.
**Exception:** None.
**Example:**
```lisp
;; Avoid: ( foo bar )
;; Good:  (foo bar)
;; Stacked closers — don't put them on their own line:
;; Avoid:
;; (+ 1
;;    (* 2 3)
;;    )
;; Good:
(+ 1 (* 2 3))
```

## CL-16 — Top-Level Form Separation
**Signal:** Top-level definitions have no separator, multiple blank separators, or arbitrary blank lines inside short forms.
**Problem:** A uniform single blank line distinguishes independent definitions without fragmenting the file.
**Exception:** Closely coupled forms constituting one unit, such as a `defvar` and its `defpackage` export, may be adjacent.
**Example:**
```lisp
(defun start () :started)

(defun stop () :stopped)
```

## CL-17 — Configured-Width Lines
**Signal:** Lines exceed the configured project/path width; the default is 119 columns unless an explicit project or path policy, or `--line-width`, overrides it.
**Problem:** Long lines impair side-by-side reading and produce unwieldy diffs.
**Exception:** Follow an explicit project or path policy, or the `--line-width` value, where one is supplied.
**Example:**
```lisp
(process-request request
                 :timeout timeout
                 :retry-count retry-count)
```

## CL-18 — Semantic Standard-Form Indentation
**Signal:** Standard forms depart from SLIME/SLY-style semantic indentation or place unrelated clauses on crowded lines.
**Problem:** Conventional layout exposes a form’s roles—bindings, clauses, bodies, and branches—at a glance.
**Exception:** A custom macro may legitimately supply a `common-lisp-indent-function` indentation property.
**Example:**
```lisp
(let ((item (first items)))
  (if item
      (handle item)
      (report-empty)))
```

Align `let`/`let*` binding pairs under the first binding pair, then indent the body two spaces from the opening parenthesis of the `let` form.
Put each `cond`, `case`, or `typecase` clause on its own line and indent its body beneath the clause.
Keep a short definition lambda list on its opening line; otherwise continue it cleanly and indent the body two spaces.
Place one `defclass` slot per line with slot options aligned; align major `loop` clauses beneath `loop` and indent nested clauses further.

## CL-19 — Purposeful Internal Blank Lines
**Signal:** A definition contains scattered empty lines, or short definitions use internal vertical spacing without a structural reason.
**Problem:** Random whitespace hides the real phases of a routine and weakens visual grouping.
**Exception:** Forms shorter than roughly 15 lines should normally have no internal blank lines.
**Example:**
```lisp
(defun run-job (job)
  (let ((state (prepare job)))

    (execute state)

    (cleanup state)))
```

## CL-20 — Semicolon Scope Hierarchy
**Signal:** The number of leading semicolons does not correspond to the scope of the comment.
**Problem:** Readers cannot readily tell whether prose describes the file, a section, a local block, or one expression.
**Exception:** None; use the hierarchy consistently.
**Example:**
```lisp
;;;; File overview
;;; Request processing
  ;; Preserve order for protocol compatibility.
  (send request) ; May block on the peer.
```

Use `;;;;` at column zero for file headers or major divisions, and `;;;` at column zero for top-level sections.
Use `;;` within forms at the code’s indentation; reserve `;` for an end-of-line note separated from code by one space.

## CL-21 — Docstrings for Public Definitions
**Signal:** Exported functions, macros, generic functions, types, classes, packages, or externally meaningful slots lack documentation strings. Every hand-written `defclass` gets a class-level `(:documentation ...)`, exported or not, subject to governing principle 2.
**Problem:** Public callers need an interface contract available through standard Lisp introspection; a class without a docstring has no stated role or instance protocol.
**Exception:** Internal helpers may instead use a nearby `;;` explanation when that is more useful. The class docstring should also record the rationale for representation decisions a reader will question — notably a closed `kind`/enum slot chosen over subclasses (CL-215).
**Example:**
```lisp
(defun open-session (endpoint)
  "Open a session to ENDPOINT and return it."
  (make-session endpoint))
```

A public docstring should state purpose, argument meanings, return value, side effects, and conditions signaled when applicable.

## CL-22 — Structured Docstrings
**Signal:** A docstring starts with detail rather than a summary, omits important contract facts, or becomes a verbose implementation narrative.
**Problem:** Predictable structure lets users find interface behavior quickly in documentation tools.
**Exception:** Very small, self-evident public accessors may need only a concise summary.
**Example:**
```lisp
(defun parse-header (stream)
  "Read and parse an HTTP header from STREAM.
Returns a plist of header fields. Signals PARSE-ERROR
if the header is malformed."
  ...)
```

Start with one concise sentence; then add paragraphs for arguments (with parameter names capitalized), returns, side effects, and conditions.

## CL-23 — Explain Reasons, Not Mechanics
**Signal:** A comment merely translates the immediately following expression into English.
**Problem:** Such narration drifts out of date and adds no information beyond the code itself.
**Exception:** A terse mechanical note is acceptable when the code cannot make an external protocol or workaround apparent.
**Example:**
```lisp
;; Bad: Add 1 to x.
;; Good: Offset by 1 because protocol indices are 1-based.
(incf x)
```

Prefer comments that record a non-obvious decision, constraint, trade-off, or subtle failure mode.

## CL-24 — No Commented-Out Code
**Signal:** Disabled executable forms remain in ordinary comments under version control.
**Problem:** Dead snippets confuse maintenance and duplicate information already retained by history.
**Exception:** Code may be briefly commented during active debugging, but it must not be committed that way. Reader-suppressed comparisons (`#+(or)` or `#-(and)`) are subject to the same no-commit rule; use conditional compilation features for supported build variants, not for retaining obsolete code.
**Example:**
```lisp
#+(or)
(expensive-experiment input)   ; committed — violates this rule
```

Remove obsolete code; for a supported build variant use a real feature, e.g. `#+:sbcl (sb-ext:save-lisp-and-die ...)`. `#+(or)`/`#-(and)` always suppress their form and are not a way to retain code.

## CL-208 — One Symbol per Line in Package Clauses
**Signal:** A `defpackage` (or `uiop:define-package`) clause packs several symbols on one line — for `:export` that is any line with 2+ designators; for `:import-from` any line with 2+ designators *after* the source package — or carries an end-of-line `;;` label, or lists alist/plist items several to a line.
**Problem:** One symbol per line keeps diffs minimal, makes grep for a symbol name reliable, and leaves no ambiguity about trailing comments.
**Exception:** None for `:export`/`:import-from`; a short `(:use #:cl)` clause stays on one line.
**Example:**
```lisp
;; Avoid: (:export #:start #:stop #:reset) ; public API
;; Good:
(defpackage #:myapp.api
  (:use #:cl)
  (:export
   #:start
   #:stop
   #:reset))
```

## CL-209 — No Section Banners
**Signal:** Comments of the form `;;; ---- Title ----` or similar decorative banner lines.
**Problem:** Banners are pure navigation noise: they duplicate the semicolon hierarchy (CL-20) and the symbol names, and they rot as code moves.
**Exception:** None.
**Example:**
```lisp
;; Avoid: ;;; ---- Request processing ----
;; Good:  ;;; Request processing
```

## CL-210 — Comment Necessity Test
**Signal:** A comment restates what the adjacent code obviously does, is a bare label naming the next single form, duplicates a docstring or comment directly above it, or records process/history (ticket IDs, stage codes, "review fix #N").
**Scope note:** CL-23 is the narrower rule (keep non-obvious *reasons*, drop mechanical narration); this rule adds the deletion categories — bare labels, duplicates, process residue — and the necessity test for any comment.
**Problem:** Low-value comments raise maintenance cost and bury the comments that carry real information. Code is not a literate program: a comment earns its place only by clarifying something not obvious from reading the code — a non-obvious decision, constraint, trade-off, or failure mode (CL-23).
**Exception:** A terse mechanical note is acceptable when an external protocol or workaround cannot be made apparent from the code; a short `;;;` label grouping several related forms under one section is fine (CL-20) — decorative banners are not (CL-209).
**Example:**
```lisp
;; Avoid: ;; scroll keys drive the viewport
;; Avoid: ;; step 1: enter the critical section
;; Good:   ;; Ordering is load-bearing: the consumer must see the
;;         ;; entry before the worker can remove it.
```

## CL-211 — Docstrings Describe Behavior and Usage, Never Process
**Signal:** A docstring (or repo doc) narrates implementation mechanics, or contains process residue: review ledgers, work logs, commit narratives, ticket/decision/plan IDs, review-fix tags, scratch-file citations, or line-pinned `file.lisp:N` references. Also flag docstrings that are inaccurate — omitting a secondary return value, or contradicting an adjacent comment — and docstrings over 500 characters (300 preferred).
**Problem:** Docstrings are the interface contract, available through standard introspection; process notes belong in the issue tracker, and mechanism narration drifts out of date. Inaccurate docstrings actively mislead maintainers.
**Exception:** File headers may be 2–6 lines; very small self-evident accessors may keep a one-sentence docstring.
**Example:**
```lisp
;; Avoid: "Parses the header. Added in W1; see review fix #3 of FEL-12."
;; Good:  "Read and parse an HTTP header from STREAM.
;;          Returns a plist of header fields and, as a second value, the
;;          position after the header. Signals PARSE-ERROR if malformed."
```

## CL-212 — Verifiable, Stable Documentation Anchors
**Signal:** Documentation cites artifacts not present in the repository, pins drifting source line numbers (`file.lisp:123`), or states a convention the repository does not actually enforce (e.g. a universal line-width limit).
**Problem:** Readers cannot verify what they cannot resolve, line pins go stale on every edit, and false convention claims mislead contributors.
**Exception:** A citation to an explicitly external, named source is acceptable; historical revision references may be kept when the history itself is the evidence.
**Example:**
```lisp
;; Avoid: ;; see src/wire.lisp:232 for the encoding rule
;; Good:  ;; wire encoding follows ENCODE-WIRE-MESSAGE in wire.lisp
```
