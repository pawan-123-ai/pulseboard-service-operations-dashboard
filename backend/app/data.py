"""Dataset loading, normalization, aggregation, and data quality handling."""
from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path
from typing import Any

DATA_PATH = Path(os.getenv("SERVICE_USAGE_FILE", Path(__file__).parents[1] / "data" / "service-usage.json"))


def normalize_service(value: Any) -> str:
    """Normalize casing and whitespace without changing meaningful punctuation."""
    return re.sub(r"\s+", "-", str(value or "").strip().lower())


def load_records(path: Path = DATA_PATH) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not path.exists():
        return [], {"source_rows": 0, "exact_duplicates_removed": 0, "invalid_rows": 0, "issues": []}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Could not read service usage dataset: {exc}") from exc
    if not isinstance(raw, list):
        raise RuntimeError("Dataset must contain a JSON array of records.")

    issues: list[dict[str, Any]] = []
    clean: list[dict[str, Any]] = []
    seen: set[str] = set()
    removed = 0
    invalid = 0
    for index, source in enumerate(raw):
        if not isinstance(source, dict):
            invalid += 1
            issues.append({"type": "invalid_record", "row": index + 1, "message": "Record is not an object and was excluded."})
            continue
        row = dict(source)
        row["service"] = normalize_service(row.get("service"))
        try:
            row["date"] = date.fromisoformat(str(row.get("date"))).isoformat()
        except (TypeError, ValueError):
            invalid += 1
            issues.append({"type": "invalid_date", "row": index + 1, "message": "Record has an invalid date and was excluded."})
            continue
        if not row["service"] or not row.get("region"):
            invalid += 1
            issues.append({"type": "missing_identity", "row": index + 1, "message": "Record is missing service or region and was excluded."})
            continue
        signature = json.dumps(row, sort_keys=True, separators=(",", ":"), default=str)
        if signature in seen:
            removed += 1
            continue
        seen.add(signature)

        for field in ("requests", "errors"):
            val = row.get(field)
            if isinstance(val, bool) or not isinstance(val, (int, float)) or val < 0:
                issues.append({"type": "invalid_metric", "row": index + 1, "field": field, "message": f"Invalid {field}; treated as zero in totals."})
                row[field] = 0
        latency = row.get("p95_ms")
        if latency is None:
            issues.append({"type": "missing_latency", "row": index + 1, "service": row["service"], "date": row["date"], "message": "Latency is unavailable and excluded from latency averages."})
        elif isinstance(latency, bool) or not isinstance(latency, (int, float)) or latency < 0:
            issues.append({"type": "invalid_latency", "row": index + 1, "service": row["service"], "date": row["date"], "message": "Invalid latency is treated as unavailable."})
            row["p95_ms"] = None
        cost = row.get("cost_usd")
        if isinstance(cost, bool) or not isinstance(cost, (int, float)) or cost < 0:
            issues.append({"type": "invalid_cost", "row": index + 1, "service": row["service"], "date": row["date"], "value": cost, "message": "Invalid or negative cost is excluded from valid-cost totals; the original value is retained."})
        clean.append(row)

    # Keep same-day normalized collisions; they may represent a real source anomaly.
    identities: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for row in clean:
        identities.setdefault((row["date"], row["service"], str(row["region"])), []).append(row)
    for (day, service, region), rows in identities.items():
        if len(rows) > 1:
            issues.append({"type": "conflicting_duplicate", "date": day, "service": service, "region": region, "records": len(rows), "message": "Different records share a normalized date/service/region key; all were retained and aggregated."})

    return clean, {"source_rows": len(raw), "exact_duplicates_removed": removed, "invalid_rows": invalid, "issues": issues}


def filtered_records(records: list[dict[str, Any]], service: str | None = None,
                     start_date: date | None = None, end_date: date | None = None) -> list[dict[str, Any]]:
    key = normalize_service(service) if service and service != "all" else None
    return [r for r in records if (key is None or r["service"] == key)
            and (start_date is None or date.fromisoformat(r["date"]) >= start_date)
            and (end_date is None or date.fromisoformat(r["date"]) <= end_date)]


