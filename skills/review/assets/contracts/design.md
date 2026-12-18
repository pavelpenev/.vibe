# Evidence contract — artifact_type: design (frozen asset)

version: 1
applies-to: artifact_type `design` (design proposals, architecture docs)

Every DEFECT finding must satisfy ALL of:

1. `anchor` is `{ "section": <heading-path> }`, e.g. `"## Components > Storage"`.
2. `quote` is a verbatim excerpt of <= 25 words from that section.
3. If the finding asserts a contradiction, include `rationale` naming the
   `contradicted_sentence` (verbatim) it conflicts with.
4. Unstated assumptions, missing requirements, and over/under-engineering are
   valid findings when anchored per above; use `defect_class:
   missing-requirement` for the latter.
5. First line of the finding is the section anchor path (or `GLOBAL`).
