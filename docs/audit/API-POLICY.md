# API stability policy

`struds.api` follows semantic versioning on `API_VERSION`, a `(major, minor)`
pair. `tools/gate_api.py` enforces it; `docs/audit/api_snapshot.json` is the
baseline.

## Breaking — needs a major bump
- Removing or renaming a public name, parameter, field, or enum member.
- Changing a type or a return type.
- Adding a **required** parameter or dataclass field.
- Changing or removing a default.
- Reordering positional parameters.
- Shrinking `__all__`.
- Adding a private name to `__all__`, or leaving a public name out of it.

## Additive — needs a minor bump
- Adding a public name, optional parameter, defaulted field, or enum member.
- Widening `__all__`.

## No change — no bump
Anything else. Moving a version with no surface change also fails: the number
must mean something.

## Deprecation
1. Add the name to `docs/audit/api_deprecations.json` with `since`,
   `remove_in`, `replacement`.
2. Put `.. deprecated:: <version>` in its docstring.
3. Remove it at the stated major; the gate fails if you forget.

## Baseline
The gate diffs against the snapshot at the merge-base with `origin/main`.
Regenerating the baseline inside the same branch does not hide a change.

## Review
`/src/struds/api/` is in `CODEOWNERS`. A snapshot diff is a review artefact:
read the classification lines, not just the JSON.
