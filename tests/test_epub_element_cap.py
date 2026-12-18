"""EPUB chapters crowded past the element caps: skipped with a
note, never a hang and never a silent cut.

Byte caps alone did not bound this work. A chapter at the
two-megabyte byte cap holds some 260,000 minimal paragraphs,
every element is asked the stated-property questions the
showing needs, and measured on 2026-12-18 that chapter had not
finished extracting in ninety seconds on a loaded machine
(20,000 plain paragraphs alone took 37.6 seconds there). The
caps were sized from real books measured the same day over
every EPUB this project bundles or shelves (1,660 chapter
files): the median chapter carries about a hundred elements,
the largest real chapter 1,564, the largest whole real book
18,330 -- so one chapter may carry more elements than that
entire book, and one book more than three such books.

The oracle is behaviour, as for every other bad chapter: the
hostile chapter is skipped whole with a note naming the cap and
the verified download, the normal chapter beside it still
reads, search skips the same chapters, a chapter exactly at the
cap reads whole, and elements counted in a refused chapter
still spend the book budget. The clocks are ceilings for a
loaded machine, not benchmarks: refusing these inputs takes
about a second unloaded, while walking them took minutes.
"""

import time

from cypherlibrary import extract_epub_text
from cypherlibrary import epub_text
from cypherlibrary.epub_text import extract_epub_words
from tests.test_epub_text import chapter, make_book

# Generous on purpose: the known flakes in this suite are clock
# tests with tight ceilings under parallel load. The old shape
# needed minutes for these inputs; half a minute still catches it.
_CEILING = 30.0


def _timed(work):
    start = time.perf_counter()
    answer = work()
    assert time.perf_counter() - start < _CEILING
    return answer


def _normal():
    return ("ok", "ok.xhtml", chapter(
        "Normal", "<h1>Normal</h1><p>O farol guarda a costa.</p>"))


def test_a_chapter_at_the_byte_cap_is_refused_not_walked():
    # 260,000 minimal paragraphs: inside the byte cap, far past
    # the element cap. The chapter beside it still reads.
    book = _timed(lambda: extract_epub_text(make_book([
        ("bad", "bad.xhtml", chapter("Cheio", "<p>x</p>" * 260_000)),
        _normal(),
    ])))
    hostile, normal = book.chapters
    assert hostile.paragraphs == []
    assert str(epub_text.MAX_ELEMENTS_PER_CHAPTER) in hostile.note
    assert "markup elements" in hostile.note
    # Never a silent cut: the note says where the full book is.
    assert "download the verified copy" in hostile.note
    assert normal.paragraphs == ["O farol guarda a costa."]
    assert normal.note == ""
    assert not book.truncated


def test_empty_and_inline_crowds_meet_the_same_cap():
    # Empty paragraphs pack denser still, and a crowd of spans
    # inside one paragraph is the same work in one block.
    book = _timed(lambda: extract_epub_text(make_book([
        ("a", "a.xhtml", chapter("Vazio", "<p/>" * 500_000)),
        ("b", "b.xhtml", chapter(
            "Spans", "<p>" + "<span>x</span>" * 100_000 + "</p>")),
        _normal(),
    ])))
    assert [c.paragraphs for c in book.chapters[:2]] == [[], []]
    assert all("markup elements" in c.note for c in book.chapters[:2])
    assert book.chapters[2].paragraphs == ["O farol guarda a costa."]


def test_the_html_fallback_refuses_before_the_walk():
    # Sloppy HTML is counted with the walk's own tokenizer first,
    # so the refusal does not first pay for a chapter at the cap.
    book = _timed(lambda: extract_epub_text(make_book([
        ("bad", "bad.html",
         "<html><body>" + "<p>x</p>" * 260_000),
        _normal(),
    ])))
    assert book.chapters[0].paragraphs == []
    assert "markup elements" in book.chapters[0].note
    assert book.chapters[1].paragraphs == ["O farol guarda a costa."]


def test_comments_and_script_content_mint_no_elements():
    # The count is the walk's tokenizer, not a scan for angle
    # brackets: markup a comment or a script merely mentions is
    # not elements the chapter carries.
    sloppy = ("<html><body><!-- " + "<p>x</p>" * 30_000 + " -->"
              "<script>" + "<p>x</p>" * 30_000 + "</script>"
              "<p>Presente.</p>")
    book = extract_epub_text(make_book([("c", "c.html", sloppy)]))
    assert book.chapters[0].paragraphs == ["Presente."]
    assert book.chapters[0].note == ""


