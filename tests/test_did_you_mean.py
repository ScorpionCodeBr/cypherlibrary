"""One letter off is not an empty library.

Measured by the hidden clients on the exact published 0.22.0:
``casmuro`` found nothing and suggested nothing, one letter from
Dom Casmurro on the shelf, and a filter year typed ``circa 44
a.C.`` was refused without the ``44 a.C.`` example the add form
already gives. The suggestion here is only ever this shelf's own
real words -- titles, authors, tags as shown -- verified to find
something under the same filters before it is offered, absent
when nothing sits close, and hard-bounded so a large or hostile
catalog cannot make an empty search wait. The search itself still
matches exact word starts; nothing is corrected behind a reader.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import search as search_module
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.reader import Reader, _filters_from_params
from cypherlibrary.search import (SearchFilters, search_records,
                                  suggest_query)


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def record(title, author="", tags=(), work="0", **kw):
    return CatalogRecord(work_id="cl1-" + work * 64, title=title,
                         author=author, tags=list(tags), **kw)


SHELF = [
    record("Dom Casmurro", "Machado de Assis",
           ["classic", "public-domain"], work="1",
           language="pt", format="epub", year=1899),
    record("Memórias Póstumas de Brás Cubas", "Machado de Assis",
           ["classic"], work="2", language="pt", format="epub",
           year=1881),
    record("Os Maias", "Eça de Queirós", ["classic"], work="3",
           language="pt", format="epub", year=1888),
    record("Caderno da Vila", "Ana Autora", ["história-local"],
           work="4", language="pt", format="txt", year=2001),
]


def test_the_measured_typo_meets_the_real_book():
    assert search_records(SHELF, "casmuro") == []
    assert suggest_query(SHELF, "casmuro") == "Casmurro"
    # The words that were spelled right stay as typed, and a
    # swapped pair, a dropped letter in an author, an old spelling
    # of a name, and a shown tag each meet the shelf's own word,
    # in the spelling the record carries.
    assert suggest_query(SHELF, "dom casmuro") == "dom Casmurro"
    assert suggest_query(SHELF, "casmuror") == "Casmurro"
    assert suggest_query(SHELF, "machdo") == "Machado"
    # "queiroz" needed no suggestion since the catalog folded
    # old spelling (grafia fatia 1): the search itself finds
    # Queirós now, so the token is answered, never corrected.
    assert search_records(SHELF, "queiroz")
    assert suggest_query(SHELF, "queiroz") is None
    assert suggest_query(SHELF, "clasico") == "clássico"
    assert suggest_query(SHELF, "histora") == "história"


def test_nothing_close_means_no_invention():
    # A distant word, words that all exist but never meet, a word
    # already answered, and corrections that still meet in no
    # record each offer nothing rather than a guess or a second
    # empty shelf.
    assert suggest_query(SHELF, "xyzqq") is None
    assert suggest_query(SHELF, "sertoesausentes") is None
    assert suggest_query(SHELF, "casmurro maias") is None
    assert suggest_query(SHELF, "casmurro") is None
    assert suggest_query(SHELF, "casmuro maias") is None
    assert suggest_query(SHELF, "") is None
    assert suggest_query([], "casmuro") is None
    # Too short to correct honestly, and too many words to try.
    assert suggest_query(SHELF, "zz") is None
    assert suggest_query(SHELF, " ".join(["casmuro"] * 9)) is None


def test_filters_are_never_pointed_past():
    txt = SearchFilters(formats=("txt",))
    assert suggest_query(SHELF, "casmuro", filters=txt) is None
    # "cadernno" is old spelling (doubled consonant), folded by
    # the search itself since grafia fatia 1; a plain typo of the
    # same word still earns its suggestion inside the filter.
    assert suggest_query(SHELF, "caderbo", filters=txt) == "Caderno"
    held = SearchFilters(held_only=True)
    assert suggest_query(
        SHELF, "casmuro", filters=held,
        held_work_ids=frozenset({SHELF[0].work_id})) == "Casmurro"
    assert suggest_query(
        SHELF, "casmuro", filters=held,
        held_work_ids=frozenset({SHELF[2].work_id})) is None


def test_the_cost_is_capped_not_catalog_sized(monkeypatch):
    # The bounds are the mechanism, whatever their shipped size: a
    # book past the records examined, and words past the candidate
    # bound, are simply not seen -- never a longer wait.
    monkeypatch.setattr(search_module, "MAX_SUGGEST_RECORDS", 2)
    assert suggest_query(SHELF, "casmuro") == "Casmurro"
    assert suggest_query(SHELF, "queirpz") is None
    monkeypatch.setattr(search_module, "MAX_SUGGEST_RECORDS", 10_000)
    monkeypatch.setattr(search_module, "MAX_SUGGEST_WORDS", 3)
    assert suggest_query(SHELF, "queiroz") is None
    assert search_module.MAX_SUGGEST_RECORDS == 10_000
    monkeypatch.undo()
    assert (search_module.MAX_SUGGEST_WORDS,
            search_module.MAX_SUGGEST_TOKENS) == (20_000, 8)


def test_a_tie_is_settled_the_same_way_every_time():
    shelf = [record("Porto", work="5"), record("Porta", work="6"),
             record("Porta Nova", work="7")]
    # Same distance, same shared start: the word more records
    # carry wins, in either catalog order.
    assert suggest_query(shelf, "porti") == "Porta"
    assert suggest_query(shelf[::-1], "porti") == "Porta"


def _reader():
    node = Node(name="did-you-mean")
    identity = Identity.generate()
    node.add_work(b"texto", identity, title="Dom Casmurro",
                  author="Machado de Assis", format="txt",
                  language="pt", license="Public domain")
    node.add_work(b"outro", identity,
                  title='<script>alert(1)</script> Zumbido',
                  author="Ana", format="txt", language="pt",
                  license="Public domain")
    return Reader(node)


def test_the_page_offers_the_book_and_the_link_finds_it():
    reader = _reader()
    page = reader.search("casmuro").decode()
    assert "Você quis dizer:" in page
    assert '<a href="/search?q=Casmurro">Casmurro</a>?' in page
    # The empty search keeps its other doors, and a search that
    # found the book corrects nothing.
    assert "Buscar dentro dos livros guardados aqui" in page
    found = reader.search("Casmurro").decode()
    assert "Dom Casmurro" in found and "Você quis dizer" not in found
    assert "Você quis dizer" not in reader.search("xyzqq").decode()


def test_a_hostile_title_reaches_the_page_only_as_a_word():
    page = _reader().search("zumbdo").decode()
    assert '<a href="/search?q=Zumbido">Zumbido</a>?' in page
    assert "<script>alert(1)</script>" not in page


def test_the_suggestion_link_carries_the_same_filters():
    reader = _reader()
    page = reader.search(
        "casmuro", filters=SearchFilters(languages=("pt",))).decode()
    assert 'href="/search?q=Casmurro&amp;lang=pt"' in page
    # Filtered past the book, no suggestion points back to it.
    page = reader.search(
        "casmuro", filters=SearchFilters(languages=("en",))).decode()
    assert "Você quis dizer" not in page


def test_a_filter_year_is_refused_with_the_shape_that_works():
    for name, words in (
            ("year_from", "o ano inicial precisa ser um ano, "
                          "como 1881 ou 44 a.C."),
            ("year_to", "o ano final precisa ser um ano, "
                        "como 1881 ou 44 a.C.")):
        with pytest.raises(ValueError) as refused:
            _filters_from_params({name: ["circa 44 a.C."]})
        assert words in str(refused.value)
    # Out of range speaks the same Portuguese, never the filter's
    # programmer English.
    with pytest.raises(ValueError) as refused:
        _filters_from_params({"year_from": ["99999"]})
    assert "44 a.C." in str(refused.value)
    assert "year_from" not in str(refused.value)
    # The example itself parses, in both fields.
    filters = _filters_from_params({"year_from": ["100 a.C."],
                                    "year_to": ["44 a.C."]})
    assert (filters.year_from, filters.year_to) == (-100, -44)
