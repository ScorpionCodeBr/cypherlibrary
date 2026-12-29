"""Regression tests for the 8 open findings carried from 0.42.13 / 0.42.15.

1. Real progress count while starter works stock (from the initial waiting
   page) and while a book first opens (EPUB sections / PDF pages).
2. One chapter selector on the reading page (no two identical selectors).
3. An invented stocking address never claims its stocking finished, even
   when the shelf is already stocked.
4. A genuinely finished stocking address answers HTTP 200 (not a friendly
   400) when the shelf is stocked.
5. A huge ``parte=`` warning discloses that the asked value was shortened.
6. Invented shelf ``kind=`` / ``sort=`` values are named on the page
   instead of silently ignored.
7. A short or bare ``/channel/downloading`` address gets the honest
   channel-download-gone page instead of a generic 404.
8. Download filenames fold Latin accents instead of turning them into
   hyphens.
"""

import http.client
import re
import threading
import time
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader, _slug
from cypherlibrary.starter import starter_planned_count

from test_app_reading_027 import SOURCE_BOOK
from test_pdf_text import PAGE_ONE, PAGE_TWO, book as make_pdf_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1], timeout=60)
    body = (urllib.parse.urlencode(fields)
            if fields is not None else None)
    conn.request(method, path, body=body, headers=(
        {"Content-Type": "application/x-www-form-urlencoded"}
        if body is not None else {}))
    response = conn.getresponse()
    text = response.read().decode("utf-8", "replace")
    headers = dict(response.getheaders())
    conn.close()
    return response.status, headers, text


def _token(page):
    return re.search(r'name="token" value="([0-9a-f]+)"', page).group(1)


def test_1a_starter_waiting_page_shows_progress_count_immediately(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f1-stocking")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, waiting = _request(
            base, "POST", "/starter-works", {"token": _token(home)})
        assert status == 200
        planned = starter_planned_count()
        assert f"0 de {planned} obras prontas." in waiting
        assert f'<progress value="0" max="{planned}"></progress>' in waiting
    finally:
        server.shutdown()
        server.server_close()


def test_1b_book_first_opening_shows_section_and_page_progress(
        tmp_path, monkeypatch):
    # EPUB: pause mid-extraction and verify section progress count appears
    started = threading.Event()
    release = threading.Event()
    real_epub = reader_module.extract_epub_text

    def slow_epub(data, progress=None):
        if progress is not None:
            progress(1, 4)
        started.set()
        assert release.wait(15)
        return real_epub(data, progress=progress)

    node = Node(path=tmp_path / "epub-shelf", name="f1-epub")
    rec = node.add_work(
        SOURCE_BOOK, Identity.generate(), title="Livro EPUB",
        author="Ana Autora", format="epub", license="Public domain")
    # Trigger lazy loader before monkeypatching
    reader_module._load_text_extractors()
    real_epub = reader_module.extract_epub_text
    monkeypatch.setattr(reader_module, "extract_epub_text", slow_epub)
    server, base = serve_reader_in_thread(node)
    try:
        status, _, prep = _request(base, "GET", f"/read/{rec.work_id}")
        assert status == 200
        url = re.search(r'url=(/preparing/[A-Za-z0-9_-]+)', prep).group(1)
        assert started.wait(10)
        status, _, state = _request(base, "GET", url)
        assert status == 200
        assert "1 de 4 seções preparadas." in state
        assert '<progress value="1" max="4"></progress>' in state
    finally:
        release.set()
        server.shutdown()
        server.server_close()

    # PDF: verify page progress callback reports pages
    pdf_bytes = make_pdf_book([PAGE_ONE, PAGE_TWO])
    seen = []
    reader_module.extract_pdf_text(
        pdf_bytes, progress=lambda d, t: seen.append((d, t)))
    assert seen[0] == (0, 2)
    assert seen[-1] == (2, 2)


def test_2_reading_page_has_single_chapter_selector(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f2-single")
    rec = node.add_work(
        SOURCE_BOOK, Identity.generate(), title="Livro Único",
        author="Ana Autora", format="epub", license="Public domain")
    reader = Reader(node)
    page = reader.read_page(rec.work_id).decode()
    assert page.count('<select name="chapter">') == 1
    assert page.count('class="chapter-mark"') == 1


def test_3_and_4_stocking_invented_vs_finished_addresses(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f34-stocking")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        status, _, waiting = _request(
            base, "POST", "/starter-works", {"token": _token(home)})
        assert status == 200
        step = re.search(r'url=(/stocking/[A-Za-z0-9_-]+)', waiting).group(1)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            status, headers, _ = _request(base, "GET", step)
            if status == 303:
                break
            time.sleep(0.1)
        assert status == 303

        # Finding 4: revisiting the genuinely finished address answers 200.
        status, _, finished_page = _request(base, "GET", step)
        assert status == 200
        assert "Sua prateleira já está abastecida" in finished_page

        # Finding 3: an invented stocking address on the same stocked shelf
        # never claims it belonged to a finished stocking.
        status, _, invented_page = _request(
            base, "GET", "/stocking/" + "Z" * 43)
        assert status == 400
        assert "Este passo não vale mais" in invented_page
        assert "Sua prateleira já está abastecida" not in invented_page
    finally:
        server.shutdown()
        server.server_close()


def test_5_huge_parte_warning_discloses_shortening(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f5-parte")
    rec = node.add_work(
        b"Um livro curto.\n", Identity.generate(), title="Livro Curto",
        author="Ana Autora", format="txt", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        huge = "9" * 80
        status, _, page = _request(
            base, "GET", f"/read/{rec.work_id}?parte={huge}")
        assert status == 200
        assert "9" * 50 + "…" in page
        assert "(encurtado)" in page
        assert "9" * 55 not in page
    finally:
        server.shutdown()
        server.server_close()


def test_6_invented_shelf_kind_and_sort_are_named(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f6-shelf")
    node.add_work(
        b"Texto simples.\n", Identity.generate(), title="Livro Teste",
        author="Ana Autora", format="txt", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        status, _, page = _request(
            base, "GET", "/shelf?kind=inventado&sort=maluco")
        assert status == 200
        assert "A aba “inventado” não existe" in page
        assert "A ordenação “maluco” não existe" in page

        # Valid values show no notice.
        status, _, clean = _request(base, "GET", "/shelf?sort=title")
        assert status == 200
        assert "não existe" not in clean
    finally:
        server.shutdown()
        server.server_close()


def test_7_short_channel_downloading_gets_honest_page(tmp_path):
    node = Node(path=tmp_path / "shelf", name="f7-channel")
    server, base = serve_reader_in_thread(node)
    try:
        for path in ("/channel/downloading",
                     "/channel/downloading/",
                     "/channel/downloading/x"):
            status, _, page = _request(base, "GET", path)
            assert status == 404
            assert "Este download não conta mais" in page
            assert "Não encontrado" not in page
    finally:
        server.shutdown()
        server.server_close()


def test_8_download_filenames_preserve_accented_letters(tmp_path):
    assert _slug("Memórias Póstumas de Brás Cubas") == \
        "memorias-postumas-de-bras-cubas"
    assert _slug("A Mão e a Luva — Edição Crítica") == \
        "a-mao-e-a-luva-edicao-critica"
    node = Node(path=tmp_path / "shelf", name="f8-slug")
    rec = node.add_work(
        b"Texto.\n", Identity.generate(),
        title="Memórias Póstumas de Brás Cubas",
        author="Machado de Assis", format="txt", license="Public domain")
    _, _, filename = Reader(node).download(rec.work_id)
    assert filename == "memorias-postumas-de-bras-cubas.txt"
