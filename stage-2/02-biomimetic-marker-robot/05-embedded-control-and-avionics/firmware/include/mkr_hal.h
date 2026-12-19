/* SPDX-License-Identifier: MIT
 * Project 02 real-time firmware baseline - hardware abstraction layer.
 *
 * The host build uses a deterministic simulated HAL. The target HAL keeps the
 * same API and maps it to STM32H7 peripherals. Only payload_gate.c may request
 * the latch rail or a cell driver; the scanner enforces that rule.
 */
#ifndef MKR_HAL_H
#define MKR_HAL_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "mkr_config.h"
#include "mkr_types.h"

typedef enum {
    HAL_PIN_ARM_SWITCH_ARMED = 0,
    HAL_PIN_ESTOP_N,
    HAL_PIN_SOC_HEARTBEAT,
    HAL_PIN_TAMPER_N,
    HAL_PIN_BAY_CLOSED_N,
    HAL_PIN_LATCH_RAIL_SENSE,
    HAL_PIN_MOTOR_ENABLE,
    HAL_PIN_MOTOR_BRAKE,
    HAL_PIN_LATCH_ENABLE,
    HAL_PIN_PRECHARGE_ENABLE,
    HAL_PIN_CONTACTOR_CLOSE,
    HAL_PIN_STATUS_LED,
    HAL_PIN_COUNT
} hal_pin_t;

void hal_init(void);
mkr_time_us_t hal_now_us(void);
void hal_advance_us(uint64_t delta_us);
bool hal_read_pin(hal_pin_t pin);
void hal_write_pin(hal_pin_t pin, bool level);
void hal_sim_set_input(hal_pin_t pin, bool level);

bool hal_latch_enable_set(bool enabled);
bool hal_latch_rail_powered(void);
bool hal_set_cell_driver(uint8_t cell, bool enabled);
uint8_t hal_active_cell_mask(void);

void hal_motor_set_enabled(bool enabled);
bool hal_motor_enabled(void);
void hal_motor_set_brake(bool braked);
bool hal_motor_braked(void);
/* Signed motor duty in [-1, 1]. The magnitude is the PWM fraction and the sign
 * is the commanded direction: positive drives the joint in its positive-angle
 * direction, negative reverses it. Implementations clamp to [-1, 1]; a HAL that
 * cannot realise a direction must not silently drive the opposite way (see the
 * target HAL direction note). hal_motor_get_pwm returns the last signed value. */
void hal_motor_set_pwm(uint8_t joint, float duty);
float hal_motor_get_pwm(uint8_t joint);

void hal_watchdog_set_timeout_ms(uint32_t timeout_ms);
void hal_watchdog_kick(void);
uint32_t hal_watchdog_kick_count(void);
bool hal_watchdog_expired(void);

#endif /* MKR_HAL_H */
