# Stage 2 / Project 01 — Autonomous Hybrid VTOL Aircraft
# Entry points for the P0-P12 baseline; expanded as phases are added.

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
P8_DIR := 08-embedded-software
P9_DIR := 09-verification-and-validation
P10_DIR := 10-safety-and-security
P11_DIR := 13-assurance-hardening
P12_DIR := 14-external-validation-readiness
# Resolve a relative interpreter path before invoking make in the P8 subdirectory.
P8_PYTHON := $(if $(findstring /,$(PYTHON)),$(abspath $(PYTHON)),$(PYTHON))

.PHONY: check-toolchain validate lint typecheck test check p3-evidence p4-evidence p5-evidence p5-octave p5-dialect p6-evidence p6-octave p7-evidence p7-octave p8-build p8-static p8-test-c p8-coverage p8-check p8-evidence p9-check p9-evidence p10-check p10-evidence p11-check p11-evidence p12-check p12-evidence

check-toolchain:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/check_toolchain.py \
		--output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.md \
		--json-output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.json

validate:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_traceability.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_architecture.py

lint:
	$(RUFF) check $(TOOLCHAIN_DIR) $(P3_DIR) $(P4_DIR) $(P5_DIR) $(P6_DIR) $(P7_DIR) $(P8_DIR) $(P9_DIR) $(P10_DIR) $(P11_DIR) $(P12_DIR)
	$(RUFF) format --check $(TOOLCHAIN_DIR) $(P3_DIR) $(P4_DIR) $(P5_DIR) $(P6_DIR) $(P7_DIR) $(P8_DIR) $(P9_DIR) $(P10_DIR) $(P11_DIR) $(P12_DIR)

typecheck:
	$(MYPY) --strict $(TOOLCHAIN_DIR)/scripts $(TOOLCHAIN_DIR)/tests
	$(MYPY) --strict $(P3_DIR)/src $(P3_DIR)/tests $(P3_DIR)/scripts
	$(MYPY) --strict $(P4_DIR)/src $(P4_DIR)/tests $(P4_DIR)/scripts
	$(MYPY) --strict $(P5_DIR)/src $(P5_DIR)/tests $(P5_DIR)/scripts
	$(MYPY) --strict $(P6_DIR)/src $(P6_DIR)/tests $(P6_DIR)/scripts
	$(MYPY) --strict $(P7_DIR)/src $(P7_DIR)/tests $(P7_DIR)/scripts
	$(MYPY) --strict $(P8_DIR)/scripts $(P8_DIR)/tests
	$(MYPY) --strict $(P9_DIR)/src $(P9_DIR)/tests $(P9_DIR)/scripts
	$(MYPY) --strict $(P10_DIR)/src $(P10_DIR)/tests $(P10_DIR)/scripts
	$(MYPY) --strict $(P11_DIR)/src $(P11_DIR)/tests $(P11_DIR)/scripts
	$(MYPY) --strict $(P12_DIR)/src $(P12_DIR)/tests $(P12_DIR)/scripts

test:
	$(PYTHON) -m pytest $(TOOLCHAIN_DIR)/tests $(P3_DIR)/tests $(P4_DIR)/tests $(P5_DIR)/tests $(P6_DIR)/tests $(P7_DIR)/tests $(P8_DIR)/tests $(P9_DIR)/tests $(P10_DIR)/tests $(P11_DIR)/tests $(P12_DIR)/tests -q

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

p8-build:
	$(MAKE) -C $(P8_DIR) all

p8-static:
	$(MAKE) -C $(P8_DIR) static PYTHON=$(P8_PYTHON)

p8-test-c:
	$(MAKE) -C $(P8_DIR) test PYTHON=$(P8_PYTHON)

p8-coverage:
	$(MAKE) -C $(P8_DIR) coverage PYTHON=$(P8_PYTHON)

p8-check: p8-build p8-static p8-test-c p8-coverage

p8-evidence:
	$(PYTHON) $(P8_DIR)/scripts/run_p8_analysis.py

p9-check:
	$(PYTHON) -m pytest $(P9_DIR)/tests -q

p9-evidence:
	$(PYTHON) $(P9_DIR)/scripts/run_p9_analysis.py

p10-check:
	$(PYTHON) -m pytest $(P10_DIR)/tests -q

p10-evidence:
	$(PYTHON) $(P10_DIR)/scripts/run_p10_analysis.py

p11-check:
	$(PYTHON) -m pytest $(P11_DIR)/tests -q

p11-evidence:
	$(PYTHON) $(P11_DIR)/scripts/run_p11_analysis.py

p12-check:
	$(PYTHON) -m pytest $(P12_DIR)/tests -q

p12-evidence:
	$(PYTHON) $(P12_DIR)/scripts/run_p12_analysis.py

check: lint typecheck validate test p8-check p9-check p10-check p11-check p12-check
