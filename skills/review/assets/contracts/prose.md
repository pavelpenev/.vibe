# Evidence contract — artifact_type: prose (frozen asset)

version: 1
applies-to: artifact_type `prose` (docs, reports, non-design narrative)

Every DEFECT finding must satisfy ALL of:

1. `anchor` is `{ "section": <heading-path> }` when the document has
   headings, otherwise `{ "line": <n> }` with `path:line` as the first line.
2. `quote` is a verbatim excerpt of <= 25 words.
3. If the finding claims a factual error, `defect_class: factual-accuracy`
   and the `contradicted_sentence` (verbatim) goes in `rationale`.
4. Readability problems are kind `STYLE_READABILITY` with optional
   `reader_impact` and `rewrite`; capped at 5 per receipt, non-gating.
5. First line of the finding is the anchor (or `GLOBAL`).
