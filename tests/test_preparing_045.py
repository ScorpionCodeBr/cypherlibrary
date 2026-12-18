"""The first opening says what it is doing (0.4.5).

A first EPUB/PDF opening rebuilds the whole showing -- seconds on
a real classic -- and the reader answered no byte until the book
was ready, so the screen sat silent, again for every new book and
again after an update. Now a held EPUB/PDF with no kept showing
answers at once with a plain preparation page that moves on to
the real opening by meta refresh (no script), a kept showing and
plain text go straight to the book, and a continue-reading
destination survives the intermediate page through an allowlist,
never through reflected query text.
"""

import http.client

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader

from test_app_reading_027 import SOURCE_BOOK
from test_pdf_text import PAGE_ONE, PAGE_TWO, book as make_pdf_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def fetch(base, path):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=10)
    conn.request("GET", path)
    response = conn.getresponse()
    body = response.read()
    headers = dict(response.getheaders())
    conn.close()
    return response.status, headers, body.decode()


def epub_shelf(title="Meu Livro"):
    node = Node(name="preparing-045")
    record = node.add_work(
        SOURCE_BOOK, Identity.generate(), title=title,
        author="Ana Autora", format="epub", license="Public domain")
    return node, record


def test_first_opening_prepares_at_once_then_book_then_direct(
        monkeypatch):
    node, record = epub_shelf()
    server, base = serve_reader_in_thread(node)
    try:
        reader_module._load_text_extractors()
        real = reader_module.extract_epub_text

        def boom(*args, **kwargs):
            raise AssertionError("the extractor ran on the "
                                 "preparation page")
        monkeypatch.setattr(reader_module, "extract_epub_text", boom)
        status, headers, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200
        assert "está preparando este livro" in page
        assert "pode levar um minuto ou mais" in page
        assert "alguns segundos" not in page
        assert "você não precisa fazer nada" in page
        # Honest, not eternal -- and since 0.4.7 an unrelated
        # update alone no longer charges it again.
        assert "Uma atualização sozinha não cobra isto de novo" in page
        opening = f"/read/{record.work_id}?open=1"
        assert (f'<meta http-equiv="refresh" content="0; url={opening}">'
                in page)
        assert f'href="{opening}">' in page and "Abrir agora" in page
        assert "<script" not in page
        assert "default-src 'none'" in headers["Content-Security-Policy"]
        assert len(node.render_cache) == 0

        monkeypatch.setattr(reader_module, "extract_epub_text", real)
        status, _, page = fetch(base, opening)
        assert status == 200 and "Cap" in page
        assert "está preparando" not in page
        assert len(node.render_cache) == 1

        # Second visit: the book itself, no intermediate page, and
        # the extractor stays asleep (the 0.4.4 contract).
        monkeypatch.setattr(reader_module, "extract_epub_text", boom)
        status, _, again = fetch(base, f"/read/{record.work_id}")
        assert status == 200 and "está preparando" not in again
        assert "http-equiv=\"refresh\"" not in again
    finally:
        server.shutdown()
        server.server_close()


def test_pdf_first_opening_prepares_too():
    node = Node(name="preparing-pdf")
    record = node.add_work(
        make_pdf_book([PAGE_ONE, PAGE_TWO]), Identity.generate(),
        title="Documento", author="Ana", format="pdf",
        license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        status, _, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200 and "está preparando" in page
        status, _, page = fetch(base, f"/read/{record.work_id}?open=1")
        assert status == 200 and "biblioteca" in page
        status, _, page = fetch(base, f"/read/{record.work_id}")
        assert "está preparando" not in page and "biblioteca" in page
    finally:
        server.shutdown()
        server.server_close()


def test_continue_destination_survives_and_hostile_one_is_ignored():
    node, record = epub_shelf()
    reader = Reader(node)
    reader.reading.set(record.work_id, "reading", 50, "")
    # The card carries the destination where the server can see it.
    assert (f"/read/{record.work_id}?to=continuar#continuar"
            in reader.home().decode())
    server, base = serve_reader_in_thread(node)
    try:
        status, _, page = fetch(
            base, f"/read/{record.work_id}?to=continuar")
        assert status == 200 and "está preparando" in page
        # The saved place rides in the query too, not only the
        # fragment, so a long book opens in the part that carries it.
        assert (f'url=/read/{record.work_id}?open=1&amp;to=continuar'
                f'#continuar">' in page)
        assert (f'href="/read/{record.work_id}?open=1&amp;to=continuar'
                f'#continuar">' in page)
        # Anything else in the query is dropped, never reflected.
        for hostile in ("https%3A%2F%2Fevil.example%2Fx",
                        "%22%3E%3Cscript%3Ex()%3C%2Fscript%3E",
                        "..%2F..%2Fetc", "continuar%23x"):
            status, _, page = fetch(
                base, f"/read/{record.work_id}?to={hostile}")
            assert status == 200 and "está preparando" in page
            assert "evil" not in page and "<script" not in page
            assert f'url=/read/{record.work_id}?open=1">' in page
    finally:
        server.shutdown()
        server.server_close()


def test_text_catalog_only_missing_and_hostile_title():
    node = Node(name="preparing-edges")
    text = node.add_work("Texto direto.\n".encode(),
                         Identity.generate(), title="Texto",
                         format="txt", license="Public domain")
    elsewhere = Node(name="elsewhere").add_work(
        SOURCE_BOOK, Identity.generate(), title="Longe",
        format="epub", license="Public domain")
    node.add_record(elsewhere)
    server, base = serve_reader_in_thread(node)
    try:
        status, _, page = fetch(base, f"/read/{text.work_id}")
        assert status == 200 and "Texto direto." in page
        assert "está preparando" not in page
        # Catalog-only and missing keep their honest answer: no
        # preparation is promised for bytes that are not here.
        status, _, page = fetch(base, f"/read/{elsewhere.work_id}")
        assert status == 404 and "está preparando" not in page
        status, _, page = fetch(base, "/read/cl1-" + "0" * 64)
        assert status == 404
        status, _, _ = fetch(base, "/read/not-a-work")
        assert status == 404
    finally:
        server.shutdown()
        server.server_close()


def test_hostile_title_is_escaped_on_the_preparation_page():
    node, record = epub_shelf(title='<script>alert(1)</script>"Livro')
    server, base = serve_reader_in_thread(node)
    try:
        status, _, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200 and "está preparando" in page
        assert "<script>alert" not in page
        assert "&lt;script&gt;" in page
    finally:
        server.shutdown()
        server.server_close()


def test_preparation_page_unit_contract():
    node, record = epub_shelf()
    reader = Reader(node)
    assert reader.preparation_page(record.work_id) is not None
    assert reader.preparation_page("cl1-" + "0" * 64) is None
    reader.read_page(record.work_id)
    assert reader.preparation_page(record.work_id) is None
