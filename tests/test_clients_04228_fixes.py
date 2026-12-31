"""Hidden-client failures from the 0.42.27 round, fixed in 0.42.29.

(1) MEDIUM (common M1): a search on an empty shelf repeated its
    verdict -- "No matches" twice and "keeps no books yet" twice,
    with the starter block in between. Now the verdict stands
    once at the top, the starter form follows without repeating
    the sentence, and the real-paths paragraph no longer opens
    with a second "No matches".

(2) LOW (hurried F3): a book download could not be resumed --
    no Accept-Ranges, no Range handling, so an interrupted
    download started from zero. Now a single byte range is
    served as 206 with Content-Range, an unsatisfiable range
    as 416, and a malformed or multi-range header falls back
    to the whole verified book.
"""

import re

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader, _parse_byte_range
from test_reader_upload import request


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def _text(html):
    text = re.sub(r"<style.*?</style>", "", html, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text)


def test_empty_shelf_search_says_its_verdict_once(tmp_path):
    reader = Reader(Node(name=str(tmp_path / "s")))
    text = _text(reader.search("machado de assis").decode())
    assert text.count("Nenhum resultado") == 1
    assert text.count("ainda não guarda nenhum livro") == 1
    # The starter button and the real paths still stand, once.
    assert "Colocar as obras iniciais" in text
    assert text.count("A busca só enxerga o que esta "
                      "prateleira já conhece") == 1


def test_empty_shelf_search_with_filters_says_its_verdict_once(tmp_path):
    from cypherlibrary.search import SearchFilters
    reader = Reader(Node(name=str(tmp_path / "s")))
    page = reader.search("machado", filters=SearchFilters(languages=("pt",))).decode()
    text = _text(page)
    assert text.count("Nenhum resultado") == 1
    assert text.count("ainda não guarda nenhum livro") == 1
    assert "limpe os filtros" in text


def test_parse_byte_range_bounds():
    assert _parse_byte_range("bytes=0-9", 100) == (0, 9)
    assert _parse_byte_range("bytes=90-", 100) == (90, 99)
    assert _parse_byte_range("bytes=-10", 100) == (90, 99)
    assert _parse_byte_range("bytes=0-9999", 100) == (0, 99)
    assert _parse_byte_range("bytes=100-", 100) == "unsatisfiable"
    assert _parse_byte_range("bytes=-0", 100) == "unsatisfiable"
    assert _parse_byte_range("bytes=0-1,5-6", 100) is None
    assert _parse_byte_range("bytes=abc-def", 100) is None
    assert _parse_byte_range("bytes=" + "9" * 10000 + "-", 100) is None
    assert _parse_byte_range(None, 100) is None


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="range", path=tmp_path / "shelf")
    record = node.add_work(b"0123456789" * 10, Identity.generate(),
                           title="Livro Faixa", author="Ana Autora",
                           format="txt", license="Public domain")
    server, base = serve_reader_in_thread(node)
    yield record.work_id, base
    server.shutdown()


def test_download_range_resumes(shelf):
    work_id, base = shelf
    status, headers, data = request(
        base, "GET", f"/download/{work_id}",
        headers={"Range": "bytes=10-19"})
    assert status == 206
    assert data == b"0123456789"
    assert headers["Content-Range"] == "bytes 10-19/100"
    assert headers["Accept-Ranges"] == "bytes"


def test_download_suffix_and_open_range(shelf):
    work_id, base = shelf
    status, headers, data = request(
        base, "GET", f"/download/{work_id}",
        headers={"Range": "bytes=-5"})
    assert status == 206 and data == b"56789"
    assert headers["Content-Range"] == "bytes 95-99/100"
    status, headers, data = request(
        base, "GET", f"/download/{work_id}",
        headers={"Range": "bytes=98-"})
    assert status == 206 and data == b"89"


def test_download_unsatisfiable_and_plain(shelf):
    work_id, base = shelf
    status, headers, data = request(
        base, "GET", f"/download/{work_id}",
        headers={"Range": "bytes=100-"})
    assert status == 416 and data == b""
    assert headers["Content-Range"] == "bytes */100"
    status, headers, data = request(base, "GET", f"/download/{work_id}")
    assert status == 200 and len(data) == 100
    assert headers["Accept-Ranges"] == "bytes"
    # A malformed range is ignored, never a crash or a slice.
    status, headers, data = request(
        base, "GET", f"/download/{work_id}",
        headers={"Range": "bytes=abc-def"})
    assert status == 200 and len(data) == 100
