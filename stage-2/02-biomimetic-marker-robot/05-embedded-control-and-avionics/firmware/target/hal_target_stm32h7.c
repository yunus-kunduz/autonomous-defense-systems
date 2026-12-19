/* SPDX-License-Identifier: MIT
 * Project 02 target HAL mapping - STM32H743/H747-class MCU.
 *
 * This file is the target-side implementation of mkr_hal.h. It maps the
 * platform-independent HAL calls to STM32H7 memory-mapped GPIO, timer, IWDG
 * and DWT registers. It is design intent for the HW-MCU board and has NOT
 * been compiled with an ARM cross-compiler or run on target hardware in P5
 * (the ARM toolchain and STM32CubeH7 board package are absent; see
 * RISK-018 and the host verification report).
 *
 * Safety rule: only src/payload_gate.c may call hal_latch_enable_set() or
 * hal_set_cell_driver(); no other firmware module may request payload energy.
 */
#include "mkr_hal.h"

#include <stddef.h>
#include <stdint.h>

#include "target_pinmap.h"

#define MKR_RCC_BASE UINT32_C(0x58024400)
#define MKR_RCC_AHB4ENR_OFFSET UINT32_C(0xE0)
#define MKR_RCC_APB1LENR_OFFSET UINT32_C(0xE8)
#define MKR_RCC_APB2ENR_OFFSET UINT32_C(0xF0)
#define MKR_GPIO_BASE UINT32_C(0x58020000)
#define MKR_GPIO_STRIDE UINT32_C(0x0400)
#define MKR_GPIO_MODER_OFFSET UINT32_C(0x00)
#define MKR_GPIO_OSPEEDR_OFFSET UINT32_C(0x08)
#define MKR_GPIO_PUPDR_OFFSET UINT32_C(0x0C)
#define MKR_GPIO_IDR_OFFSET UINT32_C(0x10)
#define MKR_GPIO_ODR_OFFSET UINT32_C(0x14)

#define MKR_IWDG_BASE UINT32_C(0x58004800)
#define MKR_IWDG_KR_OFFSET UINT32_C(0x00)
#define MKR_IWDG_PR_OFFSET UINT32_C(0x04)
#define MKR_IWDG_RLR_OFFSET UINT32_C(0x08)
#define MKR_IWDG_SR_OFFSET UINT32_C(0x0C)
#define MKR_IWDG_KEY_UNLOCK UINT32_C(0x5555)
#define MKR_IWDG_KEY_START UINT32_C(0xCCCC)
#define MKR_IWDG_KEY_RELOAD UINT32_C(0xAAAA)
#define MKR_IWDG_PRESCALER_DIV64 UINT32_C(4)
#define MKR_IWDG_CLOCK_HZ UINT32_C(32000)
#define MKR_IWDG_TICK_HZ (MKR_IWDG_CLOCK_HZ / UINT32_C(64))

#define MKR_DEMCR_ADDR UINT32_C(0xE000EDFC)
#define MKR_DWT_CTRL_ADDR UINT32_C(0xE0001000)
#define MKR_DWT_CYCCNT_ADDR UINT32_C(0xE0001004)
#define MKR_DEMCR_TRCENA UINT32_C(0x01000000)
#define MKR_DWT_CTRL_CYCCNTENA UINT32_C(0x00000001)
#define MKR_CPU_CYCLES_PER_US UINT32_C(480)

