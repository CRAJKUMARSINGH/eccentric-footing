# Release ledger

Append-only. One row per release. A release is identified by a number **and** a
title; both are unique, and `tools/release.py` refuses a collision before it
writes anything.

## Rules

1. **One number, one title, one release.** A number is never reused, even after
   a revert. A title is never reused, even in a different case.
2. **Number** is monotonic semver, assigned by `bump()` from the current
   `__version__`. It is not chosen by hand.
3. **Title** is a lowercase noun phrase, 3–60 characters, no trailing period,
   describing the one thing the release changes. A release that changes two
   unrelated things is two releases.
4. **Slug** is the title with non-alphanumerics collapsed to `-`; it is the
   ledger key and the tag subject line.
5. **Scope** names the commit, gate or doc that carries the change.
6. A row is added by `tools/release.py` at cut time. Editing a row afterwards is
   `--retitle` and is recorded as an amendment on the same row.

## Ledger

| Number | Title | Slug | Date | Scope |
|---|---|---|---|---|
| 0.1.1 | `site docs and release tooling` | `site-docs-and-release-tooling` | 2026-12-15 | backfilled — heading shipped title-less |
| 0.1.2 | `strap shear to stirrups` | `strap-shear-to-stirrups` | — | reserved — `[Unreleased]` + `docs/notes/0.1.2.md` |
| 0.1.3 | `pack built from source` | `pack-built-from-source` | — | reserved — commits B and C of `DELETE-COPIES.md` |
| 0.1.4 | `one engine copy` | `one-engine-copy` | — | reserved — commit A of `DELETE-COPIES.md`, after G1–G5 |

## Amendments

None.
