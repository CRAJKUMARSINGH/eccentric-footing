.PHONY: test verify lint docs docs-check

docs:
	python -m tools.gen_clauses

docs-check:
	python -m tools.gen_clauses --check

lint:
	python -m ruff check src/struds tools

test:
	python -m pytest tests

verify:
	python -m tools.verify
