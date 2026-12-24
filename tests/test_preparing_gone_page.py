"""A preparation address outliving its process answers honestly.

Reproduced by the hidden clients on the exact published 0.40.8
(common + hurried): kill the process mid-preparation, restart,
and the old ``/preparing/<name>`` address answered the generic
404 -- "may have been removed, or the address may be wrong" --
when nothing had been removed at all: preparations live only
in the process's memory, so the restart ended them. The stocking
and full-text-search addresses already answered an expired name
with a plain-words "no longer counts" page; the preparation
address now does the same for a well-formed name (400), while a
malformed name keeps the plain nothing (404) and the unit-level
``preparing_status`` still returns None either way.

A huge part ask is covered here too: ``parte=`` with more than
nine digits used to be capped to 1,000,000,000 before parsing,
and the notice on the page then named that cap as the part the
reader had asked for -- a number nobody typed (hurried client).
The page now names the asker's own digits.
"""

import http.client

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                         raising=False)


def fetch(base, path):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=10)
    conn.request("GET", path)
    response = conn.getresponse()
    body = response.read()
    conn.close()
    return response.status, body.decode()


def test_gone_preparation_page_unit_words():
    node = Node(name="preparing-gone")
    reader = Reader(node)
    page = reader.preparing_gone_page().decode()
    assert "Esta preparação não vale mais" in page
    assert "nada foi removido" in page
    assert "continua na sua prateleira" in page
    assert 'href="/shelf"' in page
    # The unit contract is unchanged: an unknown name is still
    # no preparation at all.
    assert reader.preparing_status("A" * 43) is None
    assert reader.preparing_status("short") is None


def test_gone_preparation_over_http():
    node = Node(name="preparing-gone-http")
    node.add_work("Texto.\n".encode(), Identity.generate(),
                  title="Texto", format="txt",
                  license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        status, page = fetch(base, "/preparing/" + "A" * 43)
        assert status == 400
        assert "Esta preparação não vale mais" in page
        assert "Pode ter sido removido" not in page
        # A malformed name is still the plain nothing.
        status, _ = fetch(base, "/preparing/short")
        assert status == 404
        status, _ = fetch(base, "/preparing/" + "A" * 65)
        assert status == 404
    finally:
        server.shutdown()
        server.server_close()


def test_huge_part_ask_names_the_askers_own_digits():
    node = Node(name="preparing-gone-part")
    paragraph = ("Era uma vez uma biblioteca inteira. " * 20
                 + "\n\n")
    text = paragraph * (1_470_021 // len(paragraph) + 1)
    record = node.add_work(
        text.encode(), Identity.generate(), title="Livro Longo",
        format="txt", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        ask = "9" * 20
        status, page = fetch(base, f"/read/{record.work_id}"
                                   f"?parte={ask}&open=1")
        assert status == 200
        assert ask in page
        assert "1.000.000.000" not in page
        assert "você está na última parte" in page
    finally:
        server.shutdown()
        server.server_close()
