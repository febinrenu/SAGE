SHELL := sh

ifeq ($(OS),Windows_NT)
BOOT_PYTHON ?= py -3.12
VENV_PY := .venv/Scripts/python.exe
else
BOOT_PYTHON ?= python3.12
VENV_PY := .venv/bin/python
endif

.PHONY: web-setup web-dev web-schema web-check web-build e2e stack-up stack-prod help setup migrate ingest ingest-from-snapshot understand claims graph serve test lint format typecheck contracts audit verify-kb eval check

help:
	@echo "setup      create .venv (Python 3.12) and install dependencies"
	@echo "migrate    apply database migrations"
	@echo "ingest     parse data/kb into documents and passages"
	@echo "understand build the source-quality layer for ingested documents"
	@echo "claims     extract verified claims and change events (needs a model profile)"
	@echo "graph      judge claims against the timeline; write snapshot and report"
	@echo "ingest-from-snapshot  rebuild the evidence store from the committed snapshot (no key)"
	@echo "serve      run the development server"
	@echo "test       run the test suite with coverage"
	@echo "lint       ruff lint and format check"
	@echo "format     apply ruff formatting and safe fixes"
	@echo "typecheck  mypy (strict on domain and application)"
	@echo "contracts  import-linter layer contracts"
	@echo "audit      pip-audit on pinned dependencies"
	@echo "verify-kb  check data/kb against data/kb.sha256"
	@echo "eval       run the evaluation harness (PROFILE=extractive RUNS=3 SPLIT=dev)"
	@echo "check      lint, typecheck, contracts, test"
	@echo "web-setup  install the web app's dependencies (pnpm)"
	@echo "web-dev    run the web app against the local API (http://localhost:3000)"
	@echo "web-schema regenerate the API schema and types the web app is built on"
	@echo "web-check  lint, typecheck, unit tests, build, bundle budgets, API type check"
	@echo "e2e        browser journeys against a running stack (API on :8000)"
	@echo "stack-up   the whole stack in Docker, no key needed (web :3000, API :8000)"
	@echo "stack-prod production-like stack (needs SECRET_KEY, SAGE_API_KEYS, SAGE_WEB_API_KEY)"

setup:
	$(BOOT_PYTHON) -m venv .venv
	$(VENV_PY) -m pip install --upgrade pip
	$(VENV_PY) -m pip install -r requirements-dev.txt

migrate:
	$(VENV_PY) manage.py migrate

ingest: migrate
	$(VENV_PY) manage.py ingest_kb

ingest-from-snapshot: migrate
	$(VENV_PY) manage.py load_snapshot

understand: ingest
	$(VENV_PY) manage.py build_understanding

claims: understand
	$(VENV_PY) manage.py build_claims

graph: claims
	$(VENV_PY) manage.py build_graph

serve: migrate
	$(VENV_PY) manage.py runserver

test:
	$(VENV_PY) -m pytest --cov --cov-report=term-missing

lint:
	$(VENV_PY) -m ruff check .
	$(VENV_PY) -m ruff format --check .

format:
	$(VENV_PY) -m ruff check --fix .
	$(VENV_PY) -m ruff format .

typecheck:
	$(VENV_PY) -m mypy src config tests evaluation

contracts:
	$(VENV_PY) -c "import sys; sys.path.insert(0, 'src'); from importlinter.cli import lint_imports_command; sys.exit(lint_imports_command())"

audit:
	$(VENV_PY) -m pip_audit -r requirements.txt

verify-kb:
	cd data/kb && sha256sum -c ../kb.sha256 --quiet

PROFILE ?= extractive
RUNS ?= 3
SPLIT ?= dev

eval:
	PYTHONPATH=src $(VENV_PY) -m evaluation.harness run --profile $(PROFILE) --runs $(RUNS) --split $(SPLIT) $(EVAL_ARGS)

check: lint typecheck contracts test

web-setup:
	cd frontend && pnpm install --frozen-lockfile

web-dev:
	cd frontend && pnpm dev

web-schema:
	$(VENV_PY) manage.py spectacular --format openapi-json --file frontend/src/lib/api/openapi.json
	$(VENV_PY) -c "import pathlib; p = pathlib.Path('frontend/src/lib/api/openapi.json'); p.write_text(p.read_text(encoding='utf-8').rstrip() + chr(10), encoding='utf-8', newline=chr(10))"
	cd frontend && pnpm gen:api

web-check:
	cd frontend && pnpm lint && pnpm typecheck && pnpm test:coverage && pnpm build && pnpm budget && pnpm gen:api:check

web-build:
	cd frontend && pnpm build

e2e:
	cd frontend && pnpm e2e

stack-up:
	docker compose up --build

stack-prod:
	docker compose -f docker-compose.yml -f docker-compose.prod.yml up --build
