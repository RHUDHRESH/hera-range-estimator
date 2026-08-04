"""Shared estimate runner for HTML and JSON APIs."""

from __future__ import annotations

from hera.insights import build_insights
from hera.models import ClimateInputs, Environment, load_vehicle_preset
from hera.monte_carlo import estimate_range_mc
from hera.route import load_sample_route
from app.schemas import BucketOut, EstimateOut, EstimateRequest, FactorOut


def run_estimate(req: EstimateRequest) -> EstimateOut:
    cfg = load_vehicle_preset(req.vehicle_preset)
    capacity = req.battery_capacity_kwh or cfg.battery.capacity_kwh
    cfg.battery.capacity_kwh = capacity
    if cfg.battery.nominal_voltage_v > 0:
        cfg.battery.capacity_ah = (capacity * 1000.0) / cfg.battery.nominal_voltage_v

    env = Environment(t_amb_c=req.t_amb_c)
    climate = ClimateInputs(
        cabin_set_c=req.cabin_set_c,
        n_passengers=req.n_passengers,
        enabled=req.climate_enabled,
    )
    route = load_sample_route(req.route_preset)

    mc = estimate_range_mc(
        route,
        vehicle=cfg.vehicle,
        battery=cfg.battery,
        env=env,
        climate=climate,
        soc_pct=req.soc_pct,
        mode=req.driving_mode,
        traffic=req.traffic,
        planned_distance_km=req.planned_distance_km,
        n_samples=max(5, min(req.n_samples, 80)),
        use_ecm=req.use_ecm,
        ec_base_kwh_per_km=req.ec_base_kwh_per_km,
        unknown_corridor=req.unknown_corridor,
    )

    insight = build_insights(
        route=route,
        vehicle=cfg.vehicle,
        battery=cfg.battery,
        env=env,
        climate=climate,
        mc=mc,
        soc_pct=req.soc_pct,
        mode=req.driving_mode,
        traffic=req.traffic,
        use_ecm=req.use_ecm,
    )

    traj = mc.median_march.trajectory
    step = max(1, len(traj) // 120)
    xs = [p.distance_km for p in traj[::step]]
    ys = [p.soc * 100.0 for p in traj[::step]]

    return EstimateOut(
        p10_km=mc.p10_km,
        p50_km=mc.p50_km,
        p90_km=mc.p90_km,
        mean_km=mc.mean_km,
        can_make_it=mc.can_make_it,
        planned_distance_km=mc.planned_distance_km,
        required_soc_p90_pct=mc.required_soc_p90 * 100.0,
        march_range_km=mc.median_march.range_km,
        division_range_km=mc.median_march.division_range_km,
        energy_kwh=mc.median_march.energy_wh / 1000.0,
        soc_final_pct=mc.median_march.soc_final * 100.0,
        limp_events=mc.median_march.limp_events,
        bucket=BucketOut(
            range_km=mc.bucket.range_km,
            soc_final_pct=mc.bucket.soc_final_pct,
            ec_mode_kwh_per_km=mc.bucket.ec_mode_kwh_per_km,
            e_used_kwh=mc.bucket.e_used_kwh,
            e_remaining_kwh=mc.bucket.e_remaining_kwh,
        ),
        trajectory_distance_km=xs,
        trajectory_soc=ys,
        route_name=route.name,
        route_distance_km=route.total_distance_km,
        arrival_soc_pct=insight.arrival_soc_pct,
        arrival_reserve_pct=insight.arrival_reserve_pct,
        margin_km=insight.margin_km,
        reference_range_km=insight.reference_range_km,
        factors=[FactorOut(name=f.name, delta_km=f.delta_km, detail=f.detail) for f in insight.factors],
        tips=insight.tips,
        explanation=insight.explanation,
        confidence_width_km=mc.p90_km - mc.p10_km,
    )
