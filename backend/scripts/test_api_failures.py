from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import ReadTimeout

from api.routes import router

from services.metrics import (
    load_query_metrics,
    load_operation_failures,
)


def run_tests():

    app = FastAPI()
    app.include_router(router)

    passed = 0

    with TemporaryDirectory() as directory:

        root = Path(directory)

        documents_path = root / "documents"
        documents_path.mkdir()

        empty_documents_path = root / "empty_documents"
        empty_documents_path.mkdir()

        metrics_path = root / "metrics"

        # Create an existing document for the duplicate upload test.
        (documents_path / "existing.txt").write_text(
            "This document already exists.",
            encoding="utf-8",
        )

        with patch(
            "services.metrics.QUERY_LOG_PATH",
            metrics_path / "queries.jsonl",
        ), patch(
            "services.metrics.FAILURE_LOG_PATH",
            metrics_path / "failures.jsonl",
        ), patch(
            "services.documents.DOCUMENTS_DIRECTORY",
            documents_path,
        ), TestClient(
            app
        ) as client:

            def check_response(
                name,
                response,
                expected_status,
                expected_error,
                query=False,
            ):
                nonlocal passed

                print(f"\nTEST: {name}")
                print("HTTP status:", response.status_code)
                print("Response:", response.json())

                assert response.status_code == expected_status

                assert response.json().get("detail")

                if query:
                    records = load_query_metrics()
                else:
                    records = load_operation_failures()

                assert records

                assert records[-1]["error_type"] == expected_error
                assert records[-1]["http_status"] == expected_status

                passed += 1

                print("Failure logging: PASS")
                print("Test: PASS")

            # Test 1: Empty question.
            response = client.post(
                "/api/ask",
                json={"question": "   ", "k": 3},
            )

            check_response(
                "Empty question",
                response,
                400,
                "empty_query",
                query=True,
            )

            # Tests 2–4: Simulated RAG execution failures.
            query_failures = [
                (
                    "Missing index",
                    FileNotFoundError("Simulated missing index"),
                    503,
                    "FileNotFoundError",
                ),
                (
                    "Ollama unavailable",
                    ConnectionError("Simulated unavailable service"),
                    503,
                    "ConnectionError",
                ),
                (
                    "Model timeout",
                    ReadTimeout("Simulated model timeout"),
                    504,
                    "model_timeout",
                ),
            ]

            for name, error, status, error_type in query_failures:

                with patch(
                    "api.routes.ask_guidely",
                    side_effect=error,
                ):

                    response = client.post(
                        "/api/ask",
                        json={"question": "Test question", "k": 3},
                    )

                check_response(
                    name,
                    response,
                    status,
                    error_type,
                    query=True,
                )

            # Test 5: No relevant results.
            with patch(
                "api.routes.ask_guidely",
                return_value={
                    "answer": "No relevant information found.",
                    "sources": [],
                },
            ):

                response = client.post(
                    "/api/ask",
                    json={"question": "Unrelated question", "k": 3},
                )

            check_response(
                "No relevant results",
                response,
                404,
                "no_results",
                query=True,
            )

            # Test 6: Corrupted PDF upload.
            response = client.post(
                "/api/documents/upload",
                files={
                    "file": (
                        "corrupted.pdf",
                        b"This is not a valid PDF.",
                        "application/pdf",
                    ),
                },
            )

            check_response(
                "Corrupted PDF upload",
                response,
                400,
                "invalid_document",
            )

            # Test 7: Duplicate document upload.
            response = client.post(
                "/api/documents/upload",
                files={
                    "file": (
                        "existing.txt",
                        b"Duplicate document.",
                        "text/plain",
                    ),
                },
            )

            check_response(
                "Duplicate document upload",
                response,
                409,
                "duplicate_document",
            )

            # Test 8: Nonexistent document deletion.
            response = client.delete("/api/documents/nonexistent.pdf")

            check_response(
                "Nonexistent document deletion",
                response,
                404,
                "document_not_found",
            )

            # Test 9: Re-indexing an empty document directory.
            with patch(
                "services.indexing.DOCUMENTS_DIRECTORY",
                empty_documents_path,
            ):

                response = client.post("/api/reindex")

            check_response(
                "Re-indexing without documents",
                response,
                400,
                "reindex_rejected",
            )

            # Test 10: Unexpected internal indexing failure.
            with patch(
                "api.routes.build_index",
                side_effect=RuntimeError("Simulated internal indexing failure"),
            ):

                response = client.post("/api/reindex")

            check_response(
                "Internal indexing failure",
                response,
                500,
                "reindex_failed",
            )

            # Verify the aggregated metrics.
            response = client.get("/api/metrics")

            assert response.status_code == 200

            summary = response.json()

            expected_errors = {
                "empty_query": 1,
                "FileNotFoundError": 1,
                "ConnectionError": 1,
                "model_timeout": 1,
                "no_results": 1,
                "invalid_document": 1,
                "duplicate_document": 1,
                "document_not_found": 1,
                "reindex_rejected": 1,
                "reindex_failed": 1,
            }

            checks = {
                "Total query count": summary["total_queries"] == 5,
                "Failed query count": summary["failed_queries"] == 4,
                "No-result query count": summary["no_result_queries"] == 1,
                "Successful query count": summary["successful_queries"] == 0,
                "Operation failure count": summary["total_operation_failures"] == 5,
                "Combined error counts": summary["error_counts"] == expected_errors,
                "Operation failure breakdown": summary["operation_failure_counts"]
                == {
                    "upload": 2,
                    "delete": 1,
                    "reindex": 2,
                },
                "No successful latency samples": summary["latency_samples"] == 0,
                "No unwanted upload files": {
                    path.name for path in documents_path.iterdir()
                }
                == {"existing.txt"},
                "Original document preserved": (
                    documents_path / "existing.txt"
                ).read_text(encoding="utf-8")
                == "This document already exists.",
                "Backend remains responsive": client.get("/api/health").status_code
                == 200,
            }

            print("\n" + "=" * 60)
            print("METRICS AND STATE VALIDATION")
            print("=" * 60)

            for name, result in checks.items():
                print(f"{name}: {'PASS' if result else 'FAIL'}")

            assert all(checks.values())

    print("\n" + "=" * 60)
    print("API FAILURE REGRESSION SUMMARY")
    print("=" * 60)

    print("Total API failure tests: 10")
    print("Passed:", passed)
    print("Failed:", 10 - passed)
    print("All additional validation checks passed.")


if __name__ == "__main__":
    run_tests()
