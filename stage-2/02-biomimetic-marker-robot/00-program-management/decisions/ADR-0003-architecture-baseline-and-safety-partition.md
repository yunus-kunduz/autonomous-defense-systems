# ADR-0003 — Architecture Baseline and Safety Partition

- **Status:** Accepted
- **Date:** 2026-12-18
- **Phase:** P2
- **Owners:** Systems Engineering / Safety / Embedded / Mechanical
- **Parents:** [ADR-0001](ADR-0001-product-scope-and-safety-boundary.md), [ADR-0002](ADR-0002-visible-recoverable-marker-payload.md)

## Context

P1 fixed the product scope, the visible recoverable marker payload, the single placement gate, and the dual-processor requirement. P2 had to select a kinematic baseline, a payload-latch actuator concept, a processor partition, and a safety architecture that fit a 1–2 kg sealed hexapod with 18 leg joints, 6–12 payload cells, 45–90 min active endurance, 72 h standby, IP67 sealing, and −20…+55 °C operation.

The main architectural tension is that perception, SLAM, and planning need a high-performance application SoC, while actuator and payload authority must remain deterministic, verifiable, and independent of that SoC. The second tension is mass and thermal closure inside a sealed 2 kg envelope.

## Decision

1. **Kinematic baseline.** Retain the **hexapod with 6 legs × 3 DOF (18 joints)** and a statically stable alternating tripod gait as the P2 baseline. The weighted trade study in [kinematic_trade_study.md](../../02-architecture/trade-studies/kinematic_trade_study.md) scores the hexapod 4.10 versus 3.35 for a quadruped and 2.80 for a wheel-leg hybrid. The quadruped and wheel-leg options remain documented alternatives; changing the baseline requires an engineering change with a new trade study.
2. **Payload actuator.** Use the **normally-closed spring-biased latch held by a low-power electromagnetic actuator** (option A, 4.30) with one-hot cell drivers and per-cell presence/lock sensors. The low-energy shape-memory-alloy trigger remains a documented alternative (3.70), not the baseline. No energetic, pyrotechnic, or second release path is permitted.
3. **Processor partition.** Use a **dual-processor architecture**: an STM32H7-class real-time MCU with an independent watchdog owns motor control, gait, state estimation, safety supervision, the single placement gate, datalink security, and logging; a Jetson Orin Nano or i.MX8-class application SoC owns perception, SLAM, and planning and has **no direct actuator or payload authority**. The SoC supplies advisory requests only, validated by the MCU against its own limits and interlocks.
4. **Power and interlock partition.** The battery feeds a BMS-protected pack and fuse; the motor rail passes through a hardware contactor driven by the dual-channel E-stop loop. The payload latch rail is enabled only by a **hardware AND gate** combining the physical key/guard arm switch and an MCU enable line; the MCU can only assert the enable in the single placement gate’s `APPROVAL_PENDING`/`RELEASE_READY` path. There is no software-only path to latch power.
5. **Safety authority.** Only `CMP-PAY` (running on the MCU) can advance the single placement gate to `RELEASED`. The mission/authority state machine, operator station, application SoC, application software, test modes, and service tools can request, verify, deny, or inhibit but cannot energise the latch rail or command release. Test-isolation mode blocks release unless an external test fixture is present.
6. **Energy and thermal architecture.** Use a 6S1P 18650-class 3.0 Ah pack (66.6 Wh nominal, 53.28 Wh usable at 80% depth of discharge), a 15 A continuous / 30 A peak BMS, and three power modes (eco, nominal, high) plus low-power standby. Heat-generating electronics and motors conduct heat into the 7075-T6 chassis and leg structures; the battery is in a monitored, thermally distinct bay. A hot-ambient derating mode is required, and the P2 boundary conflict between +55 °C operation and the +55 °C discharge limit is recorded as an open P3/P4 action (OA-01).
7. **EMC design basis.** Apply a MIL-STD-461-style applicability matrix (CE102, CE106, CE107, CS101, CS103, CS114, CS115, CS116, RE101, RE102, RS101, RS103; RS105 tailored out) as design targets with no compliance claim until an external chamber test is executed.
8. **Traceability.** Allocate every SYS, SWR, and SAF requirement to at least one architecture component in [component_traceability.csv](../../02-architecture/traceability/component_traceability.csv); every external or internal interface is controlled in the ICD.

## Consequences

1. The architecture is fail-safe in the de-energised state: payload latches are held closed by springs, the latch rail is unpowered in `SAFE_LOCKED`, and the motor contactor drops on E-stop, watchdog, or power loss.
2. The SoC can hang, reboot, or be compromised without granting actuator or release authority; SoC loss triggers a safe stop through the MCU and heartbeat supervision.
3. The hexapod has 18 actuators and six leg controllers, which drives mass, cost, and wiring complexity; the mass allocation (2.0 kg target, 1.55 kg dry, 0.45 kg payload = 22.5%) is aggressive and tracked as a top risk for P3.
4. A sealed 2 kg enclosure at +55 °C ambient cannot reject high-mode heat while holding the battery at or below +55 °C. The architecture therefore requires hot-ambient derating and a P4 requirement clarification/ECR (OA-01) before thermal closure is claimed.
5. All P2 results are analysis and design inspection only. CAD/FEA, thermal tests, EMC chamber tests, gait simulation, HIL, and field trials remain P3–P12 or external work.
