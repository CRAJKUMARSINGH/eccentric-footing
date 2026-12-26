# Units contract

Dimensional safety lives at the boundary and nowhere else.

## Rules
1. `struds.api` accepts `Qty` **only** through `DesignRequest.from_qty()`.
   Nothing downstream sees a `Qty`.
2. Inside `src/struds`, every quantity is a bare `float` in the working unit,
   carried by the field or parameter name. The suffix is mandatory:
   `_mm`, `_mm2`, `_m`, `_m2`, `_kN`, `_kNm`, `_kPa`, `_MPa`.
3. A unit-suffixed parameter is annotated `float`. A public function does not
   return a bare `float`.
4. `Qty` may be imported in `src/struds/api/types.py` only. Anywhere else is a
   bug, not a style choice.
5. `UnitError` propagates: a dimension clash is the caller's mistake and is
   never caught internally.

## Why not `Qty` everywhere
`Qty` allocates per operation. In the growth loop, which runs hundreds of
`_check` passes, that is measurable, and every internal signature would then
have to be read twice — once for the name, once for the type. Suffixes are free
and survive review; `Qty` is reserved for the place where the caller's mistake
actually happens.

## Enforcement
`tools/gate_units.py`, rules U1–U5, in the `units` verify phase. The allowlist
is deliberately short; if you need to add to it, say why in the PR.
