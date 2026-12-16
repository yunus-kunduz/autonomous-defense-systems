# Stage 2 / Project 01 — Autonomous Hybrid VTOL Aircraft
# Lightweight entry points for the P0-P2 baseline; expanded as phases are added.

PYTHON ?= python3
RUFF ?= ruff
MYPY ?= mypy
TOOLCHAIN_DIR := 11-configuration-and-toolchain

.PHONY: check-toolchain validate lint typecheck test check

check-toolchain:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/check_toolchain.py \
		--output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.md \
		--json-output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.json

validate:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_traceability.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_architecture.py

lint:
	$(RUFF) check $(TOOLCHAIN_DIR)
	$(RUFF) format --check $(TOOLCHAIN_DIR)

typecheck:
	$(MYPY) --strict $(TOOLCHAIN_DIR)/scripts $(TOOLCHAIN_DIR)/tests

test:
	$(PYTHON) -m pytest $(TOOLCHAIN_DIR)/tests -q

check: lint typecheck validate test
