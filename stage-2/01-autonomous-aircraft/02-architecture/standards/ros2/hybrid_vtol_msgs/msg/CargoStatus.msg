# Mirrors MAVLink HYBRID_VTOL_CARGO_STATUS and civil payload monitor.
# Status/inhibit flags only; no weapon/effector path and no release command message.
uint8 HEALTH_NOMINAL=0
uint8 HEALTH_DEGRADED=1
uint8 HEALTH_CRITICAL=2
uint8 HEALTH_INVALID=3
uint8 SAFE_ARM_SAFE_LOCKED=0
uint8 SAFE_ARM_ARMED=1
uint8 SAFE_ARM_INHIBITED=2
uint8 SAFE_ARM_FAULT=3
uint8 LOCK_LOCKED=0
uint8 LOCK_UNLOCKED=1
uint8 LOCK_UNKNOWN=2
uint8 LOCK_FAULT=3

uint64 timestamp_us
uint32 inhibit_bitmask
float32 payload_quality
float32 cargo_mass_kg
float32 cargo_cg_offset_m
uint8 health
uint8 safe_arm_state
uint8 lock_state
uint8 monitor_only
