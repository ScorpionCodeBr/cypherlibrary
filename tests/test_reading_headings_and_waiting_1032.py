"""Headings in order, and a wait that does not steal the focus.

Hidden clients, 2026-12-18, on the exact 0.22.0: Dom Casmurro
read as h1 (the page) -> h3 (the title page) -> h6 (every
chapter), because the edition sets its chapters in h4/h5 and the
reader merely shifted every level down two; heading navigation
in a screen reader skipped levels and flattened the bottom. And
the stocking state page reloaded the whole document every two
seconds, restarting a screen reader and dropping keyboard focus
each time. No script runs in this reader, so the count cannot
change in place: the reload is slow enough to read and act
between, updating by hand is the prominent way, and a version of
the page never reloads by itself. The technical extraction
paragraph is folded, not removed -- the book first, the truth
still on the page.
"""

import http.client
import re
import threading
import time
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
from cypherlibrary.epub_text import EpubParagraph
from cypherlibrary.reader import (
    STOCKING_REFRESH_SECONDS, Reader, _block_html,
    _shown_heading_levels)

from test_epub_links import chapter, make_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _headings(markup):
    return [(int(level), anchor, re.sub(r"<[^>]+>", "", inner))
            for level, anchor, inner in re.findall(
                r'<h([1-6])(?: id="([^"]+)")?[^>]*>(.*?)</h\1>',
                markup, re.S)]


def _no_skipped_level(levels):
    return all(after <= before + 1
               for before, after in zip(levels, levels[1:]))


def test_the_map_is_consecutive_and_keeps_the_editions_order():
    def blocks(*kinds):
        return [[EpubParagraph(kind, kind=kind) for kind in kinds]]

    # The measured classic's shape: a title page above chapters
    # the edition numbered deep. No gap, no flattening.
    assert _shown_heading_levels(
        blocks("h1", "h4", "h5", "p"), 2) == {1: 2, 4: 3, 5: 4}
    # Chapters alone are the top divisions, whatever their number.
    assert _shown_heading_levels(blocks("h4", "h4"), 2) == {4: 2}
    # Below a printed chapter title the same order starts at h3.
    assert _shown_heading_levels(
        blocks("h2", "h5"), 3) == {2: 3, 5: 4}
    # More distinct levels than HTML has left shares only the
    # very bottom, and nothing is promoted past what stands above.
    deep = _shown_heading_levels(
        blocks("h1", "h2", "h3", "h4", "h5", "h6"), 3)
    assert deep == {1: 3, 2: 4, 3: 5, 4: 6, 5: 6, 6: 6}
    assert _shown_heading_levels([[]], 2) == {}
    # A caller cannot smuggle a second h1 or markup through a map.
    block = EpubParagraph("Capítulo", kind="h4")
    assert _block_html(block, "Capítulo", "", {4: 1}).startswith("<h6>")
    assert _block_html(
        block, "Capítulo", "", {4: "2><script"}).startswith("<h6>")
    assert _block_html(block, "Capítulo", "titulo-7", {4: 3}) == (
        '<h3 id="titulo-7">Capítulo</h3>')


def test_dom_casmurro_headings_in_order_and_anchors_unmoved():
    data = unpack(next(e for e in BUNDLED_CLASSICS
                       if e[0] == "Dom Casmurro"))
    node = Node(name="headings-1032")
    record = node.add_work(
        data, Identity.generate(), title="Dom Casmurro",
        author="Machado de Assis", format="epub",
        license="Public domain")
    reader = Reader(node)
    showing, entries, _total = reader._epub_body(data, record.work_id)
    headings = _headings(showing)
    # Under the page's h1: the title page, then the chapters --
    # consecutive, nothing at h5/h6, no level skipped anywhere
    # in document order.
    assert {level for level, _a, _t in headings} == {2, 3, 4}
    assert _no_skipped_level([1] + [h[0] for h in headings])
    assert headings[0][0] == 2 and "DOM CASMURRO" in headings[0][2]
    # The anchors are the contract, and they did not move: every
    # index entry still lands on a heading (or its declaration)
    # carrying exactly its generated name, the index links to
    # exactly those names, and the count is the measured one.
    assert len(entries) == 151
    for anchor, _label, _at in entries:
        assert re.search(
            rf'<(?:h[2-4]|p|span) id="{anchor}"', showing), anchor
        assert f'href="#{anchor}"' in showing
    # The extraction truth is folded, still on the page, and the
    # book's own first heading comes after one summary line --
    # not after an open technical paragraph.
    assert '<details class="reading-note"><summary>' in showing
    assert "Como esta leitura foi feita" in showing
    assert "texto e estrutura extraídos do EPUB" in showing
    assert '<details class="reading-note" open' not in showing
    # Continue still lands exactly: mark a chapter, reopen, and
    # the saved place stands on that same anchor.
    anchor = entries[10][0]
    entry = reader.mark_chapter(record.work_id, anchor)
    assert entry.place == anchor
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert '<span id="continuar"></span>' in page
    assert f'id="{anchor}"' in page.split(
        'id="continuar"', 1)[1][:60]


