"""The index keeps the site's promise, and zero results point
somewhere that exists.

Hidden clients on the exact published 0.19.0 measured two highs:
the chapter selector and the saved place said "VOLUME II - III",
but the book index itself still listed bare repeated numerals,
although the site promised the section "in the index, in the
selector and in the saved place"; and a search with no matches
sent the reader first to the opt-in network -- which the program
itself says has no living network of volunteers yet -- never to
the signed new-books channel where a missing classic really
arrives. Only a repeated label gains its section here; a unique
label still reads exactly as the edition stated it, and no
anchor moves. A "did you mean" suggestion is not built here.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader, SearchFilters

from test_own_key_and_chapter_context import two_volume_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_the_book_index_itself_carries_the_section():
    reader, record = two_volume_book()
    reading = reader.read_page(record.work_id).decode()
    index = reading[reading.index('class="book-index"'):]
    index = index[:index.index("</details>")]
    links = re.findall(r'<a href="#(titulo-\d+)">([^<]+)</a>', index)
    named = dict(links)
    # Same anchors as the selector, now tellable apart in the
    # index itself; unique labels untouched.
    assert named["titulo-3"] == "VOLUME I · III (1 de 2 com esse nome)"
    assert named["titulo-4"] == "VOLUME I · III (2 de 2 com esse nome)"
    assert named["titulo-6"] == "VOLUME II · III"
    assert named["titulo-8"] == "IX"
    assert ">III</a>" not in index
    assert len({label for _, label in links}) == len(links)


def _shelf_with_one_book():
    node = Node(name="zero-search")
    node.add_work(
        b"um livro guardado", Identity.generate(),
        title="Livro Guardado", author="Ana Autora",
        format="txt", license="Public domain")
    return Reader(node)


def test_zero_results_point_to_new_books_not_the_dead_network():
    page = _shelf_with_one_book().search("sertoesausentes").decode()
    zero = page[page.index("Nenhum resultado"):]
    zero = zero[:zero.index("</p>")]
    assert '<a href="/channel">Livros novos</a>' in zero
    assert "ainda não existe uma rede viva de voluntários" in zero
    # The network is never offered as where a missing book comes
    # from, and the channel is named before it.
    assert "conecte à rede</a> — os livros de outras prateleiras" \
        not in page
    assert zero.index("/channel") < zero.index("/network")


def test_zero_results_with_filters_keep_the_same_honest_doors():
    reader = _shelf_with_one_book()
    filters = SearchFilters(languages=("pt",))
    page = reader.search("sertoesausentes", filters=filters).decode()
    zero = page[page.index("Nenhum resultado com esses filtros"):]
    zero = zero[:zero.index("</p>")]
    assert '<a href="/channel">Livros novos</a>' in zero
    assert "ainda não existe uma rede viva de voluntários" in zero
    assert "conecte à rede</a> — os livros de outras prateleiras" \
        not in page