def aggregate(records: list[dict[str, Any]]) -> dict[str, Any]:
    requests = sum(r["requests"] for r in records)
    errors = sum(r["errors"] for r in records)
    latencies = [r["p95_ms"] for r in records if r.get("p95_ms") is not None]
    valid_costs = [r["cost_usd"] for r in records if isinstance(r.get("cost_usd"), (int, float)) and not isinstance(r.get("cost_usd"), bool) and r["cost_usd"] >= 0]
    return {"records": len(records), "total_requests": requests, "total_errors": errors,
            "error_rate": errors / requests if requests else 0,
            "avg_p95_ms": sum(latencies) / len(latencies) if latencies else None,
            "total_cost_usd": round(sum(valid_costs), 2), "valid_cost_records": len(valid_costs),
            "missing_latency_records": len(records) - len(latencies)}


def service_summaries(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in records:
        groups.setdefault(row["service"], []).append(row)
    out = []
    for name, rows in groups.items():
        stats = aggregate(rows)
        regions = sorted({str(r["region"]) for r in rows})
        avg_latency = stats["avg_p95_ms"]
        error_rate = stats["error_rate"]
        status = "critical" if error_rate >= .02 or (avg_latency is not None and avg_latency >= 1000) else "watch" if error_rate >= .01 or (avg_latency is not None and avg_latency >= 500) else "healthy"
        out.append({"service": name, "region": ", ".join(regions), **stats, "health": status})
    return sorted(out, key=lambda x: x["total_requests"], reverse=True)


def daily_trends(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    days: dict[str, list[dict[str, Any]]] = {}
    for row in records:
        days.setdefault(row["date"], []).append(row)
    result = []
    for day, rows in sorted(days.items()):
        stats = aggregate(rows)
        result.append({"date": day, "requests": stats["total_requests"], "errors": stats["total_errors"],
                       "error_rate": stats["error_rate"], "avg_p95_ms": stats["avg_p95_ms"], "cost_usd": stats["total_cost_usd"]})
    return result


def build_insights(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    summaries = service_summaries(records)
    insights: list[dict[str, Any]] = []
    if not summaries:
        return insights
    busiest = summaries[0]
    insights.append({"kind": "traffic", "severity": "info", "title": "Traffic leader", "description": f"{busiest['service']} handled {busiest['total_requests']:,} requests, the highest volume in this selection."})
    for item in summaries:
        if item["error_rate"] >= .02:
            insights.append({"kind": "errors", "severity": "critical", "title": f"Elevated errors: {item['service']}", "description": f"Error rate is {item['error_rate']:.2%}, above the 2% critical threshold."})
        elif item["error_rate"] >= .01:
            insights.append({"kind": "errors", "severity": "warning", "title": f"Error rate watch: {item['service']}", "description": f"Error rate is {item['error_rate']:.2%}, above the 1% watch threshold."})
        if item["avg_p95_ms"] is not None and item["avg_p95_ms"] >= 500:
            insights.append({"kind": "latency", "severity": "critical" if item["avg_p95_ms"] >= 1000 else "warning", "title": f"High latency: {item['service']}", "description": f"Average recorded p95 latency is {item['avg_p95_ms']:.0f} ms; watch begins at 500 ms and critical at 1,000 ms."})
        # Compare the earliest and latest thirds to surface sustained movement.
        ordered = sorted((r for r in records if r["service"] == item["service"] and r.get("p95_ms") is not None), key=lambda r: r["date"])
        if len(ordered) >= 6:
            n = max(1, len(ordered) // 3)
            early = sum(r["p95_ms"] for r in ordered[:n]) / n
            late = sum(r["p95_ms"] for r in ordered[-n:]) / n
            if late - early >= 100 and late > early * 1.25:
                insights.append({"kind": "trend", "severity": "warning", "title": f"Latency is rising: {item['service']}", "description": f"Average p95 moved from {early:.0f} ms in the first third to {late:.0f} ms in the last third of the selected period."})
    spender = max(summaries, key=lambda x: x["total_cost_usd"])
    insights.append({"kind": "cost", "severity": "info", "title": "Highest valid spend", "description": f"{spender['service']} has the highest valid cost at ${spender['total_cost_usd']:,.2f}; negative or invalid values are excluded."})
    return insights
