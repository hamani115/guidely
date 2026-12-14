from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pymupdf
from docx import Document

from services.documents import save_uploaded_document
from services.parser import extract_document_pages


def create_pdf() -> BytesIO:
    with pymupdf.open() as document:
        page = document.new_page()

        page.insert_text(
            (72, 72),
            "This is a valid PDF document.",
            fontsize=12,
        )

        return BytesIO(document.tobytes())


def create_docx(document) -> BytesIO:
    buffer = BytesIO()

    document.save(buffer)

    buffer.seek(0)

    return buffer


def run_tests():

    normal_docx = Document()

    normal_docx.add_paragraph("This is a normal Word document.")

    table_docx = Document()

    table = table_docx.add_table(rows=2, cols=2)

    table.cell(0, 0).text = "Employee"
    table.cell(0, 1).text = "Department"
    table.cell(1, 0).text = "Ahmed"
    table.cell(1, 1).text = "Engineering"

    empty_table_docx = Document()

    empty_table_docx.add_table(rows=2, cols=2)

    test_cases = [
        (
            "valid.pdf",
            create_pdf(),
            True,
        ),
        (
            "corrupted.pdf",
            BytesIO(b"This is not a PDF."),
            False,
        ),
        (
            "valid.txt",
            BytesIO(b"This is a valid TXT document."),
            True,
        ),
        (
            "bom.txt",
            BytesIO("UTF-8 BOM document.".encode("utf-8-sig")),
            True,
        ),
        (
            "empty.txt",
            BytesIO(b""),
            False,
        ),
        (
            "whitespace.txt",
            BytesIO(b"   \n\t   "),
            False,
        ),
        (
            "invalid-encoding.txt",
            BytesIO(b"\xff\xfe\xfa"),
            False,
        ),
        (
            "normal.docx",
            create_docx(normal_docx),
            True,
        ),
        (
            "table-only.docx",
            create_docx(table_docx),
            True,
        ),
        (
            "empty.docx",
            create_docx(Document()),
            False,
        ),
        (
            "empty-table.docx",
            create_docx(empty_table_docx),
            False,
        ),
        (
            "corrupted.docx",
            BytesIO(b"This is not a DOCX document."),
            False,
        ),
        (
            "unsupported.png",
            BytesIO(b"Unsupported file."),
            False,
        ),
        (
            "valid.txt",
            BytesIO(b"Duplicate document."),
            False,
        ),
    ]

    passed = 0
    failed = 0

    with TemporaryDirectory() as directory:

        documents_path = Path(directory)

        with patch(
            "services.documents.DOCUMENTS_DIRECTORY",
            documents_path,
        ):

            for filename, file_object, expected in test_cases:

                print(f"\nTesting: {filename}")

                try:
                    save_uploaded_document(
                        filename,
                        file_object,
                    )

                    accepted = True

                    print("Result: ACCEPTED")

                except (ValueError, FileExistsError) as error:

                    accepted = False

                    print("Result: REJECTED")
                    print("Reason:", error)

                if accepted != expected:

                    failed += 1

                    print("Test: FAIL")

                    continue

                if accepted:

                    pages = extract_document_pages(documents_path / filename)

                    if not pages or not any(page["text"].strip() for page in pages):
                        failed += 1

                        print("Parsing: FAIL")

                        continue

                    print("Parsing: PASS")

                passed += 1

                print("Test: PASS")

            temporary_files = list(documents_path.glob("*.uploading"))

            print("\nTemporary upload files:", len(temporary_files))

            print("\nRemaining accepted documents:")

            for path in sorted(documents_path.iterdir()):
                print(path.name)

    print("\n" + "=" * 60)
    print("REGRESSION TEST SUMMARY")
    print("=" * 60)

    print("Total tests:", len(test_cases))
    print("Passed:", passed)
    print("Failed:", failed)

    if failed or temporary_files:
        raise SystemExit(1)


if __name__ == "__main__":
    run_tests()
