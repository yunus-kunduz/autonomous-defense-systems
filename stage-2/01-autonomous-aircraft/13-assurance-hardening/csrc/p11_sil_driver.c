/*
 * P11 host P3-P7-to-P8 software-in-the-loop bridge driver.
 *
 * Fixed-frame binary protocol over stdin/stdout. Input frame: 48 bytes.
 * Output frame: 56 bytes. All integer and IEEE-754 float fields are
 * little-endian. The driver links the P8 static flight-software library and
 * runs fcc_system_step for each frame. It is a host/reference component SIL
 * harness, not target hardware, not HIL, and not a certified implementation.
 */

#include "fcc/fcc_system.h"

#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define P11_INPUT_MAGIC 0x50313153u
#define P11_OUTPUT_MAGIC 0x5031314Fu
#define P11_INPUT_BYTES 48u
#define P11_OUTPUT_BYTES 56u

_Static_assert(sizeof(float) == 4u, "P11 bridge requires 32-bit IEEE-754 float");

static uint32_t read_u32(const uint8_t *buffer)
{
    return ((uint32_t)buffer[0]) | ((uint32_t)buffer[1] << 8u) | ((uint32_t)buffer[2] << 16u) |
           ((uint32_t)buffer[3] << 24u);
}

static void write_u32(uint8_t *buffer, uint32_t value)
{
    buffer[0] = (uint8_t)(value & 0xFFu);
    buffer[1] = (uint8_t)((value >> 8u) & 0xFFu);
    buffer[2] = (uint8_t)((value >> 16u) & 0xFFu);
    buffer[3] = (uint8_t)((value >> 24u) & 0xFFu);
}

static float read_f32(const uint8_t *buffer)
{
    uint32_t bits = read_u32(buffer);
    float value = 0.0f;

    memcpy(&value, &bits, sizeof(value));
    return value;
}

static void write_f32(uint8_t *buffer, float value)
{
    uint32_t bits = 0u;

    memcpy(&bits, &value, sizeof(bits));
    write_u32(buffer, bits);
}

static fcc_status_t load_config(const char *path, fcc_config_t *config)
{
    char text[FCC_CONFIG_TEXT_MAX];
    FILE *handle;
    size_t length;

    if ((path == NULL) || (config == NULL)) {
        return FCC_ERR_ARGUMENT;
    }
    handle = fopen(path, "rb");
    if (handle == NULL) {
        return FCC_ERR_ARGUMENT;
    }
    length = fread(text, 1u, sizeof(text), handle);
    if (ferror(handle) != 0) {
        (void)fclose(handle);
        return FCC_ERR_FORMAT;
    }
    if (length == sizeof(text)) {
        int extra = fgetc(handle);
        if (extra != EOF) {
            (void)fclose(handle);
            return FCC_ERR_FORMAT;
        }
    }
    (void)fclose(handle);
    return fcc_config_parse(config, text, length, FCC_CONFIG_VERSION);
}

