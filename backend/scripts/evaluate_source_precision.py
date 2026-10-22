import json
from collections import defaultdict
from pathlib import Path

from services.retrieval import search_documents

QUERIES_PATH = Path("data/evaluation/retrieval_queries.json")

SAMPLES_PER_SOURCE = 2
MAX_SAMPLES = 10
TARGET_PERCENT = 80.0


with QUERIES_PATH.open(
    "r",
    encoding="utf-8",
) as file:
    test_cases = json.load(file)


# Select a balanced sample:
# two questions from each source document.
source_counts = defaultdict(int)

spotcheck_cases = []


for test_case in test_cases:
    expected_source = test_case["expected_source"]

    if source_counts[expected_source] >= SAMPLES_PER_SOURCE:
        continue

    spotcheck_cases.append(test_case)

    source_counts[expected_source] += 1

    if len(spotcheck_cases) >= MAX_SAMPLES:
        break


relevant_sources = 0


for number, test_case in enumerate(
    spotcheck_cases,
    start=1,
):
    query = test_case["query"]

    expected_source = test_case["expected_source"]

    expected_pages = set(test_case["expected_pages"])

    results = search_documents(
        query,
        k=1,
    )

    if not results:
        relevant = False
        top_result = None
    else:
        top_result = results[0]

        correct_source = top_result["source"] == expected_source

        correct_page = top_result["page"] in expected_pages

        relevant = correct_source and correct_page

    if relevant:
        relevant_sources += 1

    status = "RELEVANT" if relevant else "NOT RELEVANT"

    print(f"{number}. " f"[{status}] " f"{query}")

    print(
        f"   Expected: " f"{expected_source}, " f"page(s) " f"{sorted(expected_pages)}"
    )

    if top_result is None:
        print("   Retrieved: " "no source")
    else:
        print(
            f"   Retrieved: "
            f"{top_result['source']}, "
            f"page "
            f"{top_result['page']}"
        )

        print(f"   Title: " f"{top_result.get('title')}")

        print(f"   Section: " f"{top_result.get('section')}")

        print(f"   Semantic score: " f"{top_result['semantic_score']:.4f}")

        print(f"   Rerank score: " f"{top_result['rerank_score']:.4f}")

    print()


total = len(spotcheck_cases)

precision = relevant_sources / total * 100 if total else 0

target_met = precision >= TARGET_PERCENT


print("=" * 70)

print(
    "Source precision spot-check: " f"{relevant_sources}/{total} " f"({precision:.1f}%)"
)

print(f"Target: >= " f"{TARGET_PERCENT:.0f}%")

print("Result: " + ("PASS" if target_met else "FAIL"))
