"""Physics and ECM unit tests."""

from hera.battery import ECMState, p_max_w, solve_current, step_ecm
from hera.models import Battery, Environment, Vehicle
from hera.physics import segment_physics


def test_solve_current_prefers_small_root():
    ocv, v_rc, r = 360.0, 0.0, 0.1
    p = 20_000.0  # 20 kW
    i, u, limp = solve_current(ocv, v_rc, r, p)
    assert not limp
    assert i > 0
    # Power identity approximately
    assert abs(u * i - p) / p < 0.02
    # Below peak current
    i_peak = (ocv - v_rc) / (2 * r)
    assert i < i_peak


def test_solve_current_limp_when_over_pmax():
    ocv, v_rc, r = 300.0, 0.0, 0.2
    p_max = (ocv - v_rc) ** 2 / (4 * r)
    i, u, limp = solve_current(ocv, v_rc, r, p_max * 2)
    assert limp
    assert abs(u * i - p_max) / p_max < 0.05


def test_segment_physics_positive_on_grade():
    v = Vehicle()
    env = Environment()
    flat = segment_physics(
        vehicle=v, env=env, distance_m=50, grade=0.0, v_ms=15.0, v_prev_ms=15.0
    )
    climb = segment_physics(
        vehicle=v, env=env, distance_m=50, grade=0.055, v_ms=15.0, v_prev_ms=15.0
    )
    assert climb.e_wh > flat.e_wh
    assert climb.p_bat_w > flat.p_bat_w


def test_ecm_step_discharges():
    b = Battery()
    s0 = ECMState(soc=0.8, v_rc=0.0, t_pack_c=25.0)
    step = step_ecm(b, s0, p_bat_w=15_000.0, dt_s=2.0, t_amb_c=25.0)
    assert step.state.soc < 0.8
    assert step.current_a > 0
