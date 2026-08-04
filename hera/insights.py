"""Trip insights: arrival SoC, factor attribution, actionable tips."""

from __future__ import annotations

from dataclasses import dataclass

from hera.climate import climate_power
from hera.march import march
from hera.models import Battery, ClimateInputs, Environment, Vehicle
from hera.monte_carlo import MCResult
from hera.physics import segment_physics
from hera.route import Route


@dataclass
class FactorImpact:
    name: str
    delta_km: float  # positive = adds range vs baseline
    detail: str


@dataclass
class TripInsight:
    arrival_soc_pct: float
    arrival_reserve_pct: float
    margin_km: float  # P10 − planned
    reference_range_km: float  # flat, mild, no HVAC bucket-like reference
    factors: list[FactorImpact]
    tips: list[str]
    explanation: str


def _one_shot_range(
    route: Route,
    vehicle: Vehicle,
    battery: Battery,
    env: Environment,
    climate: ClimateInputs,
    soc0: float,
    mode: str,
    traffic: str,
    use_ecm: bool,
) -> float:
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
        max_extra_loops=60,
    )
    return r.range_km


def build_insights(
    *,
    route: Route,
    vehicle: Vehicle,
    battery: Battery,
    env: Environment,
    climate: ClimateInputs,
    mc: MCResult,
    soc_pct: float,
    mode: str,
    traffic: str,
    use_ecm: bool,
) -> TripInsight:
    soc0 = soc_pct / 100.0
    planned = mc.planned_distance_km

    # Arrival SoC from median trajectory at planned distance
    arrival = battery.soc_min * 100.0
    traj = mc.median_march.trajectory
    if traj:
        for i, p in enumerate(traj):
            if p.distance_km >= planned:
                if i == 0:
                    arrival = p.soc * 100.0
                else:
                    prev = traj[i - 1]
                    span = p.distance_km - prev.distance_km
                    frac = 0.0 if span <= 0 else (planned - prev.distance_km) / span
                    arrival = (prev.soc + frac * (p.soc - prev.soc)) * 100.0
                break
        else:
            # Trip longer than simulated path before floor — extrapolate
            last = traj[-1]
            if last.distance_km > 0 and last.soc > battery.soc_min:
                rate = (soc0 - last.soc) / last.distance_km
                arrival = max(battery.soc_min, soc0 - rate * planned) * 100.0
            else:
                arrival = last.soc * 100.0

    reserve = 10.0  # preferred arrival reserve (%)
    margin_km = mc.p10_km - planned

    # Reference: mild flat cruise, HVAC off, eco, low traffic
    mild_env = Environment(t_amb_c=22.0, altitude_m=env.altitude_m)
    mild_climate = ClimateInputs(enabled=False)
    flat = Route.synthetic_constant_grade(
        length_km=min(20.0, max(route.total_distance_km, 10.0)),
        grade=0.0,
        segment_m=100.0,
        speed_limit_ms=13.9,
        name="ref_flat",
    )
    reference = _one_shot_range(
        flat, vehicle, battery, mild_env, mild_climate, soc0, "eco", "low", use_ecm
    )

    # Ablation deltas vs current settings (single march, fast)
    baseline = _one_shot_range(
        route, vehicle, battery, env, climate, soc0, mode, traffic, use_ecm
    )
    factors: list[FactorImpact] = []

    no_hvac = ClimateInputs(
        cabin_set_c=climate.cabin_set_c,
        n_passengers=climate.n_passengers,
        enabled=False,
    )
    r_no_hvac = _one_shot_range(route, vehicle, battery, env, no_hvac, soc0, mode, traffic, use_ecm)
    factors.append(
        FactorImpact(
            "Climate / HVAC",
            r_no_hvac - baseline,
            f"Ambient {env.t_amb_c:.0f}°C, cabin {climate.cabin_set_c:.0f}°C"
            if climate.enabled
            else "HVAC off",
        )
    )

    mild_t = Environment(t_amb_c=22.0, altitude_m=env.altitude_m)
    r_mild_t = _one_shot_range(
        route, vehicle, battery, mild_t, climate, soc0, mode, traffic, use_ecm
    )
    factors.append(
        FactorImpact(
            "Temperature",
            r_mild_t - baseline,
            f"{env.t_amb_c:.0f}°C vs mild 22°C reference",
        )
    )

    r_eco = _one_shot_range(route, vehicle, battery, env, climate, soc0, "eco", traffic, use_ecm)
    factors.append(
        FactorImpact("Driving mode", r_eco - baseline, f"Current mode: {mode}")
    )

    r_low_traf = _one_shot_range(route, vehicle, battery, env, climate, soc0, mode, "low", use_ecm)
    factors.append(
        FactorImpact("Traffic", r_low_traf - baseline, f"Current: {traffic}")
    )

    flat_route = Route.synthetic_constant_grade(
        length_km=route.total_distance_km,
        grade=0.0,
        segment_m=50.0,
        speed_limit_ms=route.segments[0].speed_limit_ms if route.segments else 13.9,
        name="ablate_flat",
    )
    r_flat = _one_shot_range(
        flat_route, vehicle, battery, env, climate, soc0, mode, traffic, use_ecm
    )
    factors.append(
        FactorImpact(
            "Terrain / grade",
            r_flat - baseline,
            f"Route {route.name} vs flat equivalent",
        )
    )

    # Sort by absolute impact
    factors.sort(key=lambda f: abs(f.delta_km), reverse=True)

    tips: list[str] = []
    if not mc.can_make_it:
        tips.append(
            f"P10 ({mc.p10_km:.0f} km) is short of the {planned:.0f} km trip — charge before leaving or shorten the plan."
        )
    if arrival < reserve and mc.can_make_it:
        tips.append(
            f"Arrival SoC ≈ {arrival:.0f}% is below a {reserve:.0f}% reserve — top up or switch to Eco."
        )
    if climate.enabled and abs(env.t_amb_c - climate.cabin_set_c) > 8:
        hvac_w = climate_power(climate, env, t_elapsed_s=120.0)
        tips.append(
            f"HVAC draws ~{hvac_w/1000:.1f} kW now — precondition while plugged in to protect range."
        )
    if mode == "sport":
        tips.append("Sport mode raises consumption — Eco typically recovers several km on the same route.")
    if traffic in ("heavy", "very_heavy"):
        tips.append("Heavy traffic burns energy in stop–go — leave earlier or pick a freer corridor.")
    mean_grade = 0.0
    if route.segments:
        mean_grade = sum(s.grade for s in route.segments) / len(route.segments)
    if mean_grade > 0.02:
        tips.append(
            "Sustained climb ahead: division-based range will overpredict — trust the march P10."
        )
    if mc.median_march.division_range_km > mc.p10_km * 1.25:
        over = (mc.median_march.division_range_km / max(mc.p10_km, 1e-6) - 1) * 100
        tips.append(
            f"Naive G.8 division overpredicts by ~{over:.0f}% vs HERA on this profile."
        )
    if not tips:
        tips.append("Margins look healthy — keep a ~10% arrival reserve as a habit.")

    gap = reference - mc.p10_km
    if gap > 15:
        explanation = (
            f"Dynamic P10 is {mc.p10_km:.0f} km, about {gap:.0f} km below a mild flat Eco reference "
            f"({reference:.0f} km), mainly from terrain, climate, and traffic."
        )
    else:
        explanation = (
            f"Conditions are close to a mild reference. Displayed P10 ({mc.p10_km:.0f} km) is the "
            f"conservative Monte Carlo bound — about 90% of simulated futures stay above it."
        )

    return TripInsight(
        arrival_soc_pct=float(arrival),
        arrival_reserve_pct=reserve,
        margin_km=float(margin_km),
        reference_range_km=float(reference),
        factors=factors,
        tips=tips[:4],
        explanation=explanation,
    )


def cruise_wh_per_km(vehicle: Vehicle, env: Environment, v_ms: float = 16.7) -> float:
    phys = segment_physics(
        vehicle=vehicle,
        env=env,
        distance_m=1000.0,
        grade=0.0,
        v_ms=v_ms,
        v_prev_ms=v_ms,
    )
    return phys.e_wh
