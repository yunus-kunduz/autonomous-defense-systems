# Stage 2 / Project 02 — Autonomous Biomimetic Marker Robot
# P0-P7 baseline entry points. Targets are extended as phases P8-P12 are added.

PYTHON ?= python3
RUFF ?= ruff
MYPY ?= mypy

TOOLCHAIN_DIR := 11-configuration-and-toolchain
MECHANICAL_DIR := 03-mechanical-design-and-manufacturing
POWER_DIR := 04-power-and-energy
EMBEDDED_DIR := 05-embedded-control-and-avionics
PERCEPTION_DIR := 06-perception-and-autonomy
MISSION_DIR := 07-mission-comms-and-hmi

.PHONY: check-toolchain validate lint typecheck test check

check-toolchain:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/check_toolchain.py \
		--output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.md \
		--json-output $(TOOLCHAIN_DIR)/toolchain-verification/toolchain_report.json

validate:
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_traceability.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_baseline.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_architecture.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_mechanical.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_power.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_embedded.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_perception.py
	$(PYTHON) $(TOOLCHAIN_DIR)/scripts/validate_mission.py

lint:
	$(RUFF) check $(TOOLCHAIN_DIR) $(MECHANICAL_DIR) $(POWER_DIR) $(EMBEDDED_DIR) $(PERCEPTION_DIR) $(MISSION_DIR)
	$(RUFF) format --check $(TOOLCHAIN_DIR) $(MECHANICAL_DIR) $(POWER_DIR) $(EMBEDDED_DIR) $(PERCEPTION_DIR) $(MISSION_DIR)

typecheck:
	$(MYPY) --strict $(TOOLCHAIN_DIR)/scripts $(TOOLCHAIN_DIR)/tests $(MECHANICAL_DIR) $(POWER_DIR) $(EMBEDDED_DIR) $(PERCEPTION_DIR) $(MISSION_DIR)

test:
	$(PYTHON) -m pytest $(TOOLCHAIN_DIR)/tests -q

check: check-toolchain validate lint typecheck test
