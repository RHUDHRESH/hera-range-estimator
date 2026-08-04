"""Vehicle, battery, environment, and climate dataclasses."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json


G = 9.80665
P0 = 101325.0  # Pa
R_AIR = 287.05  # J/(kg·K)
EARTH_RADIUS_M = 6_371_000.0


@dataclass
class Vehicle:
    name: str = "Nissan Leaf (class)"
    mass_kg: float = 1600.0
    mass_eff_factor: float = 1.045
    cd_a_m2: float = 0.70
    mu_rr_0: float = 0.012
    tyre_radius_m: float = 0.33
    eta_trac: float = 0.88
    eta_regen: float = 0.70
    regen_fade_sigma: float = 0.4
    pex_w: float = 400.0
    kv_rr: float = 6.5e-5  # speed dependence of µrr (H.2)
    kt_rr: float = 0.015  # cold penalty on µrr (H.2)

    @property
    def mass_eff(self) -> float:
        return self.mass_kg * self.mass_eff_factor


@dataclass
class Battery:
    capacity_kwh: float = 40.0
    capacity_ah: float = 120.0
    nominal_voltage_v: float = 333.0
    cells_series: int = 96
    r0_ohm: float = 0.08
    rc_r_ohm: float = 0.03
    rc_c_f: float = 2000.0
    alpha_r_per_k: float = 0.025
    t_ref_c: float = 25.0
    soc_min: float = 0.05
    # lumped thermal (J.26-style simplified)
    cth_j_per_k: float = 80_000.0
    ha_w_per_k: float = 12.0

    @property
    def capacity_wh(self) -> float:
        return self.capacity_kwh * 1000.0

    def ocv(self, soc: float) -> float:
        """Simple OCV curve: ~3.0–4.2 V/cell vs SOC."""
        soc = max(0.0, min(1.0, soc))
        v_cell = 3.0 + 1.2 * soc - 0.15 * (soc - 0.5) ** 2
        return v_cell * self.cells_series

    def r_ohm_pack(self, soc: float, t_c: float) -> float:
        """Rohm(T, SOC) = R0(SOC) · exp(-α(T − Tref))  (J.25)."""
        soc = max(0.05, min(1.0, soc))
        r0 = self.r0_ohm * (1.0 + 0.6 * (1.0 - soc) ** 2)
        return r0 * float(__import__("math").exp(-self.alpha_r_per_k * (t_c - self.t_ref_c)))


@dataclass
class Environment:
    t_amb_c: float = 25.0
    altitude_m: float = 0.0
    wind_ms: float = 0.0

    def air_density(self, altitude_m: float | None = None) -> float:
        """H.1: p from barometric formula, ρ = p / (R T)."""
        h = self.altitude_m if altitude_m is None else altitude_m
        t_k = self.t_amb_c + 273.15
        p = P0 * (1.0 - 2.25577e-5 * h) ** 5.25588
        return p / (R_AIR * t_k)


@dataclass
class ClimateInputs:
    cabin_set_c: float = 22.0
    n_passengers: int = 1
    q_solar_w: float = 200.0
    u_a_cabin_w_per_k: float = 35.0
    q_person_w: float = 100.0
    p_pulldown_w: float = 1500.0
    tau_pulldown_s: float = 600.0
    enabled: bool = True


@dataclass
class DrivingMode:
    name: str
    factor: float
    speed_factor: float


DRIVING_MODES: dict[str, DrivingMode] = {
    "eco": DrivingMode("Eco", 0.85, 0.90),
    "normal": DrivingMode("Normal", 1.00, 1.00),
    "sport": DrivingMode("Sport", 1.20, 1.10),
}

TRAFFIC_FACTORS: dict[str, float] = {
    "very_low": 0.95,
    "low": 1.00,
    "medium": 1.15,
    "heavy": 1.30,
    "very_heavy": 1.50,
}

# Traffic also slows free-flow speed
TRAFFIC_SPEED_FACTORS: dict[str, float] = {
    "very_low": 1.05,
    "low": 1.00,
    "medium": 0.85,
    "heavy": 0.65,
    "very_heavy": 0.45,
}


@dataclass
class VehicleConfig:
    vehicle: Vehicle = field(default_factory=Vehicle)
    battery: Battery = field(default_factory=Battery)
    environment: Environment = field(default_factory=Environment)
    climate: ClimateInputs = field(default_factory=ClimateInputs)


def load_vehicle_preset(name: str = "nissan_leaf") -> VehicleConfig:
    path = Path(__file__).resolve().parents[1] / "data" / "presets" / "vehicles.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    raw = data[name]
    vehicle = Vehicle(
        name=raw["name"],
        mass_kg=raw["mass_kg"],
        mass_eff_factor=raw["mass_eff_factor"],
        cd_a_m2=raw["cd_a_m2"],
        mu_rr_0=raw["mu_rr_0"],
        tyre_radius_m=raw["tyre_radius_m"],
        eta_trac=raw["eta_trac"],
        eta_regen=raw["eta_regen"],
        regen_fade_sigma=raw["regen_fade_sigma"],
        pex_w=raw["pex_w"],
    )
    battery = Battery(
        capacity_kwh=raw["battery_capacity_kwh"],
        capacity_ah=raw["battery_capacity_ah"],
        nominal_voltage_v=raw["nominal_voltage_v"],
        cells_series=raw["cells_series"],
        r0_ohm=raw["r0_ohm"],
        rc_r_ohm=raw["rc_r_ohm"],
        rc_c_f=raw["rc_c_f"],
        alpha_r_per_k=raw["alpha_r_per_k"],
        soc_min=raw["soc_min_pct"] / 100.0,
    )
    return VehicleConfig(vehicle=vehicle, battery=battery)