#define MKR_TIMER_BASE_COUNT 7u
#define MKR_TIMER_CR1_OFFSET UINT32_C(0x00)
#define MKR_TIMER_EGR_OFFSET UINT32_C(0x14)
#define MKR_TIMER_CCMR1_OFFSET UINT32_C(0x18)
#define MKR_TIMER_CCMR2_OFFSET UINT32_C(0x1C)
#define MKR_TIMER_CCER_OFFSET UINT32_C(0x20)
#define MKR_TIMER_PSC_OFFSET UINT32_C(0x28)
#define MKR_TIMER_ARR_OFFSET UINT32_C(0x2C)
#define MKR_TIMER_BDTR_OFFSET UINT32_C(0x44)
#define MKR_TIMER_CCR1_OFFSET UINT32_C(0x34)
#define MKR_TIMER_CCR_STRIDE UINT32_C(0x04)
#define MKR_TIMER_CR1_CEN UINT32_C(0x0001)
#define MKR_TIMER_CR1_ARPE UINT32_C(0x0080)
#define MKR_TIMER_EGR_UG UINT32_C(0x0001)
#define MKR_TIMER_CCMR_OCM_PWM1 UINT32_C(0x0060)
#define MKR_TIMER_CCMR_OCPE UINT32_C(0x0008)
#define MKR_TIMER_CCER_CCE UINT32_C(0x0001)
#define MKR_TIMER_BDTR_MOE UINT32_C(0x8000)
#define MKR_TIMER_ADVANCED_COUNT 2u

static const uint32_t k_timer_base[MKR_TIMER_BASE_COUNT] = {
    UINT32_C(0x40010000), /* TIM1 */
    UINT32_C(0x40010400), /* TIM8 */
    UINT32_C(0x40000000), /* TIM2 */
    UINT32_C(0x40000400), /* TIM3 */
    UINT32_C(0x40000800), /* TIM4 */
    UINT32_C(0x40000C00), /* TIM5 */
    UINT32_C(0x40014000)  /* TIM15 */
};

static float g_motor_pwm[MKR_JOINT_COUNT];
static uint8_t g_active_cell_mask;
static uint32_t g_watchdog_timeout_ms;
static uint32_t g_watchdog_kick_count;
static mkr_time_us_t g_watchdog_last_kick_us;
static mkr_time_us_t g_now_us;
static uint32_t g_last_cycles;
static uint32_t g_cycle_remainder;
static bool g_initialized;
/* Sticky record that a reverse command was refused because the pin map has no
 * motor direction channel. Read by debugger/latched-fault integration later. */
static bool g_motor_direction_fault;

static volatile uint32_t *reg32(uint32_t address)
{
    return (volatile uint32_t *)(uintptr_t)address;
}

static volatile uint32_t *gpio_reg(uint32_t port, uint32_t offset)
{
    return reg32(MKR_GPIO_BASE + (port * MKR_GPIO_STRIDE) + offset);
}

static void gpio_clock_enable(uint32_t port)
{
    volatile uint32_t *enr = reg32(MKR_RCC_BASE + MKR_RCC_AHB4ENR_OFFSET);
    *enr = *enr | (UINT32_C(1) << port);
}

static void gpio_configure_input(uint32_t port, uint32_t pin, bool pull_up)
{
    volatile uint32_t *moder = gpio_reg(port, MKR_GPIO_MODER_OFFSET);
    volatile uint32_t *pupdr = gpio_reg(port, MKR_GPIO_PUPDR_OFFSET);
    uint32_t shift = pin * 2u;

    *moder = *moder & ~(UINT32_C(3) << shift);
    *pupdr = *pupdr & ~(UINT32_C(3) << shift);
    *pupdr = *pupdr | ((pull_up ? UINT32_C(1) : UINT32_C(2)) << shift);
}

static void gpio_configure_output(uint32_t port, uint32_t pin)
{
    volatile uint32_t *moder = gpio_reg(port, MKR_GPIO_MODER_OFFSET);
    volatile uint32_t *pupdr = gpio_reg(port, MKR_GPIO_PUPDR_OFFSET);
    volatile uint32_t *ospeedr = gpio_reg(port, MKR_GPIO_OSPEEDR_OFFSET);
    uint32_t shift = pin * 2u;

    *moder = (*moder & ~(UINT32_C(3) << shift)) | (UINT32_C(1) << shift);
    *pupdr = *pupdr & ~(UINT32_C(3) << shift);
    *ospeedr = *ospeedr & ~(UINT32_C(3) << shift);
}

