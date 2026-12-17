# P8 embedded C11 baseline build and verification.
#
# Toolchain verified locally: GCC 13.3.0, GNU Make 4.3, gcov 13.3.0.
# Native MATLAB/Simulink and CMake/Ninja are absent; this Makefile is the
# reproducible build entry point for the host/reference baseline.

CC ?= gcc
AR ?= ar
PYTHON ?= python3

STATIC_FLAGS := -std=c11 -Wall -Wextra -Werror -Wpedantic -Wconversion -Wshadow \
	-Wstrict-prototypes -Wmissing-prototypes -Wcast-qual -Wcast-align \
	-Wundef -Wformat=2 -Werror=implicit-function-declaration
ANALYZER_FLAGS ?= -fanalyzer
CFLAGS ?= $(STATIC_FLAGS) -O2 -g $(ANALYZER_FLAGS)
LDFLAGS ?=
LDLIBS ?=

CONFIG_PATH := $(CURDIR)/config/fcc_config.ini
CPPFLAGS ?= -Iinclude -DFCC_TEST_CONFIG_PATH=\"$(CONFIG_PATH)\"

BUILD_DIR ?= build
OBJ_DIR := $(BUILD_DIR)/obj
LIB_SRCS := $(sort $(wildcard src/*.c))
LIB_OBJS := $(patsubst src/%.c,$(OBJ_DIR)/%.o,$(LIB_SRCS))
LIB := $(BUILD_DIR)/libfcc_embedded.a
TEST_SRC := tests/test_fcc_embedded.c
TEST_BIN := $(BUILD_DIR)/fcc_tests
SCENARIO_SRC := tests/fcc_p8_scenarios.c
SCENARIO_BIN := $(BUILD_DIR)/fcc_p8_scenarios
HEADERS := $(wildcard include/fcc/*.h)

.PHONY: all lib test scenario static coverage clean clean-coverage print-flags

all: $(TEST_BIN) $(SCENARIO_BIN)

lib: $(LIB)

$(OBJ_DIR):
	mkdir -p $(OBJ_DIR)

$(OBJ_DIR)/%.o: src/%.c $(HEADERS) | $(OBJ_DIR)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c $< -o $@

$(LIB): $(LIB_OBJS)
	$(AR) rcs $@ $(LIB_OBJS)

$(TEST_BIN): $(TEST_SRC) $(LIB) $(HEADERS)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(TEST_SRC) $(LIB) $(LDFLAGS) $(LDLIBS) -o $@

$(SCENARIO_BIN): $(SCENARIO_SRC) $(LIB) $(HEADERS)
	$(CC) $(CPPFLAGS) $(CFLAGS) $(SCENARIO_SRC) $(LIB) $(LDFLAGS) $(LDLIBS) -o $@

test: all
	./$(TEST_BIN)

scenario: all
	./$(SCENARIO_BIN) "$(CONFIG_PATH)"

static: all
	$(PYTHON) scripts/check_c_rules.py

coverage:
	$(MAKE) clean-coverage
	$(MAKE) BUILD_DIR=build/coverage \
		CFLAGS="$(STATIC_FLAGS) -O0 -g --coverage" \
		LDFLAGS="--coverage" \
		all
	./build/coverage/fcc_tests
	./build/coverage/fcc_p8_scenarios "$(CONFIG_PATH)" > build/coverage/p8_scenarios.json
	gcov -b -c -o build/coverage/obj build/coverage/obj/*.gcda > build/coverage/gcov_stdout.txt
	mv *.gcov build/coverage/
	$(PYTHON) scripts/check_c_rules.py

clean-coverage:
	rm -rf build/coverage

clean:
	rm -rf build

print-flags:
	@printf '%s\n' "$(CFLAGS)"
