/* SPDX-License-Identifier: MIT
 * Host unit and integration tests for the Project 02 P5 firmware baseline.
 * These are host-compiled reference tests, not target, HIL, bench, or field
 * evidence.
 */
#include <stdio.h>

#include "test_runner.h"
#include "test_support.h"

uint32_t g_checks = 0u;
uint32_t g_failures = 0u;
const char *g_current_test = "";

static unsigned int run_test(const char *name, void (*fn)(void))
{
    uint32_t before_failures = g_failures;

    g_current_test = name;
    fn();
    if (g_failures == before_failures) {
        (void)printf("PASS %s\n", name);
        return 0u;
    }
    (void)printf("FAIL %s\n", name);
    return 1u;
}

int main(void)
{
    unsigned int failed_tests = 0u;

#define RUN(fn) failed_tests += run_test(#fn, fn)
    RUN(test_scheduler_basic);
    RUN(test_scheduler_deadline_budget);
    RUN(test_watchdog_service);
    RUN(test_crc_vectors);
    RUN(test_log_capacity_and_corruption);
    RUN(test_config_store_validation);
    RUN(test_config_store_atomic_commit);
    RUN(test_bms_crc_and_ingest);
    RUN(test_bms_state_flow);
    RUN(test_bms_faults_and_service);
    RUN(test_bms_telemetry_loss);
    RUN(test_ipc_codec);
    RUN(test_ipc_validation);
    RUN(test_ipc_heartbeat);
    RUN(test_gait_ik_fk);
    RUN(test_gait_plan_and_margin);
    RUN(test_gait_invalid_inputs);
    RUN(test_motor_limits_and_step);
    RUN(test_motor_faults_and_reset);
    RUN(test_pg_interlock_table);
    RUN(test_pg_happy_path_and_fresh_arm);
    RUN(test_pg_arm_guards);
    RUN(test_pg_site_and_approval_guards);
    RUN(test_pg_release_ready_no_actuation_on_loss);
    RUN(test_pg_confirmation_faults);
    RUN(test_pg_tamper_fault_and_reset);
    RUN(test_app_boot_and_scheduler);
    RUN(test_app_active_soc_and_bms);
    RUN(test_app_estop_and_tamper);
    RUN(test_app_watchdog_fault);
    RUN(test_bms_discharge_requires_contactor);
    RUN(test_motor_per_joint_limits);
    RUN(test_motor_signed_pwm_to_hal);
    RUN(test_pg_stale_confirmation_denied);
    RUN(test_app_bay_seal_recovers);
#undef RUN

    (void)printf("TEST_SUMMARY checks=%u failures=%u failed_tests=%u\n", g_checks, g_failures,
                 failed_tests);
    return (g_failures == 0u) ? 0 : 1;
}
