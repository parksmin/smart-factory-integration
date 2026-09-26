# 검증 도구 진입점 (docs/spec/03-harness.md 2절). GNU Make 3.81, 레시피는 탭.
COMPOSITION ?= COMPOSITION.json
PY = PYTHONPATH=src .venv/bin/python

.PHONY: venv test static candidate

venv: .venv/.installed

.venv/.installed: requirements.txt requirements-dev.txt
	python3 -c 'import sys; sys.exit(sys.version_info[:2] != (3, 12))'
	python3 -m venv .venv && .venv/bin/python -m pip install -q --disable-pip-version-check -r requirements-dev.txt && touch .venv/.installed

test: venv
	.venv/bin/python -m pytest -q

static: venv
	$(PY) -m sf_integration check-static

candidate: venv
	$(PY) -m sf_integration candidate
