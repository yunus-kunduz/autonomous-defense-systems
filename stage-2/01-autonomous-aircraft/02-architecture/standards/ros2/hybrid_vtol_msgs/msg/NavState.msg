# Mirrors MAVLink HYBRID_VTOL_NAV_STATE and ICD IF-NAV.
# Telemetry/health only; no actuator or cargo-release command fields.
uint8 MODE_NOMINAL=0
uint8 MODE_DEGRADED_GNSS=1
uint8 MODE_DEAD_RECKONING=2
uint8 MODE_INVALID=3

uint64 timestamp_us
float32 pn_m
float32 pe_m
float32 pd_m
float32 vn_mps
float32 ve_mps
float32 vd_mps
float32 psi_rad
float32 yaw_rate_rps
float32 position_uncertainty_m
float32 confidence_index
uint8 mode
uint8 flags
uint16 rejected_updates
uint16 accepted_updates
