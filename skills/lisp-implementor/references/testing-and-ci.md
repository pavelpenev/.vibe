# Testing, Benchmarks, CI, and Layout Rules

### CL-141 — Standard project layout
**Requirement:** The repository has a README, LICENSE, ASDF system, `src/`, and `tests/`.
**Problem:** Missing or improvised structure makes a Common Lisp project harder to discover and build.
**Exception:** A published generated artifact may intentionally use a different layout.
**Example:**
```text
README.md  LICENSE  myapp.asd  src/  tests/
```

### CL-142 — Source and test separation
**Requirement:** Library implementation and tests live in distinct directories or systems.
**Problem:** Tests shipped in `src/` can become accidental runtime dependencies.
**Exception:** A tiny executable may deliberately keep its test harness beside its entrypoint.
**Example:**
```text
src/reader.lisp   tests/reader.lisp   myapp-test.asd
```

### CL-143 — Predictable test-system names
**Requirement:** The test system follows a recognizable name and loads through the normal ASDF path.
**Problem:** An opaque or inseparable test system frustrates automation and independent diagnosis.
**Exception:** Retain an established public name when changing it would break documented users.
**Example:**
```lisp
(asdf:defsystem "myapp-test"
  :depends-on ("myapp" "fiveam"))
```

### CL-144 — Generated output stays out of source
**Requirement:** Documentation output, FASLs, images, and build products are absent from source trees.
**Problem:** Committed generated files obscure review and create stale or platform-specific artifacts.
**Exception:** Include generated material only when publication of that material is an explicit project goal.
**Example:**
```text
src/reader.lisp   ; not src/reader.fasl or src/api.html
```

### CL-145 — Logical definition order
**Requirement:** A file moves from package and declarations toward methods, implementation, and public entrypoints.
**Problem:** Scattered related definitions increase the effort needed to understand dependencies.
**Exception:** Keep protocol declarations near the API when that ordering improves discoverability.
**Example:**
```lisp
(defpackage ...) (define-condition ...) (defgeneric ...) (defun read-input ...)
```

### CL-146 — Descriptive test names
**Requirement:** Every test has a stable name that states the behavior under examination.
**Problem:** Anonymous or numeric labels make failures difficult to identify without opening the body.
**Exception:** Framework-generated names are acceptable when the surrounding suite supplies the missing context.
**Example:**
```lisp
(test parses-empty-input (is (null (parse ""))))
```

### CL-147 — Organized test suites
**Requirement:** Tests are grouped by feature, subsystem, or domain, with nested suites where useful.
**Problem:** One large flat assertion file hides coverage boundaries and becomes difficult to navigate.
**Exception:** A genuinely small project need not manufacture hierarchy; flag disorder, not file size alone.
**Example:**
```lisp
(def-suite parser) (in-suite parser) (test rejects-invalid-token ...)
```

### CL-148 — Failure diagnostics
**Requirement:** Failed checks expose expected and actual values plus relevant input context.
**Problem:** A bare assertion forces every failure investigation to reproduce the test manually.
**Exception:** A framework assertion is sufficient when it already prints complete diagnostics.
**Example:**
```lisp
(is (= expected actual) "input=~S expected=~S actual=~S" input expected actual)
```

### CL-149 — Quiet CI execution
**Requirement:** The test command supports batch or quiet operation and emits output only when useful.
**Problem:** Unconditional progress and debug printing obscures failures in automated logs.
**Exception:** Output is appropriate when console output itself is the behavior under test.
**Example:**
```lisp
(asdf:test-system :myapp-test) ; no unconditional FORMAT progress stream
```

### CL-150 — Pure and side-effecting tests separated
**Requirement:** Tests that alter globals, files, processes, or threads are isolated from pure checks.
**Problem:** Shared mutable environment makes unrelated tests order-sensitive and harder to repeat.
**Exception:** Deliberate integration suites may share setup when teardown is explicit and reliable.
**Example:**
```text
tests/unit/   tests/integration/   ; global-state and thread tests stay isolated
```

### CL-151 — Individually runnable tests
**Requirement:** A single test can run without relying on an earlier test's definitions or mutations.
**Problem:** Sequence-dependent tests produce misleading failures and prevent focused debugging.
**Exception:** Shared immutable fixture construction is fine when the framework manages it per test.
**Example:**
```lisp
(test lookup-missing-key (with-fixture (fresh-table) (is (null (lookup :x)))))
```

### CL-152 — Benchmarks separate from tests
**Requirement:** Performance experiments reside under `benchmarks/` or in a dedicated ASDF system.
**Problem:** Timing code mixed with correctness assertions makes both suites slower and less predictable.
**Exception:** A test may enforce a functional complexity property without measuring wall-clock time.
**Example:**
```text
benchmarks/parser.lisp   tests/parser.lisp
```

### CL-153 — Benchmark context is recorded
**Requirement:** Results identify implementation, optimization settings, hardware, inputs, warm-up, and repetitions.
**Problem:** A naked timing number cannot be compared or reproduced responsibly.
**Exception:** Exploratory local measurements may omit metadata, but committed results should not.
**Example:**
```lisp
(format t "SBCL ~A, speed=3, input=~D, runs=~D~%" *version* 10000 30)
```

