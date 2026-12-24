"""Catalog plurals and search synonyms (grafia fatia 2).

Design: hidden_files/design-2212-grafia-plurais.md sections
2.3/2.4/2.5/3. A plural answers through its conservative
singular and three measured synonyms through theirs; a derived
form matches whole words only, never earns the whole-word
ranking bonus, and is named to the reader ("also searched
for") because it is a different word, not another spelling.
Oracles are equalities between two queries, never invented
counts.
"""
from cypherlibrary import Identity, Node, SearchFilters
from cypherlibrary.i18n import translate
from cypherlibrary.reader import Reader
from cypherlibrary.search import _derived_form, query_expansions


def library():
    node = Node("shelf")
    ana = Identity.generate()
    node.add_work(b"marilia", ana, title="Marilia de Dirceo",
                  author="Tomás Antônio Gonzaga", year=1792,
                  language="pt", format="txt", tags=["poesia"])
    node.add_work(b"cantos", ana, title="Cantos",
                  author="Gonçalves Dias", year=1846,
                  language="pt", format="txt",
                  tags=["poesia", "indigena"])
    node.add_work(b"iracema", ana, title="Iracema",
                  author="José de Alencar", year=1865,
                  language="pt", format="txt",
                  tags=["romance", "indigena"])
    node.add_work(b"novico", ana, title="O Noviço",
                  author="Martins Pena", year=1845,
                  language="pt", format="txt", tags=["teatro"])
    node.add_work(b"papeis", ana, title="Papéis Avulsos",
                  author="Machado de Assis", year=1882,
                  language="pt", format="txt", tags=["conto"])
    node.add_work(b"morgadinha", ana,
                  title="A Morgadinha dos Canaviais",
                  author="Júlio Dinis", year=1868,
                  language="pt", format="txt", tags=["romance"])
    node.add_work(b"inocencia", ana, title="Inocência",
                  author="Visconde de Taunay", year=1872,
                  language="pt", format="txt",
                  tags=["romance", "sertao"])
    node.add_work(b"contorno", ana, title="Contorno",
                  author="Ana", year=2000, language="pt",
                  format="txt", tags=["ensaio"])
    node.add_work(b"casaco", ana, title="Casaco",
                  author="Ana", year=2000, language="pt",
                  format="txt", tags=["ensaio"])
    node.add_work(b"sonetos", ana, title="Os Sonetos Completos",
                  author="Antero de Quental", year=1886,
                  language="pt", format="txt", tags=["poesia"])
    return node


def titles(records):
    return [r.title for r in records]


def title_set(records):
    return {r.title for r in records}


def test_plural_and_synonym_oracles():
    node = library()
    # Design section 7B, as equalities between queries.
    assert title_set(node.search("poemas")) == \
        title_set(node.search("poema")) == \
        title_set(node.search("poesia"))
    assert title_set(node.search("peça")) == \
        title_set(node.search("peças")) == \
        title_set(node.search("teatro")) == {"O Noviço"}
    assert title_set(node.search("índio")) == \
        title_set(node.search("índios")) == \
        title_set(node.search("indígena")) == {"Cantos", "Iracema"}
    # contos == conto on a shelf with no word the singular is a
    # prefix of; here "conto" also reaches "Contorno" by the
    # word-start matching that always existed, and the derived
    # form must not (whole words only -- see the negative test).
    assert title_set(node.search("contos")) == {"Papéis Avulsos"}
    assert title_set(node.search("conto")) == {
        "Papéis Avulsos", "Contorno"}
    assert title_set(node.search("poesias")) == \
        title_set(node.search("poesia"))
    assert titles(node.search("morgadinhas")) == [
        "A Morgadinha dos Canaviais"]
    assert titles(node.search("sonetos")) == ["Os Sonetos Completos"]


def test_sertoes_shows_the_sertao_tag_named_and_second():
    node = library()
    # The one declared collision: sertões derives sertão, so the
    # work tagged sertão shows -- alone here, and second when the
    # exact title exists, because a derived form earns no bonus.
    assert titles(node.search("sertões")) == ["Inocência"]
    ana = Identity.generate()
    node.add_work(b"sertoes", ana, title="Os Sertões",
                  author="Euclides da Cunha", year=1902,
                  language="pt", format="txt", tags=["historia"])
    assert titles(node.search("sertões")) == [
        "Os Sertões", "Inocência"]


def test_derived_forms_match_whole_words_only():
    node = library()
    # contos -> conto must not reach "Contorno"; casas -> casa
    # must not reach "Casaco".
    assert "Contorno" not in titles(node.search("contos"))
    assert node.search("casas") == []
    assert "Casaco" not in titles(node.search("casas"))


def test_declared_non_derivations():
    # The guards of the table itself: these words derive nothing.
    for word in ("pais", "mais", "deus", "tres", "frances",
                 "ingles", "meses", "cores", "luzes", "bens",
                 "dois", "reis"):
        assert _derived_form(word) is None, word
    # A dead derived form is harmless: it matches no whole word.
    node = library()
    assert node.search("franceses") == []
    assert node.search("ingleses") == []


def test_filters_get_the_same_forms_except_the_author():
    node = library()
    assert title_set(node.search(
        "", filters=SearchFilters(tags=("poemas",)))) == \
        title_set(node.search("poesia"))
    assert titles(node.search(
        "", filters=SearchFilters(tags=("peça",)))) == ["O Noviço"]
    assert title_set(node.search(
        "", filters=SearchFilters(tags=("contos",)))) == \
        title_set(node.search(
            "", filters=SearchFilters(tags=("conto",))))
    # A name is not pluralised: machados still finds nothing.
    assert node.search(
        "", filters=SearchFilters(author="machados")) == []
    assert titles(node.search(
        "", filters=SearchFilters(author="machado"))) == [
        "Papéis Avulsos"]


def test_expansions_are_named_and_spelling_stays_silent():
    assert query_expansions("poemas") == (("poemas", "poesia"),)
    assert query_expansions("contos") == (("contos", "conto"),)
    assert query_expansions("peças e índios") == (
        ("pecas", "teatro"), ("indios", "indigena"))
    # Same word, another spelling or accent: nothing to name.
    assert query_expansions("poesia") == ()
    assert query_expansions("Dirceu") == ()
    assert query_expansions("theatro") == ()
    assert query_expansions("") == ()


def test_exact_match_is_never_dethroned_by_a_derived_one():
    node = Node("ranking")
    ana = Identity.generate()
    node.add_work(b"cantos", ana, title="Cantos", author="Ana",
                  year=2000, language="pt", format="txt",
                  tags=["poesia"])
    node.add_work(b"poemas", ana, title="Poemas Escolhidos",
                  author="Ana", year=2000, language="pt",
                  format="txt", tags=["ensaio"])
    # The work actually titled with the word typed comes first;
    # the derived poesia match follows.
    assert titles(node.search("poemas")) == [
        "Poemas Escolhidos", "Cantos"]


def test_reader_names_the_expansion_in_both_languages():
    node = library()
    page = Reader(node).search("poemas").decode()
    assert "poemas → poesia" in page
    assert translate("pt-BR", "Also searched for: {0}.") == \
        "Também procurei: {0}."
    plain = Reader(node).search("poesia").decode()
    assert "Também procurei" not in plain
    assert "Also searched for" not in plain
