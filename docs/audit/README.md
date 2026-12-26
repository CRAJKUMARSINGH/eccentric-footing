A number that moved is not a failure by itself; an unexplained one is. Every
`--check` failure must be named in a PR before it is accepted.

## Rules
- `baseline.json` is written **once**, at the tag. Re-running `--write` later is
  a decision, not a refresh — say why in the PR.
- `api_snapshot.json` is regenerated with `gate_api --update` in the same commit
  as the version bump, never alone.
- Nothing here is hand-edited except the hand-check sheets and the override file.
