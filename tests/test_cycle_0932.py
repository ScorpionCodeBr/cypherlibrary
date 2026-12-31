"""Hidden clients on 0.42.16 (2026-12-31): three first-window
failures, fixed together.

(1) The first painting of a book's preparation page carried
neither bar nor fraction in 45 of 45 books -- the extractor
states the section total as its first act, but the page was
already built. The first page now waits a short moment for
that first report and, when none lands in time, carries an
indeterminate bar and a plain "counting" sentence instead of
nothing.

(2) A removed-and-restored book stayed on a finished job's
preparation page for ever through /read/ ("9 of 9 sections
prepared", clock climbing) while the job's own address already
served the book: a finished job is never reused as "still
preparing" again.

(3) A search made while the starter works were being placed
answered "this shelf keeps no books yet" and offered the
starter button again. It now says the placing is under way,
with the live count, and links to its status page.
"""

import http.client
import re
import time

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader

from test_app_reading_027 import SOURCE_BOOK


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def fetch(base, path):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=15)
    conn.request("GET", path)
    response = conn.getresponse()
    body = response.read()
    conn.close()
    return response.status, body.decode()


def status_url(page):
    match = re.search(r'content="2; url=(/preparing/[A-Za-z0-9_-]+)"',
                      page)
    assert match, page[:400]
    return match.group(1)


def epub_shelf():
    node = Node(name="cycle-0932")
    record = node.add_work(
        SOURCE_BOOK, Identity.generate(), title="Meu Livro",
        author="Ana Autora", format="epub", license="Public domain")
    return node, record


def test_first_painting_carries_a_progress_bar():
    node, record = epub_shelf()
    server, base = serve_reader_in_thread(node)
    try:
        status, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200
        assert "está preparando este livro" in page
        # Bar from the first painting, and either the real
        # fraction or the honest counting sentence -- never
        # neither, as in 45 of 45 books on 0.42.16.
        assert "<progress" in page
        assert ("seções preparadas" in page
                or "Contando as seções deste livro" in page)
    finally:
        server.shutdown()
        server.server_close()


def test_finished_job_is_not_reused_as_still_preparing():
    node, record = epub_shelf()
    server, base = serve_reader_in_thread(node)
    try:
        status, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200
        first_url = status_url(page)
        # The job finishes and its address serves the book.
        deadline = time.time() + 15
        while time.time() < deadline:
            status, page = fetch(base, first_url)
            if "está preparando" not in page:
                break
            time.sleep(0.1)
        assert "está preparando" not in page
        # The kept showing goes away (the remove-and-restore
        # shape): /read/ must not pin the reader on the finished
        # job's page again -- a NEW preparation starts, finishes,
        # and then the book opens directly.
        node.render_cache.discard(record.work_id)
        status, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200
        if "está preparando" in page:
            second_url = status_url(page)
            assert second_url != first_url
            deadline = time.time() + 15
            while time.time() < deadline:
                status, page = fetch(base, second_url)
                if "está preparando" not in page:
                    break
                time.sleep(0.1)
            assert "está preparando" not in page
        status, page = fetch(base, f"/read/{record.work_id}")
        assert status == 200
        assert "está preparando" not in page
    finally:
        server.shutdown()
        server.server_close()


def test_search_during_stocking_says_so():
    node = Node(name="cycle-0932-search")
    reader = Reader(node)
    name = "A" * 43
    with reader._stocking_lock:
        reader._stocking_jobs[name] = {
            "action": "starter", "started": time.monotonic(),
            "done": 3, "total": 49, "current": "",
            "result": None, "finished": 0.0}
    page = reader.search("machado").decode()
    # Since 0.42.25 the placing is stated by the stocking
    # strip the search page now carries (count once, with the
    # way back to the state page), and the zero branch adds
    # only the sentence the strip does not carry: this search
    # only sees the works already in place.
    assert page.count("estão sendo colocadas na sua prateleira") == 1
    assert "3 de 49" in page
    assert f'href="/stocking/{name}"' in page
    assert "Ver como está andando" in page
    assert "Esta busca só vê as obras já colocadas" in page
    # The start is not offered again while it is already running.
    assert "Esta prateleira ainda não guarda nenhum livro" not in page
