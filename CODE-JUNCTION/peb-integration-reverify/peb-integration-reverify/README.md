# PEB integration — reverification bundle

Self-contained zip for reviewing/re-verifying the PEB (pre-engineered steel
building) integration into the `eccentric-footing` repo.

Prepared: 2026-12-21

## Contents

```
peb-integration-reverify/
├── README.md                     <- this file
├── MANIFEST.sha256               <- checksums of every file below
├── patch/
│   └── peb-integration-patch.zip <- ORIGINAL patch zip, unmodified (for reverification)
└── integrated/                   <- what is now on disk in the repo (ecc-current)
    ├── peb/                      <- PEB module (schema, generator, optimize, aggregate, run,
    │   │                            samples, staad_inputs + samples/ + inputs)
    │   ├── staad_inputs.py       <- NEW separate module (STAAD input for all example projects)
    │   └── ...
    ├── staad_input/              <- NEW separate folder: STAAD input for all example projects
    │   ├── INDEX.md / INDEX.json
    │   ├── s01_warehouse.std … s15_textile_mill.std   (15 portfolio projects)
    │   └── PEB1.std                                    (peb/example_input.json)
    ├── docs/PEB_INTEGRATION.md   <- run steps, exit codes, STAAD-input folder
    ├── docs/SAMPLE_PORTFOLIO.md  <- 15 illustrative samples
    ├── tests/test_peb.py         <- 19 tests (incl. staad_inputs)
    ├── project-onjective.md      <- objective/contract doc (updated: PEB §4a + history)
    └── AGENTS.md                 <- agent guide (updated: PEB + staad_inputs entrypoints)
```

## What was integrated (delta from the patch zip)

The patch zip ships `peb/`, `docs/PEB_INTEGRATION.md`, `docs/SAMPLE_PORTFOLIO.md`,
`tests/test_peb.py`. This integration adds, on top of it:

1. **`peb/staad_inputs.py`** — separate module (`python -m peb.staad_inputs`) that
   writes one STAAD input deck per example project (15 portfolio samples +
   `peb/example_input.json`) into one dedicated folder, plus `INDEX.{md,json}`.
   It strips the presentation-only `_note` / `title` keys the sample inputs carry
   (the schema rejects them) via `load_example()`.
2. **`staad_input/`** — the generated folder (16 `.std` decks + index).
3. **2 new tests** in `tests/test_peb.py` (`test_staad_inputs_export`,
   `test_staad_inputs_cli`) — file now 19 tests.
4. **Doc wiring** — `project-onjective.md` (§4a + history), `AGENTS.md`,
   `docs/PEB_INTEGRATION.md`.

Nothing in the pre-existing repo outside these PEB files was modified.

## Re-verify (from repo root of `ecc-current`)

```bash
# 1. Original patch (re-extract to a scratch dir and compare to integrated/peb)
unzip -o patch/peb-integration-patch.zip -d /tmp/patch_reverify

# 2. PEB design run (deterministic)
python -m peb.run --input peb/example_input.json --out out/peb --dry-run      # -> exit 0

# 3. STAAD input for all example projects (the new module)
python -m peb.staad_inputs                                                    # -> exit 0, 16 decks
rm -rf staad_input && python -m peb.staad_inputs && diff -r staad_input integrated/staad_input

# 4. Tests
python -m pytest tests/test_peb.py -q                                          # -> 19 passed

# 5. Optional: regenerate the portfolio
python -m peb.samples --all                                                    # -> 15 samples
```

### Expected results
- `peb.run … --dry-run` → `OK [dry-run] PEB1: … -> out/peb`, exit **0**.
- non-dry-run without STAAD → exit **3** (loud); bad input → exit **2**.
- `peb.staad_inputs` → `OK: 16 STAAD input deck(s) … (0 error(s))`, exit **0**.
- `pytest tests/test_peb.py` → **19 passed**.

## Verify checksums

```bash
sha256sum -c MANIFEST.sha256
```

_Screening models only — confirm every design in STAAD before use._
