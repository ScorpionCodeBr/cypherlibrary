"""A cut search and an over-long header block are never silent.

Hidden clients on 0.42.17 (tech): a catalog search longer than
500 characters was truncated by the server with no word on the
page -- the form reflected the first 500 characters as if they
were the whole ask, so the reader was answered a different
search than the one typed. And a request whose header line ran
past the HTTP layer's own limit still got the stock server's
bare English 431 page, quoting the internal byte limit -- the
last reader answer not in the reader's own words (the 414 and
501 answers were already the reader's own page).

F4 in the same report (``parte=`` silently corrected) did NOT
reproduce on the exact published artifact: out-of-range and
non-numeric asks are already named on the page by
``Reader._part_notice`` (2026-12-24), so no test is added for it.
"""

import socket

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.display import DisplaySettings
from cypherlibrary.reader import MAX_QUERY_LENGTH, Reader

TEXT = "A biblioteca nao tem dono.\n".encode("utf-8")


@pytest.fixture()
def shelf():
    node = Node(name="cut-shelf")
    curator = Identity.generate()
    record = node.add_work(
        TEXT, curator, title="Biblioteca Livre", author="Autora",
        year=1911, language="pt", license="Public domain",
        format="txt", tags=["bibliotecas"])
    return node, record


def test_catalog_search_names_the_cut(shelf):
    node, _record = shelf
    reader = Reader(node)
    long_query = "biblioteca " * 80  # 880 chars, matches at the start
    assert len(long_query) > MAX_QUERY_LENGTH
    page = reader.search(long_query).decode("utf-8")
    assert "only the first 500 were searched" in page
    assert "the rest was not looked for" in page
    # The answer itself still comes from the kept first 500.
    assert "Biblioteca Livre" in page


def test_catalog_search_at_the_cap_stays_quiet(shelf):
    node, _record = shelf
    reader = Reader(node)
    page = reader.search("biblioteca " * 45).decode("utf-8")  # 495
    assert "only the first" not in page
    page = reader.search("x" * MAX_QUERY_LENGTH).decode("utf-8")
    assert "only the first" not in page


def test_full_text_search_names_the_cut(shelf):
    node, _record = shelf
    reader = Reader(node)
    page = reader.search("biblioteca " * 80,
                         full_text=True).decode("utf-8")
    assert "only the first 500 were searched" in page


def test_cut_notice_in_portuguese(shelf):
    node, _record = shelf
    display = DisplaySettings()
    display.language = "pt-BR"
    reader = Reader(node, display=display)
    page = reader.search("biblioteca " * 80).decode("utf-8")
    assert "só os primeiros 500 foram buscados" in page
    assert "o resto não foi procurado" in page


def _raw_exchange(base, payload: bytes) -> bytes:
    host, port = base.split("://", 1)[1].split(":")
    with socket.create_connection((host, int(port)), timeout=10) as sock:
        sock.sendall(payload)
        chunks = []
        while True:
            chunk = sock.recv(65536)
            if not chunk:
                break
            chunks.append(chunk)
    return b"".join(chunks)


def test_431_is_the_readers_own_page(shelf):
    node, _record = shelf
    server, base = serve_reader_in_thread(node)
    try:
        raw = _raw_exchange(
            base, b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            b"X-Big: " + b"A" * 70000 + b"\r\n\r\n")
    finally:
        server.shutdown()
    head, _, body = raw.partition(b"\r\n\r\n")
    assert b"431" in head.split(b"\r\n", 1)[0]
    text = body.decode("utf-8")
    assert "headings are too long" in text
    assert "nothing was opened and nothing was changed" in text
    assert "Back to your shelf" in text
    # The stock page and its internal limit never reach the reader.
    assert "Error response" not in text
    assert "65536" not in text
    assert 'lang="en"' not in text.split(">", 1)[0]


def test_431_page_in_portuguese(shelf, monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")
    node, _record = shelf
    server, base = serve_reader_in_thread(node)
    try:
        raw = _raw_exchange(
            base, b"GET / HTTP/1.1\r\nHost: 127.0.0.1\r\n"
            b"X-Big: " + b"A" * 70000 + b"\r\n\r\n")
    finally:
        server.shutdown()
    _head, _, body = raw.partition(b"\r\n\r\n")
    text = body.decode("utf-8")
    assert "Os cabeçalhos desse pedido são compridos demais" in text
    assert "nada foi aberto e nada foi mudado" in text
