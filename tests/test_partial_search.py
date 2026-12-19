"""A word too many is not a missing book.

Measured by the hidden clients on the exact published 0.32.0: the
catalog is a strict AND and never relaxes, so ``livro dom
casmurro``, ``machado casmurro capitu``, ``sonetos portugueses``,
``cortiço machado`` (the author misremembered), ``dom casmurro
eça``, ``Artur Azevedo``, and ``camilo machado`` each found nothing
and said nothing partial -- with the empty page still pointing at
new books and the network, as if a book on the shelf were missing.
A reader who remembers too much is the ordinary case. The empty
search now shows the best partial, named: which words had to go,
how many works the rest really find under the same filters, and
plainly not the search that was asked for. The search itself stays
a strict AND, function words alone never dress the whole shelf up
as an answer, and the cost is capped before any record is read --
two hundred terms are a refusal, never a walk of subsets.
"""

import time

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import search as search_module
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.cli import main as cli_main
from cypherlibrary.reader import Reader
from cypherlibrary.search import (SearchFilters, partial_search,
                                  search_records)


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def record(title, author="", tags=(), work="0", **kw):
    return CatalogRecord(work_id="cl1-" + work * 64, title=title,
                         author=author, tags=list(tags), **kw)


# The measured shelf in miniature: several Machado, one Cortiço by
# the other Azevedo, an Eça, a Camilo, sonnets with no "portugueses"
# anywhere on the record.
SHELF = [
    record("Dom Casmurro", "Machado de Assis", ["classic"], work="1",
           language="pt", format="epub", year=1899),
    record("Memórias Póstumas de Brás Cubas", "Machado de Assis",
           ["classic"], work="2", language="pt", format="epub",
           year=1881),
    record("Papéis Avulsos", "Machado de Assis", ["classic"], work="3",
           language="pt", format="epub", year=1882),
    record("O Cortiço", "Aluísio Azevedo", ["classic"], work="4",
           language="pt", format="epub", year=1890),
    record("Os Maias", "Eça de Queirós", ["classic"], work="5",
           language="pt", format="epub", year=1888),
    record("Amor de Perdição", "Camilo Castelo Branco", ["classic"],
           work="6", language="pt", format="epub", year=1862),
    record("Sonetos", "Luís de Camões", ["classic"], work="7",
           language="pt", format="txt", year=1595),
]


def titles(partial):
    return [r.title for r in partial.records]


def test_the_measured_words_too_many_meet_the_real_book():
    for query in ("livro dom casmurro", "machado casmurro capitu",
                  "sonetos portugueses", "cortiço machado",
                  "dom casmurro eça", "Artur Azevedo",
                  "camilo machado"):
        assert search_records(SHELF, query) == [], query
    partial = partial_search(SHELF, "livro dom casmurro")
    assert (partial.kept, partial.dropped) == (("dom", "casmurro"),
                                               ("livro",))
    assert titles(partial) == ["Dom Casmurro"]
    partial = partial_search(SHELF, "machado casmurro capitu")
    assert partial.dropped == ("capitu",)
    assert titles(partial) == ["Dom Casmurro"]
    partial = partial_search(SHELF, "sonetos portugueses")
    assert (partial.kept, titles(partial)) == (("sonetos",),
                                               ["Sonetos"])
    # The author misremembered: among one-word equals the specific
    # word wins -- one Cortiço, not the three Machado.
    partial = partial_search(SHELF, "cortiço machado")
    assert (partial.kept, partial.dropped) == (("cortiço",),
                                               ("machado",))
    assert titles(partial) == ["O Cortiço"]
    partial = partial_search(SHELF, "dom casmurro eça")
    assert partial.dropped == ("eça",)
    assert titles(partial) == ["Dom Casmurro"]
    # The wrong first name still lands on the Azevedo there is, and
    # two authors who never meet land on the rarer one.
    partial = partial_search(SHELF, "Artur Azevedo")
    assert (partial.kept, titles(partial)) == (("Azevedo",),
                                               ["O Cortiço"])
    partial = partial_search(SHELF, "camilo machado")
    assert (partial.kept, titles(partial)) == (
        ("camilo",), ["Amor de Perdição"])
    # More than one word too many, dropped together and all named,
    # in the order and spelling typed.
    partial = partial_search(SHELF, "Livro romance Dom Casmurro Capitu")
    assert partial.kept == ("Dom", "Casmurro")
    assert partial.dropped == ("Livro", "romance", "Capitu")
    assert partial.query == "Dom Casmurro"


