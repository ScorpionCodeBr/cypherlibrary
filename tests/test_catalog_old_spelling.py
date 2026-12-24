"""Catalog old-spelling folding (grafia fatia 1).

Design: hidden_files/design-2212-grafia-plurais.md sections
2.1/2.2/2.5. Old Portuguese spelling is the same word, folded on
both sides of the catalog exactly as full-text search folds it,
additively -- every match that existed still exists. Oracles are
equalities between two queries, never invented counts.
"""
from cypherlibrary import Identity, Node, SearchFilters


def library():
    node = Node("shelf")
    ana = Identity.generate()
    node.add_work(b"marilia", ana, title="Marilia de Dirceo",
                  author="Tomás Antônio Gonzaga", year=1792,
                  language="pt", format="txt", tags=["poesia"])
    node.add_work(b"atheneu", ana, title="O Atheneu",
                  author="Raul Pompeia", year=1888,
                  language="pt", format="txt", tags=["romance"])
    node.add_work(b"cortico", ana, title="O Cortiço",
                  author="Aluísio Azevedo", year=1890,
                  language="pt", format="txt", tags=["romance"])
    node.add_work(b"teoria", ana, title="Teoria do Medalhão",
                  author="Machado de Assis", year=1882,
                  language="pt", format="txt", tags=["conto"])
    node.add_work(b"queiros", ana, title="Os Maias",
                  author="Eça de Queirós", year=1888,
                  language="pt", format="txt", tags=["romance"])
    node.add_work(b"peca", ana, title="O Noviço",
                  author="Martins Pena", year=1845,
                  language="pt", format="txt", tags=["theatro"])
    return node


def titles(records):
    return [r.title for r in records]


def test_modern_spelling_finds_the_old_printed_title():
    node = library()
    # The measured worst case: the starter record prints
    # "Marilia de Dirceo" and the modern query found nothing.
    assert titles(node.search("Marília de Dirceu")) == [
        "Marilia de Dirceo"]
    assert titles(node.search("Ateneu")) == ["O Atheneu"]


def test_old_spelling_typed_finds_the_modern_record():
    node = library()
    assert titles(node.search("theoria")) == ["Teoria do Medalhão"]
    assert titles(node.search("cortisso")) == []


def test_author_and_tag_filters_fold_too():
    node = library()
    assert titles(node.search("", filters=SearchFilters(
        author="queiroz"))) == ["Os Maias"]
    assert titles(node.search("", filters=SearchFilters(
        tags=("teatro",)))) == ["O Noviço"]
    assert titles(node.search("novico", filters=SearchFilters(
        tags=("theatro",)))) == ["O Noviço"]


def test_old_prefixes_typed_on_purpose_still_work():
    node = library()
    # Additive, never substitution: the raw form stays indexed.
    assert titles(node.search("athen")) == ["O Atheneu"]
    assert titles(node.search("dirceo")) == ["Marilia de Dirceo"]


def test_declared_misses_stay_misses():
    node = library()
    # z between vowels is not folded by rule, and this name is
    # not a whole-word table entry (design section 1.1).
    assert node.search("aluizio") == []
    # Short old prefixes against a modern record: the th rule
    # needs six letters in the whole word.
    assert node.search("theo") == []


def test_codes_and_numbers_are_never_expanded():
    node = Node("codes")
    ana = Identity.generate()
    node.add_work(b"coded", ana, title="Catalogue", author="Ana",
                  language="en", format="txt", isbn="9788535914849",
                  license="CC0 1.0")
    assert titles(node.search("9788535914849")) == ["Catalogue"]
    assert titles(node.search("cc0")) == ["Catalogue"]
