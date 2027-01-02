.DEFAULT_GOAL := help

.PHONY: footing-a4p gate-api gate-footing-peb gate-golden gate-peb gate-tolerance gate-units golden-audit golden-diff help seed-goldens docs docs-check codes lint lint-code lint-docs lint-codes prosefix test test-slow test-struds harness promote-xpasses test-packaged repo gate gate-footing e2e verify-fast verify bootstrap rebootstrap distclean distclean-dry distclean-all pack release release-check serve serve-debug nav jinly-gate jinly-import preflight struds struds-live struds-list struds-staad aggregate runbook run-open run-status wall-marks wall-confirm peb

help:  ## List targets
	@python tools/help.py

preflight:  ## Can this machine run a live phase? (json on request)
	@python tools/preflight.py

struds:  ## Dry-run demo of the full STRUDWIN chain (any platform, no GUI)
	python run_struds_pipeline.py --stage all

struds-live:  ## Live STRUDWIN phases 1-3 (Windows + STRUDS 2009 required)
	python run_struds_pipeline.py --phase 1-3 --execute --resume

struds-list:  ## LIST step: components StrudWin does not cover (design in STAAD)
	python staad_due_elements.py build --auto

struds-staad:  ## DESIGN step: run every due component through STAAD
	python run_struds_pipeline.py --stage design

aggregate:  ## Build the run index over the newest run folder
	python run_aggregator.py --latest

peb:  ## PEB frame: generate + optimise from the example input (dry-run, no STAAD)
	python -m peb.run --input peb/example_input.json --out out/peb --optimize --dry-run

runbook:  ## Enforce the mandatory runbook (file, version, sections, wiring)
	@python -m tools.runbook_gate

run-open:  ## Open a run with an agent attestation
	@python tools/run_state.py open --agent "$(AGENT)"

run-status:  ## CLOSED / OPEN / STALE per stage; fails while anything is open
	@python tools/run_state.py status "$(RUN)"

wall-marks:  ## Propose wall marks, then review by hand
	@python wall_marks.py propose --deck "RAJAT VILLA/jinly2.std"

wall-confirm:  ## Confirm the proposals you accepted (ACCEPT="W-01 W-03")
	@python wall_marks.py review $(foreach m,$(ACCEPT),--accept $(m))

docs:  ## Build the clause index
	python -m tools.gen_clauses

docs-check:  ## Check the clause index is current
	python -m tools.gen_clauses --check

codes:  ## Build the finding-code table
	python -m tools.gen_codes --write

lint:  ## Lint only
	python -m tools.verify --phase lint --phase docs --phase codes-doc --phase docs-links --phase prose --phase repo --phase changelog

lint-code:  ## Ruff on src/struds and tools
	python -m ruff check src/struds tools

lint-docs:  ## Prose lint over the docs scope
	python -m tools.prose

lint-codes:  ## Check the code table is current
	python -m tools.gen_codes --check

prosefix:  ## Apply mechanical prose fixes
	python -m tools.prosefix --write

test:  ## Test suite only
	python -m tools.verify --phase test

test-slow:  ## Slow (wall-clock heavy) tests only
	python -m tools.verify --phase test-slow

test-struds:  ## Desktop STRUDS tests (needs strudwin.exe)
	python -m tools.verify --phase test-struds

harness:  ## Harness contract: what a default run includes
	python -m tools.verify --phase harness

promote-xpasses:  ## Strip xfail from tests that now pass (dry run)
	python scripts/promote_xpasses.py

jinly-gate:  ## Preflight a JINALAYA deck
	python design-projects/rajat-villa/jinalaya/deck_gate.py design-projects/rajat-villa/jinalaya/jinly2s.std

jinly-import:  ## File-first import (one GUI action, file evidence only)
	python design-projects/rajat-villa/jinalaya/file_first_import.py design-projects/rajat-villa/jinalaya/jinly2s.std

test-packaged:  ## Packaged-layer test suite
	python -m tools.verify --phase packaged-test

nav:  ## Landing-page link contract
	python -m pytest tests/test_nav_contract.py -q

repo:  ## Repository invariants (gate_repo)
	python -m tools.gate_repo

gate:  ## Repository invariants via verify
	python -m tools.verify --phase repo

gate-footing:  ## Footing component gates
	python -m tools.verify --phase gate

gate-footing-peb:  ## RAJAT + PEB goldens + envelope smoke (matches CI)
	pytest tests/test_eccentric_footing_golden.py tests/test_golden_footing.py tests/test_peb_golden.py tests/test_envelope.py -v --tb=short
	mkdir -p output/ci_envelope_s01
	python scripts/run_peb_footing_envelope.py peb/samples/s01_warehouse.json -o output/ci_envelope_s01 --project "Local gate S01"
	@test -s output/ci_envelope_s01/DESIGN_ENVELOPE.md
	@echo "gate-footing-peb OK"

e2e:  ## End-to-end CLI tests
	python -m pytest tests -m e2e -q

verify-fast:  ## Lint, docs, repo gates, tests — what CI runs on a push
	python -m tools.verify --phase lint --phase docs --phase codes-doc --phase docs-links --phase prose --phase repo --phase runbook --phase changelog --phase test

verify:  ## Every phase, packaged layer included
	python -m tools.verify --all

bootstrap:  ## Create .venv and install the toolchain
	python tools/bootstrap.py

rebootstrap:  ## Rebuild .venv from scratch
	python tools/bootstrap.py --force

distclean:  ## Remove build output
	@python tools/clean.py

distclean-dry:  ## Show what distclean would remove
	@python tools/clean.py --dry-run

distclean-all:  ## Remove build output and .venv
	@python tools/clean.py --venv

serve:  ## Run the app on 5000, reloader off
	python app_server.py

serve-debug:  ## Run with the reloader and the debugger
	python app_server.py --debug --reload

pack:  ## Rebuild the deploy pack from src/ and docs/ (never hand-edit the output)
	python scripts/_embed_pack.py
	python make_pack.py --extract

release:  ## Tag a release; needs VERSION and its notes file
	python tools/release.py $(VERSION)

release-check:  ## Dry-run the release path
	python tools/release.py $(VERSION) --dry-run --no-ci

footing-a4p:  ## Footing plan+section, A4 portrait, 1 per page, 20 mm border (PDF + DXF)
	python -m footing_sheet_a4p --out out/footing_a4p

gate-api:  ## Public API surface gate (snapshot + version discipline)
	python -m tools.gate_api --check
gate-units:  ## Units boundary gate (U1-U5 + allowlist)
	python -m tools.gate_units --check
gate-golden:  ## Footing golden fixture contract gate
	python -m tools.gate_golden --check
gate-tolerance:  ## Property-file tolerance citations gate
	python -m tools.gate_tolerance
gate-drawings:  ## PEB drawing catalogue: canvas-bounds + no-literal-newline gate
	python -m tools.gate_drawings
seed-goldens:  ## Rebuild footing golden expected blocks from the engine
	python -m tools.seed_goldens --write
golden-audit:  ## Expected-vs-actual table for every footing golden
	python -m tools.golden_audit
golden-diff:  ## Write the golden drift table for a PR comment
	python -m tools.golden_diff --out docs/audit/golden-diff.md
