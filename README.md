# HERA Range Estimator

Estimates how far an electric car can go on the battery it has left. It uses vehicle physics, a battery
model and a Monte Carlo spread, shown as P10 / P50 / P90.

**Stack:** FastAPI and Python (NumPy, Pydantic) · React 19, TypeScript and Vite

## Where this fits

This is the earlier four-wheeler estimator in the HERA lineage. The current app for cars and two-wheelers
is [range-2.0](https://github.com/RHUDHRESH/range-2.0). The two-wheeler estimator is
[hera-scoot](https://github.com/RHUDHRESH/hera-scoot).

## Quick start

Requires Python and Node.js. Run these from the repository root:

```bash
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt   # Linux/macOS: .venv/bin/python
cd frontend && npm install && npm run build && cd ..
.venv/Scripts/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Open <http://127.0.0.1:8001>. The built React app is served at `/`. If the build is missing, `/`
redirects to the server-rendered page at `/legacy`.

For hot reload while working on the frontend, keep the API running and start the Vite dev server in a
second terminal. It serves on port 5174 and proxies `/api` to `http://127.0.0.1:8001`.

```bash
cd frontend && npm run dev
```

Tests:

```bash
.venv/Scripts/python -m pytest -q
```

## What it does

- **Physics and a battery model.** Vehicle physics is in `hera/physics.py`. The Thevenin pack model is in
  `hera/battery.py`. Explicit HVAC power is in `hera/climate.py`.
- **Forward integration.** `hera/march.py` steps the route forward until the state-of-charge floor, rather
  than dividing remaining energy by a constant.
- **Bucket estimate.** `hera/bucket.py` estimates consumption from driving mode, traffic and base
  consumption.
- **Monte Carlo spread.** `hera/monte_carlo.py` propagates uncertainty. The result panel shows the P10
  figure.
- **Presets and sample routes.** Vehicle classes are in `data/presets/vehicles.json`, for example the
  Nissan Leaf and Hyundai Ioniq 5 classes. Sample routes are in `data/samples/routes/`.
- **JSON API.** `GET /api/meta`, `POST /api/estimate` and `GET /health`. The legacy HTMX page is at
  `/legacy`.

## How it works

```
frontend/ (React + Vite)  ── /api ──▶  app/ (FastAPI)  ──▶  hera/ (physics, battery, climate, march, Monte Carlo)
```

The API in `app/` calls the estimator in `hera/`. The legacy page at `/legacy` is a server-rendered
HTMX interface on the same backend.

## Project structure

- `app/`: FastAPI app, JSON API, and the legacy HTMX templates and CSS
- `hera/`: the estimation engine
- `frontend/`: React and TypeScript single-page app, built with Vite
- `data/`: vehicle presets and sample routes
- `tests/`: pytest suite for the engine

## Roadmap

- Earlier four-wheeler version. For cars, use [range-2.0](https://github.com/RHUDHRESH/range-2.0).
- Vehicle presets are class-level estimates. They are labelled "(class)" in `data/presets/vehicles.json`
  and are not measured figures for a specific model.

Estimates only. Always keep a charging buffer.

---
Built by [Rhudhresh R](https://github.com/RHUDHRESH)