static bool pin_map(hal_pin_t pin, uint32_t *port, uint32_t *bit)
{
    bool mapped = true;

    switch (pin) {
    case HAL_PIN_ARM_SWITCH_ARMED:
        *port = MKR_PIN_ARM_SWITCH_ARMED_PORT;
        *bit = MKR_PIN_ARM_SWITCH_ARMED_PIN;
        break;
    case HAL_PIN_ESTOP_N:
        *port = MKR_PIN_ESTOP_N_PORT;
        *bit = MKR_PIN_ESTOP_N_PIN;
        break;
    case HAL_PIN_SOC_HEARTBEAT:
        *port = MKR_PIN_SOC_HEARTBEAT_PORT;
        *bit = MKR_PIN_SOC_HEARTBEAT_PIN;
        break;
    case HAL_PIN_TAMPER_N:
        *port = MKR_PIN_TAMPER_N_PORT;
        *bit = MKR_PIN_TAMPER_N_PIN;
        break;
    case HAL_PIN_BAY_CLOSED_N:
        *port = MKR_PIN_BAY_CLOSED_N_PORT;
        *bit = MKR_PIN_BAY_CLOSED_N_PIN;
        break;
    case HAL_PIN_LATCH_RAIL_SENSE:
        *port = MKR_PIN_LATCH_RAIL_SENSE_PORT;
        *bit = MKR_PIN_LATCH_RAIL_SENSE_PIN;
        break;
    case HAL_PIN_MOTOR_ENABLE:
        *port = MKR_PIN_MOTOR_ENABLE_PORT;
        *bit = MKR_PIN_MOTOR_ENABLE_PIN;
        break;
    case HAL_PIN_MOTOR_BRAKE:
        *port = MKR_PIN_MOTOR_BRAKE_PORT;
        *bit = MKR_PIN_MOTOR_BRAKE_PIN;
        break;
    case HAL_PIN_LATCH_ENABLE:
        *port = MKR_PIN_LATCH_ENABLE_PORT;
        *bit = MKR_PIN_LATCH_ENABLE_PIN;
        break;
    case HAL_PIN_PRECHARGE_ENABLE:
        *port = MKR_PIN_PRECHARGE_ENABLE_PORT;
        *bit = MKR_PIN_PRECHARGE_ENABLE_PIN;
        break;
    case HAL_PIN_CONTACTOR_CLOSE:
        *port = MKR_PIN_CONTACTOR_CLOSE_PORT;
        *bit = MKR_PIN_CONTACTOR_CLOSE_PIN;
        break;
    case HAL_PIN_STATUS_LED:
        *port = MKR_PIN_STATUS_LED_PORT;
        *bit = MKR_PIN_STATUS_LED_PIN;
        break;
    case HAL_PIN_COUNT:
    default:
        *port = 0u;
        *bit = 0u;
        mapped = false;
        break;
    }
    return mapped;
}

static void timer_clock_enable(uint32_t timer)
{
    /* TIM1/TIM8 (APB2 bits 0-1), TIM2-TIM5 (APB1L bits 0-3), TIM15 (APB2 bit 16). */
    if (timer < MKR_TIMER_ADVANCED_COUNT) {
        *reg32(MKR_RCC_BASE + MKR_RCC_APB2ENR_OFFSET) |= UINT32_C(1) << timer;
    } else if (timer == 6u) {
        *reg32(MKR_RCC_BASE + MKR_RCC_APB2ENR_OFFSET) |= UINT32_C(1) << 16u;
    } else {
        *reg32(MKR_RCC_BASE + MKR_RCC_APB1LENR_OFFSET) |= UINT32_C(1) << (timer - 2u);
    }
}

