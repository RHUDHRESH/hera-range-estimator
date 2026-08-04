from hera.insights import build_insights
from hera.models import ClimateInputs, Environment, load_vehicle_preset
from hera.monte_carlo import estimate_range_mc
from hera.route import Route


def test_insights_have_factors_and_tips():
    cfg = load_vehicle_preset("nissan_leaf")
    route = Route.synthetic_constant_grade(length_km=15.0, grade=0.055, segment_m=100.0)
    env = Environment(t_amb_c=-5.0)
    climate = ClimateInputs(enabled=True, cabin_set_c=22.0)
    mc = estimate_range_mc(
        route,
        vehicle=cfg.vehicle,
        battery=cfg.battery,
        env=env,
        climate=climate,
        soc_pct=80.0,
        planned_distance_km=50.0,
        n_samples=10,
        seed=1,
        use_ecm=True,
    )
    insight = build_insights(
        route=route,
        vehicle=cfg.vehicle,
        battery=cfg.battery,
        env=env,
        climate=climate,
        mc=mc,
        soc_pct=80.0,
        mode="normal",
        traffic="low",
        use_ecm=True,
    )
    assert len(insight.factors) >= 3
    assert len(insight.tips) >= 1
    assert insight.reference_range_km > insight.margin_km  # sanity
    assert 0 <= insight.arrival_soc_pct <= 100