int main(int argc, char **argv)
{
    fcc_config_t config;
    fcc_system_t system;
    fcc_status_t config_status;
    fcc_status_t arm_status;

    if (argc != 2) {
        (void)fprintf(stderr, "usage: p11_sil_bridge <fcc_config.ini>\n");
        return 2;
    }
    config_status = load_config(argv[1], &config);
    if (config_status != FCC_OK) {
        (void)fprintf(stderr, "config load failed: %d\n", (int)config_status);
        return 3;
    }
    if (fcc_system_init(&system, &config, NULL, 11001u, 1700000000000u) != FCC_OK) {
        (void)fprintf(stderr, "system init failed\n");
        return 4;
    }
    arm_status = fcc_system_arm(&system);
    if (arm_status != FCC_OK) {
        (void)fprintf(stderr, "system arm failed: %d\n", (int)arm_status);
        return 5;
    }

    for (;;) {
        uint8_t input[P11_INPUT_BYTES];
        uint8_t output[P11_OUTPUT_BYTES];
        size_t count = fread(input, 1u, sizeof(input), stdin);
        uint32_t magic;
        uint32_t sequence;
        uint32_t flags;
        uint32_t heartbeat_mask;
        uint32_t required_mask;
        uint32_t frame_elapsed_ms;
        uint32_t output_flags = 0u;
        fcc_system_inputs_t inputs;
        fcc_status_t status;
        uint32_t offset;

        if (count == 0u) {
            break;
        }
        if (count != sizeof(input)) {
            (void)fprintf(stderr, "truncated input frame\n");
            return 6;
        }
        magic = read_u32(&input[0]);
        if (magic != P11_INPUT_MAGIC) {
            (void)fprintf(stderr, "bad input magic\n");
            return 7;
        }
        sequence = read_u32(&input[4]);

        (void)memset(&inputs, 0, sizeof(inputs));
        inputs.requested_command.aileron_rad = read_f32(&input[8]);
        inputs.requested_command.elevator_rad = read_f32(&input[12]);
        inputs.requested_command.rudder_rad = read_f32(&input[16]);
        inputs.requested_command.prop_thrust_norm = read_f32(&input[20]);
        inputs.requested_command.vtol_thrust_norm = read_f32(&input[24]);
        inputs.requested_command.tilt_rad = read_f32(&input[28]);
        flags = read_u32(&input[32]);
        heartbeat_mask = read_u32(&input[36]);
        required_mask = read_u32(&input[40]);
        frame_elapsed_ms = read_u32(&input[44]);

        inputs.requested_command.valid = (flags & (1u << 0)) != 0u;
        inputs.health_inputs.sensor_valid = (flags & (1u << 1)) != 0u;
        inputs.health_inputs.nav_valid = (flags & (1u << 2)) != 0u;
        inputs.health_inputs.actuator_valid = (flags & (1u << 3)) != 0u;
        inputs.health_inputs.power_ok = (flags & (1u << 4)) != 0u;
        inputs.health_inputs.geofence_ok = (flags & (1u << 5)) != 0u;
        inputs.health_inputs.config_valid = true;
        inputs.heartbeat_mask = heartbeat_mask;
        inputs.required_mask = required_mask;
        inputs.frame_elapsed_ms = frame_elapsed_ms;

        status = fcc_system_step(&system, &inputs, NULL);

        if (system.last_command.valid) {
            output_flags |= (1u << 0);
        }
        if (system.last_command.clamped) {
            output_flags |= (1u << 1);
        }
        if (fcc_watchdog_gate_ok(&system.watchdog)) {
            output_flags |= (1u << 2);
        }
        if (system.armed) {
            output_flags |= (1u << 3);
        }

        write_u32(&output[0], P11_OUTPUT_MAGIC);
        write_u32(&output[4], sequence);
        write_u32(&output[8], (uint32_t)(int32_t)status);
        write_u32(&output[12], (uint32_t)(int32_t)system.health_state);
        write_f32(&output[16], system.last_command.aileron_rad);
        write_f32(&output[20], system.last_command.elevator_rad);
        write_f32(&output[24], system.last_command.rudder_rad);
        write_f32(&output[28], system.last_command.prop_thrust_norm);
        write_f32(&output[32], system.last_command.vtol_thrust_norm);
        write_f32(&output[36], system.last_command.tilt_rad);
        write_u32(&output[40], output_flags);
        write_u32(&output[44], system.last_command.clamp_flags);
        write_u32(&output[48], system.frame_index);
        write_u32(&output[52], system.watchdog.fault_flags);

        offset = 0u;
        while (offset < sizeof(output)) {
            size_t written = fwrite(&output[offset], 1u, sizeof(output) - offset, stdout);
            if (written == 0u) {
                (void)fprintf(stderr, "stdout write failed\n");
                return 8;
            }
            offset += (uint32_t)written;
        }
    }
    if (fflush(stdout) != 0) {
        (void)fprintf(stderr, "stdout flush failed\n");
        return 9;
    }
    return 0;
}
