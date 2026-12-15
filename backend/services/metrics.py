import json
import logging

from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from collections import Counter
from math import ceil

METRICS_DIRECTORY = Path("data/metrics")

QUERY_LOG_PATH = METRICS_DIRECTORY / "queries.jsonl"

FAILURE_LOG_PATH = METRICS_DIRECTORY / "failures.jsonl"

logger = logging.getLogger(__name__)

_log_lock = Lock()


def append_jsonl_record(
    path: Path,
    record: dict,
) -> None:

    try:
        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        with _log_lock:
            with path.open(
                "a",
                encoding="utf-8",
            ) as file:
                file.write(json.dumps(record) + "\n")

    except OSError:
        logger.exception(
            "Failed to write metrics record to %s",
            path,
        )


def log_query_metric(
    latency_ms: float,
    status: str,
    http_status: int,
    k: int,
    source_count: int = 0,
    error_type: str | None = None,
) -> None:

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

    append_jsonl_record(
        QUERY_LOG_PATH,
        record,
    )


def log_operation_failure(
    operation: str,
    http_status: int,
    error_type: str,
) -> None:

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "operation": operation,
        "http_status": http_status,
        "error_type": error_type,
    }

    append_jsonl_record(
        FAILURE_LOG_PATH,
        record,
    )


def load_jsonl_records(path: Path) -> list[dict]:

    if not path.exists():
        return []

    records = []

    with _log_lock:
        with path.open(
            "r",
            encoding="utf-8",
        ) as file:

            for line in file:
                line = line.strip()

                if not line:
                    continue

                try:
                    record = json.loads(line)

                    if isinstance(record, dict):
                        records.append(record)

                except json.JSONDecodeError:
                    continue

    return records


def load_query_metrics() -> list[dict]:
    return load_jsonl_records(QUERY_LOG_PATH)


def load_operation_failures() -> list[dict]:
    return load_jsonl_records(FAILURE_LOG_PATH)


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
    operation_failures = load_operation_failures()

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
        if (record["status"] in ("error", "no_results") and record.get("error_type"))
    )

    error_counts.update(
        record["error_type"]
        for record in operation_failures
        if record.get("error_type")
    )

    operation_failure_counts = Counter(
        record["operation"] for record in operation_failures if record.get("operation")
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
        "total_operation_failures": len(operation_failures),
        "operation_failure_counts": dict(operation_failure_counts),
    }
