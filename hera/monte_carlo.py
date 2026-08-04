"""Monte Carlo range estimation with AR(1) terrain and speed noise."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from hera.bucket import BucketResult, estimate_bucket
from hera.march import MarchResult, march
from hera.models import ClimateInputs, Environment, Vehicle, Battery
from hera.route import Route


@dataclass
class MCResult:
    p10_km: float
    p50_km: float
    p90_km: float
    mean_km: float
    samples: np.ndarray
    median_march: MarchResult
    bucket: BucketResult
    can_make_it: bool
    planned_distance_km: float
    required_soc_p90: float


def sample_ar1_grades(
    n: int,
    *,
    base_grades: np.ndarray,
    rho_g: float = 0.86,
    sigma_g: float = 0.01,
    rng: np.random.Generator,
) -> np.ndarray:
    """
    H.4: gi = ρg gi−1 + εi with stationary variance σg².
    Perturb around known base grades (persistence of residuals).
    """
    eps_std = sigma_g * math_sqrt(1.0 - rho_g**2)
    g = np.empty(n)
    # Start near first base grade
    g[0] = base_grades[0] + rng.normal(0.0, sigma_g)
    for i in range(1, n):
        # Residual AR(1) around base profile
        target = base_grades[i % len(base_grades)]
        innov = rng.normal(0.0, eps_std)
        g[i] = target + rho_g * (g[i - 1] - base_grades[(i - 1) % len(base_grades)]) + innov
        g[i] = float(np.clip(g[i], -0.20, 0.20))
    return g


def math_sqrt(x: float) -> float:
    return float(np.sqrt(x))


def estimate_range_mc(
    route: Route,
    *,
    vehicle: Vehicle,
    battery: Battery,
    env: Environment,
    climate: ClimateInputs,
    soc_pct: float = 80.0,
    mode: str = "normal",
    traffic: str = "low",
    planned_distance_km: float | None = None,
    n_samples: int = 40,
    seed: int = 42,
    use_ecm: bool = True,
    ec_base_kwh_per_km: float = 0.15,
    unknown_corridor: bool = False,
) -> MCResult:
    """
    Run n_samples marches with speed noise and optional AR(1) grade.
    Display value is P10. can_make_it uses P90 energy conservatism
    via whether P10 range covers planned distance (stranding-safe).
    """
    rng = np.random.default_rng(seed)
    soc0 = soc_pct / 100.0
    planned = planned_distance_km if planned_distance_km is not None else route.total_distance_km
    base_grades = np.array([s.grade for s in route.segments], dtype=float)
    n_seg = len(route.segments)

    ranges = np.empty(n_samples)
    marches: list[MarchResult] = []

    for i in range(n_samples):
        speed_scale = float(np.clip(rng.normal(1.0, 0.08), 0.75, 1.25))
        if unknown_corridor:
            grade_ov = sample_ar1_grades(
                n_seg,
                base_grades=np.zeros(n_seg),
                rho_g=0.86,
                sigma_g=0.025,
                rng=rng,
            )
        else:
            # Mild AR(1) residual around known profile for distributional width
            grade_ov = sample_ar1_grades(
                n_seg,
                base_grades=base_grades,
                rho_g=0.86,
                sigma_g=0.008,
                rng=rng,
            )

        r = march(
            route,
            vehicle=vehicle,
            battery=battery,
            env=env,
            climate=climate,
            soc0=soc0,
            mode=mode,
            traffic=traffic,
            use_ecm=use_ecm,
            speed_scale=speed_scale,
            grade_override=grade_ov,
        )
        ranges[i] = r.range_km
        marches.append(r)

    p10, p50, p90 = np.percentile(ranges, [10, 50, 90])
    median_idx = int(np.argmin(np.abs(ranges - p50)))
    median_march = marches[median_idx]

    bucket = estimate_bucket(
        battery_capacity_kwh=battery.capacity_kwh,
        soc_pct=soc_pct,
        distance_km=planned,
        driving_mode=mode,
        traffic=traffic,
        ec_base_kwh_per_km=ec_base_kwh_per_km,
    )

    # Required SOC at P90 consumption for planned trip (conservative)
    # Approximate: scale from median energy
    if median_march.range_km > 1e-6:
        e_per_km = median_march.energy_wh / median_march.range_km
        # Inflate to P90 severity using range ratio
        severity = p50 / max(p10, 1e-6)
        e_trip_p90 = e_per_km * planned * severity
        required_soc = e_trip_p90 / (battery.capacity_wh) + battery.soc_min
    else:
        required_soc = 1.0

    can = bool(p10 >= planned)

    return MCResult(
        p10_km=float(p10),
        p50_km=float(p50),
        p90_km=float(p90),
        mean_km=float(np.mean(ranges)),
        samples=ranges,
        median_march=median_march,
        bucket=bucket,
        can_make_it=can,
        planned_distance_km=planned,
        required_soc_p90=float(min(required_soc, 1.5)),
    )