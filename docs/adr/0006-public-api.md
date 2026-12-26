# 0006 — A narrow frozen API with a snapshotted surface

- **Status:** Proposed
- **Date:** 2027-05-31
- **Reviewer:** —
- **Supersedes:** —
- **Superseded-by:** —

## Context
Downstream tools — the frame bridge, the envelope runner, the footing batch —
need to call this. If they reach into modules, every internal rename is a
breaking change; if they call one wide function with a dict, the units and the
snapshot gates never see the call.

## Decision
`struds.api` is the only importable surface.

- Everything crossing the boundary is a frozen, slotted dataclass.
- `API_VERSION = (major, minor)`. Additive changes bump the minor in the same
  commit; anything that removes or retypes a field bumps the major and requires
  a migration note.
- A serialised surface snapshot is committed and regenerated in the same commit
  as any change; `gate_api` fails on a snapshot diff without the matching bump.
- Internal modules are not part of the contract. `peb/` is private to the
  concrete side.

## Alternatives
- **Import internals directly.** No facade to maintain, and every rename
  cascades. Lost on the number of renames already in this repo's history.
- **A `dict`-based request/response.** Flexible, and units, field names and
  required keys all become runtime concerns. Lost on the gate coverage.
- **`attrs` / `pydantic` models.** Validation for free, plus a dependency and a
  serialisation policy to defend. Lost on scope.

## Consequences
- A field addition costs a version bump and a snapshot line — friction, and the
  friction is the mechanism.
- Frozen and slotted means no mutation after construction and no stray
  attributes; the bridge must build the whole object at once, which is how
  `column_base` became a typed payload instead of a dict.
- Optional fields are the escape hatch that keeps existing fixtures valid. They
  are also the place a required field hides: `column_base` stays optional until
  the frame bridge always supplies it, then becomes required in a major.
- The facade is one more module to keep honest; if it re-exports broadly it
  becomes a passthrough and the contract erodes.
