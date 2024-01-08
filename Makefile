PYTHON ?= python3.13
PY = .venv/bin/python

.PHONY: bootstrap models demo test browser acceptance verify release
models:
	$(PYTHON) -m research.weights

bootstrap: models
	$(PYTHON) -m venv .venv
	$(PY) -m pip install --no-cache-dir -r requirements-test.txt -r requirements-build.txt
	$(PY) -m pip install --no-cache-dir --no-build-isolation --no-deps .

demo:
	$(PY) -m junction demo

test:
	$(PY) -m pytest -q

browser:
	$(PY) -m tests.browser

acceptance:
	$(PY) -m research.campaign .local-study.json

verify:
	$(PY) -m research.verify .local-study.json

release:
	$(PY) -m research.release
