"""Cycle 2026-12-25 13:42 — a search box on the empty first screen.

The common hidden client on 0.42.13 (ALTA) found no search box
at all on the empty home, while the screen itself said search
runs locally. The older first-screen rule (0.22.0 clients) had
removed the search because it came with six filters over zero
works. Both are honoured: over zero records the home and the
showcase offer the plain box alone (one field, one button, no
filter fields), the search page answers honestly that nothing
is here yet, and the full filtered form returns by itself with
the first record.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_empty_home_and_showcase_offer_plain_search_only():
    reader = Reader(Node(name="virgin"))
    for page in (reader.home().decode(),
                 reader.vitrine_page().decode()):
        assert page.count('<form action="/search"') == 1
        assert '<input type="search" name="q"' in page
        assert "Buscar título, autor, etiquetas" in page
        # No filter controls over zero works.
        assert '<details class="filters-wrap"' not in page
        for field in ('name="lang"', 'name="format"',
                      'name="year_from"', 'name="full_text"'):
            assert field not in page, field


def test_search_from_empty_shelf_answers_honestly():
    reader = Reader(Node(name="virgin"))
    page = reader.search("machado").decode()
    assert "ainda não guarda nenhum livro" in page
    assert "0 obras encontradas" in page


def test_full_form_returns_with_first_record():
    reader = Reader(Node(name="virgin"))
    reader.node.add_work(
        b"um livro", Identity.generate(), title="Um Livro",
        author="Ana Autora", format="txt", license="Public domain")
    page = reader.home().decode()
    assert '<details class="filters-wrap"' in page
    assert 'name="lang"' in page
