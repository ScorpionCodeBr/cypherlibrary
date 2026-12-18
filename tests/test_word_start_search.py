"""Free-text catalog search matches word starts, never word insides.

Reproduced by the hidden clients on the published 0.17.0 shelf
(38 starter works): searching "Eça" returned all 38, because folded
``eca`` sits inside ``colecao``, the displayed starter tag on every
work; "arte" and "com" returned all 38 from inside the signed
``starter-commons`` code; "a" and "o" returned everything; and
"machado eca" narrowed nothing. Eça is the author most likely to be
searched by his short name, and he was exactly the one who failed,
with nothing said. The author filter shared the inside-a-word match
("ado" found Machado), so it is pinned here too. Full-text search
inside the books never had the defect — it counts whole folded
words only — and one test below proves that on the same words
instead of leaving it as a claim.
"""

from cypherlibrary import fulltext
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.search import SearchFilters, _tokens, search_records

STARTER_TAGS = ["classic", "public-domain", "starter-commons"]


def record(title, author="", tags=(), **kw):
    return CatalogRecord(work_id="cl1-" + "0" * 64, title=title,
                         author=author, tags=list(tags), **kw)


def titles(records, query, **kw):
    return [r.title for r in search_records(records, query,
                                            limit=1000, **kw)]


SHELF = [
    record("Os Maias", "Eça de Queirós", STARTER_TAGS,
           language="pt", format="epub", year=1888),
    record("A Correspondência de Fradique Mendes", "Eça de Queirós",
           STARTER_TAGS, language="pt", format="epub", year=1900),
    record("Dom Casmurro", "Machado de Assis", STARTER_TAGS,
           language="pt", format="epub", year=1899),
    record("Memórias Póstumas de Brás Cubas", "Machado de Assis",
           STARTER_TAGS, language="pt", format="epub", year=1881),
    record("A Brasileira de Prazins", "Camilo Castelo Branco",
           STARTER_TAGS, language="pt", format="epub", year=1882),
    record("A Capital Federal", "Coelho Neto", STARTER_TAGS,
           language="pt", format="epub", year=1893),
    record("O Cortiço", "Aluísio Azevedo", STARTER_TAGS,
           language="pt", format="epub", year=1890),
    record("Why Copies Keep a Library Alive",
           "CypherLibrary starter commons",
           ["preservation", "libraries", "starter-commons"],
           language="en", format="txt"),
]


def test_eca_finds_only_eca_not_colecao():
    expected = ["A Correspondência de Fradique Mendes", "Os Maias"]
    assert titles(SHELF, "Eça") == expected
    assert titles(SHELF, "eca") == expected
    assert titles(SHELF, "ECA") == expected


def test_word_insides_match_nothing():
    # arte/com lived inside starter-commons, ado inside Machado,
    # ass is a word start (Assis) and must keep working, adique
    # inside Fradique must not.
    assert titles(SHELF, "arte") == []
    assert titles(SHELF, "ado") == []
    assert titles(SHELF, "adique") == []
    assert titles(SHELF, "ortico") == []
    assert set(titles(SHELF, "ass")) == {
        "Dom Casmurro", "Memórias Póstumas de Brás Cubas"}


def test_hidden_tag_codes_answer_whole_words_only():
    # Nobody sees starter-commons on the shelf, so its prefixes
    # must not flood a search; its whole words, and the words the
    # reader does show, still find what they name.
    # Only the seed text, whose visible author really is
    # "CypherLibrary starter commons" -- never the classics that
    # merely carry the code.
    assert titles(SHELF, "com") == ["Why Copies Keep a Library Alive"]
    assert titles(SHELF, "star") == ["Why Copies Keep a Library Alive"]
    assert titles(SHELF, "doma") == []
    assert len(titles(SHELF, "commons")) == len(SHELF)
    assert len(titles(SHELF, "coleção")) == len(SHELF)
    assert len(titles(SHELF, "inicial")) == len(SHELF)
    assert len(titles(SHELF, "clássico")) == len(SHELF) - 1
    assert len(titles(SHELF, "classic")) == len(SHELF) - 1
    assert len(titles(SHELF, "domain")) == len(SHELF) - 1
    assert titles(SHELF, "preservation") == [
        "Why Copies Keep a Library Alive"]
    assert titles(SHELF, "preservação") == [
        "Why Copies Keep a Library Alive"]


def test_prefixes_and_accents_still_work():
    assert set(titles(SHELF, "mach")) == {
        "Dom Casmurro", "Memórias Póstumas de Brás Cubas"}
    assert titles(SHELF, "casm") == ["Dom Casmurro"]
    assert titles(SHELF, "queiros") == titles(SHELF, "Queirós")
    assert titles(SHELF, "correspondencia") == [
        "A Correspondência de Fradique Mendes"]
    assert titles(SHELF, "cortico") == ["O Cortiço"]
    # Two characters already narrow, so prefixes start there.
    assert "Dom Casmurro" in titles(SHELF, "do")


