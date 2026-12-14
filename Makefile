.PHONY: help format lint test check install-dev

PYTHON ?= python3
RUFF ?= ruff
PYTEST ?= pytest

help:
	@echo "Targets:"
	@echo "  install-dev  Install both packages with test/lint dependencies"
	@echo "  format       Format Python files with Ruff"
	@echo "  lint         Run Ruff checks and formatting verification"
	@echo "  test         Run unit tests for both projects"
	@echo "  check        Run lint and test"

install-dev:
	$(PYTHON) -m pip install -e "01-autonomous-ibvs-uav[dev]"
	$(PYTHON) -m pip install -e "02-helmet-cuas-net-launcher[dev]"

format:
	$(RUFF) format .

lint:
	$(RUFF) check .
	$(RUFF) format --check .

test:
	cd 01-autonomous-ibvs-uav && $(PYTEST)
	cd 02-helmet-cuas-net-launcher && $(PYTEST)

check: lint test
