"""The record remembers where you stopped; the tag filter can see.

Reproduced by the hidden clients on the published shelf: the work
record offered only "Ler aqui" from the beginning even with a saved
chapter, marking "terminado" with 12% typed silently became 100%,
the tag filter was a free-text box with no suggestions (a person had
to guess the tags that exist), and ``tag=cc0`` returned nothing
although the CC0 texts state CC0 -- in their license, not in a tag.

Pinned here: the record leads with Continue reading (exact saved
anchor, percent, chapter named) beside reading from the start, and
shows no ghost button without progress; the progress form says out
loud, before the click, that finished always saves 100%; the tag
field suggests the tags really on this shelf (escaped, bounded),
and a license code typed as a tag (``cc0``) matches the signed license field -- a filter
synonym, never a rewritten record, and never a bare word of the
license sentence. No genre field exists in a signed record, so
"poesia" is not invented here.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.reader import Reader
from cypherlibrary.search import SearchFilters, search_records


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def make_reader(**metadata):
    node = Node(name="record-continue")
    record = node.add_work(
        ("Capitulo um. " * 40).encode(), Identity.generate(),
        title="Livro em Andamento", author="Ana Autora",
        format="txt", license="Public domain", **metadata)
    return Reader(node), record


def page(reader, record):
    return reader.work_page(record.work_id).decode("utf-8")


# --- 1. The record remembers where you stopped -------------------

def test_no_progress_no_ghost_continue():
    reader, record = make_reader()
    html = page(reader, record)
    assert "Ler aqui" in html
    assert "to=continuar" not in html
    assert "Continuar lendo" not in html


def test_saved_chapter_continues_at_the_exact_place():
    reader, record = make_reader()
    reader.reading.set(record.work_id, "reading", 4,
                       place="titulo-3",
                       place_label="CANÇÃO DO EXILIO")
    html = page(reader, record)
    assert (f'/read/{record.work_id}?to=continuar#continuar' in html)
    assert "Continuar lendo" in html
    assert "4% lido" in html
    assert "Você parou em: CANÇÃO DO EXILIO" in html
    # Reading from the beginning stays one click away, named so.
    assert f'href="/read/{record.work_id}"' in html
    assert "Ler aqui, do começo" in html


def test_typed_percent_alone_still_continues():
    reader, record = make_reader()
    reader.reading.set(record.work_id, "reading", 42)
    html = page(reader, record)
    assert "to=continuar#continuar" in html
    assert "42% lido" in html


@pytest.mark.parametrize("status,percent", [("want", 0),
                                            ("finished", 100),
                                            ("reading", 0)])
def test_no_place_to_continue_from(status, percent):
    reader, record = make_reader()
    reader.reading.set(record.work_id, status, percent)
    html = page(reader, record)
    assert "to=continuar" not in html
    assert "Ler aqui" in html


def test_saved_label_is_escaped_on_the_record():
    reader, record = make_reader()
    reader.reading.set(record.work_id, "reading", 9,
                       place="titulo-1",
                       place_label='<script>alert(1)</script>')
    html = page(reader, record)
    assert "<script>alert(1)" not in html
    assert "&lt;script&gt;" in html


# --- 2. Finished is never a silent 100% ---------------------------

def test_form_says_finished_always_saves_100_before_the_click():
    reader, record = make_reader()
    html = page(reader, record)
    assert "Terminado guarda sempre 100%" in html
    assert "mesmo que você digite outra porcentagem" in html


def test_finished_with_12_typed_is_100_and_the_page_says_so():
    reader, record = make_reader()
    saved = reader.save_progress(record.work_id, "finished", "12", "")
    assert (saved.status, saved.percent) == ("finished", 100)
    html = page(reader, record)
    assert "100%" in html
    assert "Terminado guarda sempre 100%" in html


# --- 3. The tag filter sees ---------------------------------------

def catalog(title, tags=(), license=""):
    return CatalogRecord(work_id="cl1-" + "0" * 64, title=title,
                         tags=list(tags), license=license)


SHELF = [
    catalog("Dom Casmurro",
            ["classic", "public-domain", "starter-commons"],
            "Public domain: the author died in 1908."),
    catalog("Texto Livre", ["preservation"],
            "CC0 1.0 (public domain dedication)"),
    catalog("Livro Fechado", ["história-local"],
            "All rights reserved by the publisher."),
    catalog("Sem Etiqueta Velho", [],
            "Domínio público: o autor morreu há muito tempo."),
]


def tagged(value):
    return [r.title for r in search_records(
        SHELF, "", limit=100,
        filters=SearchFilters(tags=(value,)))]


@pytest.mark.parametrize("value", ["cc0", "CC0"])
def test_tag_cc0_finds_the_cc0_license(value):
    assert tagged(value) == ["Texto Livre"]


@pytest.mark.parametrize("value", ["dominio-publico",
                                   "domínio público",
                                   "public-domain"])
def test_public_domain_tag_already_works_in_both_languages(value):
    # LIV's own tag, either language or spelling -- and the CC0
    # dedication is NOT silently pulled into the classics' filter
    # through its license; cc0 is its own honest question above.
    assert tagged(value) == ["Dom Casmurro"]


@pytest.mark.parametrize("value", ["dedication", "cc", "died", "1908",
                                   "publisher", "poesia"])
def test_no_bare_license_word_and_no_invented_genre(value):
    assert tagged(value) == []


def test_real_tags_still_filter_as_before():
    assert tagged("história-local") == ["Livro Fechado"]
    assert tagged("clássico") == ["Dom Casmurro"]


def datalist(html):
    match = re.search(r'<datalist id="liv-tags">(.*?)</datalist>',
                      html, re.S)
    assert match, "no tag datalist on the page"
    return match.group(1)


def reader_with(records):
    node = Node(name="tag-sight")
    for number, record in enumerate(records):
        record.work_id = "cl1-" + f"{number:064x}"
        node.records[f"rec-{number}"] = record
    return Reader(node)


def test_tag_field_suggests_the_tags_that_exist():
    reader = reader_with(list(SHELF))
    html = reader.search("").decode("utf-8")
    assert 'list="liv-tags"' in html
    options = datalist(html)
    # Shown in the words the reader sees, plus the license code the
    # filter now answers -- never a tag nobody here carries.
    assert 'value="domínio público"' in options
    assert 'value="clássico"' in options
    assert 'value="história-local"' in options
    assert 'value="cc0"' in options
    assert "poesia" not in options
    # The screen says cc0 works through the license, not a tag.
    assert "cc0" in html and "licença" in html


def test_hostile_and_oversized_tags_never_reach_the_datalist_raw():
    reader = reader_with([
        catalog("Hostil", ['"><script>alert(1)</script>',
                           "x" * 120, "com,virgula", "boa"]),
    ])
    options = datalist(reader.search("").decode("utf-8"))
    assert "<script>" not in options
    assert "&lt;script&gt;" in options
    assert "x" * 120 not in options
    assert "com,virgula" not in options
    assert 'value="boa"' in options


def test_suggestions_are_bounded_and_the_common_tag_survives():
    records = [catalog(f"Obra {n}", [f"etiqueta-{n:03d}", "comum"])
               for n in range(90)]
    options = datalist(reader_with(records).search("").decode())
    assert options.count("<option") <= 60
    assert 'value="comum"' in options


def test_empty_shelf_suggests_nothing_invented():
    html = Reader(Node(name="vazia")).search("").decode("utf-8")
    assert 'value="cc0"' not in html
