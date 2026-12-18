"""A broken book already signed explains itself in the reader's words.

The add door now refuses a provably broken PDF or DOCX, but a work
signed before that gate (or arriving signed) still opened with the
extractor's English operator detail inside the Portuguese page.
The page now says what happened and what to do, and nothing else.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _signed(data, fmt):
    node = Node(name="broken-signed-1112")
    record = node.add_work(
        data, Identity.generate(), title="Livro Quebrado",
        author="Ana Autora", format=fmt, license="Public domain")
    return Reader(node), record


def test_broken_signed_pdf_and_epub_speak_portuguese():
    for data, fmt, name in (
            (b"%PDF-1.4\n" + b"garbage " * 40, "pdf", "PDF"),
            (b"not a zip at all " * 20, "epub", "EPUB")):
        reader, record = _signed(data, fmt)
        page = reader.read_page(record.work_id).decode()
        assert f"catalogada como {name}" in page
        assert "quebrado ou incompleto" in page
        assert "traga outra cópia da mesma obra" in page
        # No raw extractor detail rides along.
        for raw in ("could not be opened", "not a zip", "BadZipFile",
                    "no objects", "xref", "Traceback"):
            assert raw not in page, (fmt, raw)
