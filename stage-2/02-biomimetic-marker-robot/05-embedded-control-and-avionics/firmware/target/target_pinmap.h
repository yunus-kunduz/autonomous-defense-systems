/* SPDX-License-Identifier: MIT
 * Project 02 target pin map - STM32H743/H747-class MCU (LQFP176 baseline).
 *
 * This header is design intent for the HW-MCU board. It is not a CubeMX
 * project: vendor startup, clock-tree and board-support files are provided by
 * the target integration flow when the ARM toolchain and STM32CubeH7 package
 * are available. No target binary has been built or run in P5.
 */
#ifndef MKR_TARGET_PINMAP_H
#define MKR_TARGET_PINMAP_H

/* GPIO port indices used by hal_target_stm32h7.c. */
#define MKR_GPIO_PORT_A 0u
#define MKR_GPIO_PORT_B 1u
#define MKR_GPIO_PORT_C 2u
#define MKR_GPIO_PORT_D 3u

/* Safety and handshake inputs (GPIOA, inputs with defined pulls). */
#define MKR_PIN_ARM_SWITCH_ARMED_PORT MKR_GPIO_PORT_A
#define MKR_PIN_ARM_SWITCH_ARMED_PIN 0u /* PA0, pull-down, physical arm switch pole A */
#define MKR_PIN_ESTOP_N_PORT MKR_GPIO_PORT_A
#define MKR_PIN_ESTOP_N_PIN 1u /* PA1, pull-up, dual-channel E-stop loop sense */
#define MKR_PIN_SOC_HEARTBEAT_PORT MKR_GPIO_PORT_A
#define MKR_PIN_SOC_HEARTBEAT_PIN 2u /* PA2, SoC 10 Hz heartbeat/ownership square wave */
#define MKR_PIN_TAMPER_N_PORT MKR_GPIO_PORT_A
#define MKR_PIN_TAMPER_N_PIN 3u /* PA3, backup-domain tamper latch, active low */
#define MKR_PIN_BAY_CLOSED_N_PORT MKR_GPIO_PORT_A
#define MKR_PIN_BAY_CLOSED_N_PIN 4u /* PA4, service/payload bay seal switch, active low */
#define MKR_PIN_LATCH_RAIL_SENSE_PORT MKR_GPIO_PORT_A
#define MKR_PIN_LATCH_RAIL_SENSE_PIN 5u /* PA5, divided VLATCH continuity/voltage sense */

/* Discrete outputs (GPIOB). */
#define MKR_PIN_MOTOR_ENABLE_PORT MKR_GPIO_PORT_B
#define MKR_PIN_MOTOR_ENABLE_PIN 0u /* PB0, motor driver enable request */
#define MKR_PIN_MOTOR_BRAKE_PORT MKR_GPIO_PORT_B
#define MKR_PIN_MOTOR_BRAKE_PIN 1u /* PB1, active-high dynamic brake request */
#define MKR_PIN_LATCH_ENABLE_PORT MKR_GPIO_PORT_B
#define MKR_PIN_LATCH_ENABLE_PIN 2u /* PB2, MCU side of hardware latch-rail AND gate */
#define MKR_PIN_PRECHARGE_ENABLE_PORT MKR_GPIO_PORT_B
#define MKR_PIN_PRECHARGE_ENABLE_PIN 3u /* PB3, BMS precharge request */
#define MKR_PIN_CONTACTOR_CLOSE_PORT MKR_GPIO_PORT_B
#define MKR_PIN_CONTACTOR_CLOSE_PIN 4u /* PB4, main contactor close request */
#define MKR_PIN_STATUS_LED_PORT MKR_GPIO_PORT_B
#define MKR_PIN_STATUS_LED_PIN 5u /* PB5, visible status indicator */

/* One-hot payload cell select, low byte of GPIOD output data register. */
#define MKR_CELL_DRIVER_PORT MKR_GPIO_PORT_D
#define MKR_CELL_DRIVER_FIRST_PIN 0u
#define MKR_CELL_DRIVER_PIN_COUNT 8u
#define MKR_CELL_DRIVER_MASK 0x00FFu

/* 18 joint PWM compare channels: six timers x three channels plus one timer
 * pair for the last three joints. Timer base addresses follow STM32H7. */
#define MKR_PWM_TIMER_COUNT 7u
#define MKR_PWM_CHANNELS_PER_TIMER 4u
#define MKR_PWM_TIMER_ARR 8399u /* 20 kHz center-aligned equivalent at 168 MHz timer clock */

#endif /* MKR_TARGET_PINMAP_H */
