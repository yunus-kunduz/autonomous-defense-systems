.PHONY: help format lint typecheck test check install-dev

PYTHON ?= python3
RUFF ?= ruff
PYTEST ?= pytest
MYPY ?= mypy
COV ?= --cov --cov-report=term-missing --cov-fail-under=90

help:
	@echo "Targets:"
	@echo "  install-dev  Install both packages with test/lint dependencies"
	@echo "  format       Format Python files with Ruff"
	@echo "  lint         Run Ruff checks and formatting verification"
	@echo "  typecheck    Run strict mypy checks for both Python packages"
	@echo "  test         Run unit tests with coverage for both projects"
	@echo "  check        Run lint, typecheck, and test"

install-dev:
	$(PYTHON) -m pip install -e "01-autonomous-ibvs-uav[dev]"
	$(PYTHON) -m pip install -e "02-helmet-cuas-net-launcher[dev]"

format:
	$(RUFF) format .

lint:
	$(RUFF) check .
	$(RUFF) format --check .

typecheck:
	cd 01-autonomous-ibvs-uav && $(MYPY) src/ibvs_uav
	cd 02-helmet-cuas-net-launcher && $(MYPY) src/helmet_cuas

test:
	cd 01-autonomous-ibvs-uav && $(PYTEST) $(COV)
	cd 02-helmet-cuas-net-launcher && $(PYTEST) $(COV)

check: lint typecheck test
