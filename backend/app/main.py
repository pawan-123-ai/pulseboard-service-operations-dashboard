from datetime import date
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .data import DATA_PATH, aggregate, build_insights, daily_trends, filtered_records, load_records, service_summaries

app = FastAPI(title="Pulseboard Service Operations API", version="1.0.0", description="Operational usage analytics from the supplied service usage dataset.")
app.add_middleware(CORSMiddleware, allow_origins=[x.strip() for x in __import__("os").getenv("CORS_ORIGINS", "*").split(",")], allow_credentials=False, allow_methods=["GET"], allow_headers=["*"])


def get_dataset():
    return load_records(DATA_PATH)


def select(service: str | None, start_date: date | None, end_date: date | None):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=400, detail="start_date must be on or before end_date")
    records, quality = get_dataset()
    return filtered_records(records, service, start_date, end_date), quality


Service = Annotated[str | None, Query(description="Optional service name; matching is case and whitespace insensitive.")]
Start = Annotated[date | None, Query(description="Inclusive ISO date, YYYY-MM-DD.")]
End = Annotated[date | None, Query(description="Inclusive ISO date, YYYY-MM-DD.")]


@app.get("/api/health")
def health():
    records, quality = get_dataset()
    return {"status": "ok", "dataset_available": DATA_PATH.exists(), "records": len(records), "services": sorted({r["service"] for r in records}), "date_range": {"start": min((r["date"] for r in records), default=None), "end": max((r["date"] for r in records), default=None)}, "data_quality": {"source_rows": quality["source_rows"], "exact_duplicates_removed": quality["exact_duplicates_removed"], "invalid_rows": quality["invalid_rows"]}}


@app.get("/api/summary")
def summary(service: Service = None, start_date: Start = None, end_date: End = None):
    records, quality = select(service, start_date, end_date)
    return {**aggregate(records), "data_quality": quality}


@app.get("/api/services")
def services(service: Service = None, start_date: Start = None, end_date: End = None):
    records, _ = select(service, start_date, end_date)
    return {"services": service_summaries(records), "count": len(service_summaries(records)), "thresholds": {"watch_error_rate": 0.01, "critical_error_rate": 0.02, "watch_latency_ms": 500, "critical_latency_ms": 1000}}


@app.get("/api/records")
def records(service: Service = None, start_date: Start = None, end_date: End = None):
    selected, quality = select(service, start_date, end_date)
    return {"records": selected, "count": len(selected), "data_quality": quality}


@app.get("/api/trends")
def trends(service: Service = None, start_date: Start = None, end_date: End = None):
    selected, _ = select(service, start_date, end_date)
    return {"trends": daily_trends(selected), "count": len(daily_trends(selected))}


@app.get("/api/insights")
def insights(service: Service = None, start_date: Start = None, end_date: End = None):
    selected, _ = select(service, start_date, end_date)
    return {"insights": build_insights(selected), "count": len(build_insights(selected)), "thresholds": {"watch_error_rate": 0.01, "critical_error_rate": 0.02, "watch_latency_ms": 500, "critical_latency_ms": 1000}}
