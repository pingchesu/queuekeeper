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
	tmp=$$(mktemp -d); trap 'rm -rf "$$tmp"' EXIT; \
		$(PYTHON) -m venv "$$tmp/venv"; \
		"$$tmp/venv/bin/python" -m pip install --no-deps dist/*.whl >/dev/null; \
		"$$tmp/venv/bin/queuekeeper" --help >/dev/null

verify: test lint typecheck