def test_nothing_honest_means_no_partial():
    # Found already, one word, words no record answers, and only
    # function words left: "de" answering half the shelf must never
    # be dressed up as the closest thing to a book.
    assert partial_search(SHELF, "dom casmurro") is None
    assert partial_search(SHELF, "casmurro") is None
    assert partial_search(SHELF, "xyzqq zumbidofaroeste") is None
    assert partial_search(SHELF, "de xyzqq") is None
    assert partial_search(SHELF, "o de a xyzqq") is None
    assert partial_search(SHELF, "") is None
    assert partial_search([], "dom casmurro livro") is None
    # A repeated word is one word, not a partial of itself.
    assert partial_search(SHELF, "casmurro casmurro") is None
    # A year carries a partial by itself; it is no function word.
    partial = partial_search(SHELF, "1899 xyzqq")
    assert titles(partial) == ["Dom Casmurro"]


def test_function_words_never_outvote_a_title_word():
    shelf = [record("Alfa de para com", work="8"),
             record("Beta Gama", work="9")]
    # One significant word plus three function words loses to two
    # significant words, however many words it keeps altogether.
    partial = partial_search(shelf, "alfa de para com beta gama")
    assert partial.kept == ("beta", "gama")


def test_a_tie_is_settled_the_same_way_every_time():
    # Catalog order decides nothing, in the measured cases or a
    # true tie; a true tie keeps the word typed first.
    for query in ("livro dom casmurro", "cortiço machado",
                  "camilo machado"):
        here = partial_search(SHELF, query)
        there = partial_search(SHELF[::-1], query)
        assert (here.kept, here.dropped) == (there.kept, there.dropped)
    shelf = [record("Porto", work="a"), record("Porta", work="b")]
    assert partial_search(shelf, "porto porta").kept == ("porto",)
    assert partial_search(shelf[::-1], "porto porta").kept == ("porto",)
    assert partial_search(shelf, "porta porto").kept == ("porta",)


def test_filters_are_never_pointed_past():
    txt = SearchFilters(formats=("txt",))
    assert partial_search(SHELF, "livro dom casmurro",
                          filters=txt) is None
    partial = partial_search(SHELF, "sonetos portugueses", filters=txt)
    assert titles(partial) == ["Sonetos"]
    # Under a year filter the partial is chosen from that slice
    # alone, not chosen shelf-wide and then emptied.
    early = SearchFilters(year_to=1885)
    partial = partial_search(SHELF, "casmurro machado livro",
                             filters=early)
    assert partial.kept == ("machado",)
    assert "Dom Casmurro" not in titles(partial)
    held = SearchFilters(held_only=True)
    assert partial_search(
        SHELF, "livro dom casmurro", filters=held,
        held_work_ids=frozenset({SHELF[4].work_id})) is None
    partial = partial_search(
        SHELF, "livro dom casmurro", filters=held,
        held_work_ids=frozenset({SHELF[0].work_id}))
    assert titles(partial) == ["Dom Casmurro"]


def test_the_cost_is_capped_not_combinatorial(monkeypatch):
    # Two hundred terms -- the hidden clients' pathological probe,
    # now with a partial to tempt -- are refused at the token bound
    # before any record is read, and so is one word past it.
    assert search_module.MAX_PARTIAL_TOKENS == 12
    words = " ".join(f"termo{i}" for i in range(200))
    started = time.perf_counter()
    assert partial_search(SHELF, words) is None
    assert partial_search(SHELF, "dom casmurro " + words) is None
    assert time.perf_counter() - started < 5  # a refusal, not a walk
    assert partial_search(
        SHELF, " ".join(["casmurro"] + [f"x{i}" for i in range(12)])
    ) is None
    assert partial_search(
        SHELF, " ".join(["casmurro"] + [f"x{i}" for i in range(11)])
    ) is not None
    # Past the records bound the partial is chosen from the part
    # examined -- a book past it is simply not seen, never a longer
    # wait -- and the count shown is still the whole shelf's.
    monkeypatch.setattr(search_module, "MAX_PARTIAL_RECORDS", 2)
    assert partial_search(SHELF, "sonetos portugueses") is None
    partial = partial_search(SHELF, "machado xyzqq")
    assert len(partial.records) == 3  # examined 2, shelf has 3


