"""Notes energy-bucket remaining-range estimator (§§1–8)."""

from __future__ import annotations

from dataclasses import dataclass

from hera.models import DRIVING_MODES, TRAFFIC_FACTORS


@dataclass
class BucketResult:
    soc_initial: float
    e_remaining_kwh: float
    f_traffic: float
    f_mode: float
    ec_mode_kwh_per_km: float
    e_used_kwh: float
    soc_final: float
    soc_final_pct: float
    range_km: float
    range_after_trip_km: float


def estimate_bucket(
    *,
    battery_capacity_kwh: float,
    soc_pct: float,
    distance_km: float,
    driving_mode: str = "normal",
    traffic: str = "low",
    ec_base_kwh_per_km: float = 0.15,
) -> BucketResult:
    mode_key = driving_mode.lower()
    traffic_key = traffic.lower().replace(" ", "_")
    if mode_key not in DRIVING_MODES:
        raise ValueError(f"Unknown driving mode: {driving_mode}")
    if traffic_key not in TRAFFIC_FACTORS:
        raise ValueError(f"Unknown traffic: {traffic}")

    soc_initial = soc_pct / 100.0
    e_remaining = battery_capacity_kwh * soc_initial
    f_traffic = TRAFFIC_FACTORS[traffic_key]
    f_mode = DRIVING_MODES[mode_key].factor
    ec_mode = ec_base_kwh_per_km * f_traffic * f_mode
    e_used = distance_km * ec_mode
    soc_final = (battery_capacity_kwh * soc_initial - e_used) / battery_capacity_kwh
    range_km = e_remaining / ec_mode if ec_mode > 0 else 0.0
    range_after = (battery_capacity_kwh * max(soc_final, 0.0)) / ec_mode if ec_mode > 0 else 0.0

    return BucketResult(
        soc_initial=soc_initial,
        e_remaining_kwh=e_remaining,
        f_traffic=f_traffic,
        f_mode=f_mode,
        ec_mode_kwh_per_km=ec_mode,
        e_used_kwh=e_used,
        soc_final=soc_final,
        soc_final_pct=soc_final * 100.0,
        range_km=range_km,
        range_after_trip_km=range_after,
    )