### CL-154 — Tolerant performance regression checks
**Requirement:** Performance gates use a justified range rather than one exact elapsed-time cutoff.
**Problem:** Scheduler and machine variation can make hard timing thresholds fail healthy builds.
**Exception:** A controlled benchmark environment may use strict limits when its stability is documented.
**Example:**
```lisp
(assert (< measured (* baseline 1.20))) ; allow 20 percent variance
```

### CL-155 — Multiple implementation coverage
**Requirement:** A portable library runs CI on SBCL and at least one additional implementation.
**Problem:** Single-implementation CI can hide portability defects until users encounter them.
**Exception:** Document an intentional implementation restriction and test the supported target explicitly.
**Example:**
```yaml
matrix:
  lisp: [sbcl, ccl]
```

### CL-156 — Unexpected warnings fail CI
**Requirement:** Compilation keeps warnings visible and treats unanticipated warnings as failures.
**Problem:** Global warning suppression lets interface mistakes and portability issues accumulate unnoticed.
**Exception:** A narrowly documented, known warning may be locally excluded with an explanation.
**Example:**
```lisp
(handler-bind ((warning #'error)) (asdf:load-system :myapp))
```

### CL-157 — Reproducible dependency selection
**Requirement:** CI uses a lockfile, pinned Qlot/CLPM environment, or named distribution snapshot.
**Problem:** Floating dependency resolution means the same commit may build differently over time.
**Exception:** A deliberately rolling development job may float versions, but release checks should be pinned.
**Example:**
```text
qlfile.lock   ; dependency versions are resolved from the committed lock
```

### CL-158 — ASDF test-op is the CI entrypoint
**Requirement:** Local and CI verification invoke the project's ASDF test operation. A failing assertion or unhandled test condition must cause the verification command to exit unsuccessfully.
**Problem:** Ad-hoc scripts can skip systems, setup, or tests that the declared project interface includes; ASDF defines no return-status contract for `test-op`; the test system's `:perform` must signal or otherwise fail the build on test failure — checking a return value can mask failures.
**Exception:** Additional lint or matrix jobs may supplement, but should not replace, the test operation.
**Example:**
```lisp
(asdf:test-system :myapp-test)
```

### CL-171 — Positive-polarity assertions
**Signal:** A test asserts presence with a double negative such as `(false (null x))`.
**Problem:** Double negation makes the intended fact harder to read.
**Exception:** None for pure presence checks.
**Example:**
```lisp
;; Avoid: (false (null (app-pending-approval app)))
;; Good:  (true (app-pending-approval app))
```

### CL-172 — Table-driven tests for consecutive literal mappings
**Signal:** Several consecutive tests each assert one literal input→output pair with the same shape.
**Problem:** Per-case tests repeat the harness and scatter the mapping; a reader cannot see the whole table.
**Exception:** Cases needing distinct setups or diagnostics may stay individual.
**Example:**
```lisp
;; Avoid: five separate (is (equal "a" (convert 1))) style tests
;; Good:  (dolist (case '((1 . "a") (2 . "b") (3 . "c")))
;;         (is (equal (cdr case) (convert (car case)))))
```

### CL-173 — One shared dynamic test environment for repeated bindings
**Signal:** The same group of special-variable bindings is repeated verbatim in many tests.
**Problem:** Every test carries fixture plumbing, and the group's meaning is hidden.
**Exception:** A test that deliberately varies one binding of the group.
**Example:**
```lisp
;; Avoid: (let ((*tools* ...) (*safe-tools* ...)) ...) in 8 tests
;; Good:  (defmacro with-fixture ((&optional tools) &body body) ...)
```

### CL-174 — One cleanup owner per scoped resource
**Signal:** A test nests two cleanup helpers that both close the same resource.
**Problem:** Maintainers must trace two owners to learn which layer closes; ordering bugs hide here.
**Exception:** Intentional closes inside assertion bodies.
**Example:**
```lisp
;; Avoid: (with-open-file (s ...) (with-guaranteed-close (s ...))) ;; both close s
;; Good:  one owner closes; the other only joins/tears down what it opened
```

### CL-175 — Call barrier helpers directly
**Signal:** A helper whose failure already signals (a wait/timeout barrier) is wrapped in an assertion such as `(true (wait-until ...))`.
**Problem:** The wrapper adds no diagnostic and suggests the helper is a boolean predicate.
**Exception:** Tests whose purpose is to verify the helper's return contract; setup barriers that must unwind before interrupting a worker.
**Example:**
```lisp
;; Avoid: (true (wait-until (ready-p)))
;; Good:  (wait-until (ready-p))
```