def _reader():
    node = Node(name="partial")
    identity = Identity.generate()
    node.add_work(b"texto", identity, title="Dom Casmurro",
                  author="Machado de Assis", format="txt",
                  language="pt", license="Public domain")
    node.add_work(b"outro", identity, title="O Cortiço",
                  author="Aluísio Azevedo", format="txt",
                  language="pt", license="Public domain")
    return Reader(node)


def test_the_page_names_the_partial_and_keeps_its_other_doors():
    reader = _reader()
    page = reader.search("livro dom casmurro").decode()
    assert "O mais perto nesta prateleira" in page
    assert ("Nenhuma obra tem todas essas palavras. Sem a palavra "
            "“livro”: 1 obra — não é a busca que você pediu") in page
    assert "Dom Casmurro" in page  # the card itself, not only a link
    assert 'href="/search?q=dom+casmurro"' in page
    # The book is on this page, so the generic empty text sending
    # the reader to new books and the network is gone; the door
    # inside the held books stays.
    assert "não é de onde um livro que falta vem" not in page
    assert "Buscar dentro dos livros guardados aqui" in page
    # A search that found the book, and one nothing answers, get no
    # partial -- and the second keeps the honest empty text.
    assert "O mais perto" not in reader.search("dom casmurro").decode()
    page = reader.search("xyzqq zumbidofaroeste").decode()
    assert "O mais perto" not in page
    assert "não é de onde um livro que falta vem" in page
    # Function words alone never pour the shelf under an empty page.
    assert "O mais perto" not in reader.search("de xyzqq").decode()


def test_the_suggestion_and_the_partial_stand_together():
    # One letter off and a word too many at once: the correction is
    # still offered first, and the partial names what the words as
    # typed find. Neither eats the other.
    page = _reader().search("dom casmuro").decode()
    assert "Você quis dizer:" in page
    assert "Sem a palavra “casmuro”: 1 obra" in page
    assert page.index("Você quis dizer:") < page.index("O mais perto")


def test_the_partial_link_carries_the_same_filters():
    reader = _reader()
    page = reader.search(
        "livro dom casmurro",
        filters=SearchFilters(languages=("pt",))).decode()
    assert 'href="/search?q=dom+casmurro&amp;lang=pt"' in page
    page = reader.search(
        "livro dom casmurro",
        filters=SearchFilters(languages=("en",))).decode()
    assert "O mais perto" not in page


def test_a_shelf_wide_partial_shows_a_page_not_a_flood():
    node = Node(name="partial-many")
    identity = Identity.generate()
    for index in range(25):
        node.add_work(f"texto {index}".encode(), identity,
                      title=f"Casa Número {index:02d}", author="Ana",
                      format="txt", language="pt",
                      license="Public domain")
    page = Reader(node).search("casa xyzqq").decode()
    assert "Sem a palavra “xyzqq”: 25 obras" in page
    assert "Mostrando as primeiras 20 de 25 obras." in page
    assert 'href="/search?q=casa"' in page


def test_the_terminal_names_the_partial_too(tmp_path, capsys):
    data_dir = str(tmp_path / "shelf")
    source = tmp_path / "livro.txt"
    source.write_bytes(b"conteudo")
    assert cli_main(["--data", data_dir, "add", str(source),
                      "--title", "Dom Casmurro",
                      "--author", "Machado de Assis",
                      "--language", "pt"]) == 0
    capsys.readouterr()
    assert cli_main(["--data", data_dir, "search",
                     "livro dom casmurro"]) == 0
    out = capsys.readouterr().out
    assert "No matches in the local catalog." in out
    assert 'Without the word "livro": 1 record(s)' in out
    assert "not the search you asked for" in out
    assert "Dom Casmurro" in out
    assert cli_main(["--data", data_dir, "search", "de xyzqq"]) == 0
    assert "Without" not in capsys.readouterr().out
