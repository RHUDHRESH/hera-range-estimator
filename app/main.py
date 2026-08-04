"""FastAPI entry — HERA Range Estimator (JSON API + SPA + HTMX legacy)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.estimate_service import run_estimate
from app.schemas import EstimateOut, EstimateRequest

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIST = ROOT / "frontend" / "dist"
TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

app = FastAPI(title="HERA Range Estimator", version="0.3.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")


def _sparkline_svg(xs: list[float], ys: list[float], w: int = 420, h: int = 120) -> str:
    if len(xs) < 2:
        return ""
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    if xmax <= xmin:
        xmax = xmin + 1
    if ymax <= ymin:
        ymax = ymin + 0.01
    pad = 8

    def px(x: float) -> float:
        return pad + (x - xmin) / (xmax - xmin) * (w - 2 * pad)

    def py(y: float) -> float:
        return h - pad - (y - ymin) / (ymax - ymin) * (h - 2 * pad)

    pts = " ".join(f"{px(x):.1f},{py(y):.1f}" for x, y in zip(xs, ys))
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" height="{h}" '
        f'role="img" aria-label="SoC versus distance">'
        f'<polyline fill="none" stroke="currentColor" stroke-width="2" points="{pts}"/>'
        f"</svg>"
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/meta")
async def api_meta() -> dict:
    return {
        "modes": ["eco", "normal", "sport"],
        "traffics": ["very_low", "low", "medium", "heavy", "very_heavy"],
        "routes": ["flat_20km", "grade_5p5_20km"],
        "vehicles": [
            {"id": "nissan_leaf", "name": "Nissan Leaf (class)"},
            {"id": "hyundai_ioniq5", "name": "Hyundai Ioniq 5 (class)"},
            {"id": "tata_nexon_ev", "name": "Tata Nexon EV (class)"},
        ],
        "scenarios": [
            {
                "id": "commute_mild",
                "label": "City commute",
                "blurb": "Mild day, medium traffic, flat",
                "patch": {
                    "route_preset": "flat_20km",
                    "planned_distance_km": 35,
                    "t_amb_c": 28,
                    "cabin_set_c": 24,
                    "driving_mode": "normal",
                    "traffic": "medium",
                    "climate_enabled": True,
                    "n_samples": 28,
                },
            },
            {
                "id": "winter_highway",
                "label": "Winter highway",
                "blurb": "Cold pack + HVAC hit",
                "patch": {
                    "route_preset": "flat_20km",
                    "planned_distance_km": 120,
                    "t_amb_c": -5,
                    "cabin_set_c": 22,
                    "driving_mode": "normal",
                    "traffic": "low",
                    "climate_enabled": True,
                    "n_samples": 32,
                },
            },
            {
                "id": "mountain_climb",
                "label": "Mountain climb",
                "blurb": "5.5% grade — march vs G.8",
                "patch": {
                    "route_preset": "grade_5p5_20km",
                    "planned_distance_km": 60,
                    "t_amb_c": 18,
                    "cabin_set_c": 22,
                    "driving_mode": "normal",
                    "traffic": "low",
                    "climate_enabled": True,
                    "n_samples": 28,
                },
            },
            {
                "id": "sport_hot",
                "label": "Sport + heat",
                "blurb": "Aggressive + A/C stress",
                "patch": {
                    "route_preset": "flat_20km",
                    "planned_distance_km": 80,
                    "t_amb_c": 38,
                    "cabin_set_c": 22,
                    "driving_mode": "sport",
                    "traffic": "heavy",
                    "climate_enabled": True,
                    "n_samples": 28,
                },
            },
        ],
    }


@app.post("/api/estimate", response_model=EstimateOut)
async def api_estimate(body: EstimateRequest) -> EstimateOut:
    return run_estimate(body)


@app.get("/legacy", response_class=HTMLResponse)
async def legacy_index(request: Request) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(
        "index.html",
        {
            "request": request,
            "modes": ["eco", "normal", "sport"],
            "traffics": ["very_low", "low", "medium", "heavy", "very_heavy"],
            "routes": ["flat_20km", "grade_5p5_20km"],
        },
    )


@app.post("/estimate", response_class=HTMLResponse)
async def estimate_html(
    request: Request,
    vehicle_preset: str = Form("nissan_leaf"),
    soc_pct: float = Form(80.0),
    battery_capacity_kwh: float = Form(40.0),
    planned_distance_km: float = Form(50.0),
    driving_mode: str = Form("normal"),
    traffic: str = Form("medium"),
    ec_base_kwh_per_km: float = Form(0.15),
    route_preset: str = Form("flat_20km"),
    t_amb_c: float = Form(25.0),
    cabin_set_c: float = Form(22.0),
    n_passengers: int = Form(1),
    climate_enabled: str = Form("on"),
    use_ecm: str = Form("on"),
    n_samples: int = Form(30),
    unknown_corridor: str = Form(""),
) -> HTMLResponse:
    out = run_estimate(
        EstimateRequest(
            vehicle_preset=vehicle_preset,
            soc_pct=soc_pct,
            battery_capacity_kwh=battery_capacity_kwh,
            planned_distance_km=planned_distance_km,
            driving_mode=driving_mode,
            traffic=traffic,
            ec_base_kwh_per_km=ec_base_kwh_per_km,
            route_preset=route_preset,
            t_amb_c=t_amb_c,
            cabin_set_c=cabin_set_c,
            n_passengers=n_passengers,
            climate_enabled=(climate_enabled == "on"),
            use_ecm=(use_ecm == "on"),
            n_samples=n_samples,
            unknown_corridor=(unknown_corridor == "on"),
        )
    )
    svg = _sparkline_svg(out.trajectory_distance_km, out.trajectory_soc)
    return TEMPLATES.TemplateResponse(
        "partials/result.html",
        {
            "request": request,
            "p10": out.p10_km,
            "p50": out.p50_km,
            "p90": out.p90_km,
            "mean": out.mean_km,
            "can_make_it": out.can_make_it,
            "planned": out.planned_distance_km,
            "required_soc_p90_pct": out.required_soc_p90_pct,
            "march_range": out.march_range_km,
            "division_range": out.division_range_km,
            "energy_kwh": out.energy_kwh,
            "soc_final_pct": out.soc_final_pct,
            "limp_events": out.limp_events,
            "bucket_range": out.bucket.range_km,
            "bucket_soc_final": out.bucket.soc_final_pct,
            "bucket_ec": out.bucket.ec_mode_kwh_per_km,
            "bucket_e_used": out.bucket.e_used_kwh,
            "route_name": out.route_name,
            "route_km": out.route_distance_km,
            "sparkline": svg,
            "soc_pct": soc_pct,
        },
    )


# SPA assets (after API routes). Mount only if built.
if FRONTEND_DIST.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=str(FRONTEND_DIST / "assets")),
        name="spa_assets",
    )


@app.get("/", response_model=None)
async def spa_root():
    index = FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(index)
    from fastapi.responses import RedirectResponse

    return RedirectResponse("/legacy")