static void timer_configure_channel(uint32_t base, uint32_t channel)
{
    uint32_t ccmr_offset = (channel < 2u) ? MKR_TIMER_CCMR1_OFFSET : MKR_TIMER_CCMR2_OFFSET;
    uint32_t shift = (channel % 2u) * 8u;
    volatile uint32_t *ccmr = reg32(base + ccmr_offset);

    /* PWM mode 1 (OCxM = 110) with output compare preload (OCxPE). */
    *ccmr = *ccmr | (MKR_TIMER_CCMR_OCM_PWM1 << shift) | (MKR_TIMER_CCMR_OCPE << shift);
    *reg32(base + MKR_TIMER_CCER_OFFSET) |= MKR_TIMER_CCER_CCE << (channel * 4u);
}

static void timer_pwm_init(uint32_t timer)
{
    uint32_t base = k_timer_base[timer];
    uint32_t channel = 0u;

    timer_clock_enable(timer);
    *reg32(base + MKR_TIMER_PSC_OFFSET) = 0u;
    *reg32(base + MKR_TIMER_ARR_OFFSET) = MKR_PWM_TIMER_ARR;
    for (channel = 0u; channel < 3u; ++channel) {
        timer_configure_channel(base, channel);
    }
    if (timer < MKR_TIMER_ADVANCED_COUNT) {
        *reg32(base + MKR_TIMER_BDTR_OFFSET) |= MKR_TIMER_BDTR_MOE;
    }
    *reg32(base + MKR_TIMER_EGR_OFFSET) = MKR_TIMER_EGR_UG;
    *reg32(base + MKR_TIMER_CR1_OFFSET) |= MKR_TIMER_CR1_ARPE | MKR_TIMER_CR1_CEN;

    /* TODO(FWR-HAL-DIR): target_pinmap.h defines no PWM GPIO alternate-function
     * pins, so the timer channels are configured but not routed to pads. Add
     * the AF pin definitions (and AFRL/AFRH programming) when the board pin
     * map is released; do not guess pin numbers here. */
}

static void pwm_write(uint8_t joint, float duty)
{
    uint32_t timer = (uint32_t)joint / 3u;
    uint32_t channel = (uint32_t)joint % 3u;
    uint32_t compare = 0u;
    volatile uint32_t *ccr = NULL;

    if (timer >= MKR_TIMER_BASE_COUNT) {
        return;
    }
    /* Signed HAL contract: magnitude goes to the compare register. */
    compare = (uint32_t)(mkr_absf(duty) * (float)MKR_PWM_TIMER_ARR);
    ccr = reg32(k_timer_base[timer] + MKR_TIMER_CCR1_OFFSET + (channel * MKR_TIMER_CCR_STRIDE));
    *ccr = compare;
    if (duty < 0.0f) {
        /* No motor direction pin or driver direction field exists in the
         * target pin map. Driving the magnitude anyway would move the joint
         * the wrong way, so refuse the reverse request (CCR = 0) and record a
         * direction fault until the hardware channel is defined. */
        *ccr = 0u;
        g_motor_direction_fault = true;
    }
}

