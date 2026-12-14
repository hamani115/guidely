from transformers import AutoTokenizer

from config import (
    CHUNK_MAX_TOKENS,
    CHUNK_OVERLAP_TOKENS,
    CONTEXT_TOKENS,
    EMBEDDING_MODEL_NAME,
)

from services.embeddings import get_embedding_model

tokenizer = AutoTokenizer.from_pretrained(EMBEDDING_MODEL_NAME)


def count_tokens(text: str) -> int:
    tokens = tokenizer.encode(
        text,
        add_special_tokens=False,
        verbose=False,
    )

    return len(tokens)


def chunk_text(
    text: str,
    max_tokens: int = CHUNK_MAX_TOKENS,
    overlap_tokens: int = CHUNK_OVERLAP_TOKENS,
) -> list[str]:
    if max_tokens <= 0:
        raise ValueError("max_tokens must be greater than 0")

    if overlap_tokens < 0:
        raise ValueError("overlap_tokens cannot be negative")

    if overlap_tokens >= max_tokens:
        raise ValueError("overlap_tokens must be smaller than max_tokens")

    encoding = tokenizer(
        text,
        add_special_tokens=False,
        return_offsets_mapping=True,
        verbose=False,
    )

    offsets = encoding["offset_mapping"]

    if not offsets:
        return []

    chunks = []

    start = 0

    while start < len(offsets):
        end = min(
            start + max_tokens,
            len(offsets),
        )

        char_start = offsets[start][0]
        char_end = offsets[end - 1][1]

        chunk = text[char_start:char_end].strip()

        while chunk and count_tokens(chunk) > max_tokens:

            if end - start <= 1:
                raise ValueError("Unable to create a chunk within the token limit")

            end -= 1
            char_end = offsets[end - 1][1]

            chunk = text[char_start:char_end].strip()

        if chunk:
            chunks.append(chunk)

        if end == len(offsets):
            break

        start = max(start + 1, end - overlap_tokens)

    return chunks


def build_embedding_text(
    text: str,
    hierarchy: list[str],
    previous_page_context: str,
    model,
) -> str:

    def fits_model_limit(value: str) -> bool:
        tokens = model.tokenizer.encode(
            value,
            add_special_tokens=True,
            truncation=False,
            verbose=False,
        )

        return len(tokens) <= model.max_seq_length

    embedding_parts = []

    if previous_page_context:
        embedding_parts.append("Previous page context:\n" + previous_page_context)

    if hierarchy:
        embedding_parts.append("Document hierarchy:\n" + " > ".join(hierarchy))

    embedding_parts.append(text)

    embedding_text = "\n\n".join(embedding_parts)

    if fits_model_limit(embedding_text):
        return embedding_text

    hierarchy_words = " > ".join(hierarchy).split()

    while hierarchy_words:

        embedding_text = (
            "Document hierarchy:\n" + " ".join(hierarchy_words) + "\n\n" + text
        )

        if fits_model_limit(embedding_text):
            return embedding_text

        hierarchy_words.pop()

    # If no additional context fits, use the original chunk.
    if fits_model_limit(text):
        return text

    raise ValueError("Original chunk exceeds the embedding model token limit")


def chunk_pages(pages: list[dict]) -> list[dict]:
    model = get_embedding_model()

    chunks = []
    chunk_index = 0

    heading_path = {}
    
    for page_position, page in enumerate(pages):
        sections, heading_path = split_page_into_sections(
            page,
            heading_path,
        )

        previous_page_context = ""

        if page_position > 0:
            previous_page_context = get_tail_tokens(
                pages[page_position - 1]["text"],
                CONTEXT_TOKENS,
            )

        for section in sections:
            path = section["heading_path"]

            hierarchy = [path[level] for level in sorted(path)]

            title = path.get(1)

            section_name = None

            if path:
                deepest_level = max(path)
                section_name = path[deepest_level]

            section_chunks = chunk_text(section["text"])

            for text in section_chunks:

                embedding_text = build_embedding_text(
                    text,
                    hierarchy,
                    previous_page_context,
                    model,
                )

                chunks.append(
                    {
                        "source": page["source"],
                        "page": page["page"],
                        "title": title,
                        "section": section_name,
                        "heading_path": hierarchy,
                        "chunk_index": chunk_index,
                        "text": text,
                        "embedding_text": (embedding_text),
                    }
                )

                chunk_index += 1

    return chunks


def get_tail_tokens(
    text: str,
    token_count: int,
) -> str:
    if token_count <= 0:
        return ""

    encoding = tokenizer(
        text,
        add_special_tokens=False,
        return_offsets_mapping=True,
        verbose=False,
    )

    offsets = encoding["offset_mapping"]

    if not offsets:
        return ""

    start = max(
        0,
        len(offsets) - token_count,
    )

    char_start = offsets[start][0]
    char_end = offsets[-1][1]

    return text[char_start:char_end].strip()


def split_page_into_sections(
    page: dict,
    heading_path: dict[int, str],
) -> tuple[list[dict], dict[int, str]]:
    sections = []

    current_path = heading_path.copy()
    current_lines = []
    has_body_text = False

    for element in page["elements"]:
        if element["type"] == "heading":

            if current_lines and has_body_text:
                sections.append(
                    {
                        "heading_path": current_path.copy(),
                        "text": "\n".join(current_lines).strip(),
                    }
                )

            level = element["level"]

            levels_to_remove = [
                existing_level
                for existing_level in current_path
                if existing_level >= level
            ]

            for existing_level in levels_to_remove:
                del current_path[existing_level]

            current_path[level] = element["text"]

            current_lines = [element["text"]]

            has_body_text = False

        else:
            current_lines.append(element["text"])

            has_body_text = True

    if current_lines and has_body_text:
        sections.append(
            {
                "heading_path": current_path.copy(),
                "text": "\n".join(current_lines).strip(),
            }
        )

    return sections, current_path
