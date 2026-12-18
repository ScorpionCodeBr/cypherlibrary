"""Continue lands on a span-anchored chapter, not back at the top.

Pre-existing defect proved while building "Marcar aqui": an ordinary
chapter's anchor is ``<span id="titulo-N"></span>`` before the
printed title, but the reading page only put ``id="continuar"``
before a heading or paragraph carrying the anchor. Marking such a
chapter therefore returned the reader to the top, part 1.
"""

import pytest

from cypherlibrary import reader as reader_module

from test_epub_links import chapter, make_book
from test_mark_here_and_chapter_55_1112 import shelf


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _ordinary(filler=""):
    return make_book([
        (f"c{n}", f"{n}.xhtml", chapter(
            name, f"<h1>{name}</h1><p>Texto {n}.</p>{filler}"))
        for n, name in enumerate(
            ("Primeiro", "Segundo", "Terceiro", "Quarto"), 1)])


def test_continue_span_before_a_span_anchored_chapter():
    reader, record = shelf(_ordinary(), "Livro Comum")
    page = reader.read_page(record.work_id).decode()
    assert '<span id="titulo-2"></span>' in page
    entry = reader.mark_chapter(record.work_id, "titulo-2")
    assert entry.place == "titulo-2"
    landed = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert ('<span id="continuar"></span><span id="titulo-2"></span>'
            in landed)


def test_continue_span_anchor_chooses_the_later_part(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 700)
    filler = "".join(f"<p>Paragrafo {n} " + "palavra " * 12 + ".</p>"
                     for n in range(12))
    reader, record = shelf(_ordinary(filler), "Livro Comum Longo")
    later = reader.read_part_for_anchor(record.work_id, "titulo-4")
    assert later and later > 1
    reader.mark_chapter(record.work_id, "titulo-4")
    landed = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert ('<span id="continuar"></span><span id="titulo-4"></span>'
            in landed)
    assert "Quarto" in landed