void hal_init(void)
{
    size_t index = 0u;

    g_initialized = false;
    g_active_cell_mask = 0u;
    g_watchdog_kick_count = 0u;
    g_watchdog_last_kick_us = 0u;
    g_now_us = 0u;
    g_last_cycles = 0u;
    g_cycle_remainder = 0u;
    g_motor_direction_fault = false;

    for (index = 0u; index < (size_t)MKR_GPIO_PORT_D + 1u; ++index) {
        gpio_clock_enable((uint32_t)index);
    }

    gpio_configure_input(MKR_PIN_ARM_SWITCH_ARMED_PORT, MKR_PIN_ARM_SWITCH_ARMED_PIN, false);
    gpio_configure_input(MKR_PIN_ESTOP_N_PORT, MKR_PIN_ESTOP_N_PIN, true);
    gpio_configure_input(MKR_PIN_SOC_HEARTBEAT_PORT, MKR_PIN_SOC_HEARTBEAT_PIN, false);
    gpio_configure_input(MKR_PIN_TAMPER_N_PORT, MKR_PIN_TAMPER_N_PIN, true);
    gpio_configure_input(MKR_PIN_BAY_CLOSED_N_PORT, MKR_PIN_BAY_CLOSED_N_PIN, true);
    gpio_configure_input(MKR_PIN_LATCH_RAIL_SENSE_PORT, MKR_PIN_LATCH_RAIL_SENSE_PIN, false);

    gpio_configure_output(MKR_PIN_MOTOR_ENABLE_PORT, MKR_PIN_MOTOR_ENABLE_PIN);
    gpio_configure_output(MKR_PIN_MOTOR_BRAKE_PORT, MKR_PIN_MOTOR_BRAKE_PIN);
    gpio_configure_output(MKR_PIN_LATCH_ENABLE_PORT, MKR_PIN_LATCH_ENABLE_PIN);
    gpio_configure_output(MKR_PIN_PRECHARGE_ENABLE_PORT, MKR_PIN_PRECHARGE_ENABLE_PIN);
    gpio_configure_output(MKR_PIN_CONTACTOR_CLOSE_PORT, MKR_PIN_CONTACTOR_CLOSE_PIN);
    gpio_configure_output(MKR_PIN_STATUS_LED_PORT, MKR_PIN_STATUS_LED_PIN);

    /* Safe reset levels: motor disabled and braked, latch rail off, contactor
     * open, precharge off, all cell drivers off, status LED off. */
    hal_write_pin(HAL_PIN_MOTOR_ENABLE, false);
    hal_write_pin(HAL_PIN_MOTOR_BRAKE, true);
    hal_write_pin(HAL_PIN_LATCH_ENABLE, false);
    hal_write_pin(HAL_PIN_PRECHARGE_ENABLE, false);
    hal_write_pin(HAL_PIN_CONTACTOR_CLOSE, false);
    hal_write_pin(HAL_PIN_STATUS_LED, false);
    /* The eight one-hot cell-select lines are GPIO outputs, not inputs. */
    for (index = 0u; index < (size_t)MKR_CELL_DRIVER_PIN_COUNT; ++index) {
        gpio_configure_output(MKR_CELL_DRIVER_PORT,
                              MKR_CELL_DRIVER_FIRST_PIN + (uint32_t)index);
    }
    *gpio_reg(MKR_CELL_DRIVER_PORT, MKR_GPIO_ODR_OFFSET) =
        *gpio_reg(MKR_CELL_DRIVER_PORT, MKR_GPIO_ODR_OFFSET) &
        ~((uint32_t)MKR_CELL_DRIVER_MASK);
    /* PWM timers actually addressed by pwm_write (joint / 3 = 0..5). */
    for (index = 0u; index < 6u; ++index) {
        timer_pwm_init((uint32_t)index);
    }
    for (index = 0u; index < (size_t)MKR_JOINT_COUNT; ++index) {
        g_motor_pwm[index] = 0.0f;
        pwm_write((uint8_t)index, 0.0f);
    }

    /* DWT cycle counter for the microsecond timebase. */
    *reg32(MKR_DEMCR_ADDR) = *reg32(MKR_DEMCR_ADDR) | MKR_DEMCR_TRCENA;
    *reg32(MKR_DWT_CYCCNT_ADDR) = 0u;
    *reg32(MKR_DWT_CTRL_ADDR) = *reg32(MKR_DWT_CTRL_ADDR) | MKR_DWT_CTRL_CYCCNTENA;

    g_watchdog_timeout_ms = MKR_WATCHDOG_TIMEOUT_MS;
    hal_watchdog_set_timeout_ms(g_watchdog_timeout_ms);
    hal_watchdog_kick();
    g_initialized = true;
}

mkr_time_us_t hal_now_us(void)
{
    uint32_t cycles;
    uint32_t delta;
    uint64_t total;

    if (!g_initialized) {
        return g_now_us;
    }
    cycles = *reg32(MKR_DWT_CYCCNT_ADDR);
    delta = cycles - g_last_cycles;
    g_last_cycles = cycles;
    total = (uint64_t)delta + (uint64_t)g_cycle_remainder;
    g_now_us += total / (uint64_t)MKR_CPU_CYCLES_PER_US;
    g_cycle_remainder = (uint32_t)(total % (uint64_t)MKR_CPU_CYCLES_PER_US);
    return g_now_us;
}

