from config import (
    MIN_ANSWER_REFERENCE_COVERAGE,
)

from services.citations import (
    calculate_reference_coverage,
)

from services.llm import (
    generate_answer,
    repair_answer_citations,
)

from services.retrieval import (
    search_documents,
)


def ask_guidely(
    question: str,
    k: int = 3,
) -> dict:
    question = question.strip()

    if not question:
        raise ValueError("Question cannot be empty")

    sources = search_documents(
        question,
        k=k,
    )

    if not sources:
        return {
            "answer": (
                "No relevant information was " "found in the indexed documents."
            ),
            "sources": [],
        }

    answer = generate_answer(
        question,
        sources,
    )

    reference_coverage = calculate_reference_coverage(
        answer,
        source_count=len(sources),
    )

    if reference_coverage < MIN_ANSWER_REFERENCE_COVERAGE:
        answer = repair_answer_citations(
            question,
            answer,
            sources,
        )

    return {
        "answer": answer,
        "sources": sources,
    }
