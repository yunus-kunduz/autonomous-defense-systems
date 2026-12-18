"""Frozen P11 requirement-to-implementation and package-verification link register.

P9 test cards remain the primary verification reference for requirements they tag.
This register closes the remaining software-requirement verification links to the
P3-P8 package test suites and evidence artifacts, and maps every SWR to the
first-party implementation artifacts that realise it.
"""

from __future__ import annotations

IMPLEMENTATION_LINKS: dict[str, tuple[str, ...]] = {
    "SWR-ARC-001": (
        "05-estimation-and-sensor-fusion/src/estimation_fusion/transport.py",
        "05-estimation-and-sensor-fusion/src/estimation_fusion/ima.py",
    ),
    "SWR-ARC-002": (
        "08-embedded-software/src/fcc_scheduler.c",
        "08-embedded-software/src/fcc_watchdog.c",
    ),
    "SWR-ARC-003": ("08-embedded-software/src/fcc_config.c",),
    "SWR-PLT-001": (
        "03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/params.py",
        "06-guidance-navigation-control/src/gnc_fms/transition.py",
    ),
    "SWR-PLT-002": ("04-environment-and-sensors/src/sensor_health/payload.py",),
    "SWR-PLT-003": (
        "04-environment-and-sensors/src/sensor_health/dropzone.py",
        "03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/release.py",
    ),
    "SWR-PLT-004": ("03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/release.py",),
    "SWR-PLT-005": ("03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/release.py",),
    "SWR-PLT-006": (
        "03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/release.py",
        "03-flight-dynamics-and-aerodynamics/src/hybrid_vtol/simulation.py",
    ),
    "SWR-SEN-001": ("04-environment-and-sensors/src/sensor_health/models.py",),
    "SWR-SEN-002": (
        "04-environment-and-sensors/src/sensor_health/health.py",
        "04-environment-and-sensors/src/sensor_health/actuation.py",
    ),
    "SWR-EST-001": (
        "05-estimation-and-sensor-fusion/src/estimation_fusion/filters.py",
        "05-estimation-and-sensor-fusion/src/estimation_fusion/scenario.py",
    ),
    "SWR-EST-002": (
        "05-estimation-and-sensor-fusion/src/estimation_fusion/filters.py",
        "05-estimation-and-sensor-fusion/src/estimation_fusion/scenario.py",
    ),
    "SWR-SIT-001": ("06-guidance-navigation-control/src/gnc_fms/safety.py",),
    "SWR-FMS-001": ("06-guidance-navigation-control/src/gnc_fms/fms.py",),
    "SWR-FMS-002": (
        "06-guidance-navigation-control/src/gnc_fms/fms.py",
        "06-guidance-navigation-control/src/gnc_fms/envelope.py",
    ),
    "SWR-FMS-003": (
        "06-guidance-navigation-control/src/gnc_fms/safety.py",
        "06-guidance-navigation-control/src/gnc_fms/fms.py",
    ),
    "SWR-FMS-004": ("06-guidance-navigation-control/src/gnc_fms/safety.py",),
    "SWR-FMS-005": (
        "07-mission-autonomy-and-failsafe/src/mission_autonomy/mission.py",
        "07-mission-autonomy-and-failsafe/src/mission_autonomy/system.py",
    ),
    "SWR-GNC-001": (
        "06-guidance-navigation-control/src/gnc_fms/control.py",
        "06-guidance-navigation-control/src/gnc_fms/envelope.py",
    ),
    "SWR-GNC-002": ("06-guidance-navigation-control/src/gnc_fms/transition.py",),
    "SWR-GNC-003": ("06-guidance-navigation-control/src/gnc_fms/landing.py",),
    "SWR-AUT-001": ("07-mission-autonomy-and-failsafe/src/mission_autonomy/authority.py",),
    "SWR-AUT-002": ("07-mission-autonomy-and-failsafe/src/mission_autonomy/failsafe.py",),
    "SWR-MAN-001": (
        "07-mission-autonomy-and-failsafe/src/mission_autonomy/manual.py",
        "08-embedded-software/src/fcc_system.c",
        "08-embedded-software/src/fcc_security.c",
    ),
    "SWR-HMI-001": ("07-mission-autonomy-and-failsafe/src/mission_autonomy/hmi.py",),
    "SWR-HMI-002": (
        "07-mission-autonomy-and-failsafe/src/mission_autonomy/hmi.py",
        "07-mission-autonomy-and-failsafe/src/mission_autonomy/manual.py",
        "08-embedded-software/src/fcc_system.c",
    ),
    "SWR-OPS-001": ("08-embedded-software/src/fcc_log.c",),
    "SWR-OPS-002": (
        "09-verification-and-validation/src/verification_validation/monte_carlo.py",
        "09-verification-and-validation/src/verification_validation/catalog.py",
    ),
    "SWR-SEC-001": ("08-embedded-software/src/fcc_security.c",),
    "SWR-EMB-001": (
        "08-embedded-software/src/fcc_scheduler.c",
        "08-embedded-software/src/fcc_log.c",
        "08-embedded-software/scripts/check_c_rules.py",
    ),
}

# SWRs not directly tagged by a P9 test card at the P11 baseline; verified by
# package test suites and/or generated P3 evidence instead.
REGISTERED_VERIFICATION_LINKS: dict[str, tuple[str, ...]] = {
    "SWR-ARC-001": ("05-estimation-and-sensor-fusion/tests/test_ima_transport_standards.py",),
    "SWR-PLT-001": (
        "03-flight-dynamics-and-aerodynamics/tests/test_plant.py",
        "06-guidance-navigation-control/tests/test_safety_transition_landing.py",
    ),
    "SWR-PLT-002": ("04-environment-and-sensors/tests/test_dropzone_payload.py",),
    "SWR-PLT-003": (
        "04-environment-and-sensors/tests/test_dropzone_payload.py",
        "03-flight-dynamics-and-aerodynamics/tests/test_release.py",
    ),
    "SWR-PLT-004": (
        "03-flight-dynamics-and-aerodynamics/tests/test_release.py",
        "12-results-and-evidence/p3/p3_release_gate_matrix.csv",
    ),
    "SWR-PLT-005": (
        "03-flight-dynamics-and-aerodynamics/tests/test_release.py",
        "12-results-and-evidence/p3/p3_release_gate_matrix.csv",
    ),
    "SWR-PLT-006": (
        "03-flight-dynamics-and-aerodynamics/tests/test_release.py",
        "12-results-and-evidence/p3/p3_release_gate_matrix.csv",
    ),
    "SWR-SEN-001": (
        "04-environment-and-sensors/tests/test_models_validation.py",
        "04-environment-and-sensors/tests/test_scenarios.py",
    ),
    "SWR-SEN-002": (
        "04-environment-and-sensors/tests/test_health_actuation.py",
        "04-environment-and-sensors/tests/test_scenarios.py",
    ),
    "SWR-EST-001": ("05-estimation-and-sensor-fusion/tests/test_models_filters.py",),
    "SWR-EST-002": (
        "05-estimation-and-sensor-fusion/tests/test_models_filters.py",
        "05-estimation-and-sensor-fusion/tests/test_scenarios_consistency.py",
    ),
    "SWR-GNC-001": (
        "06-guidance-navigation-control/tests/test_guidance_envelope.py",
        "06-guidance-navigation-control/tests/test_scenarios_closed_loop.py",
    ),
    "SWR-OPS-001": ("08-embedded-software/tests/test_p8_embedded.py",),
}
