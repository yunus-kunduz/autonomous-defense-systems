"""Energy reserve, geofence containment, and detect-and-avoid safety functions."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .models import (
    NavSolution,
    TrafficIntruder,
    Vec3,
    bearing_ned,
    clamp,
    exponential_density,
    horizontal_distance,
    horizontal_norm,
    unit_horizontal,
    wrap_angle,
    zeros3,
)


@dataclass(frozen=True)
class EnergyConfig:
    """First-order energy/range policy with wind and density compensation."""

    battery_capacity_wh: float = 1600.0
    reserve_fraction: float = 0.15
    specific_range_m_per_wh: float = 12.0
    cruise_speed_mps: float = 22.0
    min_ground_speed_mps: float = 8.0
    density_exponent: float = 0.15
    rtb_margin_m: float = 500.0
    reserve_warning_m: float = 1000.0


@dataclass(frozen=True)
class EnergyStatus:
    """Energy/range status with an explicit recommended action."""

    valid: bool
    status: str
    action: str
    energy_remaining_wh: float
    reserve_wh: float
    usable_wh: float
    range_m: float
    distance_home_m: float
    return_energy_wh: float
    margin_m: float
    density_factor: float
    wind_factor: float
    headwind_mps: float
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "status": self.status,
            "action": self.action,
            "energy_remaining_wh": round(float(self.energy_remaining_wh), 6),
            "reserve_wh": round(float(self.reserve_wh), 6),
            "usable_wh": round(float(self.usable_wh), 6),
            "range_m": round(float(self.range_m), 6),
            "distance_home_m": round(float(self.distance_home_m), 6),
            "return_energy_wh": round(float(self.return_energy_wh), 6),
            "margin_m": round(float(self.margin_m), 6),
            "density_factor": round(float(self.density_factor), 6),
            "wind_factor": round(float(self.wind_factor), 6),
            "headwind_mps": round(float(self.headwind_mps), 6),
            "flags": list(self.flags),
        }


class EnergyManager:
    """Remaining-range estimate with reserve floor and early-RTB trigger."""

    def __init__(self, config: EnergyConfig | None = None) -> None:
        self.config = config or EnergyConfig()

    def density_factor(self, altitude_m: float) -> float:
        rho = exponential_density(altitude_m)
        return clamp((1.225 / rho) ** self.config.density_exponent, 0.70, 1.30)

    def wind_factor(
        self, position_ned_m: Vec3, home_ned_m: Vec3, wind_ned_mps: Vec3
    ) -> tuple[float, float]:
        direction = home_ned_m - position_ned_m
        distance = horizontal_norm(direction)
        if distance < 1e-6:
            return 1.0, 0.0
        unit = unit_horizontal(direction)
        wind_component = float(wind_ned_mps[0]) * float(unit[0]) + float(wind_ned_mps[1]) * float(
            unit[1]
        )
        headwind = max(-wind_component, 0.0)
        ground_speed = max(
            self.config.cruise_speed_mps - headwind, self.config.min_ground_speed_mps
        )
        factor = clamp(ground_speed / self.config.cruise_speed_mps, 0.35, 1.25)
        return factor, headwind

    def energy_used_wh(
        self, distance_m: float, altitude_m: float, headwind_mps: float = 0.0
    ) -> float:
        ground_speed = max(
            self.config.cruise_speed_mps - max(headwind_mps, 0.0), self.config.min_ground_speed_mps
        )
        factor = self.density_factor(altitude_m) * ground_speed / self.config.cruise_speed_mps
        return float(max(distance_m, 0.0) / max(self.config.specific_range_m_per_wh * factor, 1e-9))

    def update(
        self,
        energy_remaining_wh: float,
        position_ned_m: Vec3,
        home_ned_m: Vec3,
        wind_ned_mps: Vec3,
        altitude_m: float,
        alternate_ned_m: Vec3 | None = None,
    ) -> EnergyStatus:
        cfg = self.config
        reserve = cfg.battery_capacity_wh * cfg.reserve_fraction
        if not math.isfinite(energy_remaining_wh) or energy_remaining_wh < 0.0:
            return EnergyStatus(
                valid=False,
                status="INVALID",
                action="HOLD",
                energy_remaining_wh=energy_remaining_wh,
                reserve_wh=reserve,
                usable_wh=0.0,
                range_m=0.0,
                distance_home_m=0.0,
                return_energy_wh=0.0,
                margin_m=0.0,
                density_factor=1.0,
                wind_factor=1.0,
                headwind_mps=0.0,
                flags=("ENERGY_INVALID",),
            )
        density = self.density_factor(altitude_m)
        wind, headwind = self.wind_factor(position_ned_m, home_ned_m, wind_ned_mps)
        usable = max(energy_remaining_wh - reserve, 0.0)
        range_m = usable * cfg.specific_range_m_per_wh * density * wind
        distance_home = horizontal_distance(position_ned_m, home_ned_m)
        denominator = max(cfg.specific_range_m_per_wh * density * wind, 1e-9)
        return_energy = distance_home / denominator
        margin = range_m - distance_home
        flags: list[str] = []
        action = "CONTINUE"
        status = "NOMINAL"
        if margin <= cfg.rtb_margin_m:
            status = "RTB_REQUIRED"
            action = "RTB"
            flags.append("RTB_REQUIRED")
        elif margin <= cfg.reserve_warning_m:
            status = "RESERVE_LOW"
            action = "CONTINUE_RESERVE_LOW"
            flags.append("RESERVE_LOW")
        if energy_remaining_wh < reserve:
            status = "RTB_REQUIRED"
            action = "RTB"
            flags.append("RESERVE_FLOOR_BREACHED")
        if (
            alternate_ned_m is not None
            and horizontal_distance(position_ned_m, alternate_ned_m) < distance_home
            and horizontal_distance(position_ned_m, alternate_ned_m) <= range_m
            and status == "RTB_REQUIRED"
        ):
            action = "DIVERT"
            flags.append("DIVERT_AVAILABLE")
        if headwind > 0.25 * cfg.cruise_speed_mps:
            flags.append("STRONG_HEADWIND")
        return EnergyStatus(
            valid=True,
            status=status,
            action=action,
            energy_remaining_wh=energy_remaining_wh,
            reserve_wh=reserve,
            usable_wh=usable,
            range_m=range_m,
            distance_home_m=distance_home,
            return_energy_wh=return_energy,
            margin_m=margin,
            density_factor=density,
            wind_factor=wind,
            headwind_mps=headwind,
            flags=tuple(flags),
        )


@dataclass(frozen=True)
class GeofenceConfig:
    """Horizontal polygon and altitude corridor."""

    polygon_ned_m: tuple[tuple[float, float], ...]
    min_altitude_m: float = 20.0
    max_altitude_m: float = 120.0
    warning_margin_m: float = 60.0
    prediction_horizon_s: float = 8.0
    containment_target_ned_m: tuple[float, float] | None = None

    def __post_init__(self) -> None:
        if len(self.polygon_ned_m) < 3:
            raise ValueError("Geofence polygon requires at least three vertices")
        if self.max_altitude_m <= self.min_altitude_m:
            raise ValueError("Geofence altitude corridor must be positive")
        if self.warning_margin_m < 0.0 or self.prediction_horizon_s < 0.0:
            raise ValueError("Geofence margins/horizon must be non-negative")


@dataclass(frozen=True)
class GeofenceStatus:
    """Containment status with safety priority over mission completion."""

    valid: bool
    status: str
    action: str
    priority: str
    inside: bool
    altitude_ok: bool
    boundary_margin_m: float
    predicted_breach: bool
    time_to_breach_s: float | None
    containment_target_ned_m: Vec3
    containment_heading_rad: float
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "status": self.status,
            "action": self.action,
            "priority": self.priority,
            "inside": bool(self.inside),
            "altitude_ok": bool(self.altitude_ok),
            "boundary_margin_m": round(float(self.boundary_margin_m), 6),
            "predicted_breach": bool(self.predicted_breach),
            "time_to_breach_s": None
            if self.time_to_breach_s is None
            else round(float(self.time_to_breach_s), 6),
            "containment_target_ned_m": [float(v) for v in self.containment_target_ned_m],
            "containment_heading_rad": round(float(self.containment_heading_rad), 9),
            "flags": list(self.flags),
        }


def _point_on_segment_distance(point: Vec3, start: Vec3, end: Vec3) -> float:
    segment = end - start
    length_sq = float(segment[0] ** 2 + segment[1] ** 2)
    if length_sq < 1e-12:
        return horizontal_distance(point, start)
    t = clamp(
        (
            (float(point[0]) - float(start[0])) * float(segment[0])
            + (float(point[1]) - float(start[1])) * float(segment[1])
        )
        / length_sq,
        0.0,
        1.0,
    )
    closest = np.array(
        [float(start[0]) + t * float(segment[0]), float(start[1]) + t * float(segment[1]), 0.0],
        dtype=np.float64,
    )
    return horizontal_distance(point, closest)


class GeofenceMonitor:
    """Point-in-polygon, boundary-margin, altitude-corridor and prediction logic."""

    def __init__(self, config: GeofenceConfig) -> None:
        self.config = config
        self.polygon = np.array(config.polygon_ned_m, dtype=np.float64)
        if config.containment_target_ned_m is not None:
            self.target = np.array(
                [config.containment_target_ned_m[0], config.containment_target_ned_m[1], 0.0],
                dtype=np.float64,
            )
        else:
            self.target = np.array(
                [float(np.mean(self.polygon[:, 0])), float(np.mean(self.polygon[:, 1])), 0.0],
                dtype=np.float64,
            )

    def point_inside(self, north_m: float, east_m: float) -> bool:
        vertices = self.polygon
        inside = False
        count = len(vertices)
        j = count - 1
        for i in range(count):
            ni, ei = float(vertices[i, 0]), float(vertices[i, 1])
            nj, ej = float(vertices[j, 0]), float(vertices[j, 1])
            crosses = (ei > east_m) != (ej > east_m)
            edge_east = ej - ei
            if crosses and abs(edge_east) >= 1e-12:
                # Standard ray-cast parity: the denominator keeps its sign. A
                # horizontal edge (|ej - ei| < eps) is skipped because it cannot
                # cross the eastward ray.
                boundary_east = (nj - ni) * (east_m - ei) / edge_east + ni
                if north_m < boundary_east:
                    inside = not inside
            j = i
        return inside

    def boundary_distance(self, north_m: float, east_m: float) -> float:
        point = np.array([north_m, east_m, 0.0], dtype=np.float64)
        count = len(self.polygon)
        best = math.inf
        for index in range(count):
            start = np.array(
                [self.polygon[index, 0], self.polygon[index, 1], 0.0], dtype=np.float64
            )
            end = np.array(
                [self.polygon[(index + 1) % count, 0], self.polygon[(index + 1) % count, 1], 0.0],
                dtype=np.float64,
            )
            best = min(best, _point_on_segment_distance(point, start, end))
        return float(best) if math.isfinite(best) else 0.0

    def update(self, nav: NavSolution) -> GeofenceStatus:
        cfg = self.config
        if not nav.valid:
            return GeofenceStatus(
                valid=False,
                status="INVALID",
                action="HOLD",
                priority="SAFETY",
                inside=False,
                altitude_ok=False,
                boundary_margin_m=0.0,
                predicted_breach=True,
                time_to_breach_s=None,
                containment_target_ned_m=self.target,
                containment_heading_rad=bearing_ned(nav.position_ned_m, self.target),
                flags=("NAV_INVALID",),
            )
        position = nav.position_ned_m
        inside = self.point_inside(float(position[0]), float(position[1]))
        altitude_ok = cfg.min_altitude_m <= nav.altitude_m <= cfg.max_altitude_m
        boundary = self.boundary_distance(float(position[0]), float(position[1]))
        predicted = position + nav.velocity_ned_mps * cfg.prediction_horizon_s
        predicted_inside = self.point_inside(float(predicted[0]), float(predicted[1]))
        predicted_breach = inside and not predicted_inside
        time_to_breach: float | None = None
        if predicted_breach:
            outside_distance = self.boundary_distance(float(predicted[0]), float(predicted[1]))
            time_to_breach = (
                cfg.prediction_horizon_s * boundary / max(boundary + outside_distance, 1e-9)
            )
        flags: list[str] = []
        status = "INSIDE"
        action = "NONE"
        if not inside:
            status = "BREACH"
            action = "CONTAINMENT_REQUIRED"
            flags.append("GEOFENCE_BREACH")
        elif not altitude_ok:
            status = "BREACH"
            action = "CONTAINMENT_REQUIRED"
            flags.append("ALTITUDE_CORRIDOR_BREACH")
        elif predicted_breach:
            status = "WARNING"
            action = "CONTAINMENT"
            flags.append("PREDICTED_BREACH")
        elif boundary <= cfg.warning_margin_m:
            status = "WARNING"
            action = "CONTAINMENT"
            flags.append("BOUNDARY_MARGIN_LOW")
        if not altitude_ok:
            flags.append("ALTITUDE_OUTSIDE_CORRIDOR")
        return GeofenceStatus(
            valid=True,
            status=status,
            action=action,
            priority="SAFETY",
            inside=inside,
            altitude_ok=altitude_ok,
            boundary_margin_m=boundary if inside else -boundary,
            predicted_breach=predicted_breach,
            time_to_breach_s=time_to_breach,
            containment_target_ned_m=self.target,
            containment_heading_rad=bearing_ned(position, self.target),
            flags=tuple(flags),
        )


@dataclass(frozen=True)
class DAAConfig:
    """Traffic/terrain separation thresholds and situational-awareness latency budget."""

    advisory_separation_m: float = 150.0
    corrective_separation_m: float = 80.0
    warning_separation_m: float = 40.0
    vertical_separation_m: float = 25.0
    lookahead_s: float = 20.0
    max_latency_s: float = 0.5
    min_update_rate_hz: float = 5.0
    min_terrain_clearance_m: float = 30.0


@dataclass(frozen=True)
class SituationalPicture:
    """Ownship, traffic, terrain, weather, geofence and latency inputs for DAA."""

    ownship: NavSolution
    intruders: tuple[TrafficIntruder, ...] = ()
    terrain_clearance_m: float = 100.0
    weather_ok: bool = True
    geofence_status: str = "INSIDE"
    timestamp_s: float = 0.0
    latency_s: float = 0.05
    update_rate_hz: float = 10.0


@dataclass(frozen=True)
class DAAStatus:
    """Separation alert and resolution vector; never a weapon/effector output."""

    valid: bool
    alert: str
    action: str
    priority: str
    min_separation_m: float
    cpa_time_s: float | None
    intruder_id: str
    resolution_vector_ned: Vec3
    recommended_heading_rad: float
    recommended_altitude_m: float
    latency_s: float
    update_rate_hz: float
    flags: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "valid": bool(self.valid),
            "alert": self.alert,
            "action": self.action,
            "priority": self.priority,
            "min_separation_m": round(float(self.min_separation_m), 6),
            "cpa_time_s": None if self.cpa_time_s is None else round(float(self.cpa_time_s), 6),
            "intruder_id": self.intruder_id,
            "resolution_vector_ned": [float(v) for v in self.resolution_vector_ned],
            "recommended_heading_rad": round(float(self.recommended_heading_rad), 9),
            "recommended_altitude_m": round(float(self.recommended_altitude_m), 6),
            "latency_s": round(float(self.latency_s), 6),
            "update_rate_hz": round(float(self.update_rate_hz), 6),
            "flags": list(self.flags),
        }


class DAAManager:
    """Traffic CPA, terrain/weather/geofence alerting and separation vector generation."""

    def __init__(self, config: DAAConfig | None = None) -> None:
        self.config = config or DAAConfig()

    def _evaluate_intruder(
        self, ownship: NavSolution, intruder: TrafficIntruder
    ) -> tuple[str, float, float | None, Vec3, float]:
        cfg = self.config
        rel = intruder.position_ned_m - ownship.position_ned_m
        rel_vel = intruder.velocity_ned_mps - ownship.velocity_ned_mps
        rel_h = np.array([float(rel[0]), float(rel[1]), 0.0], dtype=np.float64)
        rel_v = np.array([float(rel_vel[0]), float(rel_vel[1]), 0.0], dtype=np.float64)
        denom = float(rel_v[0] ** 2 + rel_v[1] ** 2)
        if denom < 1e-9:
            t_cpa = 0.0
        else:
            t_cpa = max(-float(rel_h[0] * rel_v[0] + rel_h[1] * rel_v[1]) / denom, 0.0)
        cpa_h = math.hypot(float(rel_h[0] + rel_v[0] * t_cpa), float(rel_h[1] + rel_v[1] * t_cpa))
        cpa_v = abs(float(rel[2] + rel_vel[2] * t_cpa))
        separation = math.hypot(cpa_h, cpa_v)
        if cpa_h < cfg.warning_separation_m and cpa_v < cfg.vertical_separation_m:
            alert = "WARNING"
        elif cpa_h < cfg.corrective_separation_m and cpa_v < cfg.vertical_separation_m:
            alert = "CORRECTIVE"
        elif cpa_h < cfg.advisory_separation_m or cpa_v < cfg.vertical_separation_m:
            alert = "ADVISORY"
        else:
            alert = "NONE"
        if t_cpa > cfg.lookahead_s:
            alert = "NONE"
        away = unit_horizontal(ownship.position_ned_m - intruder.position_ned_m)
        if horizontal_norm(away) < 1e-6:
            away = unit_horizontal(np.array([-rel_v[1], rel_v[0], 0.0], dtype=np.float64))
        horizontal_gap = (
            max(cfg.warning_separation_m - cpa_h, 0.0) + cfg.warning_separation_m * 0.25
        )
        vertical_gap = max(cfg.vertical_separation_m - cpa_v, 0.0)
        resolution = away * horizontal_gap
        if vertical_gap > 0.0:
            # NED z points down. Move away from the intruder: descend when it is
            # above (rel z < 0), climb when it is below, and keep the legacy
            # climb tie-break at equal altitude.
            vertical_direction = 1.0 if float(rel[2]) < 0.0 else -1.0
            resolution = resolution + np.array(
                [0.0, 0.0, vertical_direction * vertical_gap], dtype=np.float64
            )
        heading = (
            math.atan2(float(resolution[1]), float(resolution[0]))
            if horizontal_norm(resolution) > 0
            else ownship.heading_rad
        )
        return alert, separation, t_cpa, resolution, heading

    def update(self, picture: SituationalPicture) -> DAAStatus:
        cfg = self.config
        flags: list[str] = []
        if not picture.ownship.valid:
            return DAAStatus(
                valid=False,
                alert="WARNING",
                action="HOLD",
                priority="SAFETY",
                min_separation_m=0.0,
                cpa_time_s=None,
                intruder_id="",
                resolution_vector_ned=zeros3(),
                recommended_heading_rad=picture.ownship.heading_rad,
                recommended_altitude_m=picture.ownship.altitude_m,
                latency_s=picture.latency_s,
                update_rate_hz=picture.update_rate_hz,
                flags=("NAV_INVALID",),
            )
        if picture.latency_s > cfg.max_latency_s:
            flags.append("LATENCY_EXCEEDED")
        if picture.update_rate_hz < cfg.min_update_rate_hz:
            flags.append("UPDATE_RATE_LOW")
        if not picture.weather_ok:
            flags.append("WEATHER_DEGRADED")
        if picture.terrain_clearance_m < cfg.min_terrain_clearance_m:
            flags.append("TERRAIN_CLEARANCE_LOW")
        if picture.geofence_status in {"WARNING", "BREACH"}:
            flags.append(f"GEOFENCE_{picture.geofence_status}")

        worst_alert = "NONE"
        worst_separation = math.inf
        worst_t: float | None = None
        worst_id = ""
        worst_vector = zeros3()
        worst_heading = picture.ownship.heading_rad
        for intruder in picture.intruders:
            alert, separation, t_cpa, vector, heading = self._evaluate_intruder(
                picture.ownship, intruder
            )
            if separation < worst_separation:
                worst_separation = separation
                worst_t = t_cpa
                worst_id = intruder.track_id
                worst_vector = vector
                worst_heading = heading
            if self._alert_rank(alert) > self._alert_rank(worst_alert):
                worst_alert = alert

        if flags:
            if "TERRAIN_CLEARANCE_LOW" in flags:
                return DAAStatus(
                    valid=True,
                    alert="WARNING",
                    action="CLIMB",
                    priority="SAFETY",
                    min_separation_m=picture.terrain_clearance_m,
                    cpa_time_s=0.0,
                    intruder_id="TERRAIN",
                    resolution_vector_ned=np.array([0.0, 0.0, -cfg.min_terrain_clearance_m]),
                    recommended_heading_rad=picture.ownship.heading_rad,
                    recommended_altitude_m=picture.ownship.altitude_m + cfg.min_terrain_clearance_m,
                    latency_s=picture.latency_s,
                    update_rate_hz=picture.update_rate_hz,
                    flags=tuple(flags),
                )
            if "LATENCY_EXCEEDED" in flags or "UPDATE_RATE_LOW" in flags:
                return DAAStatus(
                    valid=False,
                    alert="DEGRADED",
                    action="HOLD",
                    priority="SAFETY",
                    min_separation_m=worst_separation if math.isfinite(worst_separation) else 0.0,
                    cpa_time_s=worst_t,
                    intruder_id=worst_id,
                    resolution_vector_ned=zeros3(),
                    recommended_heading_rad=picture.ownship.heading_rad,
                    recommended_altitude_m=picture.ownship.altitude_m,
                    latency_s=picture.latency_s,
                    update_rate_hz=picture.update_rate_hz,
                    flags=tuple(flags),
                )

        action = "MAINTAIN"
        if worst_alert == "WARNING" or worst_alert == "CORRECTIVE":
            action = "AVOID"
        elif worst_alert == "ADVISORY":
            action = "MONITOR"
        if worst_alert == "NONE" and flags:
            action = "MONITOR"
        return DAAStatus(
            valid=True,
            alert=worst_alert,
            action=action,
            priority="SAFETY" if worst_alert in {"WARNING", "CORRECTIVE"} else "ADVISORY",
            min_separation_m=worst_separation if math.isfinite(worst_separation) else 0.0,
            cpa_time_s=worst_t,
            intruder_id=worst_id,
            resolution_vector_ned=worst_vector,
            recommended_heading_rad=wrap_angle(worst_heading),
            recommended_altitude_m=picture.ownship.altitude_m - float(worst_vector[2]),
            latency_s=picture.latency_s,
            update_rate_hz=picture.update_rate_hz,
            flags=tuple(flags),
        )

    @staticmethod
    def _alert_rank(alert: str) -> int:
        return {"NONE": 0, "ADVISORY": 1, "CORRECTIVE": 2, "WARNING": 3, "DEGRADED": 4}.get(
            alert, 0
        )
