"""Longitudinal segment physics (T.3–T.4, J.17, H.1–H.2)."""

from __future__ import annotations

from dataclasses import dataclass
import math

from hera.models import G, Environment, Vehicle


@dataclass
class SegmentEnergy:
    force_n: float
    p_bat_w: float
    e_wh: float
    dt_s: float
    v_ms: float
    a_ms2: float


def mu_rr(vehicle: Vehicle, v_ms: float, t_amb_c: float, t_ref_c: float = 25.0) -> float:
    """H.2: speed- and temperature-dependent rolling resistance."""
    return vehicle.mu_rr_0 * (1.0 + vehicle.kv_rr * v_ms**2) * (
        1.0 + vehicle.kt_rr * max(0.0, t_ref_c - t_amb_c)
    )


def segment_physics(
    *,
    vehicle: Vehicle,
    env: Environment,
    distance_m: float,
    grade: float,
    v_ms: float,
    v_prev_ms: float | None = None,
    altitude_m: float = 0.0,
    p_aux_w: float = 0.0,
) -> SegmentEnergy:
    """
    Compute battery power demand and energy for one segment.
    Grade is rise/run fraction. Positive force = traction.
    """
    if distance_m <= 0 or v_ms <= 0.1:
        return SegmentEnergy(0.0, p_aux_w + vehicle.pex_w, 0.0, 0.0, v_ms, 0.0)

    v_prev = v_ms if v_prev_ms is None else max(v_prev_ms, 0.1)
    dt = distance_m / v_ms
    a = (v_ms - v_prev) / dt if dt > 0 else 0.0

    phi = math.atan(grade)
    rho = env.air_density(altitude_m)
    mu = mu_rr(vehicle, v_ms, env.t_amb_c)

    f_roll = vehicle.mass_kg * G * mu * math.cos(phi)
    f_drag = 0.5 * rho * vehicle.cd_a_m2 * (v_ms + env.wind_ms) ** 2
    f_grade = vehicle.mass_kg * G * math.sin(phi)
    f_inert = vehicle.mass_eff * a
    f_w = f_roll + f_drag + f_grade + f_inert

    p_ex = vehicle.pex_w + p_aux_w
    # Neglect driveline loss term as separate; fold into eta
    if f_w >= 0:
        p_mech = f_w * v_ms
        p_bat = p_mech / vehicle.eta_trac + p_ex
    else:
        # Regenerative branch with fade (J.17)
        fade = math.exp(-vehicle.regen_fade_sigma * abs(a))
        p_mech = f_w * v_ms * fade  # negative
        p_bat = p_mech * vehicle.eta_regen + p_ex

    e_wh = p_bat * dt / 3600.0
    return SegmentEnergy(
        force_n=f_w,
        p_bat_w=p_bat,
        e_wh=e_wh,
        dt_s=dt,
        v_ms=v_ms,
        a_ms2=a,
    )