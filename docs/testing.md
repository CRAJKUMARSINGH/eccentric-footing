# Testing

## Lanes (tests/conftest.py)

Default `pytest` run **deselects** (not skips) two opt-in lanes:

| Marker      | Meaning                                        | Opt-in flag        |
|-------------|------------------------------------------------|--------------------|
| `struds`    | drives `strudwin.exe` (needs a free desktop)   | `--live-struds`    |
| `slow`      | wall-clock heavy modules                       | `--slow`           |

`-m struds` / `-m slow` still work as aliases. `--live-struds` without
`C:\STRUDWIN\strudwin.exe` present exits 5.

## Config (pyproject.toml)

- `addopts = "-q"`, `timeout = 900` (pytest-timeout), `xfail_strict = true`.
- xfail_strict means an `xfail` test that starts passing **fails** the suite —
  that is intentional: it forces promotion instead of silent tolerance.

## Promoting xpasses

```sh
python scripts/promote_xpasses.py          # dry-run: list XPASS node ids
python scripts/promote_xpasses.py --write  # strip xfail decorators
```

The script re-runs each xpass in isolation first; order-dependent flakes stay
marked. For the gate wrapper (`struds.checks` `KNOWN_RED`) it drops the id.

## STRUDS deck pipeline (file-first)

Order matters — never open the GUI before the file evidence is clean:

```sh
make jinly-gate    # python design-projects/rajat-villa/jinalaya/deck_gate.py design-projects/rajat-villa/jinalaya/jinly2s.std
make jinly-import  # python design-projects/rajat-villa/jinalaya/file_first_import.py design-projects/rajat-villa/jinalaya/jinly2s.std
```

1. **Gate** — `design-projects/rajat-villa/jinalaya/deck_gate.py` parses the deck in the real STRUDS
   export dialect (`MEMBER INCIDENCES`, `JOINT COORDINATES`,
   `MEMBER PROPERTIES INDIAN` `YD`/`ZD`, `-` continuations, `LOAD n NAME`,
   `LOAD COMBINATION`). ERROR findings block the import; WARNs are reported.
   Known tolerated WARNs: `over-width` (STRUDS itself exceeds `INPUT WIDTH`),
   `unit-kns` (round-trip exports re-import fine), `load-list-missing`,
   `member-prop-duplicate` (last wins).
2. **Import** — `design-projects/rajat-villa/jinalaya/import_deck.py` runs `import_jinly.py <deck>
   --redo` as a subprocess (never in-process: `import_jinly` resolves its
   target from `sys.argv` at import time and exits early on an existing
   .bld). It refuses while `struds_session.lock` is held by a live session,
   then verifies `<stem>.bld` exists, is ≥ 5000 B, and starts with magic
   `85 EB D1 3F`. Anything less raises `ImportFailed` — no silent no-ops.
3. **Promote** — `file_first_import` snapshots the deck, imports once, then
   atomically promotes `<stem>s.bld` → `<stem>.bld` plus `.CTL`/`.STB`.

## Harness contract

`tests/test_harness_contract.py` pins the lane semantics above: default
collect must not contain `struds`/`slow` tests, `--slow`/`--live-struds`
must opt them back in, and a missing `strudwin.exe` must exit 5 rather than
hang or skip silently.
