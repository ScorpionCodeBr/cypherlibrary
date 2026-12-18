"""One corpus for both searches, and no held work vanishes unnamed.

Reproduced by hidden clients on the exact published 0.30.0
(2026-12-18): the shelf-wide search indexed the public-domain
source edition's own English header and full license -- searching
the source's name answered 42 works, up to 99 occurrences a book,
and the first passage of an ordinary word was often the header,
not the book -- while the search inside the book declared and kept
the opposite promise (the source's license stays out). Two
searches, two corpora, counts for the same word in the same book
that could not be compared. And a held DOCX, catalogued and on the
shelf, simply left the searched count without being named, so a
person searching a word of their own article concluded the word
was not there.

Now the shelf search reads an EPUB of that source edition between
the same strict markers the reading page already trusts (the
source's own opening note, then its START marker early in the
book; its END marker when there is one), so the header and the
license generate no hits and swell no count, the edition's own
printed index stays book text, a book merely discussing the
source is untouched, and a cached index written before the fix
is corrected on the way out instead of searching the license
until somebody deletes it. A held work whose format does not open
here is named, format and all, with the way out; a skipped work
is named too; and a zero beside either speaks only of the text
searched.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.cli import main as cli_main
from cypherlibrary.fulltext import (
    FullTextIndex, extract_segments, extract_segments_report)
from cypherlibrary.reader import Reader

from test_app_reading_027 import chapter, make_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


OPENING = ("<p>This eBook is for the use of anyone anywhere in "
           "the United States.</p>"
           "<p>Credits: creditounico da transcricao.</p>")
START = ("<p>*** START OF THE PROJECT GUTENBERG EBOOK "
         "MEU LIVRO ***</p>")
END = ("<p>*** END OF THE PROJECT GUTENBERG EBOOK MEU LIVRO *** "
       "Updated editions will replace the previous one.</p>")

SOURCE_EPUB = make_book([
    ("c1", "um.xhtml", chapter(
        "The Project Gutenberg eBook of Meu Livro",
        OPENING + START
        + "<h2>Capítulo Um</h2>"
          "<p>A agulha estava na casa. A agulha brilhava.</p>"
          "<h2>INDICE</h2><p>Capítulo Um, indiceimpresso.</p>"
        + END
        + "<h2>THE FULL PROJECT GUTENBERG LICENSE</h2>"
          "<p>licencaunica: a agulha da licenca, Gutenberg, "
          "Gutenberg.</p>")),
])


def shelf_with(*works, path=None):
    node = Node(name="busca", path=path) if path else Node(name="busca")
    curator = Identity.generate()
    records = []
    for data, title, fmt in works:
        records.append(node.add_work(
            data, curator, title=title, author="Ana Autora",
            format=fmt, license="Public domain"))
    return node, curator, records


def test_the_shelf_search_never_reads_the_source_wrapper():
    segments, in_part = extract_segments_report("epub", SOURCE_EPUB)
    words = " ".join(text for _, text in segments)
    # Header, credits, markers, and license: none of it searchable.
    for wrapper in ("creditounico", "licencaunica", "Gutenberg",
                    "GUTENBERG", "This eBook", "Updated editions"):
        assert wrapper not in words, wrapper
    # The book whole, its own printed index included, and trimming
    # the wrapper never dresses the book as read in part.
    assert "A agulha estava na casa" in words
    assert "indiceimpresso" in words
    assert in_part is False

    node, _, (record,) = shelf_with((SOURCE_EPUB, "Meu Livro", "epub"))
    assert node.search_full_text("Gutenberg").hits == []
    assert node.search_full_text("creditounico").hits == []
    report = node.search_full_text("agulha")
    (hit,) = report.hits
    # The license's agulha does not swell the count, and the
    # passage stands in the chapter, never under the license.
    assert hit.occurrences == 2
    assert hit.location == "Capítulo Um"
    assert "licenca" not in hit.snippet
    # The same corpus as the search inside the book: one count.
    page = Reader(node).read_page(record.work_id,
                                  find="agulha").decode()
    assert "2 ocorrências neste livro." in page


def test_a_book_merely_discussing_the_source_is_untouched():
    from cypherlibrary.epub_text import extract_epub_words_report
    # The marker quoted in prose, without the source's own opening
    # note before it: not a source edition, so every word stays,
    # segment for segment exactly as extraction made them.
    essay = make_book([
        ("c1", "um.xhtml", chapter(
            "Um",
            "<p>Este ensaio fala do Project Gutenberg e cita:</p>"
            + START
            + "<p>depoisdacitacao, o ensaio segue.</p>" + END
            + "<p>e termina aqui.</p>")),
    ])
    assert extract_segments_report("epub", essay) == \
        extract_epub_words_report(essay)
    node, _, _ = shelf_with((essay, "Ensaio", "epub"))
    assert node.search_full_text("depoisdacitacao").hits
    assert node.search_full_text("Gutenberg").hits


def test_a_wrapper_buried_deep_in_a_book_is_prose_not_furniture():
    # Opening note and marker together, but chapters in: the
    # reading page only trusts them early, and so does this.
    deep = make_book([
        ("c1", "um.xhtml", chapter(
            "Um",
            "<h2>Capítulo Um</h2><p>" + "palavra " * 3_000 + "</p>"
            + OPENING + START
            + "<p>miolodolivro depois da citacao longa.</p>")),
    ])
    words = " ".join(t for _, t in extract_segments("epub", deep))
    assert "creditounico" in words
    assert "miolodolivro" in words


def test_no_end_marker_keeps_everything_after_the_start():
    # The reading page's own rule: without an END marker there is
    # no proven license to move, so only the proven header goes.
    open_ended = make_book([
        ("c1", "um.xhtml", chapter(
            "The Project Gutenberg eBook of Meu Livro",
            OPENING + START
            + "<h2>Capítulo Um</h2><p>A agulha e o fecho.</p>"
              "<p>notafinal sem marca nenhuma.</p>")),
    ])
    words = " ".join(
        t for _, t in extract_segments("epub", open_ended))
    assert "creditounico" not in words
    assert "agulha" in words and "notafinal" in words


def test_book_words_sharing_a_segment_with_the_markers_survive():
    # No heading between the markers and the prose: one segment
    # carries header, book, and license, and only the book stays,
    # no longer labelled with the source's own heading.
    one_segment = make_book([
        ("c1", "um.xhtml", chapter(
            "The Project Gutenberg eBook of Meu Livro",
            "<h1>The Project Gutenberg eBook of Meu Livro</h1>"
            + OPENING + START
            + "<p>miolodolivro, a historia inteira.</p>"
            + END + "<p>licencaunica outra vez.</p>")),
    ])
    segments = extract_segments("epub", one_segment)
    words = " ".join(t for _, t in segments)
    assert "miolodolivro" in words
    assert "creditounico" not in words
    assert "licencaunica" not in words
    assert all("Gutenberg" not in location
               for location, _ in segments)


def test_an_index_cached_before_the_fix_is_corrected(tmp_path):
    # A /5 entry written by the old code holds the wrapper whole.
    # Reopening must not search the license until the cache is
    # deleted by hand, and must not pay a re-extraction either:
    # the cached words are the book's, the boundary is applied on
    # the way out.
    work_id = "cl1-" + "0" * 63 + "1"
    old = [("The Project Gutenberg eBook of Meu Livro",
            "This eBook is for the use of anyone anywhere. "
            "Credits: creditounico. *** START OF THE PROJECT "
            "GUTENBERG EBOOK MEU LIVRO ***"),
           ("Capítulo Um", "A agulha estava na casa."),
           ("THE FULL PROJECT GUTENBERG LICENSE",
            "*** END OF THE PROJECT GUTENBERG EBOOK MEU LIVRO "
            "*** licencaunica inteira.")]
    index = FullTextIndex(tmp_path)
    index.put(work_id, "epub", old)
    index.save_if_dirty()
    segments = FullTextIndex(tmp_path).get(work_id, "epub")
    assert segments == [("Capítulo Um", "A agulha estava na casa.")]


def test_a_held_docx_is_named_not_silently_uncounted():
    node, curator, _ = shelf_with(
        ("A agulha do livro inteiro.".encode(), "Livro Inteiro", "txt"),
        (b"PK\x03\x04 documento", "Meu Artigo", "docx"),
        (b"<html>pagina</html>", "Página Guardada", "html"))
    # A catalog-only DOCX is not this shelf's silence to confess:
    # nothing here was kept and left unsearched.
    elsewhere = Node(name="outra")
    far = elsewhere.add_work(b"PK\x03\x04 longe", curator,
                             title="Artigo Distante", author="Ana",
                             format="docx", license="Public domain")
    node.add_record(far)
    report = node.search_full_text("agulha")
    assert report.scanned == 1
    assert [r.title for r in report.does_not_open_here] == \
        ["Meu Artigo", "Página Guardada"]
    page = Reader(node).search("agulha", full_text=True).decode()
    assert "Meu Artigo (DOCX)" in page
    assert "Página Guardada (HTML)" in page
    assert "Artigo Distante" not in page
    assert "não buscadas por dentro" in page
    assert "exporte como EPUB, PDF ou texto simples" in page
    # The hit is still the hit, whole and unqualified.
    assert "1 obra guardada aqui buscada" in page
    # A zero beside an unsearched article never swears the word is
    # absent from the held works.
    zero = Reader(node).search("palavradoartigo",
                               full_text=True).decode()
    assert "Nenhum resultado no texto buscado" in zero
    assert "Nenhum resultado dentro das obras guardadas aqui." \
        not in zero
    assert "Meu Artigo (DOCX)" in zero


def test_the_named_unopenable_list_is_capped_and_counts_the_rest():
    works = [("A agulha.".encode(), "Livro", "txt")] + [
        (f"documento {n}".encode(), f"Documento {n}", "docx")
        for n in range(7)]
    node, _, _ = shelf_with(*works)
    page = Reader(node).search("agulha", full_text=True).decode()
    assert "Documento 0 (DOCX)" in page
    assert "Documento 4 (DOCX)" in page
    assert "e mais 2" in page
    assert "Documento 6" not in page
    assert len(node.search_full_text("agulha")
               .does_not_open_here) == 7


def test_a_work_with_a_readable_record_is_searched_not_excused():
    # Two records describe the same bytes, one in a format LIV
    # opens: the work is searched, never also named unopenable.
    node, curator, _ = shelf_with(
        ("A agulha partilhada.".encode(), "Partilhado", "docx"))
    node.add_work("A agulha partilhada.".encode(), curator,
                  title="Partilhado", author="Ana Autora",
                  format="txt", license="Public domain")
    report = node.search_full_text("agulha")
    assert report.scanned == 1 and len(report.hits) == 1
    assert report.does_not_open_here == []


def test_a_skipped_work_is_named_beside_its_count():
    node, _, _ = shelf_with(
        ("A agulha inteira.".encode(), "Livro Inteiro", "txt"),
        (b"isto nao e um epub", "Livro Quebrado", "epub"))
    report = node.search_full_text("agulha")
    assert report.skipped == 1
    assert [r.title for r in report.skipped_works] == \
        ["Livro Quebrado"]
    page = Reader(node).search("agulha", full_text=True).decode()
    assert "Livro Quebrado" in page
    zero = Reader(node).search("ausente", full_text=True).decode()
    assert "Nenhum resultado no texto buscado" in zero


def test_the_cli_names_what_it_did_not_search(tmp_path, capsys):
    data_dir = str(tmp_path / "shelf")
    shelf_with(("The needle whole.".encode(), "Whole Book", "txt"),
               (b"PK\x03\x04 doc", "My Article", "docx"),
               (b"not an epub", "Broken Book", "epub"),
               path=data_dir)
    assert cli_main(["--data", data_dir, "search", "absent",
                     "--full-text"]) == 0
    out = capsys.readouterr().out
    assert "No matches in the text searched" in out
    assert "No matches inside held works." not in out
    assert "My Article (DOCX)" in out
    assert "Broken Book" in out