def test_an_ordinary_book_sits_below_its_chapter_titles():
    book = make_book([
        ("c1", "c1.xhtml", chapter(
            "Um",
            "<h1>Um</h1><h4>Seção funda</h4><p>Texto.</p>"
            "<h6>Detalhe</h6><p>Mais.</p>")),
        ("c2", "c2.xhtml", chapter(
            "Dois",
            "<h1>Dois</h1><h4>Outra seção</h4><p>Fim.</p>")),
    ])
    node = Node(name="headings-ordinary")
    record = node.add_work(
        book, Identity.generate(), title="Livro Comum",
        format="epub", license="Public domain")
    page = Reader(node).read_page(record.work_id).decode()
    article = page[page.index("<article"):page.index("</article>")]
    headings = _headings(article)
    assert [(level, text) for level, _a, text in headings] == [
        (2, "Um"), (3, "Seção funda"), (4, "Detalhe"),
        (2, "Dois"), (3, "Outra seção")]
    assert _no_skipped_level([1] + [h[0] for h in headings])
    # The chapter anchors the contents and the book's own links
    # use are exactly what they were.
    assert 'id="chapter-0"' in article
    assert 'id="chapter-1"' in article


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=60)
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


def _until(base, path, want, tries=100):
    answer = None
    for _ in range(tries):
        answer = _request(base, "GET", path)
        if want(answer):
            return answer
        time.sleep(0.05)
    return answer


def test_the_wait_can_be_stopped_and_the_count_stays_real(
        monkeypatch, tmp_path):
    release = threading.Event()

    def slow(self, progress=None):
        progress(12, 41, "Dom Casmurro")
        assert release.wait(30)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    node = Node(path=tmp_path / "shelf", name="waiting-1032")
    server, base = serve_reader_in_thread(node)
    try:
        _, _, home = _request(base, "GET", "/")
        token = re.search(
            r'name="token" value="([^"]+)"', home).group(1)
        _, _, waiting = _request(base, "POST", "/starter-works",
                                 {"token": token})
        step = re.search(
            r'<meta http-equiv="refresh" content="[0-9]+; '
            r'url=([^"]+)">', waiting).group(1)
        _, _, page = _until(base, step,
                            lambda a: "12 de 41" in a[2])
        # Automatic, but slow, said plainly, with the hand update
        # prominent and the way to stop it. No script, and no
        # pretend live region: nothing changes in place here.
        assert STOCKING_REFRESH_SECONDS == 15
        assert (f'<meta http-equiv="refresh" content="15; '
                f'url={step}">') in page
        assert "recarrega sozinha a cada 15 segundos" in page
        assert "leitor de tela recomeça" in page
        assert f'<a class="work-action" href="{step}">' in page
        assert "Atualizar agora" in page
        assert f'href="{step}?manual=1"' in page
        assert "Parar de atualizar sozinha" in page
        assert "<script" not in page and "aria-live" not in page
        assert '<progress value="12" max="41">' in page

        # Manual: the same real count and work, no reload at all,
        # updating by hand stays manual, and the automatic page
        # is one link back. Junk in the query is not reflected.
        status, _, manual = _request(
            base, "GET", step + "?manual=1&lixo=%3Cscript%3E")
        assert status == 200
        assert 'http-equiv="refresh"' not in manual
        assert "12 de 41 obras prontas" in manual
        assert "Agora: Dom Casmurro" in manual
        assert '<progress value="12" max="41">' in manual
        assert "não vai recarregar sozinha" in manual
        assert (f'<a class="work-action" href="{step}?manual=1">'
                in manual)
        assert "Voltar a atualizar sozinha" in manual
        assert "<script" not in manual and "lixo" not in manual

        # The work ran on behind both pages, and updating the
        # finished stocking by hand claims the same landing the
        # reload would have -- exactly once.
        release.set()
        status, headers, _ = _until(
            base, step + "?manual=1", lambda a: a[0] == 303)
        assert headers["Location"] == "/shelf?starter=1"
        status, _, gone = _request(base, "GET", step + "?manual=1")
        assert status == 400 and "Este passo não vale mais" in gone
    finally:
        release.set()
        server.shutdown()
        server.server_close()
