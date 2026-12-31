"""A search during the placing of the starter works must not
answer as if the missing book did not exist (hidden clients on
0.42.24: common F1 HIGH, hurried -- a search for Machado during
the placing answered "no matches" / "this shelf keeps no books
yet", while the placing was running beside it, or stood
interrupted with the reader's consent already given, or had
simply not been claimed yet because the reader landed on the
search page first).

The search page now carries the same stocking strip the
showcase, the shelf and the work page carry -- which also claims
a consented step still waiting for its waiting page's refresh,
so arriving here first starts the work -- and the zero-result
branch no longer contradicts or repeats it: no "keeps no books
yet", no starter button offered as a first run over a consent
already given, and the placing is stated once, not twice.
"""

import re
import threading
import time

import pytest

from cypherlibrary import Node
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.reader import Reader
from cypherlibrary.starter import note_stocking_consented

CURATOR = "c" * 64


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _running_reader():
    reader = Reader(Node(name="search-stocking"))
    name = "A" * 43
    with reader._stocking_lock:
        reader._stocking_jobs[name] = {
            "action": "starter", "started": time.monotonic(),
            "done": 2, "total": 4, "current": "",
            "result": None, "finished": 0.0}
    return reader, name


def test_zero_search_during_placing_says_so_once():
    reader, name = _running_reader()
    page = reader.search("machado").decode()
    assert page.count("estão sendo colocadas na sua prateleira") == 1
    assert "2 de 4" in page
    assert f'href="/stocking/{name}"' in page
    # Never the false impression that nothing is on its way.
    assert "ainda não guarda nenhum livro" not in page
    # The old zero-branch wording said the same placing again,
    # in other words, below the strip.
    assert "agora mesmo" not in page
    # And the start is never offered again over a running placing.
    assert "Colocar as obras iniciais na minha prateleira" not in page


def test_matching_search_during_placing_still_says_so():
    reader, _name = _running_reader()
    reader.node.records["r1"] = CatalogRecord(
        work_id="cl1-" + "1" * 64, title="Dom Casmurro",
        author="Machado de Assis", format="epub", language="pt",
        curator=CURATOR, signature="b" * 128)
    page = reader.search("machado").decode()
    assert "Dom Casmurro" in page
    assert page.count("estão sendo colocadas na sua prateleira") == 1
    assert "2 de 4" in page


def test_zero_search_after_interrupted_consent_offers_continue(tmp_path):
    node = Node(path=tmp_path / "shelf",
                name="search-stocking-interrupted")
    note_stocking_consented(node, "starter")
    page = Reader(node).search("machado").decode()
    assert "Colocar as obras iniciais aqui foi interrompido." in page
    assert "Continuar de onde parou" in page
    assert "ainda não guarda nenhum livro" not in page


def test_search_landing_claims_the_waiting_step(monkeypatch):
    release = threading.Event()
    calls = []

    def slow(self, progress=None):
        calls.append(1)
        progress(2, 4, "Dom Casmurro")
        assert release.wait(30)
        return {"skipped_removed": 0}

    monkeypatch.setattr(Reader, "seed_starter_works", slow)
    reader = Reader(Node(name="search-stocking-claim"))
    waiting = reader.stocking_page("starter").decode()
    name = re.search(r'url=(/stocking/[^\"]+)', waiting).group(1) \
        .removeprefix("/stocking/")
    try:
        # The reader went straight to search, never waiting for
        # the waiting page's refresh: the landing itself starts
        # the consented work and the page says so, with the count.
        page = reader.search("machado").decode()
        assert "As obras iniciais estão sendo colocadas" in page
        assert "2 de 4" in page
        assert f'href="/stocking/{name}"' in page
        assert len(calls) == 1
    finally:
        release.set()
    for _ in range(100):
        with reader._stocking_lock:
            job = reader._stocking_jobs.get(name)
            done = job is not None and job["result"] is not None
        if done:
            break
        time.sleep(0.02)
    assert done
    assert len(calls) == 1


def test_plain_zero_search_keeps_its_old_doors():
    page = Reader(Node(name="search-no-stocking")).search(
        "machado").decode()
    assert "estão sendo colocadas" not in page
    assert "foi interrompido" not in page
    assert "ainda não guarda nenhum livro" in page
