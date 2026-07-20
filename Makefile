PYTHON ?= .venv/bin/python

.PHONY: test lint typecheck verify package-smoke

test:
	$(PYTHON) -m pytest -q

lint:
	.venv/bin/ruff check src tests

typecheck:
	.venv/bin/mypy src

package-smoke:
	rm -rf dist build
	$(PYTHON) -m build
	$(PYTHON) -m zipfile -l dist/*.whl >/dev/null

verify: test lint typecheck