void hal_advance_us(uint64_t delta_us)
{
    /* Time is hardware-driven on target; the host simulation uses hal_sim.c. */
    (void)delta_us;
}

bool hal_read_pin(hal_pin_t pin)
{
    uint32_t port = 0u;
    uint32_t bit = 0u;
    uint32_t value;

    if (!pin_map(pin, &port, &bit)) {
        return false;
    }
    if ((pin == HAL_PIN_ARM_SWITCH_ARMED) || (pin == HAL_PIN_ESTOP_N) ||
        (pin == HAL_PIN_SOC_HEARTBEAT) || (pin == HAL_PIN_TAMPER_N) ||
        (pin == HAL_PIN_BAY_CLOSED_N) || (pin == HAL_PIN_LATCH_RAIL_SENSE)) {
        value = *gpio_reg(port, MKR_GPIO_IDR_OFFSET);
    } else {
        value = *gpio_reg(port, MKR_GPIO_ODR_OFFSET);
    }
    return ((value >> bit) & 1u) != 0u;
}

void hal_write_pin(hal_pin_t pin, bool level)
{
    uint32_t port = 0u;
    uint32_t bit = 0u;
    volatile uint32_t *odr;

    if (!pin_map(pin, &port, &bit)) {
        return;
    }
    if ((pin == HAL_PIN_ARM_SWITCH_ARMED) || (pin == HAL_PIN_ESTOP_N) ||
        (pin == HAL_PIN_SOC_HEARTBEAT) || (pin == HAL_PIN_TAMPER_N) ||
        (pin == HAL_PIN_BAY_CLOSED_N) || (pin == HAL_PIN_LATCH_RAIL_SENSE)) {
        /* Input pins are read-only; ignore writes from application code. */
        return;
    }
    odr = gpio_reg(port, MKR_GPIO_ODR_OFFSET);
    if (level) {
        *odr = *odr | (UINT32_C(1) << bit);
    } else {
        *odr = *odr & ~(UINT32_C(1) << bit);
    }
}

void hal_sim_set_input(hal_pin_t pin, bool level)
{
    /* Inputs are driven by hardware on target. Simulation injection is only
     * implemented in the host HAL (src/hal_sim.c). */
    (void)pin;
    (void)level;
}

/* Protected: only payload_gate.c may call this function. */
bool hal_latch_enable_set(bool enabled)
{
    hal_write_pin(HAL_PIN_LATCH_ENABLE, enabled);
    return hal_latch_rail_powered();
}

bool hal_latch_rail_powered(void)
{
    return hal_read_pin(HAL_PIN_LATCH_RAIL_SENSE);
}

/* Protected: only payload_gate.c may call this function. */
bool hal_set_cell_driver(uint8_t cell, bool enabled)
{
    uint8_t desired = g_active_cell_mask;
    volatile uint32_t *odr;

    if (cell >= (uint8_t)MKR_CELL_COUNT) {
        return false;
    }
    if (enabled) {
        if ((g_active_cell_mask != 0u) &&
            (g_active_cell_mask != (uint8_t)(UINT8_C(1) << cell))) {
            return false;
        }
        desired = (uint8_t)(UINT8_C(1) << cell);
    } else if ((g_active_cell_mask & (uint8_t)(UINT8_C(1) << cell)) != 0u) {
        desired = (uint8_t)(g_active_cell_mask & ~(uint8_t)(UINT8_C(1) << cell));
    } else {
        desired = g_active_cell_mask;
    }
    odr = gpio_reg(MKR_CELL_DRIVER_PORT, MKR_GPIO_ODR_OFFSET);
    *odr = (*odr & ~((uint32_t)MKR_CELL_DRIVER_MASK)) | (uint32_t)desired;
    g_active_cell_mask = desired;
    return g_active_cell_mask == desired;
}

