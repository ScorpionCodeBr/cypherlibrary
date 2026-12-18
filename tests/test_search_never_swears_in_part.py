"""Search never swears about what it did not show.

Reproduced by hidden clients on the exact published 0.27.0: in a
book whose reading page admits, in so many words, that a chapter
was skipped, searching a word that IS in the skipped chapter
answered "does not appear in this book's own text", a word in the
readable chapter got "1 occurrence in this book. All of them",
and the shelf-wide search counted cut books among the works
searched, unqualified. The same class as counting LIV's own chrome
-- a wrong number with an honesty seal beside it -- now by the cut
instead of the chrome: whoever checks whether an author wrote a
word, or counts occurrences for a paper, got a verdict about a
book LIV knows it did not read whole.

Now every search claim is qualified when the book is shown in part
(a skipped chapter, a cut, a page that could not be read whole,
damage, a file that does not read here at all, or the search's own
character budget): the zero and the count speak only of the text
LIV can show and name what stayed out, the list is never "all of
them" unqualified, and the shelf search counts whole and in-part
works apart and names the in-part ones. A whole book keeps its
full claim, count and all.
"""

import re

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader

from test_book_end import epub, shelf
from test_long_book_parts_0411 import _pdf
from test_search_in_this_book import ROMANCE


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def partial_epub():
    """The hidden clients' oracle: ``agulha`` in the readable
    chapter, ``SEGREDOFINAL`` really present in a chapter past
    the element cap, which the reading skips with a note."""
    return epub([
        ("Um", "<p>A agulha estava no palheiro da casa.</p>"),
        ("Dois", "<p>SEGREDOFINAL</p>" + "<p>x</p>" * 20_050),
    ])


def strip(page):
    found = re.search(r'<p class="reading-strip">(.*?)</p>',
                      page, re.S)
    assert found, page[:2000]
    return found.group(1)


def test_a_zero_in_a_skipped_chapter_book_speaks_only_of_the_shown():
    _, reader, record = shelf(partial_epub(), fmt="epub",
                              title="Livro Parcial")
    page = reader.read_page(record.work_id,
                            find="SEGREDOFINAL").decode()
    said = strip(page)
    # The word is in the book; LIV never read that chapter.
    assert "não aparece no texto deste livro" not in said
    assert "“SEGREDOFINAL” não aparece no que o LIV consegue " \
           "mostrar deste livro." in said
    assert "1 capítulo pulado" in said
    assert "ficou fora da busca" in said
    assert "cópia verificada" in said


def test_a_count_in_a_skipped_chapter_book_is_of_the_shown_text():
    _, reader, record = shelf(partial_epub(), fmt="epub",
                              title="Livro Parcial")
    page = reader.read_page(record.work_id, find="agulha").decode()
    said = strip(page)
    assert "1 ocorrência neste livro." not in said
    assert "1 ocorrência no texto que o LIV consegue mostrar " \
           "deste livro." in said
    assert "1 capítulo pulado" in said
    # The list is never "all of them" without the qualification.
    assert "Todas, na ordem do livro" not in page
    assert "Todas as do texto mostrado, na ordem do livro" in page
    assert "agulha estava no palheiro" in page  # the passage itself


def test_loose_words_in_part_are_qualified_too():
    _, reader, record = shelf(partial_epub(), fmt="epub",
                              title="Livro Parcial")
    zero = strip(reader.read_page(
        record.work_id, find="segredofinal palheiro").decode())
    assert "nunca aparecem perto umas das outras neste livro" \
        not in zero
    assert "no que o LIV consegue mostrar deste livro" in zero
    found = strip(reader.read_page(
        record.work_id, find="agulha palheiro").decode())
    assert "lugares neste livro" not in found
    assert "lugar no texto que o LIV consegue mostrar" in found \
        or "lugares no texto que o LIV consegue mostrar" in found
    assert "1 capítulo pulado" in found


