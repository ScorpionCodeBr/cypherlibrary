"""The first opening says what it is doing (0.4.5; background
preparation since the 2026-12-24 hidden clients).

A first EPUB/PDF opening rebuilds the whole showing -- seconds
on a real classic -- and the reader answered no byte until the
book was ready, so the screen sat silent, again for every new
book and again after an update. Then the preparation page
refreshed at 0 seconds straight into that blocking opening, so
the browser sat on its own spinner for 3.9-5.7 s with no word
from LIV (hidden clients on 0.40.2, common + hurried). Now the
preparation itself is a background job: the waiting page
answers at once, reloads every 2 seconds to the job's own
``/preparing/<name>`` address, and that address returns the
book itself when ready, or a plain-words page when the
preparation failed. A kept showing and plain text go straight
to the book, and a continue-reading destination survives
through an allowlist, never through reflected query text.
"""

import http.client
import re
import time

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


def status_url(page):
    match = re.search(r'content="2; url=(/preparing/[A-Za-z0-9_-]+)"',
                      page)
    assert match, page[:400]
    return match.group(1)


def await_book(base, page, needle="Cap"):
    url = status_url(page)
    deadline = time.time() + 15
    while time.time() < deadline:
        status, _, page = fetch(base, url)
        assert status == 200
        if "está preparando" not in page:
            assert needle in page
            return page
        time.sleep(0.1)
    raise AssertionError("the preparation never finished")


def epub_shelf(title="Meu Livro"):
    node = Node(name="preparing-045")
    record = node.add_work(
        SOURCE_BOOK, Identity.generate(), title=title,
        author="Ana Autora", format="epub", license="Public domain")
    return node, record


def test_first_opening_prepares_in_background_then_book_then_direct(
        monkeypatch):
    node, record = epub_shelf()
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200
        assert "está preparando este livro" in page
        # Calm and honest (hidden clients on 0.42.23): the usual
        # case first -- a few seconds -- with the slow-computer
        # case stated without the old "a minute or more" threat,
        # and no caveat paragraphs stacked before the book.
        assert "geralmente alguns segundos" in page
        assert "um minuto ou mais" not in page
        assert "você não precisa fazer nada" in page
        assert "Uma atualização sozinha não cobra isto de novo" \
            not in page
        # The page reloads every 2 seconds to the job's own
        # address -- never at 0 seconds into the blocking
        # opening (the 0.40.2 hidden-client failure).
        url = status_url(page)
        assert f'href="{url}"' in page and "Abrir agora" in page
        assert 'content="0;' not in page
        assert "<script" not in page
        assert "default-src 'none'" in headers["Content-Security-Policy"]

        page = await_book(base, page)
        assert "Cap" in page and "está preparando" not in page
        assert len(node.render_cache) == 1

        # Second visit: the book itself, no intermediate page,
        # and the extractor stays asleep (the 0.4.4 contract).
        def boom(*args, **kwargs):
            raise AssertionError("the extractor ran on a kept "
                                 "showing")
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
        page = await_book(base, page, needle="biblioteca")
        assert "biblioteca" in page
        status, _, page = fetch(base, f"/read/{record.work_id}")
        assert "está preparando" not in page and "biblioteca" in page
    finally:
        server.shutdown()
        server.server_close()


def test_failed_preparation_is_a_plain_page_not_a_reload(monkeypatch):
    node, record = epub_shelf()
    server, base = serve_reader_in_thread(node)
    try:
        def boom(*args, **kwargs):
            raise RuntimeError("nope")
        monkeypatch.setattr(reader_module, "extract_epub_text", boom)
        status, _, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200 and "está preparando" in page
        url = status_url(page)
        deadline = time.time() + 15
        page = ""
        while time.time() < deadline:
            status, _, page = fetch(base, url)
            if "não pôde ser preparado" in page:
                break
            time.sleep(0.1)
        assert "não pôde ser preparado" in page
        assert "http-equiv=\"refresh\"" not in page
        assert f'href="/read/{record.work_id}"' in page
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
        # The ask rides inside the job, not in the waiting page's
        # address: the finished book is the continuation.
        page = await_book(base, page)
        assert "está preparando" not in page
    finally:
        server.shutdown()
        server.server_close()
    # Anything else in the query is dropped, never reflected.
    # Each hostile value gets a fresh shelf: on a used one the
    # book is already prepared and opens directly, which is the
    # point of preparing.
    for hostile in ("https%3A%2F%2Fevil.example%2Fx",
                    "%22%3E%3Cscript%3Ex()%3C%2Fscript%3E",
                    "..%2F..%2Fetc", "continuar%23x"):
        node2, record2 = epub_shelf()
        server2, base2 = serve_reader_in_thread(node2)
        try:
            status, _, page = fetch(
                base2, f"/read/{record2.work_id}?to={hostile}")
            assert status == 200 and "está preparando" in page
            assert "evil" not in page and "<script" not in page
            status_url(page)
        finally:
            server2.shutdown()
            server2.server_close()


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
        # An invented, well-formed preparation name gets the
        # honest "no longer counts" page (400), never the
        # generic not-found page claiming the book may have
        # been removed (hidden clients, 2026-12-24).
        status, _, page = fetch(base, "/preparing/" + "A" * 43)
        assert status == 400 and "não vale mais" in page
        assert "Pode ter sido removido" not in page
        assert "nada foi removido" in page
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
    page = reader.preparation_page(record.work_id)
    assert page is not None
    assert reader.preparation_page("cl1-" + "0" * 64) is None
    url = status_url(page.decode())
    deadline = time.time() + 15
    result = None
    while time.time() < deadline:
        result = reader.preparing_status(url.rsplit("/", 1)[1])
        if result is not None and "está preparando" not in result.decode():
            break
        time.sleep(0.1)
    assert result is not None and "Cap" in result.decode()
    assert reader.preparation_page(record.work_id) is None
    assert reader.preparing_status("A" * 43) is None
    assert reader.preparing_status("short") is None


def test_waiting_page_shows_the_running_clock(monkeypatch):
    # Hidden clients on 0.40.10 (common F2): the waiting page
    # was byte-identical at every reload -- no count, no
    # elapsed time, nothing that moved. The page now carries
    # the real elapsed time, in the stocking page's own words,
    # and successive reloads differ as the clock advances.
    node, record = epub_shelf()
    real_extract = reader_module.extract_epub_text

    def slow_extract(*args, **kwargs):
        time.sleep(3)
        return real_extract(*args, **kwargs)

    monkeypatch.setattr(reader_module, "extract_epub_text",
                        slow_extract)
    server, base = serve_reader_in_thread(node)
    try:
        status, _, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200 and "está preparando" in page
        assert "Começou há 0 segundos" in page
        # The elapsed line stands alone since 0.42.24: the
        # meta-paragraph explaining that no estimate is
        # promised was stacked waiting-page text (hidden
        # clients on 0.42.23) and is gone.
        assert "Nenhuma estimativa é prometida" not in page
        url = status_url(page)
        time.sleep(1.2)
        status, _, later = fetch(base, url)
        assert status == 200 and "está preparando" in later
        assert later != page
        assert "Começou há 1 segundo" in later \
            or "Começou há 2 segundos" in later
        page = await_book(base, page)
        assert "Cap" in page
    finally:
        server.shutdown()
        server.server_close()
