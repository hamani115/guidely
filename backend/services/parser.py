from collections import defaultdict
from pathlib import Path
from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

import pymupdf

class EmptyDocxError(ValueError):
    pass


def extract_pdf_pages(pdf_path: Path) -> list[dict]:

    document = pymupdf.open(pdf_path)

    raw_pages = []
    all_lines = []

    for page_number, page in enumerate(
        document,
        start=1,
    ):
        page_data = page.get_text("dict")

        lines = []

        for block in page_data["blocks"]:
            if "lines" not in block:
                continue

            for line in block["lines"]:
                spans = [span for span in line["spans"] if span["text"].strip()]

                if not spans:
                    continue

                text = "".join(span["text"] for span in spans).strip()

                if not text:
                    continue

                font_size = round(
                    max(float(span["size"]) for span in spans),
                    1,
                )

                is_bold = any(
                    (span.get("flags", 0) & 16)
                    or (
                        "bold"
                        in span.get(
                            "font",
                            "",
                        ).lower()
                    )
                    for span in spans
                )

                x0, y0, x1, y1 = line["bbox"]

                line_data = {
                    "text": text,
                    "font_size": font_size,
                    "bold": bool(is_bold),
                    "bbox": [
                        float(x0),
                        float(y0),
                        float(x1),
                        float(y1),
                    ],
                }

                lines.append(line_data)
                all_lines.append(line_data)

        lines.sort(
            key=lambda item: (
                round(item["bbox"][1], 1),
                item["bbox"][0],
            )
        )

        raw_pages.append(
            {
                "page": page_number,
                "lines": lines,
            }
        )

    if not all_lines:
        raise ValueError(
            "The PDF contains no extractable text."
        )

    body_font_size = detect_body_font_size(all_lines)

    pages = []

    for raw_page in raw_pages:
        elements = []

        for line in raw_page["lines"]:

            if line["text"].isdigit():
                continue

            heading_level = get_heading_level(
                line,
                body_font_size,
            )

            element_type = "heading" if heading_level is not None else "text"

            elements.append(
                {
                    "type": element_type,
                    "level": heading_level,
                    "text": line["text"],
                    "metadata": {
                        "font_size": line["font_size"],
                        "bold": line["bold"],
                        "bbox": line["bbox"],
                    },
                }
            )

        elements = merge_adjacent_headings(elements)

        plain_text = "\n".join(element["text"] for element in elements)

        pages.append(
            {
                "source": pdf_path.name,
                "page": raw_page["page"],
                "text": plain_text,
                "elements": elements,
            }
        )

    document.close()

    return pages


def extract_txt_pages(txt_path: Path) -> list[dict]:

    text = txt_path.read_text(encoding="utf-8-sig").strip()

    if not text:
        raise ValueError("TXT document is empty")

    elements = []

    for line in text.splitlines():
        line = line.strip()

        if not line:
            continue

        elements.append(
            {
                "type": "text",
                "level": None,
                "text": line,
                "metadata": {},
            }
        )

    return [
        {
            "source": txt_path.name,
            "page": 1,
            "text": text,
            "elements": elements,
        }
    ]


def extract_docx_pages(docx_path: Path) -> list[dict]:

    document = Document(docx_path)

    elements = []
    text_parts = []

    table_number = 0

    for item in document.iter_inner_content():

        if isinstance(item, Paragraph):

            text = item.text.strip()

            if not text:
                continue

            style_name = item.style.name if item.style else ""

            if style_name.startswith("Heading"):
                try:
                    level = int(style_name.split()[-1])
                except ValueError:
                    level = 1

                elements.append(
                    {
                        "type": "heading",
                        "level": level,
                        "text": text,
                        "metadata": {
                            "style": style_name,
                        },
                    }
                )

            else:
                elements.append(
                    {
                        "type": "text",
                        "level": None,
                        "text": text,
                        "metadata": {
                            "style": style_name,
                        },
                    }
                )

            text_parts.append(text)

        elif isinstance(item, Table):

            table_number += 1

            for row_number, row in enumerate(
                item.rows,
                start=1,
            ):

                cell_texts = [
                    cell.text.strip()
                    for cell in row.cells
                ]

                if not any(cell_texts):
                    continue

                row_text = " | ".join(cell_texts)

                elements.append(
                    {
                        "type": "text",
                        "level": None,
                        "text": row_text,
                        "metadata": {
                            "type": "table_row",
                            "table": table_number,
                            "row": row_number,
                        },
                    }
                )

                text_parts.append(row_text)

    full_text = "\n".join(text_parts).strip()

    if not full_text:
        raise EmptyDocxError("DOCX document is empty")

    return [
        {
            "source": docx_path.name,
            "page": 1,
            "text": full_text,
            "elements": elements,
        }
    ]


def extract_document_pages(document_path: Path) -> list[dict]:

    extension = document_path.suffix.lower()

    if extension == ".pdf":
        return extract_pdf_pages(document_path)

    if extension == ".txt":
        return extract_txt_pages(document_path)

    if extension == ".docx":
        return extract_docx_pages(document_path)

    raise ValueError(f"Unsupported document type: " f"{extension}")


def detect_body_font_size(lines: list[dict]) -> float:

    size_weights = defaultdict(int)

    for line in lines:

        if line["bold"]:
            continue

        alphabetic_characters = sum(character.isalpha() for character in line["text"])

        if alphabetic_characters < 3:
            continue

        size_weights[line["font_size"]] += alphabetic_characters

    if not size_weights:
        raise ValueError("Could not determine body font size")

    return max(
        size_weights,
        key=size_weights.get,
    )


def is_heading(line: dict, body_font_size: float) -> bool:

    font_size = line["font_size"]
    is_bold = line["bold"]

    bold_heading = is_bold and font_size >= body_font_size

    large_heading = font_size >= body_font_size + 2.0

    return bold_heading or large_heading


def merge_adjacent_headings(elements: list[dict]) -> list[dict]:

    if not elements:
        return []

    merged = []

    for element in elements:
        if not merged:
            merged.append(element)
            continue

        previous = merged[-1]

        both_headings = previous["type"] == "heading" and element["type"] == "heading"

        if not both_headings:
            merged.append(element)
            continue

        previous_metadata = previous["metadata"]
        current_metadata = element["metadata"]

        same_font_size = (
            abs(previous_metadata["font_size"] - current_metadata["font_size"]) < 0.2
        )

        same_weight = previous_metadata["bold"] == current_metadata["bold"]
        same_level = previous["level"] == element["level"]

        previous_bbox = previous_metadata["bbox"]
        current_bbox = current_metadata["bbox"]

        previous_top = previous_bbox[1]
        current_top = current_bbox[1]

        vertical_step = current_top - previous_top

        largest_font_size = max(
            previous_metadata["font_size"],
            current_metadata["font_size"],
        )

        close_vertically = 0 < vertical_step <= largest_font_size * 1.6

        if same_font_size and same_weight and same_level and close_vertically:
            previous["text"] = previous["text"] + " " + element["text"]

            previous_metadata["bbox"] = [
                min(
                    previous_bbox[0],
                    current_bbox[0],
                ),
                min(
                    previous_bbox[1],
                    current_bbox[1],
                ),
                max(
                    previous_bbox[2],
                    current_bbox[2],
                ),
                max(
                    previous_bbox[3],
                    current_bbox[3],
                ),
            ]

        else:
            merged.append(element)

    return merged


def get_heading_level(line: dict, body_font_size: float) -> int | None:

    if not is_heading(
        line,
        body_font_size,
    ):
        return None

    font_size = line["font_size"]

    if font_size >= body_font_size + 2.0:
        return 1

    return 2
