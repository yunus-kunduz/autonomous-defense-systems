.PHONY: help format lint typecheck test mutation check install-dev

PYTHON ?= python3
RUFF ?= ruff
PYTEST ?= pytest
MYPY ?= mypy
MUTMUT ?= mutmut
COV ?= --cov --cov-report=term-missing --cov-fail-under=90

help:
	@echo "Targets:"
	@echo "  install-dev  Install all packages with test/lint dependencies"
	@echo "  format       Format Python files with Ruff"
	@echo "  lint         Run Ruff checks and formatting verification"
	@echo "  typecheck    Run strict mypy checks for all Python packages"
	@echo "  test         Run unit tests with coverage for all projects"
	@echo "  mutation     Run the manual mutation-testing target (mutmut)"
	@echo "  check        Run lint, typecheck, and test"

install-dev:
	$(PYTHON) -m pip install -e "stage-1/01-autonomous-ibvs-uav[dev]"
	$(PYTHON) -m pip install -e "stage-1/02-helmet-cuas-net-launcher[dev]"
	$(PYTHON) -m pip install -e "stage-1/03-autonomous-ground-patrol-ugv[dev]"
	$(PYTHON) -m pip install -e "stage-1/04-passive-rf-perimeter[dev]"
	$(PYTHON) -m pip install -e "stage-1/05-navigation-integrity-monitor[dev]"
	$(PYTHON) -m pip install -e "stage-1/06-passive-timing-integrity-monitor[dev]"
	$(PYTHON) -m pip install -e "stage-1/07-passive-acoustic-bearing-monitor[dev]"
	$(PYTHON) -m pip install -e "stage-1/08-passive-magnetic-heading-monitor[dev]"
	$(PYTHON) -m pip install -e "stage-1/09-passive-altitude-integrity-monitor[dev]"
	$(PYTHON) -m pip install -e "stage-1/10-passive-attitude-integrity-monitor[dev]"

format:
	$(RUFF) format .

lint:
	$(RUFF) check .
	$(RUFF) format --check .

typecheck:
	cd stage-1/01-autonomous-ibvs-uav && $(MYPY) src/ibvs_uav
	cd stage-1/02-helmet-cuas-net-launcher && $(MYPY) src/helmet_cuas
	cd stage-1/03-autonomous-ground-patrol-ugv && $(MYPY) src/patrol_ugv src/sim_patrol.py src/hardware_patrol.py
	cd stage-1/04-passive-rf-perimeter && $(MYPY) src/rf_perimeter src/sim_perimeter.py src/gateway_perimeter.py
	cd stage-1/05-navigation-integrity-monitor && $(MYPY) src/nav_integrity src/sim_nav_integrity.py
	cd stage-1/06-passive-timing-integrity-monitor && $(MYPY) src/timing_integrity src/sim_timing_integrity.py
	cd stage-1/07-passive-acoustic-bearing-monitor && $(MYPY) src/acoustic_bearing src/sim_acoustic_bearing.py
	cd stage-1/08-passive-magnetic-heading-monitor && $(MYPY) src/magnetic_heading src/sim_magnetic_heading.py
	cd stage-1/09-passive-altitude-integrity-monitor && $(MYPY) src/altitude_integrity src/sim_altitude_integrity.py
	cd stage-1/10-passive-attitude-integrity-monitor && $(MYPY) src/attitude_integrity src/sim_attitude_integrity.py

test:
	cd stage-1/01-autonomous-ibvs-uav && $(PYTEST) $(COV)
	cd stage-1/02-helmet-cuas-net-launcher && $(PYTEST) $(COV)
	cd stage-1/03-autonomous-ground-patrol-ugv && $(PYTEST) $(COV)
	cd stage-1/04-passive-rf-perimeter && $(PYTEST) $(COV)
	cd stage-1/05-navigation-integrity-monitor && $(PYTEST) $(COV)
	cd stage-1/06-passive-timing-integrity-monitor && $(PYTEST) $(COV)
	cd stage-1/07-passive-acoustic-bearing-monitor && $(PYTEST) $(COV)
	cd stage-1/08-passive-magnetic-heading-monitor && $(PYTEST) $(COV)
	cd stage-1/09-passive-altitude-integrity-monitor && $(PYTEST) $(COV)
	cd stage-1/10-passive-attitude-integrity-monitor && $(PYTEST) $(COV)

mutation:
	cd stage-1/01-autonomous-ibvs-uav && $(MUTMUT) run
	cd stage-1/02-helmet-cuas-net-launcher && $(MUTMUT) run
	cd stage-1/03-autonomous-ground-patrol-ugv && $(MUTMUT) run
	cd stage-1/04-passive-rf-perimeter && $(MUTMUT) run
	cd stage-1/05-navigation-integrity-monitor && $(MUTMUT) run
	cd stage-1/06-passive-timing-integrity-monitor && $(MUTMUT) run
	cd stage-1/07-passive-acoustic-bearing-monitor && $(MUTMUT) run
	cd stage-1/08-passive-magnetic-heading-monitor && $(MUTMUT) run
	cd stage-1/09-passive-altitude-integrity-monitor && $(MUTMUT) run
	cd stage-1/10-passive-attitude-integrity-monitor && $(MUTMUT) run

check: lint typecheck test
