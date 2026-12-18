"""A shelf-wide tag nobody typed must not flood a short search, and
ordinary typing must find what is there.

Reproduced by the hidden clients on the published 0.19.0 shelf (39
starter works): "dom" returned 35 works -- Dom Casmurro, then every
work carrying the displayed ``domínio público`` tag, which the card
does not even show -- and "dom" plus author "machado" returned 9,
not 1. ``cláss`` flooded the same way. In the other direction,
"cc0" found none of the four CC0 texts the shelf announces,
"davila" (the apostrophe typed away, as people do) found no
d'Ávila, "3" found no "O 3º Ato", and the tag filter was exact
where free text took prefixes, so "zzz" found a work one way and
nothing the other.

The rule pinned here: LIV's own shelf-wide tags answer whole words
only, in the words shown and in the signed code alike (the code
already did); a curator's own specific tag keeps its prefixes; the
tag filter matches a tag by exactly those rules, per tag; a
license answers only the codes and names a person would type
(CC0, CC BY, public domain), never its boilerplate -- indexing
"the author died in 1908" would make 1908 a search for Machado;
an apostrophe may be typed away; an ordinal answers its bare
number. A whole word typed on purpose still tells the truth:
"clássico", "epub", and "domínio público" return every work they
name, because that is what was asked.
"""

from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.search import SearchFilters, search_records

STARTER_TAGS = ["classic", "public-domain", "starter-commons"]
CLASSIC_LICENSE = (
    "Public domain: the author died in 1908, so a life-plus-70-years "
    "term has expired, and the source catalog states this copy is "
    "public domain in the USA. The operator checks the edition in "
    "hand before signing.")


def record(title, author="", tags=(), **kw):
    return CatalogRecord(work_id="cl1-" + "0" * 64, title=title,
                         author=author, tags=list(tags), **kw)


def titles(records, query, **kw):
    return [r.title for r in search_records(records, query,
                                            limit=1000, **kw)]


SHELF = [
    record("Dom Casmurro", "Machado de Assis", STARTER_TAGS,
           language="pt", format="epub", year=1899,
           license=CLASSIC_LICENSE),
    record("Helena", "Machado de Assis", STARTER_TAGS,
           language="pt", format="epub", year=1876,
           license=CLASSIC_LICENSE),
    record("Os Maias", "Eça de Queirós", STARTER_TAGS,
           language="pt", format="epub", year=1888,
           license=CLASSIC_LICENSE),
    record("Why Copies Keep a Library Alive", "Starter commons",
           ["preservation", "starter-commons"], language="en",
           format="txt",
           license="CC0 1.0 (public domain dedication, stated in "
                   "the work)"),
    record("São-João d'Ávila: crônicas de 1848", "Maria-Clara D'Ávila",
           ["história-local", "zzzsecreta"], language="pt",
           format="txt", year=2026),
    record("O 3º Ato", "Ana", [], language="pt", format="txt"),
    record("30 Contos", "Bia", [], language="pt", format="txt"),
]
CLASSICS = ["Dom Casmurro", "Helena", "Os Maias"]


def test_dom_finds_dom_casmurro_not_every_public_domain_tag():
    assert titles(SHELF, "dom") == ["Dom Casmurro"]
    assert titles(SHELF, "dom",
                  filters=SearchFilters(author="machado")) == \
        ["Dom Casmurro"]
    # No stub of a shelf-wide tag floods, however long, short of
    # the whole word.
    for stub in ("domi", "domín", "cláss", "classi", "coleç",
                 "inicia", "preserva"):
        assert titles(SHELF, stub) == [], stub


def test_a_whole_word_typed_on_purpose_still_tells_the_truth():
    assert sorted(titles(SHELF, "domínio público")) == \
        sorted(CLASSICS)
    assert sorted(titles(SHELF, "classico")) == sorted(CLASSICS)
    assert sorted(titles(SHELF, "epub")) == sorted(CLASSICS)
    assert len(titles(SHELF, "coleção inicial")) == 4
    # The signed code's whole words, as before.
    assert set(CLASSICS) <= set(titles(SHELF, "domain"))


def test_a_curators_specific_tag_keeps_its_prefixes():
    assert titles(SHELF, "zzz") == ["São-João d'Ávila: crônicas de 1848"]
    assert titles(SHELF, "histór") == \
        ["São-João d'Ávila: crônicas de 1848"]
    records = [record("Notas", "Ana", ["biblioteconomia"])]
    assert titles(records, "bibliot") == ["Notas"]


