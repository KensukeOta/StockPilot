SHELL := /bin/bash
.DEFAULT_GOAL := help

.NOTPARALLEL:

UV := uv run --locked
ML_UV := uv run --locked --group notebook
SUPERVISOR_BIN := ../../backend/.venv/bin
TEST_COMPOSE := bash scripts/test-compose.sh

.PHONY: help
.PHONY: lint format format-check typecheck build
.PHONY: test test-backend test-frontend test-ml test-supervisor
.PHONY: test-integration test-e2e test-full
.PHONY: coverage coverage-backend-full
.PHONY: quality
.PHONY: test-env-build test-env-up test-env-down

help:
	@echo "StockPilot development commands"
	@echo ""
	@echo "Code quality:"
	@echo "  make lint                   Run all linters"
	@echo "  make format                 Format source files"
	@echo "  make format-check           Check source formatting"
	@echo "  make typecheck              Run all type checks"
	@echo "  make build                  Build the frontend"
	@echo "  make quality                Run static checks, build and quick tests"
	@echo ""
	@echo "Local tests:"
	@echo "  make test                   Run all quick tests"
	@echo "  make test-backend           Run backend unit and API tests"
	@echo "  make test-frontend          Run frontend tests"
	@echo "  make test-ml                Run ML tests"
	@echo "  make test-supervisor        Run supervisor tests"
	@echo "  make coverage               Run local coverage reports"
	@echo ""
	@echo "Docker tests:"
	@echo "  make test-env-build         Build dedicated test images"
	@echo "  make test-env-up            Start dedicated test services"
	@echo "  make test-env-down          Stop test services without deleting data"
	@echo "  make test-integration       Run PostgreSQL and Redis tests"
	@echo "  make test-e2e               Run Playwright E2E tests"
	@echo "  make coverage-backend-full  Run backend coverage with real services"
	@echo "  make test-full              Run quick, integration and E2E tests"
	@echo ""
	@echo "Rebuild test images after source or dependency changes."
	@echo "Docker test commands use the stockpilot-test project only."

# ------------------------------------------------------------
# Static analysis and formatting
# ------------------------------------------------------------

lint:
	cd backend && $(UV) ruff check .
	cd frontend && pnpm lint
	cd ml && $(ML_UV) ruff check .
	cd docker/poc && $(SUPERVISOR_BIN)/ruff check supervisor.py tests

format:
	cd backend && $(UV) ruff format .
	cd frontend && pnpm format
	cd ml && $(ML_UV) ruff format .
	cd docker/poc && $(SUPERVISOR_BIN)/ruff format supervisor.py tests

format-check:
	cd backend && $(UV) ruff format --check .
	cd frontend && pnpm format:check
	cd ml && $(ML_UV) ruff format --check .
	cd docker/poc && $(SUPERVISOR_BIN)/ruff format --check supervisor.py tests

typecheck:
	cd backend && $(UV) mypy
	cd frontend && pnpm typecheck
	cd ml && $(ML_UV) mypy
	cd docker/poc && $(SUPERVISOR_BIN)/mypy

build:
	cd frontend && pnpm build

# ------------------------------------------------------------
# Local tests
# ------------------------------------------------------------

test: test-backend test-frontend test-ml test-supervisor

test-backend:
	cd backend && $(UV) pytest -m "unit or api" -W error

test-frontend:
	cd frontend && pnpm test

test-ml:
	cd ml && $(ML_UV) pytest -W error

test-supervisor:
	cd docker/poc && $(SUPERVISOR_BIN)/python -m pytest -W error

# ------------------------------------------------------------
# Coverage
# ------------------------------------------------------------

coverage:
	cd backend && $(UV) pytest -m "unit or api" --cov=app --cov-branch --cov-report=term-missing -W error
	cd frontend && pnpm test:coverage
	cd ml && $(ML_UV) pytest --cov=stockpilot_ml --cov-branch --cov-report=term-missing -W error
	cd docker/poc && $(SUPERVISOR_BIN)/python -m pytest --cov --cov-report=term-missing -W error

coverage-backend-full:
	$(TEST_COMPOSE) coverage

# ------------------------------------------------------------
# Dedicated Docker test environment
# ------------------------------------------------------------

test-env-build:
	$(TEST_COMPOSE) build

test-env-up:
	$(TEST_COMPOSE) up

test-env-down:
	$(TEST_COMPOSE) stop

test-integration:
	$(TEST_COMPOSE) integration

test-e2e:
	$(TEST_COMPOSE) e2e

# ------------------------------------------------------------
# Combined quality checks
# ------------------------------------------------------------

quality: lint format-check typecheck build test

test-full: test test-integration test-e2e
