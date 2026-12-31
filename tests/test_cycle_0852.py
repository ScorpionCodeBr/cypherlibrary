"""Cycle 2026-12-31 08:52 — the search box at the top of the
first screen, and the network after the starter works.

The hidden clients on 0.42.15 (common reader, ALTA; hurried
reader, MEDIA) measured the new plain search box at ~96% of the
empty first screen -- after the first-run guide and the whole
showcase card -- so a reader who did not scroll to the very end
still concluded there was no search. On that same screen the
network strip, with its connect invitation, came before the
starter works, as if joining a network were step one. Now the
showcase page offers the search box right under the counts, on
empty and stocked shelves alike, and on a first run the network
strip follows the guide that already names the network as the
last, optional door. A stocked shelf keeps the strip up top,
where its live status belongs.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_empty_showcase_search_box_is_at_the_top():
    page = Reader(Node(name="virgin")).vitrine_page().decode()
    search = page.index('<form action="/search"')
    guide = page.index("Suas primeiras obras")
    showcase = page.index("Memórias Póstumas de Brás Cubas")
    assert search < guide < showcase
    # Still the plain box alone over zero works: no filters.
    assert page.count('<form action="/search"') == 1
    assert '<details class="filters-wrap"' not in page


def test_empty_showcase_network_strip_follows_the_guide():
    page = Reader(Node(name="virgin")).vitrine_page().decode()
    starter = page.index("Colocar as obras iniciais")
    network = page.index("Conectar à rede")
    assert starter < network


def test_stocked_showcase_keeps_search_on_top_and_strip_up_top():
    reader = Reader(Node(name="virgin"))
    reader.node.add_work(
        b"um livro", Identity.generate(), title="Um Livro",
        author="Ana Autora", format="txt", license="Public domain")
    page = reader.vitrine_page().decode()
    search = page.index('<form action="/search"')
    network = page.index("Conectar à rede")
    showcase = page.index("Memórias Póstumas de Brás Cubas")
    assert search < network < showcase
    # The full filtered form returns with the first record.
    assert '<details class="filters-wrap"' in page