def test_the_tag_filter_and_free_text_speak_one_rule():
    def by_tag(value):
        return titles(SHELF, "", filters=SearchFilters(tags=(value,)))
    # A curator tag's prefix, a whole word of a hyphenated tag, and
    # the exact tag all find it -- the measured "zzz" split is gone.
    for value in ("zzz", "zzzsecreta", "história", "história-local"):
        assert by_tag(value) == \
            ["São-João d'Ávila: crônicas de 1848"], value
    # LIV's own tags: whole words only here too, so the filter
    # cannot flood where free text no longer does.
    assert by_tag("dom") == []
    assert by_tag("cláss") == []
    assert sorted(by_tag("domínio")) == sorted(CLASSICS)
    assert sorted(by_tag("domínio público")) == sorted(CLASSICS)
    assert sorted(by_tag("public-domain")) == sorted(CLASSICS)
    # Per tag, never across tags: no one tag says this, although
    # free text (every token somewhere) honestly finds the works.
    assert by_tag("domínio inicial") == []
    assert sorted(titles(SHELF, "domínio inicial")) == sorted(CLASSICS)


def test_cc0_finds_the_cc0_text_and_boilerplate_finds_nothing():
    assert titles(SHELF, "cc0") == ["Why Copies Keep a Library Alive"]
    assert titles(SHELF, "CC0") == ["Why Copies Keep a Library Alive"]
    # The license sentence is not an index: a death year is not a
    # publication year, and "died"/"expired"/"70" name no work.
    for word in ("1908", "died", "expired", "70", "operator",
                 "dedication"):
        assert titles(SHELF, word) == [], word


def test_license_names_a_person_types():
    records = [
        record("Ensaio", "Ana",
               license="CC BY-NC 4.0, as stated by the author"),
        record("Versos", "Bia",
               license="Domínio público no Brasil"),
        record("Código", "Cid", license="GNU GPL v3"),
        record("Fechado", "Dora", license="Todos os direitos "
                                          "reservados"),
    ]
    assert titles(records, "cc-by") == ["Ensaio"]
    assert titles(records, "cc by nc") == ["Ensaio"]
    assert titles(records, "domínio público") == ["Versos"]
    assert titles(records, "gpl") == ["Código"]
    assert titles(records, "reservados") == []
    # A license corrected on the record is searched as corrected,
    # never as its cached earlier self.
    records[3].license = "CC0 1.0"
    assert titles(records, "cc0") == ["Fechado"]


def test_the_apostrophe_may_be_typed_away():
    one = ["São-João d'Ávila: crônicas de 1848"]
    for query in ("davila", "d'ávila", "d’ávila", "ávila", "avila"):
        assert titles(SHELF, query) == one, query
    assert titles(SHELF, "",
                  filters=SearchFilters(author="davila")) == one
    # A curly apostrophe in the record glues the same way.
    curly = [record("L’Amour", "Ana")]
    assert titles(curly, "lamour") == ["L’Amour"]
    assert titles(curly, "amour") == ["L’Amour"]


def test_an_ordinal_answers_its_bare_number_without_flooding():
    assert titles(SHELF, "3") == ["O 3º Ato"]
    assert titles(SHELF, "3º") == ["O 3º Ato"]
    assert titles(SHELF, "3o") == ["O 3º Ato"]
    # One character is still a whole word: "3" never begins 30,
    # and a year is not an ordinal.
    assert "30 Contos" not in titles(SHELF, "3")
    records = [record("A 2ª Edição", "Ana"),
               record("Volume 12º", "Bia"),
               record("Notas", "Cid", year=1899)]
    assert titles(records, "2") == ["A 2ª Edição"]
    assert titles(records, "2ª") == ["A 2ª Edição"]
    assert titles(records, "12") == ["Volume 12º"]
    assert titles(records, "1") == []


def test_the_measured_victories_still_hold():
    assert titles(SHELF, "Eça") == ["Os Maias"]
    assert titles(SHELF, "eca") == ["Os Maias"]
    assert sorted(titles(SHELF, "mach")) == ["Dom Casmurro", "Helena"]
    assert titles(SHELF, "arte") == []
    assert titles(SHELF, "asmurro") == []
    assert titles(SHELF, "ão") == []
    assert titles(SHELF, "casmurro dom") == ["Dom Casmurro"]
    assert titles(SHELF, "assis machado") == \
        titles(SHELF, "machado assis")
    assert titles(SHELF, "sao joao") == \
        ["São-João d'Ávila: crônicas de 1848"]
    assert titles(SHELF, "184") == ["São-João d'Ávila: crônicas de 1848"]


def test_the_real_classics_shelf_by_the_same_queries():
    # The curated sources with the tags and license a seeded record
    # signs, relational so the next classic shelved cannot break it.
    from cypherlibrary.classics import CLASSIC_SOURCES
    records = [record(s.title, s.author, STARTER_TAGS,
                      language=s.language, format=s.format, year=s.year,
                      license=s.license)
               for s in CLASSIC_SOURCES]
    assert titles(records, "dom") == ["Dom Casmurro"]
    assert titles(records, "dom",
                  filters=SearchFilters(author="machado")) == \
        ["Dom Casmurro"]
    assert titles(records, "cláss") == []
    assert len(titles(records, "clássico")) == len(records)
    assert len(titles(records, "domínio público")) == len(records)
    eca = sorted(r.title for r in records if r.author.startswith("Eça"))
    assert sorted(titles(records, "Eça")) == eca
    assert titles(records, "arte") == []