def test_every_token_must_match():
    assert titles(SHELF, "machado eca") == []
    assert titles(SHELF, "machado casm") == ["Dom Casmurro"]
    assert titles(SHELF, "eca maias") == ["Os Maias"]


def test_one_letter_is_a_whole_word_never_the_whole_shelf():
    assert titles(SHELF, "a") == [
        "A Brasileira de Prazins", "A Capital Federal",
        "A Correspondência de Fradique Mendes",
        "Why Copies Keep a Library Alive"]
    assert titles(SHELF, "o") == ["O Cortiço"]
    assert titles(SHELF, "d") == []
    # A lone initial is a real author word.
    initial = [record("Iracema", "J. de Alencar"),
               record("Helena", "Machado de Assis")]
    assert titles(initial, "j") == ["Iracema"]


def test_whole_word_outranks_the_longer_word_it_begins():
    # Brás whole before Brasileira, at the same title weight; and
    # Dom Casmurro first for "dom", ahead of every domínio público
    # tag, on field weight.
    assert titles(SHELF, "bras") == [
        "Memórias Póstumas de Brás Cubas", "A Brasileira de Prazins"]
    assert titles(SHELF, "dom")[0] == "Dom Casmurro"


def test_author_filter_matches_word_starts_too():
    def by_author(value):
        return titles(SHELF, "", filters=SearchFilters(author=value))
    assert by_author("ado") == []
    assert by_author("a") == []
    assert set(by_author("mach")) == {
        "Dom Casmurro", "Memórias Póstumas de Brás Cubas"}
    assert len(by_author("Eça")) == 2
    assert len(by_author("Assis, Machado")) == 2


def test_tag_filter_keeps_both_forms_whole():
    for value in ("starter-commons", "coleção inicial"):
        found = titles(SHELF, "",
                       filters=SearchFilters(tags=(value,)))
        assert len(found) == len(SHELF), value


def test_a_curators_own_tag_keeps_its_prefixes():
    records = [record("Notas", "Ana", ["biblioteconomia"]),
               record("Outras", "Bia", ["cartografia"])]
    assert titles(records, "bibliot") == ["Notas"]
    assert titles(records, "liote") == []


def test_identifiers_and_years_match_from_their_start():
    records = [record("Livro", "Ana", isbn="9788500001234",
                      doi="10.1000/xyz", year=1899, language="pt",
                      format="pdf")]
    assert titles(records, "97885") == ["Livro"]
    assert titles(records, "9788500001234") == ["Livro"]
    # The middle of a number is a word inside, like any other.
    assert titles(records, "850000") == []
    assert titles(records, "189") == ["Livro"]
    assert titles(records, "899") == []


def test_hyphenated_words_have_two_starts():
    records = [record("Bem-vindo a casa", "Ana")]
    assert titles(records, "bem") == ["Bem-vindo a casa"]
    assert titles(records, "vin") == ["Bem-vindo a casa"]
    assert titles(records, "indo") == []


def test_full_text_already_counted_whole_words_only():
    # The same trap words, inside a book: no defect to fix there.
    counts, _ = fulltext._scan_tokens(
        [("capítulo 1", "a coleção inicial de Machado")],
        {"eca", "ado", "colecao", "machado"})
    assert counts["eca"] == 0
    assert counts["ado"] == 0
    assert counts["colecao"] == 1
    assert counts["machado"] == 1


def test_the_real_classics_shelf():
    # The curated sources with exactly the tags and fields a seeded
    # starter record signs (no edition), so this is the shelf the
    # hidden clients searched, not a model of it. Relational, not
    # counted, so the next classic shelved cannot break it.
    from cypherlibrary.classics import CLASSIC_SOURCES
    records = [record(s.title, s.author, STARTER_TAGS,
                      language=s.language, format=s.format, year=s.year)
               for s in CLASSIC_SOURCES]
    eca = [r.title for r in records if r.author.startswith("Eça")]
    assert len(eca) >= 8
    assert sorted(titles(records, "Eça")) == sorted(eca)
    assert sorted(titles(records, "eca")) == sorted(eca)
    assert titles(records, "machado eca") == []
    for query in ("arte", "com", "ado"):
        # Whatever a future classic legitimately starts with the
        # query may answer; the starter tag and its code may not.
        honest = {r.title for r in records
                  if any(word.startswith(query)
                         for word in _tokens(r.title + " " + r.author))}
        assert set(titles(records, query)) <= honest, query
    assert "Dom Casmurro" in titles(records, "mach")
    assert titles(records, "casm") == ["Dom Casmurro"]
    assert len(titles(records, "a")) < len(records)
