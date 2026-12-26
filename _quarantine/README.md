# Quarantine

Code that must leave the production path without leaving the repository.
Standing order 1 (AGENTS.md) keeps folders alive, so a demotion is a move
into this directory, and the deletion happens one release later at the
earliest.

Rules:

1. Anything here is reference material. It is not imported by ``src/``,
   ``tools/`` or ``scripts/``; gate rule R20 fails a run that reaches into
   ``_quarantine`` from those trees.
2. An entry carries a header saying why it was demoted, when, and what
   supersedes it.
3. Teaching copies that still earn their keep as oracles move to
   ``tests/oracles/`` instead; only the non-oracle remainder lands here.

Current occupants: none yet. The parallel-calculator demotion plan
(`docs/audit/PARALLEL-CALCULATOR-AUDIT.md`) names its candidates; the
two-column teaching copy already lives as the oracle
``tests/oracles/two_column.py`` rather than here.
