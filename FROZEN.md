# FROZEN.md — struds design-automation layer boundary

Two `struds` trees coexist in this repo. They share a name and a CLI entry point,
not a codebase. This file is the single statement of which is which.

## canonical — `src/struds`

The grammar, parser, IR, checks, codes, explain engine, and the `struds` package
installed editable by root `pyproject.toml`. All new rules, codes, and docs live
here. `__layer__ = "canonical"`.

## legacy — `struds-design-automation/`

The packaged desktop product: binder pipeline, `struds.web.app` (:8000), golden
PDFs, and its own `src/struds` (parser/runtime/binder). It is **frozen for new
features** — bugfixes only, and only where the canonical layer cannot reach.
Its package is installed as `struds-legacy` (`__layer__ = "legacy"`) so it no
longer shadows `src/struds` for `python -m` runs.

## Rules

1. New finding codes, rules, and checks go in `src/struds` only. A change to a
   check belongs in `src/struds/checks.py` + `docs/codes.md` regeneration, not
   in a parallel copy under `struds-design-automation/`.
2. `struds-design-automation` may import from the canonical layer by absolute
   path at packaging time; it must never `sys.path`-hack into `src/` at runtime
   and it must never edit canonical files.
3. Golden PDFs in `struds-design-automation/tests/golden` are the regression
   contract for the legacy layer. They are never regenerated to make a test
   pass — fix the code or record the delta.
4. If a change must touch both trees, it is two changes: canonical first
   (with tests and docs), then a frozen-layer port with its own justification
   in the commit message.
5. The console script `struds` resolves to whichever layer's package is on
   `sys.path` first. In CI that is canonical (`pip install -e ".[ci]"` at root);
   inside `struds-design-automation` it is `struds-legacy`. Do not rely on the
   name alone — check `python -c "import struds; print(struds.__layer__)"`.
