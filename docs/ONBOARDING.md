# Onboarding

Three PRs that teach the harness by using it. Each has a known-good answer, so a
new contributor can check the result without asking.

1. **Add a tolerance rationale to one golden fixture.** Answer: a `§` reference
   from `docs/TOLERANCE.md`, no number changed.
2. **Fix one `KNOWN_RED`.** Answer: delete the id from the set, the test passes,
   `baseline --check` shows the count drop.
3. **Add one property.** Answer: a bound, not a reference calculation, with a
   `§` citation and a pinned sibling if it lands on a boundary.
