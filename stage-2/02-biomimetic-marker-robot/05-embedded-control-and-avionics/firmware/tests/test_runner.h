/* SPDX-License-Identifier: MIT */
#ifndef MKR_TEST_RUNNER_H
#define MKR_TEST_RUNNER_H

void test_scheduler_basic(void);
void test_scheduler_deadline_budget(void);
void test_watchdog_service(void);
void test_crc_vectors(void);
void test_log_capacity_and_corruption(void);
void test_config_store_validation(void);
void test_config_store_atomic_commit(void);
void test_bms_crc_and_ingest(void);
void test_bms_state_flow(void);
void test_bms_faults_and_service(void);
void test_bms_telemetry_loss(void);
void test_bms_discharge_requires_contactor(void);
void test_ipc_codec(void);
void test_ipc_validation(void);
void test_ipc_heartbeat(void);
void test_gait_ik_fk(void);
void test_gait_plan_and_margin(void);
void test_gait_invalid_inputs(void);
void test_motor_limits_and_step(void);
void test_motor_faults_and_reset(void);
void test_motor_per_joint_limits(void);
void test_motor_signed_pwm_to_hal(void);
void test_pg_interlock_table(void);
void test_pg_happy_path_and_fresh_arm(void);
void test_pg_arm_guards(void);
void test_pg_site_and_approval_guards(void);
void test_pg_release_ready_no_actuation_on_loss(void);
void test_pg_confirmation_faults(void);
void test_pg_tamper_fault_and_reset(void);
void test_pg_stale_confirmation_denied(void);
void test_app_boot_and_scheduler(void);
void test_app_active_soc_and_bms(void);
void test_app_estop_and_tamper(void);
void test_app_watchdog_fault(void);
void test_app_bay_seal_recovers(void);

#endif /* MKR_TEST_RUNNER_H */
