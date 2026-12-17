#ifndef FCC_HAL_H
#define FCC_HAL_H

#include "fcc/fcc_config.h"
#include "fcc/fcc_types.h"

typedef struct {
    void *context;
    fcc_status_t (*write_actuators)(void *context, const fcc_actuator_cmd_t *command);
} fcc_hal_t;

typedef struct {
    fcc_actuator_cmd_t last_command;
    uint32_t write_count;
    uint32_t rejected_count;
    bool fail_next;
} fcc_hal_sim_t;

void fcc_hal_sim_init(fcc_hal_sim_t *sim);
fcc_status_t fcc_hal_sim_write(void *context, const fcc_actuator_cmd_t *command);
fcc_hal_t fcc_hal_sim_interface(fcc_hal_sim_t *sim);

void fcc_hal_safe_command(fcc_actuator_cmd_t *command);
fcc_status_t fcc_hal_clamp_command(fcc_actuator_cmd_t *command, const fcc_config_t *config,
                                   bool gate_ok);

#endif
