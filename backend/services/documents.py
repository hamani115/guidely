from pathlib import Path
import shutil
from typing import BinaryIO

import pymupdf

from services.parser import (
    EmptyDocxError,
    extract_docx_pages,
)

DOCUMENTS_DIRECTORY = Path("data/sample-docs")

SUPPORTED_DOCUMENT_EXTENSIONS = {
    ".pdf",
    ".txt",
    ".docx",
}


def validate_document_extension(filename: str) -> str:
    extension = Path(filename).suffix.lower()

    if extension not in SUPPORTED_DOCUMENT_EXTENSIONS:
        raise ValueError("Only PDF, TXT, and DOCX files are supported")

    return extension


def list_documents() -> list[dict]:
    documents = []

    for path in sorted(DOCUMENTS_DIRECTORY.iterdir()):
        if not path.is_file():
            continue

        if path.suffix.lower() not in SUPPORTED_DOCUMENT_EXTENSIONS:
            continue

        documents.append(
            {
                "filename": path.name,
                "size_bytes": path.stat().st_size,
            }
        )

    return documents


def save_uploaded_document(
    filename: str,
    file_object: BinaryIO,
) -> dict:
    safe_filename = Path(filename).name

    if not safe_filename:
        raise ValueError("Uploaded file must have " "a filename")

    extension = validate_document_extension(safe_filename)

    DOCUMENTS_DIRECTORY.mkdir(
        parents=True,
        exist_ok=True,
    )

    destination = DOCUMENTS_DIRECTORY / safe_filename

    if destination.exists():
        raise FileExistsError(f"A document named " f"'{safe_filename}' already exists")

    temporary_path = DOCUMENTS_DIRECTORY / f".{safe_filename}.uploading"

    try:
        with temporary_path.open("wb") as output:
            shutil.copyfileobj(
                file_object,
                output,
            )

        page_count = 1

        if extension == ".pdf":
            try:
                with pymupdf.open(temporary_path) as pdf_document:

                    page_count = pdf_document.page_count

                    has_text = any(
                        page.get_text("text").strip()
                        for page in pdf_document
                    )

            except Exception as error:
                raise ValueError(
                    "The uploaded file is not a valid PDF"
                ) from error

            if page_count == 0:
                raise ValueError(
                    "The uploaded PDF contains no pages"
                )

            if not has_text:
                raise ValueError(
                    "The uploaded PDF contains no extractable text. "
                    "Scanned or image-only PDFs require OCR, "
                    "which is not currently supported."
                )
        
        elif extension == ".txt":
            try:
                text = temporary_path.read_text(encoding="utf-8-sig")

            except UnicodeDecodeError as error:
                raise ValueError(
                    "The uploaded TXT file is not " "valid UTF-8 text"
                ) from error

            if not text.strip():
                raise ValueError("The uploaded TXT file is empty")

        elif extension == ".docx":
            try:
                extract_docx_pages(temporary_path)

            except EmptyDocxError as error:
                raise ValueError(
                    "The uploaded DOCX document is empty"
                ) from error

            except Exception as error:
                raise ValueError(
                    "The uploaded DOCX file could not be read. "
                    "It may be corrupted or use an unsupported Word format."
                ) from error

        temporary_path.replace(destination)

    except Exception:
        if temporary_path.exists():
            temporary_path.unlink()

        raise

    return {
        "filename": destination.name,
        "size_bytes": (destination.stat().st_size),
        "pages": page_count,
    }


def delete_document(filename: str) -> dict:
    if not filename:
        raise ValueError("Document filename is required")

    safe_filename = Path(filename).name

    if safe_filename != filename:
        raise ValueError("Invalid document filename")

    validate_document_extension(safe_filename)

    document_path = DOCUMENTS_DIRECTORY / safe_filename

    if not document_path.exists():
        raise FileNotFoundError(f"Document '{safe_filename}' " "was not found")

    document_path.unlink()

    return {
        "filename": safe_filename,
        "deleted": True,
    }
