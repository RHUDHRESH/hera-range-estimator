"""Golden tests for Notes bucket estimator."""

from hera.bucket import estimate_bucket


def test_bucket_golden_example():
    # Plan sample: 40 kWh, 80%, 50 km, Eco, Medium, EC_base 0.15
    r = estimate_bucket(
        battery_capacity_kwh=40.0,
        soc_pct=80.0,
        distance_km=50.0,
        driving_mode="eco",
        traffic="medium",
        ec_base_kwh_per_km=0.15,
    )
    assert abs(r.ec_mode_kwh_per_km - 0.15 * 1.15 * 0.85) < 1e-9
    assert abs(r.e_used_kwh - 50.0 * r.ec_mode_kwh_per_km) < 1e-9
    assert abs(r.e_remaining_kwh - 32.0) < 1e-9
    assert abs(r.range_km - 32.0 / r.ec_mode_kwh_per_km) < 1e-6
    # SOC final ≈ 61.72%
    assert abs(r.soc_final_pct - (32.0 - r.e_used_kwh) / 40.0 * 100) < 1e-6


def test_bucket_normal_low():
    r = estimate_bucket(
        battery_capacity_kwh=40.0,
        soc_pct=100.0,
        distance_km=100.0,
        driving_mode="normal",
        traffic="low",
        ec_base_kwh_per_km=0.15,
    )
    assert r.f_mode == 1.0
    assert r.f_traffic == 1.0
    assert abs(r.range_km - 40.0 / 0.15) < 1e-9
