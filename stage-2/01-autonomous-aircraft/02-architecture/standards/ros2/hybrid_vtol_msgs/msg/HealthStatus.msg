# Mirrors MAVLink HYBRID_VTOL_HEALTH and ICD IF-HEALTH.
# health_ok_for_release is a status flag only and never a release command.
uint8 HEALTH_NOMINAL=0
uint8 HEALTH_DEGRADED=1
uint8 HEALTH_CRITICAL=2
uint8 HEALTH_INVALID=3

uint64 timestamp_us
uint32 sensor_fault_bitmask
uint32 payload_inhibit_bitmask
float32 dropzone_confidence
uint8 overall
uint8 health_ok_for_release
uint8 dropzone_friendly
uint8 dropzone_reason_count
uint8 degraded_mode_count
