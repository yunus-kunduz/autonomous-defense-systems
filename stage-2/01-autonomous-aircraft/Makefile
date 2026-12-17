# Stage 2 / Project 01 — Autonomous Hybrid VTOL Aircraft
# Entry points for the P0-P7 baseline; expanded as phases are added.

PYTHON ?= python3
RUFF ?= ruff
MYPY ?= mypy
OCTAVE ?= octave
TOOLCHAIN_DIR := 11-configuration-and-toolchain
P3_DIR := 03-flight-dynamics-and-aerodynamics
P4_DIR := 04-environment-and-sensors
P5_DIR := 05-estimation-and-sensor-fusion
P6_DIR := 06-guidance-navigation-control
P7_DIR := 07-mission-autonomy-and-failsafe

.PHONY: check-toolchain validate lint typecheck test check p3-evidence p4-evidence p5-evidence p5-octave p5-dialect p6-evidence p6-octave p7-evidence p7-octave

check-toolchain:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/check_toolchain.py \
		--output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.md \
		--json-output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.json

validate:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_traceability.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_architecture.py

lint:
	$(RUFF) check $(TOOLCHAIN_DIR) $(P3_DIR) $(P4_DIR) $(P5_DIR) $(P6_DIR) $(P7_DIR)
	$(RUFF) format --check $(TOOLCHAIN_DIR) $(P3_DIR) $(P4_DIR) $(P5_DIR) $(P6_DIR) $(P7_DIR)

typecheck:
	$(MYPY) --strict $(TOOLCHAIN_DIR)/scripts $(TOOLCHAIN_DIR)/tests
	$(MYPY) --strict $(P3_DIR)/src $(P3_DIR)/tests $(P3_DIR)/scripts
	$(MYPY) --strict $(P4_DIR)/src $(P4_DIR)/tests $(P4_DIR)/scripts
	$(MYPY) --strict $(P5_DIR)/src $(P5_DIR)/tests $(P5_DIR)/scripts
	$(MYPY) --strict $(P6_DIR)/src $(P6_DIR)/tests $(P6_DIR)/scripts
	$(MYPY) --strict $(P7_DIR)/src $(P7_DIR)/tests $(P7_DIR)/scripts

test:
	$(PYTHON) -m pytest $(TOOLCHAIN_DIR)/tests $(P3_DIR)/tests $(P4_DIR)/tests $(P5_DIR)/tests $(P6_DIR)/tests $(P7_DIR)/tests -q

p3-evidence:
	$(PYTHON) $(P3_DIR)/scripts/run_p3_analysis.py

p4-evidence:
	$(PYTHON) $(P4_DIR)/scripts/run_p4_analysis.py

p5-evidence:
	$(PYTHON) $(P5_DIR)/scripts/run_p5_analysis.py

p5-octave:
	$(OCTAVE) --no-gui --quiet $(P5_DIR)/matlab/run_p5_octave.m > 12-results-and-evidence/p5/p5_octave_results.md

p5-dialect:
	$(PYTHON) $(P5_DIR)/scripts/generate_mavlink_dialect.py

p6-evidence:
	$(PYTHON) $(P6_DIR)/scripts/run_p6_analysis.py

p6-octave:
	$(OCTAVE) --no-gui --quiet $(P6_DIR)/matlab/run_p6_octave.m > 12-results-and-evidence/p6/p6_octave_results.md

p7-evidence:
	$(PYTHON) $(P7_DIR)/scripts/run_p7_analysis.py

p7-octave:
	$(OCTAVE) --no-gui --quiet $(P7_DIR)/matlab/run_p7_octave.m > 12-results-and-evidence/p7/p7_octave_results.md

check: lint typecheck validate test
