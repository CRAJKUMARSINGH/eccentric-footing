.DEFAULT_GOAL := help

.PHONY: help docs docs-check codes lint lint-code lint-docs lint-codes prosefix test test-packaged repo gate gate-footing e2e verify-fast verify bootstrap rebootstrap distclean distclean-dry distclean-all pack release release-check serve serve-debug nav

help:  ## List targets
	@python tools/help.py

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

e2e:  ## End-to-end CLI tests
	python -m pytest tests -m e2e -q

verify-fast:  ## Lint, docs, repo gates, tests — what CI runs on a push
	python -m tools.verify --phase lint --phase docs --phase codes-doc --phase docs-links --phase prose --phase repo --phase changelog --phase test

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
