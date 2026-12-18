# Evidence contract — artifact_type: claim (frozen asset)

version: 1
applies-to: artifact_type `claim` (any single factual claim)

Every DEFECT/UNVERIFIABLE finding must satisfy ALL of:

1. The finding restates the `claim` verbatim in `quote`.
2. `rationale` contains `evidence` (what was observed, where) and `observed`
   (the concrete observation that confirms or refutes the claim).
3. Verdict mapping: claim holds -> no finding (zero findings is blessed);
   claim fails -> DEFECT with `defect_class: factual-accuracy`;
   claim cannot be checked -> UNVERIFIABLE with the reason in `rationale`.
4. First line of the finding is `GLOBAL` (claims are not file-anchored unless
   the claim names a `path:line`, which then becomes the first line).
