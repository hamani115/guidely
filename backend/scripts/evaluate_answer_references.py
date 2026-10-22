import json
import re
from collections import defaultdict
from pathlib import Path

from services.rag import ask_guidely

QUERIES_PATH = Path("data/evaluation/retrieval_queries.json")

SAMPLES_PER_SOURCE = 2
MAX_SAMPLES = 10
TARGET_PERCENT = 90.0


def select_spotcheck_cases(test_cases):
    source_counts = defaultdict(int)
    selected = []

    for test_case in test_cases:
        source = test_case["expected_source"]

        if source_counts[source] >= SAMPLES_PER_SOURCE:
            continue

        selected.append(test_case)
        source_counts[source] += 1

        if len(selected) >= MAX_SAMPLES:
            break

    return selected


def get_answer_units(answer):
    units = []

    for line in answer.splitlines():
        line = line.strip()

        if not line:
            continue

        # Ignore short headings or introductory
        # lines such as "The objectives are:"
        if line.endswith(":"):
            continue

        words = line.split()

        if len(words) < 5:
            continue

        units.append(line)

    return units


def has_valid_reference(
    unit,
    source_count,
):
    references = re.findall(
        r"\[(\d+)\]",
        unit,
    )

    if not references:
        return False

    return any(1 <= int(reference) <= source_count for reference in references)


with QUERIES_PATH.open(
    "r",
    encoding="utf-8",
) as file:
    test_cases = json.load(file)


spotcheck_cases = select_spotcheck_cases(test_cases)


total_units = 0
covered_units = 0


for number, test_case in enumerate(
    spotcheck_cases,
    start=1,
):
    query = test_case["query"]

    print("=" * 70)
    print(f"{number}. {query}")

    result = ask_guidely(
        query,
        k=3,
    )

    answer = result["answer"]
    sources = result["sources"]

    units = get_answer_units(answer)

    question_covered = 0

    for unit in units:
        valid = has_valid_reference(
            unit,
            len(sources),
        )

        total_units += 1

        if valid:
            covered_units += 1
            question_covered += 1

        status = "CITED" if valid else "UNCITED"

        print(f"   [{status}] {unit}")

    print(f"   Sources returned: " f"{len(sources)}")

    if units:
        question_percentage = question_covered / len(units) * 100

        print(
            "   Coverage: "
            f"{question_covered}/"
            f"{len(units)} "
            f"({question_percentage:.1f}%)"
        )
    else:
        print("   Coverage: " "no substantive answer units")

    print()


coverage = covered_units / total_units * 100 if total_units else 0

target_met = coverage >= TARGET_PERCENT


print("=" * 70)

print(
    "Answer-reference coverage: "
    f"{covered_units}/"
    f"{total_units} "
    f"({coverage:.1f}%)"
)

print(f"Target: >= " f"{TARGET_PERCENT:.0f}%")

print("Result: " + ("PASS" if target_met else "FAIL"))
