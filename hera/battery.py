"""First-order Thevenin ECM (J.24–J.31)."""

from __future__ import annotations

from dataclasses import dataclass
import math

from hera.models import Battery


@dataclass
class ECMState:
    soc: float
    v_rc: float
    t_pack_c: float


@dataclass
class ECMStep:
    current_a: float
    u_terminal_v: float
    p_delivered_w: float
    p_requested_w: float
    limp: bool
    dsoc: float
    state: ECMState


def solve_current(ocv: float, v_rc: float, r_ohm: float, p_pre: float) -> tuple[float, float, bool]:
    """
    Solve P = (OCV − I Rohm − VRC) · I for I.
    Take the smaller (physical, low-current) root of J.29.
    Clamp to Pmax when discriminant is negative (power limp).
    Returns (I, U, limp).
    """
    # Discharge positive current convention for positive power demand
    if abs(p_pre) < 1e-6:
        u = ocv - v_rc
        return 0.0, u, False

    # For regen (negative power), allow charging current (negative I)
    if p_pre < 0:
        # Approximate with OCV-based: I ≈ P / OCV, then correct once
        i = p_pre / max(ocv - v_rc, 1.0)
        u = ocv - i * r_ohm - v_rc
        return i, u, False

    p_max = (ocv - v_rc) ** 2 / (4.0 * max(r_ohm, 1e-6))
    limp = False
    p = p_pre
    if p > p_max:
        p = p_max
        limp = True

    disc = (v_rc - ocv) ** 2 - 4.0 * r_ohm * p
    if disc < 0:
        p = p_max
        limp = True
        disc = 0.0

    sqrt_d = math.sqrt(disc)
    # J.29: I = -(VRC - OCV) ± sqrt / (2 Rohm)
    # Smaller positive root for discharge:
    i1 = (-(v_rc - ocv) + sqrt_d) / (2.0 * r_ohm)
    i2 = (-(v_rc - ocv) - sqrt_d) / (2.0 * r_ohm)
    # Physical discharge currents are positive and below I_peak = (OCV-VRC)/(2R)
    candidates = [i for i in (i1, i2) if i > 0]
    if not candidates:
        i = max(i1, i2)
    else:
        i = min(candidates)  # smaller root
    u = ocv - i * r_ohm - v_rc
    return i, u, limp


def step_ecm(
    battery: Battery,
    state: ECMState,
    p_bat_w: float,
    dt_s: float,
    t_amb_c: float,
) -> ECMStep:
    """One ECM time step: current solve, RC update, coulomb SOC, thermal."""
    if dt_s <= 0:
        return ECMStep(0.0, battery.ocv(state.soc), 0.0, p_bat_w, False, 0.0, state)

    ocv = battery.ocv(state.soc)
    r_ohm = battery.r_ohm_pack(state.soc, state.t_pack_c)
    i, u, limp = solve_current(ocv, state.v_rc, r_ohm, p_bat_w)

    # RC relaxation (J.27)
    tau = battery.rc_r_ohm * battery.rc_c_f
    alpha = math.exp(-dt_s / max(tau, 1e-6))
    v_rc_next = state.v_rc * alpha + i * battery.rc_r_ohm * (1.0 - alpha)

    # Coulomb counting: discharge positive → SOC falls
    # Qst in Ah; dsoc = I dt / (Qst * 3600)
    dsoc = -(i * dt_s) / (battery.capacity_ah * 3600.0)
    soc_next = state.soc + dsoc

    # Lumped thermal: C dT/dt = I²R − hA (T − Tamb)
    p_loss = i * i * r_ohm
    dT = (p_loss - battery.ha_w_per_k * (state.t_pack_c - t_amb_c)) * dt_s / battery.cth_j_per_k
    t_next = state.t_pack_c + dT

    new_state = ECMState(soc=soc_next, v_rc=v_rc_next, t_pack_c=t_next)
    p_del = u * i
    return ECMStep(
        current_a=i,
        u_terminal_v=u,
        p_delivered_w=p_del,
        p_requested_w=p_bat_w,
        limp=limp,
        dsoc=dsoc,
        state=new_state,
    )


def p_max_w(battery: Battery, state: ECMState) -> float:
    ocv = battery.ocv(state.soc)
    r = battery.r_ohm_pack(state.soc, state.t_pack_c)
    return (ocv - state.v_rc) ** 2 / (4.0 * max(r, 1e-6))