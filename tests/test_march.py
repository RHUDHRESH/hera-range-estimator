"""March vs division on sustained grade."""

from hera.march import march
from hera.models import Battery, ClimateInputs, Environment, Vehicle, load_vehicle_preset
from hera.route import Route


def test_grade_march_less_than_division():
    """Thesis-style: sustained 5.5% grade → division overpredicts vs march."""
    route = Route.synthetic_constant_grade(
        length_km=20.0,
        grade=0.055,
        segment_m=50.0,
        speed_limit_ms=16.7,
        name="grade_5p5",
    )
    cfg = load_vehicle_preset("nissan_leaf")
    env = Environment(t_amb_c=25.0)
    climate = ClimateInputs(enabled=False)

    result = march(
        route,
        vehicle=cfg.vehicle,
        battery=cfg.battery,
        env=env,
        climate=climate,
        soc0=0.80,
        mode="normal",
        traffic="low",
        use_ecm=True,
        max_extra_loops=80,
    )

    assert result.reached_floor
    assert result.range_km > 10.0
    # Division method should overpredict on sustained climb
    assert result.division_range_km > result.range_km * 1.15


def test_flat_march_completes_short_trip_energy():
    route = Route.synthetic_constant_grade(
        length_km=10.0, grade=0.0, segment_m=50.0, name="flat"
    )
    v, b = Vehicle(), Battery()
    r = march(
        route,
        vehicle=v,
        battery=b,
        env=Environment(),
        climate=ClimateInputs(enabled=False),
        soc0=0.9,
        use_ecm=False,
        max_extra_loops=40,
    )
    assert r.range_km > 50.0  # should go well beyond one loop
