"""Route geometry: Haversine, elevation smoothing, slope (G.1–G.2 + H)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from hera.models import EARTH_RADIUS_M


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Ground distance in metres (G.1)."""
    phi1, phi2 = np.radians(lat1), np.radians(lat2)
    dphi = np.radians(lat2 - lat1)
    dlam = np.radians(lon2 - lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(phi1) * np.cos(phi2) * np.sin(dlam / 2) ** 2
    return float(2 * EARTH_RADIUS_M * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0))))


def smooth_elevation(alt_m: np.ndarray, window: int = 7, polyorder: int = 2) -> np.ndarray:
    """Savitzky–Golay-style smooth; falls back to moving average if window too short."""
    n = len(alt_m)
    if n < 3:
        return alt_m.copy()
    w = min(window, n if n % 2 == 1 else n - 1)
    if w < 3:
        return alt_m.copy()
    if w % 2 == 0:
        w -= 1
    polyorder = min(polyorder, w - 1)
    # Local polynomial fit (SG) without SciPy dependency
    half = w // 2
    x = np.arange(w, dtype=float)
    A = np.vander(x, N=polyorder + 1, increasing=True)
    pinv = np.linalg.pinv(A)
    out = alt_m.copy().astype(float)
    for i in range(n):
        lo = i - half
        hi = i + half + 1
        if lo < 0 or hi > n:
            # edge: shrink window
            lo2 = max(0, i - half)
            hi2 = min(n, i + half + 1)
            xs = np.arange(hi2 - lo2, dtype=float)
            As = np.vander(xs, N=min(polyorder + 1, hi2 - lo2), increasing=True)
            coef = np.linalg.lstsq(As, alt_m[lo2:hi2], rcond=None)[0]
            out[i] = float(As[i - lo2] @ coef)
        else:
            coef = pinv @ alt_m[lo:hi]
            out[i] = float(A[half] @ coef)
    return out


@dataclass
class Segment:
    distance_m: float
    grade: float  # rise/run as fraction (not %)
    altitude_m: float
    speed_limit_ms: float = 13.9  # ~50 km/h


@dataclass
class Route:
    segments: list[Segment]
    name: str = "route"

    @property
    def total_distance_m(self) -> float:
        return sum(s.distance_m for s in self.segments)

    @property
    def total_distance_km(self) -> float:
        return self.total_distance_m / 1000.0

    @classmethod
    def from_trace(
        cls,
        lats: np.ndarray,
        lons: np.ndarray,
        alts: np.ndarray,
        *,
        speed_limit_ms: float = 13.9,
        name: str = "trace",
        smooth: bool = True,
        clip_grade: float = 0.20,
    ) -> Route:
        alts = np.asarray(alts, dtype=float)
        if smooth:
            alts = smooth_elevation(alts)
        segs: list[Segment] = []
        for i in range(len(lats) - 1):
            d = haversine(float(lats[i]), float(lons[i]), float(lats[i + 1]), float(lons[i + 1]))
            if d < 1e-3:
                continue
            rise = float(alts[i + 1] - alts[i])
            grade = rise / d
            grade = float(np.clip(grade, -clip_grade, clip_grade))
            segs.append(
                Segment(
                    distance_m=d,
                    grade=grade,
                    altitude_m=float(alts[i]),
                    speed_limit_ms=speed_limit_ms,
                )
            )
        return cls(segments=segs, name=name)

    @classmethod
    def from_csv(cls, path: str | Path, **kwargs) -> Route:
        path = Path(path)
        data = np.genfromtxt(path, delimiter=",", names=True, dtype=None, encoding="utf-8")
        return cls.from_trace(
            data["lat"],
            data["lon"],
            data["alt_m"],
            name=path.stem,
            **kwargs,
        )

    @classmethod
    def synthetic_constant_grade(
        cls,
        *,
        length_km: float,
        grade: float,
        segment_m: float = 50.0,
        speed_limit_ms: float = 13.9,
        name: str = "synthetic",
        start_lat: float = 13.08,
        start_lon: float = 80.27,
        start_alt_m: float = 10.0,
    ) -> Route:
        """Build a constant-grade route without needing a CSV."""
        n = max(2, int(round(length_km * 1000.0 / segment_m)) + 1)
        # Approximate 50 m steps in longitude at this latitude
        meters_per_deg_lon = 111_320.0 * np.cos(np.radians(start_lat))
        dlon = (segment_m / meters_per_deg_lon)
        lats = np.full(n, start_lat)
        lons = start_lon + np.arange(n) * dlon
        alts = start_alt_m + np.arange(n) * segment_m * grade
        return cls.from_trace(
            lats,
            lons,
            alts,
            speed_limit_ms=speed_limit_ms,
            name=name,
            smooth=False,
            clip_grade=0.25,
        )


def load_sample_route(name: str) -> Route:
    base = Path(__file__).resolve().parents[1] / "data" / "samples" / "routes"
    path = base / f"{name}.csv"
    if path.exists():
        return Route.from_csv(path)
    # Fallbacks
    if name.startswith("grade"):
        return Route.synthetic_constant_grade(
            length_km=20.0, grade=0.055, name=name, speed_limit_ms=16.7
        )
    return Route.synthetic_constant_grade(
        length_km=20.0, grade=0.0, name=name, speed_limit_ms=16.7
    )