def test_exactly_at_the_cap_reads_one_over_is_refused(monkeypatch):
    monkeypatch.setattr(epub_text, "MAX_ELEMENTS_PER_CHAPTER", 20)
    monkeypatch.setattr(epub_text, "MAX_ELEMENTS_PER_BOOK", 10_000)
    # chapter() wraps the body in html/head/title/body: four
    # elements, so sixteen paragraphs stand exactly at the cap.
    at = extract_epub_text(make_book([
        ("c", "c.xhtml", chapter("C", "<p>x</p>" * 16))]))
    assert len(at.chapters[0].paragraphs) == 16
    assert at.chapters[0].note == ""
    over = extract_epub_text(make_book([
        ("c", "c.xhtml", chapter("C", "<p>x</p>" * 17))]))
    assert over.chapters[0].paragraphs == []
    assert "more than 20 markup elements" in over.chapters[0].note


def test_the_book_budget_stops_the_book_with_a_note(monkeypatch):
    monkeypatch.setattr(epub_text, "MAX_ELEMENTS_PER_CHAPTER", 20)
    monkeypatch.setattr(epub_text, "MAX_ELEMENTS_PER_BOOK", 30)
    # Nineteen elements read, eleven left: the next chapter does
    # not fit what remains, the note says the rest is not read,
    # and the chapters after it are not parsed to refuse each.
    book = extract_epub_text(make_book([
        ("a", "a.xhtml", chapter("A", "<p>x</p>" * 15)),
        ("b", "b.xhtml", chapter("B", "<p>y</p>" * 15)),
        ("c", "c.xhtml", chapter("C", "<p>z</p>")),
    ]))
    assert len(book.chapters) == 2
    assert len(book.chapters[0].paragraphs) == 15
    assert book.chapters[1].paragraphs == []
    assert "30 markup elements" in book.chapters[1].note
    assert "download the verified copy" in book.chapters[1].note
    assert book.truncated


def test_a_refused_chapter_still_spends_the_book_budget(monkeypatch):
    monkeypatch.setattr(epub_text, "MAX_ELEMENTS_PER_CHAPTER", 20)
    monkeypatch.setattr(epub_text, "MAX_ELEMENTS_PER_BOOK", 30)
    # The budget bounds work, so hostile chapters cannot each
    # collect a fresh allowance: the first refusal counts
    # twenty-one, and the next chapter meets what is left.
    book = extract_epub_text(make_book([
        ("a", "a.xhtml", chapter("A", "<p>x</p>" * 100)),
        ("b", "b.xhtml", chapter("B", "<p>y</p>" * 100)),
        ("c", "c.xhtml", chapter("C", "<p>z</p>")),
    ]))
    assert len(book.chapters) == 2
    assert "more than 20 markup elements" in book.chapters[0].note
    assert "30 markup elements" in book.chapters[1].note
    assert book.truncated


def test_search_skips_the_same_chapters_and_still_answers():
    words = _timed(lambda: extract_epub_words(make_book([
        ("bad", "bad.xhtml",
         chapter("Cheio", "<p>segredocheio</p>" * 100_000)),
        _normal(),
    ])))
    joined = " ".join(text for _, text in words)
    assert "segredocheio" not in joined
    assert "farol" in joined


def test_a_normal_book_reads_exactly_as_before():
    book = extract_epub_text(make_book([
        ("c", "c.xhtml", chapter(
            "Um", "<h1>Um</h1><p>A <em>biblioteca</em> guarda.</p>"
                  "<ul><li>um</li><li>dois</li></ul>"
                  "<p>Veja <a href=\"ok.xhtml\">o farol</a>.</p>")),
        _normal(),
    ]))
    assert book.chapters[0].note == ""
    assert book.chapters[0].paragraphs[0] == "A biblioteca guarda."
    assert book.chapters[1].paragraphs == ["O farol guarda a costa."]
    assert not book.truncated
    # The caps stay well above the real shelf they were sized
    # from: the largest real chapter measured 1,564 elements and
    # the largest whole real book 18,330.
    assert epub_text.MAX_ELEMENTS_PER_CHAPTER > 18_330
    assert epub_text.MAX_ELEMENTS_PER_BOOK > 3 * 18_330
