# Pulseboard — Service Operations Dashboard

Pulseboard is a responsive service-operations dashboard backed by FastAPI and a React/Vite client. It summarizes the supplied service usage dataset, charts daily request and latency patterns, and derives operational signals from the selected records.

## Implementation plan

1. Audit the complete supplied dataset and preserve its source values.
2. Implement a normalization and validation layer with transparent data-quality reporting.
3. Expose filtered summary, service, record, trend, and insight endpoints in FastAPI.
4. Build a responsive React dashboard that loads every view from the API.
5. Cover the calculations, filters, anomalies, and empty states with API tests; build the frontend for production.

## Dataset audit

The source file contains 241 rows across 30 dates (2026-10-01 through 2026-10-30). There are eight normalized services. One exact duplicate row appears for `payments-api` on 2026-10-12; it is removed once. The mixed-case `Payments-API` row on 2026-10-19 normalizes to `payments-api` but has different metrics from the same-day record. Both are retained and a `conflicting_duplicate` quality issue is reported. That same date has no `web-gateway` record; no missing row is synthesized. Two latency values are null. One `search` cost is negative (-$130.28); the record remains in the data, while that cost is excluded from valid-cost sums. The original input file is copied byte-for-byte into `backend/data/service-usage.json`.

## Data handling

- Service names are trimmed, lowercased, and whitespace is converted to hyphens.
- Exact duplicate normalized records are removed. Different records with the same normalized date/service/region are retained and flagged.
- Null/invalid latency values stay unavailable and are excluded from averages. Latency averages are arithmetic means of recorded daily p95 values (not a recomputed percentile).
- Costs below zero and nonnumeric costs remain visible in raw records but are excluded from valid cost totals. The source value and row are identified in the quality report.
- Invalid/missing identity fields and invalid dates are excluded with row-level issue descriptions. Invalid/negative request and error counts are reported and treated as zero.
- No synthetic rows are generated for absent service/date combinations. Aggregates use observed records only.

Service status thresholds: **watch** begins at a 1% aggregate error rate or 500 ms average p95; **critical** begins at 2% or 1,000 ms. Critical wins if either critical threshold is crossed.

## Project structure

```text
backend/app/       API and data handling
backend/data/      supplied source dataset (unchanged)
backend/tests/     FastAPI TestClient tests
frontend/src/      React dashboard and styles
render.yaml        Render API deployment configuration
frontend/vercel.json  Vercel SPA configuration
```

## Run locally

Requires Python 3.10+ and Node.js 18+.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open the Vite URL (usually http://localhost:5173). The API defaults to http://localhost:8000. Set `VITE_API_URL` in `frontend/.env.local` if the API is hosted elsewhere. Set `SERVICE_USAGE_FILE` to use a different JSON file, and `CORS_ORIGINS` to a comma-separated list of allowed frontend origins.

## API

Interactive OpenAPI documentation is available at `http://localhost:8000/docs`.

| Endpoint | Purpose |
|---|---|
| `GET /api/health` | API and dataset status, available date range |
| `GET /api/summary` | Aggregate KPIs and complete data-quality report |
| `GET /api/services` | Per-service health and totals, with threshold definitions |
| `GET /api/records` | Normalized source observations and data-quality report |
| `GET /api/trends` | Daily request, error, latency, and cost series |
| `GET /api/insights` | Data-derived traffic, reliability, latency, and spend observations |

All data endpoints accept optional `service`, `start_date`, and `end_date` query parameters. Dates are inclusive and use `YYYY-MM-DD`; invalid dates receive HTTP 422 and reversed date ranges receive HTTP 400.

## Tests and production build

```powershell
cd backend
python -m pytest -q
cd ..\frontend
npm run build
```

## Deployment

### Render (backend)

Create a Render web service from this repository and use the included `render.yaml` Blueprint. The API runs from `backend/`, and the dataset is bundled with the app. After deploying the frontend, set `CORS_ORIGINS` to its exact HTTPS origin.

### Vercel (frontend)

Import this repository in Vercel and set the project root to `frontend`. Add `VITE_API_URL` with the deployed Render API origin (no trailing slash), then deploy. `frontend/vercel.json` supports client-side route fallback.

## Notes

The dataset is a fixed snapshot. Operational insights are recalculated from each filtered selection, but they do not represent live monitoring. No credentials or API keys are required.


## Live Project Links

- **Live Dashboard:** https://pulseboard-service-operations-dashb.vercel.app/
- **Backend API:** https://pulseboard-service-operations-dashboard.onrender.com
- **API Documentation:** https://pulseboard-service-operations-dashboard.onrender.com/docs
- **GitHub Repository:** https://github.com/pawan-123-ai/pulseboard-service-operations-dashboard

## Project Status

Successfully developed, tested, and deployed.
