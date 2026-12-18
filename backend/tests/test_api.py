import json

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app import main

client = TestClient(app)


@pytest.fixture
def dataset(tmp_path, monkeypatch):
    path = tmp_path / "usage.json"
    rows = [
        {"date": "2026-01-01", "service": "Echo", "region": "x", "requests": 100, "errors": 2, "p95_ms": 10, "cost_usd": 1.5},
        {"date": "2026-01-01", "service": "echo", "region": "x", "requests": 100, "errors": 2, "p95_ms": 10, "cost_usd": 1.5},
        {"date": "2026-01-02", "service": "echo", "region": "x", "requests": 200, "errors": 4, "p95_ms": None, "cost_usd": -2},
        {"date": "2026-01-03", "service": "other", "region": "y", "requests": 50, "errors": 0, "p95_ms": 20, "cost_usd": 3},
    ]
    path.write_text(json.dumps(rows), encoding="utf-8")
    monkeypatch.setattr(main, "DATA_PATH", path)
    return path


def test_health_and_summary(dataset):
    assert client.get("/api/health").json()["status"] == "ok"
    result = client.get("/api/summary").json()
    assert result["records"] == 3
    assert result["total_requests"] == 350
    assert result["total_errors"] == 6
    assert result["total_cost_usd"] == 4.5
    assert result["data_quality"]["exact_duplicates_removed"] == 1


def test_service_and_date_filters(dataset):
    result = client.get("/api/records", params={"service": "ECHO", "start_date": "2026-01-02"}).json()
    assert result["count"] == 1
    assert result["records"][0]["service"] == "echo"


def test_invalid_date_and_range(dataset):
    assert client.get("/api/records", params={"start_date": "yesterday"}).status_code == 422
    assert client.get("/api/records", params={"start_date": "2026-02-01", "end_date": "2026-01-01"}).status_code == 400


def test_missing_latency_and_invalid_cost(dataset):
    result = client.get("/api/summary", params={"service": "echo"}).json()
    assert result["avg_p95_ms"] == 10
    assert result["missing_latency_records"] == 1
    assert result["total_cost_usd"] == 1.5
    assert any(i["type"] == "invalid_cost" for i in result["data_quality"]["issues"])


def test_empty_results(dataset):
    assert client.get("/api/summary", params={"service": "absent"}).json()["records"] == 0
    assert client.get("/api/trends", params={"service": "absent"}).json()["trends"] == []


def test_conflicting_normalized_rows_are_retained(dataset):
    path = dataset
    rows = json.loads(path.read_text(encoding="utf-8"))
    rows.append({"date": "2026-01-01", "service": "ECHO", "region": "x", "requests": 8, "errors": 1, "p95_ms": 11, "cost_usd": 2})
    path.write_text(json.dumps(rows), encoding="utf-8")
    result = client.get("/api/summary", params={"service": "echo", "start_date": "2026-01-01", "end_date": "2026-01-01"}).json()
    assert result["records"] == 2
    assert result["total_requests"] == 108
    assert any(i["type"] == "conflicting_duplicate" for i in result["data_quality"]["issues"])
