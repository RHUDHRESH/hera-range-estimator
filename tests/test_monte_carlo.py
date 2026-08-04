"""Monte Carlo quantile ordering and coverage helper."""

import numpy as np

from hera.evaluate import asymmetric_loss, coverage, mape
from hera.models import ClimateInputs, Environment, load_vehicle_preset
from hera.monte_carlo import estimate_range_mc
from hera.route import Route


def test_mc_quantile_ordering():
    route = Route.synthetic_constant_grade(
        length_km=15.0, grade=0.0, segment_m=100.0, name="flat_mc"
    )
    cfg = load_vehicle_preset("nissan_leaf")
    mc = estimate_range_mc(
        route,
        vehicle=cfg.vehicle,
        battery=cfg.battery,
        env=Environment(t_amb_c=25.0),
        climate=ClimateInputs(enabled=False),
        soc_pct=80.0,
        mode="normal",
        traffic="low",
        planned_distance_km=40.0,
        n_samples=20,
        seed=7,
        use_ecm=True,
    )
    assert mc.p10_km <= mc.p50_km <= mc.p90_km
    assert mc.mean_km > 0
    assert mc.bucket.range_km > 0


def test_evaluate_helpers():
    y = np.array([100.0, 80.0, 60.0])
    pred = np.array([90.0, 85.0, 60.0])  # one overprediction
    assert abs(coverage(y, pred) - (100.0 * 2 / 3)) < 1e-9
    assert mape(y, pred) > 0
    assert asymmetric_loss(y, pred, w=10) > asymmetric_loss(y, pred, w=1)