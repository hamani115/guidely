from ollama import Client
from httpx import Timeout

from config import (
    LLM_MODEL_NAME,
    LLM_TIMEOUT_SECONDS,
)

ollama_client = Client(
    timeout=Timeout(
        LLM_TIMEOUT_SECONDS,
        connect=5.0,
    ),
)

SYSTEM_PROMPT = """
You are Guidely, an internal knowledge assistant.

Answer the user's question using only the provided sources.

Rules:
- Do not use outside knowledge.
- Do not invent information.
- Base every factual claim on the provided sources.
- Pay close attention to document titles, section headings,
  and hierarchy.
- If the question asks about a specific section, such as
  "Program Objectives", use only information belonging to
  that section.
- Do not mix information from neighboring sections such as
  "Program Objectives" and "Program Intended Learning Outcomes".
- A section ends when another heading begins.
- If the provided sources do not contain enough information,
  clearly say that the information was not found in the sources.
- Every factual sentence or bullet point must include at least
  one supporting citation such as [1], [2], or [3].
- Place citations directly after the factual statement they
  support.
- Only cite a source if that source actually supports the claim.
- Only use citation numbers belonging to the provided sources.
- Do not create a separate references or sources section.
- Keep the answer clear and concise.
"""


def build_context(
    sources: list[dict],
) -> str:
    context_parts = []

    for number, source in enumerate(
        sources,
        start=1,
    ):
        heading_path = " > ".join(
            source.get(
                "heading_path",
                [],
            )
        )

        context_parts.append(
            f"[{number}]\n"
            f"Document: {source['source']}\n"
            f"Page: {source['page']}\n"
            f"Title: "
            f"{source.get('title') or 'None'}\n"
            f"Section: "
            f"{source.get('section') or 'None'}\n"
            f"Hierarchy: "
            f"{heading_path or 'None'}\n"
            f"Content:\n"
            f"{source['text']}"
        )

    return "\n\n".join(context_parts)


def generate_answer(
    question: str,
    sources: list[dict],
) -> str:
    context = build_context(sources)

    user_prompt = f"""
Question:
{question}

Sources:
{context}

Answer the question using only the sources above.

Important:
Every factual sentence or bullet point in your answer must
contain a valid supporting citation such as [1], [2], or [3].

Use the document title, section, and hierarchy to determine
which information actually answers the question.

Do not include information from a different section merely
because it is related.
"""

    response = ollama_client.chat(
        model=LLM_MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ],
        options={
            "temperature": 0.1,
        },
    )

    return response.message.content.strip()


def repair_answer_citations(
    question: str,
    answer: str,
    sources: list[dict],
) -> str:
    context = build_context(sources)

    repair_prompt = f"""
    Question:
    {question}

    Sources:
    {context}

    Original answer:
    {answer}

    Rewrite the original answer so that its factual claims are
    properly supported by the provided sources.

    Citation rules:
    - Every factual sentence or bullet point must end with at
    least one valid citation such as [1], [2], or [3].
    - Use only citation numbers corresponding to the provided
    sources.
    - A citation must actually support the statement immediately
    before it.
    - Do not attach citations arbitrarily.
    - If a claim in the original answer is not supported by the
    sources, remove it or correct it using the sources.
    - Do not add facts that are absent from the sources.
    - Preserve the meaning of supported information.
    - Do not create a separate references or sources section.
    - Keep the rewritten answer concise.

    Return only the corrected answer.
    """

    response = ollama_client.chat(
        model=LLM_MODEL_NAME,
        messages=[
            {
                "role": "system",
                "content": SYSTEM_PROMPT,
            },
            {
                "role": "user",
                "content": repair_prompt,
            },
        ],
        options={
            "temperature": 0.1,
        },
    )

    return response.message.content.strip()
