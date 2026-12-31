"""Hidden-client failures from the 0.42.26 round, fixed next.

(1) MEDIUM (common F3 + hurried F2): the signing warning stood
    twice before the starter button -- the short sentence and
    the folded full detail, both in front of the click, in key
    jargon, without saying what signing changes in practice.
    Now one sentence stands before the button and it says the
    practical consequence (their cards will say you catalogued
    them); the full detail stands once, folded, after the
    button, still on the page.

(2) MEDIUM (common F2): a search on an empty shelf buried the
    verdict under the whole placing block -- "No matches" was
    the last thing on the page, after the starter form, beside
    the technical word-stem note and the generic no-matches
    paragraph. Now the short verdict stands at the top, before
    the button; the stem note is not printed over zero works;
    and the generic paragraph is not repeated at the bottom.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def _text(html):
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text)


def test_starter_form_one_warning_before_the_button(tmp_path):
    form = Reader(Node(name=str(tmp_path / "s")))._starter_form()
    button = form.index("Colocar as obras iniciais")
    before = form[:button]
    # Exactly one signing warning before the click, and it says
    # what changes in practice for the reader.
    assert before.count("assinados com a chave desta "
                        "prateleira") == 1
    assert "as fichas dirão que foi você quem as " \
        "catalogou" in before
    # The full detail survives, once, folded, after the button.
    assert form.count("O detalhe honesto, por inteiro") == 1
    assert form.index("O detalhe honesto, por inteiro") > button
    assert "catalogado por você (esta prateleira)" in form


def test_empty_home_one_warning_before_the_button(tmp_path):
    page = Reader(Node(name=str(tmp_path / "s"))).home().decode()
    button = page.index("Colocar as obras iniciais")
    assert page[:button].count(
        "assinados com a chave desta prateleira") == 1
    assert "as fichas dirão" in page[:button]


def test_empty_shelf_search_verdict_at_the_top(tmp_path):
    reader = Reader(Node(name=str(tmp_path / "s")))
    page = reader.search("machado de assis").decode()
    text = _text(page)
    verdict = text.index("Nenhum resultado — esta prateleira "
                         "ainda não guarda nenhum livro.")
    button = text.index("Colocar as obras iniciais")
    assert verdict < button
    # No technical stem note over zero works. The real paths
    # (channel, add a book) stand once, after the button --
    # not as the page's buried verdict, and not repeated.
    assert "Também procurei" not in text
    assert text.count("A busca só enxerga o que esta "
                      "prateleira já conhece") == 1
    assert text.index("A busca só enxerga") > button
    # The filters stay folded when nothing narrows the search.
    assert '<details class="filters-wrap" open>' not in page


def test_stocked_shelf_search_miss_keeps_the_generic_words(tmp_path):
    node = Node(name=str(tmp_path / "s"))
    node.add_work(b"um livro", Identity.generate(),
                  title="Um Livro", author="Ana Autora",
                  format="txt", license="Public domain")
    page = Reader(node).search("xyznenhum").decode()
    text = _text(page)
    assert "A busca só enxerga o que esta prateleira já " \
        "conhece" in text
    assert "Nenhum resultado — esta prateleira" not in text
