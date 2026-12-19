/* SPDX-License-Identifier: MIT */
#include "mkr_hal.h"

#include <string.h>

typedef struct {
    mkr_time_us_t now_us;
    bool input[HAL_PIN_COUNT];
    bool output[HAL_PIN_COUNT];
    bool latch_request;
    uint8_t cell_mask;
    bool motor_enabled;
    bool motor_braked;
    float pwm[MKR_JOINT_COUNT];
    uint32_t watchdog_timeout_ms;
    mkr_time_us_t watchdog_last_kick_us;
    uint32_t watchdog_kick_count;
} hal_state_t;

static hal_state_t g_hal;

static bool pin_is_input(hal_pin_t pin)
{
    return (pin == HAL_PIN_ARM_SWITCH_ARMED) || (pin == HAL_PIN_ESTOP_N) ||
           (pin == HAL_PIN_SOC_HEARTBEAT) || (pin == HAL_PIN_TAMPER_N) ||
           (pin == HAL_PIN_BAY_CLOSED_N) || (pin == HAL_PIN_LATCH_RAIL_SENSE);
}

void hal_init(void)
{
    size_t index = 0u;

    (void)memset(&g_hal, 0, sizeof(g_hal));
    g_hal.input[HAL_PIN_ARM_SWITCH_ARMED] = false;
    g_hal.input[HAL_PIN_ESTOP_N] = true;
    g_hal.input[HAL_PIN_SOC_HEARTBEAT] = false;
    g_hal.input[HAL_PIN_TAMPER_N] = true;
    g_hal.input[HAL_PIN_BAY_CLOSED_N] = true;
    g_hal.motor_braked = true;
    g_hal.output[HAL_PIN_MOTOR_BRAKE] = true;
    g_hal.watchdog_timeout_ms = MKR_WATCHDOG_TIMEOUT_MS;
    g_hal.watchdog_last_kick_us = 0u;
    g_hal.watchdog_kick_count = 0u;
    for (index = 0u; index < MKR_JOINT_COUNT; ++index) {
        g_hal.pwm[index] = 0.0f;
    }
}

mkr_time_us_t hal_now_us(void)
{
    return g_hal.now_us;
}

void hal_advance_us(uint64_t delta_us)
{
    g_hal.now_us += delta_us;
}

bool hal_read_pin(hal_pin_t pin)
{
    if ((unsigned)pin >= (unsigned)HAL_PIN_COUNT) {
        return false;
    }
    if (pin == HAL_PIN_LATCH_RAIL_SENSE) {
        return g_hal.latch_request && g_hal.input[HAL_PIN_ARM_SWITCH_ARMED];
    }
    if (pin_is_input(pin)) {
        return g_hal.input[pin];
    }
    return g_hal.output[pin];
}

void hal_write_pin(hal_pin_t pin, bool level)
{
    if (((unsigned)pin >= (unsigned)HAL_PIN_COUNT) || pin_is_input(pin)) {
        return;
    }
    g_hal.output[pin] = level;
}

void hal_sim_set_input(hal_pin_t pin, bool level)
{
    if (((unsigned)pin < (unsigned)HAL_PIN_COUNT) && pin_is_input(pin)) {
        g_hal.input[pin] = level;
    }
}

bool hal_latch_enable_set(bool enabled)
{
    g_hal.latch_request = enabled;
    g_hal.output[HAL_PIN_LATCH_ENABLE] = enabled;
    return true;
}

bool hal_latch_rail_powered(void)
{
    return g_hal.latch_request && g_hal.input[HAL_PIN_ARM_SWITCH_ARMED];
}

bool hal_set_cell_driver(uint8_t cell, bool enabled)
{
    uint8_t bit = 0u;

    if (cell >= (uint8_t)MKR_CELL_COUNT) {
        return false;
    }
    bit = (uint8_t)(1u << cell);
    if (!enabled) {
        g_hal.cell_mask = (uint8_t)(g_hal.cell_mask & (uint8_t)~bit);
        return true;
    }
    if ((g_hal.cell_mask != 0u) && (g_hal.cell_mask != bit)) {
        return false;
    }
    g_hal.cell_mask = bit;
    return true;
}

uint8_t hal_active_cell_mask(void)
{
    return g_hal.cell_mask;
}

void hal_motor_set_enabled(bool enabled)
{
    g_hal.motor_enabled = enabled;
    g_hal.output[HAL_PIN_MOTOR_ENABLE] = enabled;
}

bool hal_motor_enabled(void)
{
    return g_hal.motor_enabled;
}

void hal_motor_set_brake(bool braked)
{
    g_hal.motor_braked = braked;
    g_hal.output[HAL_PIN_MOTOR_BRAKE] = braked;
}

bool hal_motor_braked(void)
{
    return g_hal.motor_braked;
}

void hal_motor_set_pwm(uint8_t joint, float duty)
{
    if (joint < (uint8_t)MKR_JOINT_COUNT) {
        g_hal.pwm[joint] = mkr_clampf(duty, -1.0f, 1.0f);
    }
}

float hal_motor_get_pwm(uint8_t joint)
{
    if (joint >= (uint8_t)MKR_JOINT_COUNT) {
        return 0.0f;
    }
    return g_hal.pwm[joint];
}

void hal_watchdog_set_timeout_ms(uint32_t timeout_ms)
{
    g_hal.watchdog_timeout_ms = timeout_ms;
}

void hal_watchdog_kick(void)
{
    g_hal.watchdog_last_kick_us = g_hal.now_us;
    g_hal.watchdog_kick_count += 1u;
}

uint32_t hal_watchdog_kick_count(void)
{
    return g_hal.watchdog_kick_count;
}

bool hal_watchdog_expired(void)
{
    mkr_time_us_t timeout_us = (mkr_time_us_t)g_hal.watchdog_timeout_ms * 1000u;
    return (g_hal.now_us - g_hal.watchdog_last_kick_us) >= timeout_us;
}
