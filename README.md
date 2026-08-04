# HERA Range Estimator

Hybrid physics–ECM–Monte Carlo remaining-range estimator (Phase 0–2) with React SPA.

## Run (API + built SPA)

```bash
cd /mnt/c/Users/hp/OneDrive/Desktop/Range
python3 -m pip install -r requirements.txt --break-system-packages
cd frontend && npm install && npm run build && cd ..
PYTHONPATH=. uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```

Open http://127.0.0.1:8001

- SPA (React build): `/`
- Legacy HTMX UI: `/legacy`
- JSON API: `POST /api/estimate`, `GET /api/meta`

## Frontend dev (hot reload)

Keep API on 8001, then:

```bash
cd frontend && npm run dev
```

Vite proxies `/api` → `http://127.0.0.1:8001` (port 5174).

## Tests

```bash
cd /mnt/c/Users/hp/OneDrive/Desktop/Range
PYTHONPATH=. pytest -q
```

## What it does

- **Bucket** — Notes energy model (mode × traffic × EC_base)
- **March** — forward-integrate route until SoC floor (not G.8 division)
- **ECM** — Thevenin pack with power-limp clamp
- **Climate** — explicit HVAC power (H.3)
- **Monte Carlo** — P10 / P50 / P90; UI displays **P10**