### CL-176 — Visible separators in constructed string fixtures
**Signal:** A string fixture embeds physical newlines inside a string literal where the newline is data (e.g. NDJSON records).
**Problem:** A reader cannot tell whether the newline is data or formatting; line-oriented protocols are especially risky.
**Exception:** Ordinary multiline prose and docstrings whose newlines are presentation only.
**Example:**
```lisp
;; Avoid: a string literal with a raw physical newline inside (CL strings cannot contain one unescaped)
;; Good:  (concatenate 'string line1 (string #\Newline) line2)
```

### CL-193 — Name a repeated fixture timeout policy
**Signal:** Many tests pass the same timeout literal to enforce one suite-wide budget.
**Problem:** Changing the budget requires editing every call, and a missed call silently keeps the old deadline.
**Exception:** A call deliberately uses a different budget (e.g. a longer teardown timeout).
**Example:**
```lisp
;; Avoid: :timeout 15.0 repeated at 112 call sites
;; Good:  :timeout +session-test-wait-seconds+
```

### CL-194 — Assert a condition hierarchy from one execution
**Signal:** Two adjacent assertions invoke the identical failing expression twice — once to check a subtype, once its parent type.
**Problem:** Each assertion observes a different execution; a stateful failure can behave differently on the second call.
**Exception:** Keep separate executions when different handler behavior is itself under test.
**Example:**
```lisp
;; Avoid: (is (typep (signaled ...) 'json-error)) (is (typep (signaled ...) 'error))
;; Good:  (let ((c (signaled-once ...)))
;;         (is (typep c 'json-error)) (is (typep c 'error)))
```

### CL-195 — Assert condition identity for injected-failure propagation
**Signal:** A test injects an error and later checks only the caught condition's printed report text.
**Problem:** A handler can substitute a different condition with the same text and the test still passes.
**Exception:** Keep text assertions when the report wording itself is the contract.
**Example:**
```lisp
;; Avoid: (search "injected failure" (princ-to-string caught))
;; Good:  (is eq injected caught)
```

### CL-196 — Record one observation once instead of keeping parallel lists in lockstep
**Signal:** Alternate branches push individual fields of one observation into several parallel lists, using placeholders to keep positions aligned.
**Problem:** A reader must match entries across lists by position; adding a field requires editing every branch.
**Exception:** Truly independent collections.
**Example:**
```lisp
;; Avoid: (push content paths) (push octets octs) (push nil modes) ...
;; Good:  (push (list :content content :octets octets :mode mode) *requests*)
```

### CL-199 — Never follow a failed timed wait with an unbounded join
**Signal:** A timed wait under `ignore-errors` is followed by a bare `join-thread` on the same thread.
**Problem:** The join can block forever — the exact failure mode the timeout was meant to bound.
**Exception:** None — a bounded join that reports a still-live thread is the required shape, not an exception.
**Example:**
```lisp
;; Avoid: (ignore-errors (wait-until ... :timeout 15)) (ignore-errors (bt:join-thread th))
;; Good:  (join-bounded th :timeout ...) ; reports if still alive, never blocks past the deadline
```

### CL-202 — One shared deadline for repeated waits on the same predicate
**Signal:** A timed wait on a predicate is followed by a helper that waits on the same predicate again, each with its own timeout budget.
**Scope note:** CL-199 forbids the unbounded join after a *failed* wait; this rule governs *successful but separate* waits and helpers that each carry a full budget for the same predicate — merge them into one deadline.
**Problem:** Each site can spend both budgets; the intended bound is doubled or unbounded.
**Exception:** The second wait deliberately has an independent budget.
**Example:**
```lisp
;; Avoid: (wait-until p :timeout 15) then (retry-wait p :timeout 15) ; two full budgets for one predicate
;; Good:  one monotonic deadline passed to both, or the helper consumes the remaining budget
```

### CL-206 — Expected-error tests must fail on normal return
**Signal:** A test wraps the call in `handler-case`/`ignore-errors` for an expected condition and reaches the remaining assertions if the call returns normally.
**Problem:** A missing signal can leave state assertions passing while the condition assertion never ran.
**Exception:** None when the test's purpose is to require the signal.
**Example:**
```lisp
;; Avoid: (handler-case (run) (error (c) (is (typep c 'my-error)))) ; passes if RUN doesn't signal
;; Good:  (fiveam:signals my-error (run))             ; fails on normal return (type is unevaluated)
;; Good:  (handler-case (run) (my-error (c) (setf caught c)) (error () (fail "wrong type")))
;;        with CAUGHT bound outside and (is (eq injected caught)) afterwards
```

### CL-207 — Guard dependent assertions after a nonfatal prerequisite
**Signal:** A nonfatal `typep`/presence assertion is followed unconditionally by readers or arithmetic that require it to pass.
**Problem:** A single failed prerequisite then produces secondary errors unrelated to the actual defect.
**Exception:** Use a prerequisite assertion that exits the test case.
**Example:**
```lisp
;; Avoid: (true (typep c 'my-error)) (is (= 3 (my-error-detail c))) ; secondary error if wrong type
;; Good:  (let ((ok (typep c 'my-error)))
;;         (true ok)
;;         (when ok (is (= 3 (my-error-detail c)))))
```