def test_a_cut_showing_qualifies_zero_and_count(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_SHOWING_CHARS", 400)
    _, reader, record = shelf(epub([
        ("Um", "<p>agulha " + "história longa " * 200 + "</p>"),
        ("Dois", "<p>SEGREDOFINAL no fecho</p>")]),
        fmt="epub", title="Livro Cortado")
    zero = strip(reader.read_page(
        record.work_id, find="SEGREDOFINAL").decode())
    assert "não aparece no texto deste livro" not in zero
    assert "no que o LIV consegue mostrar" in zero
    assert "cortada" in zero
    found = strip(reader.read_page(
        record.work_id, find="agulha").decode())
    assert "no texto que o LIV consegue mostrar" in found
    assert "ocorrência neste livro." not in found


def test_a_pdf_page_that_could_not_be_read_qualifies_the_search():
    data = _pdf(["Pagina com agulha aqui", "SEGREDOFINAL"])
    data = data.replace(b"/Contents 13 0 R", b"/Contents 99 0 R")
    _, reader, record = shelf(data, fmt="pdf", title="PDF Parcial")
    zero = strip(reader.read_page(
        record.work_id, find="SEGREDOFINAL").decode())
    assert "não aparece no texto deste livro" not in zero
    assert "no que o LIV consegue mostrar" in zero
    assert "página" in zero
    found = strip(reader.read_page(
        record.work_id, find="agulha").decode())
    assert "no texto que o LIV consegue mostrar" in found


def test_damaged_and_unreadable_books_never_swear_a_zero():
    good = ("Texto bom, coração. A agulha não esquece a lição.\n"
            * 50)
    damaged = good.encode() + b"\xff\xfe\x80\x81" * 5 \
        + "Fim bom.\n".encode()
    _, reader, record = shelf(damaged, title="Danificado")
    zero = strip(reader.read_page(
        record.work_id, find="SEGREDOFINAL").decode())
    assert "não aparece no texto deste livro" not in zero
    assert "no que o LIV consegue mostrar" in zero
    assert "�" in zero
    _, reader, record = shelf(b"isto nao e epub", fmt="epub",
                              title="Quebrado")
    zero = strip(reader.read_page(
        record.work_id, find="agulha").decode())
    assert "não aparece no texto deste livro" not in zero
    assert "no que o LIV consegue mostrar" in zero


def test_a_whole_book_keeps_its_full_claim():
    _, reader, record = shelf(ROMANCE.encode(), title="Romance")
    page = reader.read_page(record.work_id, find="Capitú").decode()
    assert "345 ocorrências neste livro." in strip(page)
    assert "Todas, na ordem do livro — capítulo e palavras" in page
    assert "em parte" not in strip(page)
    zero = strip(reader.read_page(
        record.work_id, find="SEGREDOFINAL").decode())
    assert "“SEGREDOFINAL” não aparece no texto deste livro." in zero
    # A whole EPUB too: no qualification invented for it.
    _, reader, record = shelf(epub([
        ("Um", "<p>A agulha inteira.</p>"),
        ("Dois", "<p>E o fim inteiro.</p>")]),
        fmt="epub", title="Inteiro")
    said = strip(reader.read_page(
        record.work_id, find="agulha").decode())
    assert "1 ocorrência neste livro." in said
    assert "em parte" not in said


def mixed_shelf(tmp_path=None):
    node = Node(name="mista", path=tmp_path) if tmp_path \
        else Node(name="mista")
    curator = Identity.generate()
    node.add_work(partial_epub(), curator, title="Livro Parcial",
                  author="Ana Autora", format="epub",
                  license="Public domain")
    node.add_work("Um livro inteiro com uma agulha também.".encode(),
                  curator, title="Livro Inteiro",
                  author="Ana Autora", format="txt",
                  license="Public domain")
    return node


def test_the_shelf_search_counts_whole_and_in_part_apart():
    node = mixed_shelf()
    report = node.search_full_text("SEGREDOFINAL")
    assert report.hits == [] and report.scanned == 2
    assert [r.title for r in report.in_part] == ["Livro Parcial"]
    page = Reader(node).search("SEGREDOFINAL",
                               full_text=True).decode()
    assert "2 obras guardadas aqui buscadas" not in page
    assert "1 obra guardada aqui buscada inteira, 1 só em parte" \
        in page
    assert "Livro Parcial" in page  # named, not a vague cap
    assert "pode estar no livro" in page
    # Zero says what it is a zero of.
    assert "Nenhum resultado dentro das obras guardadas" not in page
    assert "Nenhum resultado no texto buscado" in page


def test_a_shelf_hit_in_a_cut_book_carries_the_qualification():
    node = mixed_shelf()
    page = Reader(node).search("agulha", full_text=True).decode()
    assert "1 obra guardada aqui buscada inteira, 1 só em parte" \
        in page
    assert "(no texto buscado; este livro está em parte aqui)" in page
    # The whole book's hit is not dressed in the other's cut.
    assert page.count("este livro está em parte aqui") == 1


def test_an_all_whole_shelf_keeps_its_plain_count():
    node = Node(name="inteira")
    curator = Identity.generate()
    for title in ("Um", "Dois"):
        node.add_work(f"A agulha de {title}.".encode(), curator,
                      title=title, author="Ana", format="txt",
                      license="Public domain")
    page = Reader(node).search("agulha", full_text=True).decode()
    assert "2 obras guardadas aqui buscadas" in page
    assert "só em parte" not in page
    zero = Reader(node).search("SEGREDOFINAL",
                               full_text=True).decode()
    assert "Nenhum resultado dentro das obras guardadas aqui." in zero


def test_the_in_part_truth_survives_the_index(tmp_path):
    node = mixed_shelf(tmp_path)
    assert [r.title for r in
            node.search_full_text("agulha").in_part] == \
        ["Livro Parcial"]
    # Second search reads the cached segments: the cut is cached
    # with them, authenticated, never forgotten into a whole book.
    reopened = Node(name="mista", path=tmp_path)
    report = reopened.search_full_text("SEGREDOFINAL")
    assert [r.title for r in report.in_part] == ["Livro Parcial"]
    assert report.hits == []


def test_extraction_report_changes_no_segment():
    from cypherlibrary.epub_text import (extract_epub_words,
                                         extract_epub_words_report)
    from cypherlibrary.fulltext import (extract_segments,
                                         extract_segments_report)
    for data, part in ((partial_epub(), True),
                       (epub([("Um", "<p>Inteiro.</p>")]), False)):
        segments, in_part = extract_epub_words_report(data)
        assert segments == extract_epub_words(data)  # same words
        assert in_part is part
        assert extract_segments_report("epub", data) == \
            (extract_segments("epub", data), part)
    assert extract_segments_report("txt", "inteiro".encode())[1] \
        is False
    pdf = _pdf(["Pagina com agulha", "Outra"]).replace(
        b"/Contents 13 0 R", b"/Contents 99 0 R")
    assert extract_segments_report("pdf", pdf)[1] is True
    assert extract_segments_report(
        "pdf", _pdf(["Pagina inteira"]))[1] is False


def test_the_qualification_speaks_english(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    _, reader, record = shelf(partial_epub(), fmt="epub",
                              title="Partial Book")
    zero = strip(reader.read_page(
        record.work_id, find="SEGREDOFINAL").decode())
    assert "does not appear in this book's own text" not in zero
    assert "what LIV can show of this book" in zero
    assert "1 skipped chapter" in zero
    page = reader.read_page(record.work_id, find="agulha").decode()
    assert "1 occurrence in the text LIV can show of this book." \
        in strip(page)
    assert "All of them, in book order" not in page


def test_a_skipped_chapter_is_named_in_the_readers_language():
    # The same low finding, beside the ALTA: the skipped chapter
    # was "Chapter 2" in the contents and the reading of a
    # Portuguese page. Only LIV's own fallback is renamed -- a
    # chapter an edition really titles "Chapter 2" and LIV read
    # keeps its own words.
    _, reader, record = shelf(partial_epub(), fmt="epub",
                              title="Livro Parcial")
    page = reader.read_page(record.work_id).decode()
    assert "Chapter 2" not in page
    assert "Capítulo 2" in page
    assert "capítulo pulado" in page
    _, reader, record = shelf(epub([
        ("Chapter 1", "<p>It began.</p>"),
        ("Chapter 2", "<p>It went on, read whole.</p>")]),
        fmt="epub", title="English Book")
    page = reader.read_page(record.work_id).decode()
    assert "Chapter 2" in page and "Capítulo 2" not in page
