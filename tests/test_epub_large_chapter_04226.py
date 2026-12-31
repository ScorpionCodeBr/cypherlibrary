"""0.42.26 regression: a single EPUB chapter past the ordinary
2 MiB byte cap but inside the element caps and the whole-book
byte cap reads here (XML-only rescue) instead of showing no
text at all; a crowded or non-XML oversized chapter still
refuses with its named note, and a chapter past the large cap
still refuses as oversized."""

import time

from cypherlibrary import extract_epub_text
from cypherlibrary.epub_text import MAX_CHAPTER_BYTES, MAX_LARGE_CHAPTER_BYTES

from tests.test_epub_text import chapter, make_book

PROSE = "Era uma vez uma biblioteca que ninguem podia queimar. "


def _big_prose_chapter():
    para = "<p>" + PROSE * 20 + "</p>"
    body = "<h1>Capitulo Unico</h1>" + para * 2600
    return chapter("Capitulo Unico", body)


def test_single_chapter_over_ordinary_cap_reads():
    data = make_book([("c1", "cap1.xhtml", _big_prose_chapter())])
    raw = _big_prose_chapter().encode()
    assert len(raw) > MAX_CHAPTER_BYTES  # the premise of the slice
    start = time.monotonic()
    book = extract_epub_text(data)
    elapsed = time.monotonic() - start
    (only,) = book.chapters
    assert only.note == ""
    assert sum(len(p) for p in only.paragraphs) > MAX_CHAPTER_BYTES
    assert only.paragraphs[0].startswith("Era uma vez")
    assert elapsed < 20  # bounded work, named honestly


def test_oversized_crowded_chapter_still_refused_by_elements():
    body = "<p>x</p>" * 260_000
    data = make_book([("c1", "cap1.xhtml", chapter("H", body))])
    book = extract_epub_text(data)
    (only,) = book.chapters
    assert only.paragraphs == []
    assert "more than" in only.note and "markup elements" in only.note


def test_oversized_non_xml_chapter_still_refused():
    body = "<p>" + PROSE * 20 + "<br>"
    html = ("<html><head><title>H</title></head><body>"
            + body * 2600 + "</body></html>")
    assert len(html.encode()) > MAX_CHAPTER_BYTES
    data = make_book([("c1", "cap1.xhtml", html)])
    book = extract_epub_text(data)
    (only,) = book.chapters
    assert only.paragraphs == []
    assert only.note.startswith("chapter skipped: unreadable or larger than")


def test_chapter_over_large_cap_still_refused():
    para = "<p>" + PROSE * 20 + "</p>"
    repeats = (MAX_LARGE_CHAPTER_BYTES // len(para.encode())) + 10
    data = make_book([("c1", "cap1.xhtml",
                       chapter("H", para * repeats))])
    book = extract_epub_text(data)
    (only,) = book.chapters
    assert only.paragraphs == []
    assert only.note.startswith("chapter skipped:")
