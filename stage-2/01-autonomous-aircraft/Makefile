# Stage 2 / Project 01 — Autonomous Hybrid VTOL Aircraft
# Entry points for the P0-P4 baseline; expanded as phases are added.

PYTHON ?= python3
RUFF ?= ruff
MYPY ?= mypy
TOOLCHAIN_DIR := 11-configuration-and-toolchain
P3_DIR := 03-flight-dynamics-and-aerodynamics
P4_DIR := 04-environment-and-sensors

.PHONY: check-toolchain validate lint typecheck test check p3-evidence p4-evidence

check-toolchain:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/check_toolchain.py \
		--output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.md \
		--json-output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.json

validate:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_traceability.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_architecture.py

lint:
	$(RUFF) check $(TOOLCHAIN_DIR) $(P3_DIR) $(P4_DIR)
	$(RUFF) format --check $(TOOLCHAIN_DIR) $(P3_DIR) $(P4_DIR)

typecheck:
	$(MYPY) --strict $(TOOLCHAIN_DIR)/scripts $(TOOLCHAIN_DIR)/tests
	$(MYPY) --strict $(P3_DIR)/src $(P3_DIR)/tests $(P3_DIR)/scripts
	$(MYPY) --strict $(P4_DIR)/src $(P4_DIR)/tests $(P4_DIR)/scripts

test:
	$(PYTHON) -m pytest $(TOOLCHAIN_DIR)/tests $(P3_DIR)/tests $(P4_DIR)/tests -q

p3-evidence:
	$(PYTHON) $(P3_DIR)/scripts/run_p3_analysis.py

p4-evidence:
	$(PYTHON) $(P4_DIR)/scripts/run_p4_analysis.py

check: lint typecheck validate test
