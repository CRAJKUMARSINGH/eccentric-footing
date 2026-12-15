# Prose rules

`make lint-docs` enforces these. The mechanical three are auto-fixable with
`make prosefix`; the rest are review.

`docs/notes/` is frozen. It is linted and link-checked but never rewritten:
a note describes a release that has already shipped, and an edit there is how
the guide stops matching the tag. Fix a note by adding to it, not by editing it.

- One space after a sentence.
- `e.g.,` and `i.e.,` with the comma. `etc.` without.
- Straight quotes, not curly.
- 100 columns, except tables and fenced blocks.
- No tabs, no trailing whitespace.
- One heading level at a time.
- Code fences always closed.
- Flags in examples in the order `check`, path, options — the order the parser
  documents.

Generated files are never hand-edited. Generators pass their render through
`prosefix.fix_body`, so the output is prose-clean when written; `prosefix` skips
them anyway, and `prose` lints them so a bad generator template is still caught.

Some rules have no mechanical fix. Their findings print with `[review]` and
`prosefix` will not clear them; `make verify` still fails on them. An em dash
belongs in prose, `--` belongs in a flag, and the two are told apart by hand.

Line endings are preserved as found. Do not convert a file to settle a rule:
`prosefix` keeps `\r\n` where it was, and a mixed file is reported for review
rather than normalised.

Read and write prose files through `_prose.read` / `_prose.write`, never
`Path.read_text` / `write_text` — the latter translate newlines and undo the
preservation.
