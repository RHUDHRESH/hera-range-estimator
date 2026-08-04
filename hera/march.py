"""Forward-march remaining range (replaces G.8 division)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from hera.battery import ECMState, step_ecm
from hera.climate import climate_power
from hera.models import (
    DRIVING_MODES,
    TRAFFIC_SPEED_FACTORS,
    ClimateInputs,
    Environment,
    Vehicle,
    Battery,
)
from hera.physics import segment_physics
from hera.route import Route, Segment


def flat_reference_wh_per_km(
    vehicle: Vehicle,
    env: Environment,
    *,
    v_ms: float = 16.7,
    altitude_m: float = 10.0,
    p_aux_w: float = 0.0,
) -> float:
    """Mean Wh/km on level ground at cruise — the naive G.8 consumption rate."""
    phys = segment_physics(
        vehicle=vehicle,
        env=env,
        distance_m=1000.0,
        grade=0.0,
        v_ms=v_ms,
        v_prev_ms=v_ms,
        altitude_m=altitude_m,
        p_aux_w=p_aux_w,
    )
    return phys.e_wh  # already Wh for 1 km


@dataclass
class MarchPoint:
    distance_km: float
    soc: float
    e_cum_wh: float


@dataclass
class MarchResult:
    range_km: float
    energy_wh: float
    soc_final: float
    trajectory: list[MarchPoint] = field(default_factory=list)
    limp_events: int = 0
    reached_floor: bool = False
    trip_complete: bool = False
    division_range_km: float = 0.0  # G.8-style for comparison only


def _segment_speed(
    seg: Segment,
    mode: str,
    traffic: str,
    speed_scale: float = 1.0,
) -> float:
    mode_key = mode.lower()
    traffic_key = traffic.lower().replace(" ", "_")
    mf = DRIVING_MODES.get(mode_key, DRIVING_MODES["normal"]).speed_factor
    tf = TRAFFIC_SPEED_FACTORS.get(traffic_key, 1.0)
    return max(seg.speed_limit_ms * mf * tf * speed_scale, 1.0)


def march(
    route: Route,
    *,
    vehicle: Vehicle,
    battery: Battery,
    env: Environment,
    climate: ClimateInputs | None = None,
    soc0: float = 0.80,
    mode: str = "normal",
    traffic: str = "low",
    use_ecm: bool = True,
    speed_scale: float = 1.0,
    grade_override: np.ndarray | None = None,
    max_extra_loops: int = 50,
) -> MarchResult:
    """
    Forward-integrate along route (repeating if needed) until SOC floor.
    Range = distance travelled when SOC hits soc_min.
    """
    climate = climate or ClimateInputs(enabled=False)
    soc_min = battery.soc_min
    state = ECMState(soc=soc0, v_rc=0.0, t_pack_c=env.t_amb_c)
    # Coulomb-only fallback state
    soc = soc0

    dist_m = 0.0
    e_wh = 0.0
    t_elapsed = 0.0
    limp_events = 0
    traj: list[MarchPoint] = [MarchPoint(0.0, soc0, 0.0)]
    v_prev: float | None = None
    reached_floor = False
    trip_complete = False

    if not route.segments:
        return MarchResult(0.0, 0.0, soc0, traj, 0, False, False, 0.0)

    segs = route.segments
    n = len(segs)
    max_steps = n * max(1, max_extra_loops)

    for step_i in range(max_steps):
        idx = step_i % n
        seg = segs[idx]
        grade = float(grade_override[idx]) if grade_override is not None else seg.grade
        v = _segment_speed(seg, mode, traffic, speed_scale)
        p_hvac = climate_power(climate, env, t_elapsed_s=t_elapsed)

        phys = segment_physics(
            vehicle=vehicle,
            env=env,
            distance_m=seg.distance_m,
            grade=grade,
            v_ms=v,
            v_prev_ms=v_prev,
            altitude_m=seg.altitude_m,
            p_aux_w=p_hvac,
        )
        v_prev = v
        t_elapsed += phys.dt_s

        if use_ecm:
            ecm = step_ecm(battery, state, phys.p_bat_w, phys.dt_s, env.t_amb_c)
            if ecm.limp:
                limp_events += 1
            state = ecm.state
            soc = state.soc
            # Energy from delivered power
            e_seg = ecm.p_delivered_w * phys.dt_s / 3600.0
        else:
            # Coulomb bucket: E / capacity
            e_seg = phys.e_wh
            dsoc = -e_seg / battery.capacity_wh
            soc = soc + dsoc
            state = ECMState(soc=soc, v_rc=state.v_rc, t_pack_c=state.t_pack_c)

        dist_m += seg.distance_m
        e_wh += e_seg
        traj.append(MarchPoint(dist_m / 1000.0, soc, e_wh))

        if step_i + 1 == n:
            trip_complete = soc > soc_min

        if soc <= soc_min:
            # Interpolate last segment fraction
            prev = traj[-2]
            cur = traj[-1]
            if cur.soc != prev.soc:
                frac = (soc_min - prev.soc) / (cur.soc - prev.soc)
                frac = float(np.clip(frac, 0.0, 1.0))
                range_km = prev.distance_km + frac * (cur.distance_km - prev.distance_km)
                e_wh = prev.e_cum_wh + frac * (cur.e_cum_wh - prev.e_cum_wh)
            else:
                range_km = cur.distance_km
            reached_floor = True
            # G.8 uses a flat-road reference rate (road-behind ≠ road-ahead)
            e_usable = battery.capacity_wh * (soc0 - soc_min)
            e_rate_flat = flat_reference_wh_per_km(
                vehicle, env, v_ms=_segment_speed(segs[0], mode, traffic, speed_scale)
            )
            div_range = e_usable / e_rate_flat if e_rate_flat > 0 else 0.0
            return MarchResult(
                range_km=range_km,
                energy_wh=e_wh,
                soc_final=soc_min,
                trajectory=traj,
                limp_events=limp_events,
                reached_floor=True,
                trip_complete=trip_complete and range_km >= route.total_distance_km - 1e-6,
                division_range_km=div_range,
            )

    # Exhausted loops without hitting floor — range at least this far
    e_usable = battery.capacity_wh * (soc0 - soc_min)
    e_rate_flat = flat_reference_wh_per_km(
        vehicle, env, v_ms=_segment_speed(segs[0], mode, traffic, speed_scale)
    )
    div_range = e_usable / e_rate_flat if e_rate_flat > 0 else 0.0
    return MarchResult(
        range_km=dist_m / 1000.0,
        energy_wh=e_wh,
        soc_final=soc,
        trajectory=traj,
        limp_events=limp_events,
        reached_floor=False,
        trip_complete=True,
        division_range_km=div_range,
    )


def division_range_km(
    *,
    capacity_kwh: float,
    soc0: float,
    soc_min: float,
    energy_wh: float,
    distance_km: float,
) -> float:
    """G.8-style: Eusable / Enonlinear — for comparison only."""
    e_usable = capacity_kwh * 1000.0 * (soc0 - soc_min)
    e_rate = energy_wh / max(distance_km, 1e-6)
    return e_usable / e_rate if e_rate > 0 else 0.0