uint8_t hal_active_cell_mask(void)
{
    return g_active_cell_mask;
}

void hal_motor_set_enabled(bool enabled)
{
    hal_write_pin(HAL_PIN_MOTOR_ENABLE, enabled);
}

bool hal_motor_enabled(void)
{
    return hal_read_pin(HAL_PIN_MOTOR_ENABLE);
}

void hal_motor_set_brake(bool braked)
{
    hal_write_pin(HAL_PIN_MOTOR_BRAKE, braked);
}

bool hal_motor_braked(void)
{
    return hal_read_pin(HAL_PIN_MOTOR_BRAKE);
}

void hal_motor_set_pwm(uint8_t joint, float duty)
{
    if (joint >= (uint8_t)MKR_JOINT_COUNT) {
        return;
    }
    g_motor_pwm[joint] = mkr_clampf(duty, -1.0f, 1.0f);
    pwm_write(joint, g_motor_pwm[joint]);
}

float hal_motor_get_pwm(uint8_t joint)
{
    if (joint >= (uint8_t)MKR_JOINT_COUNT) {
        return 0.0f;
    }
    return g_motor_pwm[joint];
}

void hal_watchdog_set_timeout_ms(uint32_t timeout_ms)
{
    uint32_t ticks;
    uint32_t reload;

    if (timeout_ms == 0u) {
        timeout_ms = 1u;
    }
    g_watchdog_timeout_ms = timeout_ms;
    /* IWDG timeout = (reload + 1) * prescaler / LSI clock. With the 32 kHz LSI
     * and /64 prescaler the tick is 500 Hz (2 ms), so the 12-bit reload covers
     * 2 ms .. 8.192 s. The default 20 ms timeout is 10 ticks (reload = 9). */
    ticks = (timeout_ms * MKR_IWDG_TICK_HZ) / UINT32_C(1000);
    if (ticks == 0u) {
        ticks = 1u;
    }
    reload = (ticks > UINT32_C(4096)) ? UINT32_C(4095) : (ticks - 1u);
    /* PR/RLR are write-protected until 0x5555 is written to KR. */
    *reg32(MKR_IWDG_BASE + MKR_IWDG_KR_OFFSET) = MKR_IWDG_KEY_UNLOCK;
    *reg32(MKR_IWDG_BASE + MKR_IWDG_PR_OFFSET) = MKR_IWDG_PRESCALER_DIV64;
    *reg32(MKR_IWDG_BASE + MKR_IWDG_RLR_OFFSET) = reload;
    while ((*reg32(MKR_IWDG_BASE + MKR_IWDG_SR_OFFSET) &
            (UINT32_C(3))) != 0u) {
        /* Wait for PR/RLR update (bounded by hardware). */
    }
    /* Start the watchdog, then load the configured reload value. Once started
     * the IWDG cannot be stopped; hal_watchdog_kick() must keep refreshing it. */
    *reg32(MKR_IWDG_BASE + MKR_IWDG_KR_OFFSET) = MKR_IWDG_KEY_START;
    *reg32(MKR_IWDG_BASE + MKR_IWDG_KR_OFFSET) = MKR_IWDG_KEY_RELOAD;
}

void hal_watchdog_kick(void)
{
    *reg32(MKR_IWDG_BASE + MKR_IWDG_KR_OFFSET) = MKR_IWDG_KEY_RELOAD;
    g_watchdog_kick_count += 1u;
    g_watchdog_last_kick_us = hal_now_us();
}

uint32_t hal_watchdog_kick_count(void)
{
    return g_watchdog_kick_count;
}

bool hal_watchdog_expired(void)
{
    mkr_time_us_t now = hal_now_us();
    uint64_t timeout_us = (uint64_t)g_watchdog_timeout_ms * UINT64_C(1000);

    if (now < g_watchdog_last_kick_us) {
        return true;
    }
    return ((uint64_t)(now - g_watchdog_last_kick_us)) > timeout_us;
}
