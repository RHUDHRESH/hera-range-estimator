"""Pydantic request/response schemas."""

from __future__ import annotations

from pydantic import BaseModel, Field


class EstimateRequest(BaseModel):
    vehicle_preset: str = "nissan_leaf"
    soc_pct: float = Field(80.0, ge=0, le=100)
    battery_capacity_kwh: float | None = Field(None, gt=0)
    planned_distance_km: float = Field(50.0, gt=0)
    driving_mode: str = "normal"
    traffic: str = "medium"
    ec_base_kwh_per_km: float = Field(0.15, gt=0)
    route_preset: str = "flat_20km"
    t_amb_c: float = 25.0
    cabin_set_c: float = 22.0
    n_passengers: int = Field(1, ge=0, le=8)
    climate_enabled: bool = True
    use_ecm: bool = True
    n_samples: int = Field(30, ge=5, le=100)
    unknown_corridor: bool = False


class BucketOut(BaseModel):
    range_km: float
    soc_final_pct: float
    ec_mode_kwh_per_km: float
    e_used_kwh: float
    e_remaining_kwh: float


class FactorOut(BaseModel):
    name: str
    delta_km: float
    detail: str


class EstimateOut(BaseModel):
    p10_km: float
    p50_km: float
    p90_km: float
    mean_km: float
    can_make_it: bool
    planned_distance_km: float
    required_soc_p90_pct: float
    march_range_km: float
    division_range_km: float
    energy_kwh: float
    soc_final_pct: float
    limp_events: int
    bucket: BucketOut
    trajectory_distance_km: list[float]
    trajectory_soc: list[float]
    route_name: str
    route_distance_km: float
    # 10x insights
    arrival_soc_pct: float = 0.0
    arrival_reserve_pct: float = 10.0
    margin_km: float = 0.0
    reference_range_km: float = 0.0
    factors: list[FactorOut] = []
    tips: list[str] = []
    explanation: str = ""
    confidence_width_km: float = 0.0
