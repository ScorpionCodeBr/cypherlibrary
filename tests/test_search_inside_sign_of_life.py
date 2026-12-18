"""A slow search inside the books shows it is alive, honestly.

Reproduced before the fix: the first full-text search of a
session -- every kept work read, verified and indexed, seconds
on an ordinary shelf and more on a weak computer -- answered
nothing at all until it was done, a still screen
indistinguishable from a stuck one, and every result page
searched the whole shelf again. The node already reported real
per-work progress; no screen showed it.

Now the stocking pattern carries the search: a background job
under a random name, the real count in words and a bar, meta
refresh with the manual and stopped versions one link away, and
the finished report kept for reloads and result pages. A search
that finishes inside the grace never sees a state page, so a
warm search pays no artificial wait. These tests run the real
node search and only hold it, at named progress points, so the
counts asserted are the node's own.
"""

import http.client
import re
import threading
import time

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese_first(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    # The held search below is slow on purpose; the grace only
    # has to be shorter than the hold, not a real second.
    monkeypatch.setattr(reader_module,
                        "FULL_TEXT_SEARCH_GRACE_SECONDS", 0.05)


def _shelf(titles=("Alfa", "Beta", "Gama", "Delta")):
    node, curator = Node(name="sign"), Identity.generate()
    for i, title in enumerate(titles):
        node.add_work(
            (f"O farol de {title} brilha. " * (i + 1)).encode(),
            curator, title=title, author="Ana", language="pt",
            format="txt", license="Public domain")
    return node, curator


class _Gate:
    """The real search, held at named (phase, done) points."""

    def __init__(self, node, *points):
        self.real = node.search_full_text
        self.calls = []
        self.held = {point: (threading.Event(), threading.Event())
                     for point in points}
        node.search_full_text = self._search

    def _search(self, query, limit=50, progress=None):
        self.calls.append(query)

        def report(phase, done, total, current):
            if progress is not None:
                progress(phase, done, total, current)
            hold = self.held.get((phase, done))
            if hold is not None and not hold[0].is_set():
                hold[0].set()
                assert hold[1].wait(15), "a test forgot to release"

        return self.real(query, limit=limit, progress=report)

    def wait(self, point):
        assert self.held[point][0].wait(15)

    def release(self, point):
        self.held[point][1].set()

    def release_all(self):
        for _entered, release in self.held.values():
            release.set()


def _name(page):
    return re.search(r"/searching/([A-Za-z0-9_-]+)", page).group(1)


def _finish(reader, name):
    assert reader._full_text_jobs[name]["event"].wait(15)


def test_slow_search_shows_real_counts_then_the_same_results():
    node, _ = _shelf()
    gate = _Gate(node, ("reading", 1), ("searching", 2))
    reader = Reader(node)
    try:
        page = reader.search("farol", full_text=True).decode()
        assert "Buscando dentro dos seus livros" in page
        name = _name(page)
        gate.wait(("reading", 1))
        state = reader.full_text_search_status(name).decode()
        # The node's own numbers, in words and in the bar: one of
        # the four real works read, the next named.
        assert "1 de 4 obras lidas e conferidas." in state
        assert '<progress value="1" max="4">' in state
        assert "Agora: Beta." in state
        assert 'http-equiv="refresh" content="2; ' in state
        assert "A sua busca: farol" in state
        assert "duas passagens" in state
        assert "a rede fica como você deixou" in state
        # No script, no percent, no estimate, no live-region lie.
        assert "<script" not in state and "aria-live" not in state
        assert "Nenhuma estimativa é prometida" in state
        # The stopped version really never reloads by itself.
        manual = reader.full_text_search_status(
            name, automatic=False).decode()
        assert 'http-equiv="refresh"' not in manual
        assert "1 de 4 obras lidas e conferidas." in manual
        gate.release(("reading", 1))
        gate.wait(("searching", 2))
        state = reader.full_text_search_status(name).decode()
        # The second pass, its own real count -- progress, said
        # as the searching pass, not a restart.
        assert "2 de 4 obras buscadas." in state
        assert '<progress value="2" max="4">' in state
        gate.release(("searching", 2))
        _finish(reader, name)
        landed = reader.full_text_search_status(name)
        # Equivalence, byte for byte: the job's landing is the
        # page the synchronous path renders from the same search.
        expected = reader._full_text_report_page(
            "farol", gate.real("farol", limit=100), 1)
        assert landed == expected
        assert "4 obras guardadas aqui" in landed.decode()
        # Reloading the finished address answers the same kept
        # results; the shelf was searched once.
        assert reader.full_text_search_status(name) == landed
        assert gate.calls == ["farol"]
        assert not reader.network.running
    finally:
        gate.release_all()


def test_fast_search_lands_on_results_with_no_state_page(monkeypatch):
    monkeypatch.setattr(reader_module,
                        "FULL_TEXT_SEARCH_GRACE_SECONDS", 1.0)
    node, _ = _shelf()
    reader = Reader(node)
    page = reader.search("farol", full_text=True).decode()
    assert "Buscando dentro dos seus livros" not in page
    assert 'http-equiv="refresh"' not in page
    assert "4 obras guardadas aqui" in page


def test_double_click_and_reload_are_the_one_search():
    node, _ = _shelf()
    gate = _Gate(node, ("reading", 1))
    reader = Reader(node)
    try:
        first = reader.search("farol", full_text=True).decode()
        gate.wait(("reading", 1))
        again = reader.search("farol", full_text=True).decode()
        assert _name(again) == _name(first)
        assert gate.calls == ["farol"]
    finally:
        gate.release_all()
    _finish(reader, _name(first))
    assert gate.calls == ["farol"]


def test_result_pages_reuse_the_kept_report(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_RESULTS", 2)
    node, _ = _shelf()
    gate = _Gate(node)  # counting only, never held
    reader = Reader(node)
    monkeypatch.setattr(reader_module,
                        "FULL_TEXT_SEARCH_GRACE_SECONDS", 5.0)
    first = reader.search("farol", full_text=True, page=1).decode()
    second = reader.search("farol", full_text=True, page=2).decode()
    assert gate.calls == ["farol"]  # page two searched nothing
    titles = [t for t in ("Alfa", "Beta", "Gama", "Delta")
              if f">{t}<" in first]
    rest = [t for t in ("Alfa", "Beta", "Gama", "Delta")
            if f">{t}<" in second]
    assert len(titles) == 2 and len(rest) == 2
    assert not set(titles) & set(rest)


def test_a_changed_shelf_is_searched_anew_never_served_old(monkeypatch):
    monkeypatch.setattr(reader_module,
                        "FULL_TEXT_SEARCH_GRACE_SECONDS", 5.0)
    node, curator = _shelf()
    gate = _Gate(node)
    reader = Reader(node)
    page = reader.search("farol", full_text=True).decode()
    assert "Épsilon" not in page
    name = next(iter(reader._full_text_jobs))
    node.add_work("O farol novo de Épsilon.".encode(), curator,
                  title="Épsilon", author="Ana", language="pt",
                  format="txt", license="Public domain")
    # The old address says what it is: the shelf as it was.
    old = reader.full_text_search_status(name).decode()
    assert "A sua prateleira mudou depois que esta busca rodou" in old
    assert "Buscar a prateleira como ela está agora" in old
    # And asking again really searches again, new book included.
    fresh = reader.search("farol", full_text=True).decode()
    assert gate.calls == ["farol", "farol"]
    assert "Épsilon" in fresh
    assert "mudou depois que esta busca rodou" not in fresh
    # A different query is its own search too.
    reader.search("brilha", full_text=True)
    assert gate.calls[-1] == "brilha"


def test_expired_and_invented_names_count_for_nothing(monkeypatch):
    monkeypatch.setattr(reader_module,
                        "FULL_TEXT_SEARCH_GRACE_SECONDS", 5.0)
    node, _ = _shelf()
    reader = Reader(node)
    reader.search("farol", full_text=True)
    name = next(iter(reader._full_text_jobs))
    reader._full_text_jobs[name]["finished"] = (
        time.monotonic()
        - reader_module.FULL_TEXT_SEARCH_RESULT_SECONDS - 1)
    assert reader.full_text_search_status(name) is None
    assert reader.full_text_search_status("x" * 43) is None
    assert reader.full_text_search_status("../shelf") is None
    gone = reader.full_text_search_gone_page().decode()
    assert "Esta busca não vale mais" in gone
    assert 'href="/search"' in gone


def test_a_failed_search_says_so_and_trying_again_searches():
    node, _ = _shelf()
    real = node.search_full_text
    calls = []

    def broken(query, limit=50, progress=None):
        calls.append(query)
        raise RuntimeError("the disk said no")

    node.search_full_text = broken
    reader = Reader(node)
    page = reader.search("farol", full_text=True).decode()
    # Inside the grace or on the state page's next ask, the
    # answer is the plain failure -- never a reload for ever.
    if "Buscando dentro" in page:
        name = _name(page)
        _finish(reader, name)
        page = reader.full_text_search_status(name).decode()
    assert "Esta busca não terminou" in page
    assert 'http-equiv="refresh"' not in page
    assert "Tentar esta busca de novo" in page
    node.search_full_text = real
    reader_module_grace = reader_module.FULL_TEXT_SEARCH_GRACE_SECONDS
    try:
        reader_module.FULL_TEXT_SEARCH_GRACE_SECONDS = 5.0
        retried = reader.search("farol", full_text=True).decode()
    finally:
        reader_module.FULL_TEXT_SEARCH_GRACE_SECONDS = (
            reader_module_grace)
    assert "4 obras guardadas aqui" in retried


def test_one_runs_the_next_waits_and_the_cap_says_no(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_FULL_TEXT_SEARCH_JOBS", 2)
    node, _ = _shelf()
    gate = _Gate(node, ("reading", 1))
    reader = Reader(node)
    try:
        first = reader.search("farol", full_text=True).decode()
        gate.wait(("reading", 1))
        waiting = reader.search("brilha", full_text=True).decode()
        assert "Outra busca dentro dos livros está rodando" in waiting
        busy = reader.search("costa", full_text=True).decode()
        assert "já estão rodando ou esperando" in busy
        assert "nada foi buscado agora" in busy
        assert gate.calls == ["farol"]  # the second has not run yet
    finally:
        gate.release_all()
    _finish(reader, _name(first))
    _finish(reader, _name(waiting))
    assert gate.calls == ["farol", "brilha"]
    assert "obras guardadas aqui" in reader.full_text_search_status(
        _name(waiting)).decode()


def test_hostile_query_and_title_stand_escaped():
    node, _ = _shelf(("Alfa", "Zz <script>alert(1)</script>"))
    gate = _Gate(node, ("reading", 1))
    reader = Reader(node)
    try:
        page = reader.search("farol <script>alert(2)</script>",
                             full_text=True).decode()
        name = _name(page)
        gate.wait(("reading", 1))
        state = reader.full_text_search_status(name).decode()
        assert "<script>alert" not in state
        assert "&lt;script&gt;alert(2)&lt;/script&gt;" in state
        assert "&lt;script&gt;alert(1)&lt;/script&gt;" in state
    finally:
        gate.release_all()
    _finish(reader, name)


def test_http_state_address_and_invented_name():
    node, _ = _shelf()
    gate = _Gate(node, ("reading", 1))
    server, base = serve_reader_in_thread(node)
    try:
        host, port = base.removeprefix("http://").split(":")
        conn = http.client.HTTPConnection(host, int(port), timeout=10)
        conn.request("GET", "/search?q=farol&full=1")
        page = conn.getresponse().read().decode()
        name = _name(page)
        gate.wait(("reading", 1))
        conn.request("GET", f"/searching/{name}")
        response = conn.getresponse()
        state = response.read().decode()
        assert response.status == 200
        assert "1 de 4 obras lidas e conferidas." in state
        conn.request("GET", f"/searching/{name}?manual=1")
        assert 'http-equiv="refresh"' not in (
            conn.getresponse().read().decode())
        conn.request("GET", "/searching/" + "x" * 43)
        response = conn.getresponse()
        assert response.status == 400
        assert "não vale mais" in response.read().decode()
        conn.request("GET", f"/searching/{name}?page=abc")
        response = conn.getresponse()
        assert response.status == 400
        response.read()
        gate.release_all()
        conn.request("GET", f"/searching/{name}")
        # The refresh that finds it done lands on the results.
        for _ in range(100):
            landed = conn.getresponse().read().decode()
            if "obras guardadas aqui" in landed:
                break
            time.sleep(0.05)
            conn.request("GET", f"/searching/{name}")
        assert "4 obras guardadas aqui" in landed
    finally:
        gate.release_all()
        server.shutdown()
        server.server_close()
