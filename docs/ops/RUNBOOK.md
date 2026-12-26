# Runbook

Operational entry points under `src/`. Each section states when to reach for it
and what a good result looks like, so it can be pasted by someone who is tired.

Gate commands are not here — they live in `docs/CONTRIBUTING.md`, because they
are development steps, not operations.

## `struds.cli`

When: a single footing needs a first-pass size, or an existing result needs its
holds re-checked.

Expected: a `DesignResult` JSON on stdout with `governing`, `q_max_kPa` and the
full `holds` list. Exit 1 when a CRITICAL hold is open; exit 0 when only MAJOR or
MINOR are open.
