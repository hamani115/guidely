import json

from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from collections import Counter
from math import ceil

METRICS_DIRECTORY = Path("data/metrics")

QUERY_LOG_PATH = METRICS_DIRECTORY / "queries.jsonl"

_log_lock = Lock()


def log_query_metric(
    latency_ms: float,
    status: str,
    http_status: int,
    k: int,
    source_count: int = 0,
    error_type: str | None = None,
) -> None:
    METRICS_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "latency_ms": round(
            latency_ms,
            2,
        ),
        "status": status,
        "http_status": http_status,
        "k": k,
        "source_count": source_count,
        "error_type": error_type,
    }

    with _log_lock:
        with QUERY_LOG_PATH.open(
            "a",
            encoding="utf-8",
        ) as file:
            file.write(json.dumps(record) + "\n")


def load_query_metrics() -> list[dict]:
    if not QUERY_LOG_PATH.exists():
        return []

    records = []

    with QUERY_LOG_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:
        for line in file:
            line = line.strip()

            if not line:
                continue

            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                continue

    return records


def percentile(
    values: list[float],
    percentile_value: float,
) -> float | None:
    if not values:
        return None

    ordered = sorted(values)

    position = ceil(percentile_value * len(ordered))

    index = max(
        0,
        position - 1,
    )

    return ordered[index]


def get_metrics_summary() -> dict:
    records = load_query_metrics()

    total_queries = len(records)

    successful_queries = sum(1 for record in records if record["status"] == "success")

    no_result_queries = sum(1 for record in records if record["status"] == "no_results")

    failed_queries = sum(1 for record in records if record["status"] == "error")

    successful_latencies = [
        record["latency_ms"] for record in records if record["status"] == "success"
    ]

    median_latency_ms = None
    p95_latency_ms = None

    if successful_latencies:
        ordered = sorted(successful_latencies)

        count = len(ordered)
        midpoint = count // 2

        if count % 2 == 1:
            median_latency_ms = ordered[midpoint]
        else:
            median_latency_ms = (ordered[midpoint - 1] + ordered[midpoint]) / 2

        p95_latency_ms = percentile(
            ordered,
            0.95,
        )

    error_counts = Counter(
        record["error_type"]
        for record in records
        if (record["status"] == "error" and record.get("error_type"))
    )

    return {
        "total_queries": total_queries,
        "successful_queries": successful_queries,
        "failed_queries": failed_queries,
        "no_result_queries": no_result_queries,
        "latency_samples": len(successful_latencies),
        "median_latency_ms": (
            round(
                median_latency_ms,
                2,
            )
            if median_latency_ms is not None
            else None
        ),
        "p95_latency_ms": (
            round(
                p95_latency_ms,
                2,
            )
            if p95_latency_ms is not None
            else None
        ),
        "error_counts": dict(error_counts),
    }
