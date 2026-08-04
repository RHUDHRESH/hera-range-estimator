"""Explicit HV AC / climate power model (H.3)."""

from __future__ import annotations

from hera.models import ClimateInputs, Environment


def cop(t_amb_c: float, cabin_set_c: float) -> float:
    """
    Rough COP: heat-pump collapses toward 1 in deep cold;
    A/C degrades above 35 °C.
    """
    dt = cabin_set_c - t_amb_c
    if dt > 0:
        # Heating
        if t_amb_c <= -10:
            return 1.05
        if t_amb_c <= 0:
            return 1.5 + 0.05 * t_amb_c  # 1.0–1.5
        return 2.2 + 0.04 * min(t_amb_c, 15)
    # Cooling
    if t_amb_c >= 40:
        return 1.4
    if t_amb_c >= 35:
        return 1.8
    return 2.5 - 0.03 * max(0.0, t_amb_c - 25)


def climate_power(
    climate: ClimateInputs,
    env: Environment,
    *,
    t_elapsed_s: float = 0.0,
) -> float:
    """
    PHVAC = (UA|ΔT| + Qsolar + npax·Qperson) / COP + Ppulldown·e^{-t/τ}  (H.3)
    Returns watts drawn from the pack (always ≥ 0).
    """
    if not climate.enabled:
        return 0.0

    dT = abs(climate.cabin_set_c - env.t_amb_c)
    steady = (
        climate.u_a_cabin_w_per_k * dT
        + climate.q_solar_w
        + climate.n_passengers * climate.q_person_w
    )
    c = max(cop(env.t_amb_c, climate.cabin_set_c), 1.0)
    transient = climate.p_pulldown_w * __import__("math").exp(-t_elapsed_s / climate.tau_pulldown_s)
    # Only apply pulldown when |ΔT| is meaningful
    if dT < 2.0:
        transient = 0.0
    return steady / c + transient