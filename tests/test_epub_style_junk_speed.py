"""Inline style junk inside every cap: one parse per block,
never one scan per question.

The element caps bounded how many elements a chapter may
carry, but not what one element's style cost. Every property
reader re-split the declaration block and re-scanned every
declaration in it for its own few names, and one element is
asked some two hundred and fifty such questions, so a style's
cost was its bytes times the questions. Measured 2026-12-18:
2,000 paragraphs each carrying an 800-byte style of unknown
declarations (``x:y;`` two hundred times, about 1.7 MB of
chapter, inside the byte, element, and text caps) took
72-88 seconds of wall time to extract where the same
paragraphs plain took about three; distinct junk styles were
no better, so a memo of whole styles alone would not have
fixed it. Now a block is split once and indexed by the name
each declaration states, and each reader visits only the
declarations naming what it reads, in declaration order.

The oracle is work counted, not a wall clock a loaded machine
can flake: parses of a block are counted through the index
memo, and the one clock here is CPU time with a ceiling many
times the measured cost and well under the old shape's.
Behaviour is pinned beside it -- order, ``!important``,
shorthand against longhand, the border and margin families,
a quoted semicolon, and the 8,192-character bound every
reader always applied -- because a faster reading that reads
a book differently is a defect, not a fix.
"""

import time

from cypherlibrary import epub_text, extract_epub_text
from tests.test_epub_text import chapter, make_book


def _book(body):
    return extract_epub_text(
        make_book([("c", "c.xhtml", chapter("C", body))]))


def test_identical_junk_styles_are_parsed_once_not_per_question():
    epub_text._declaration_index.cache_clear()
    body = "".join(
        f'<p style="{"x:y;" * 200}text-align:center">p{i}</p>'
        for i in range(100))
    book = _book(body)
    assert len(book.chapters[0].paragraphs) == 100
    # The stated alignment after the junk still reads.
    assert {block.align for block in book.chapters[0].blocks} \
        == {"center"}
    info = epub_text._declaration_index.cache_info()
    # Two parses of the one block (the plain split and the
    # split around quoted strings the case-preserving readers
    # need) serve some twenty-five thousand questions. A
    # reader going back to scanning the block itself would not
    # move these counts, which is why the CPU ceiling below
    # stands beside them.
    assert info.misses <= 4
    assert info.hits > 10_000


def test_distinct_junk_styles_pay_one_parse_each():
    # A memo of whole styles alone would not stop this book:
    # no two styles are alike. Each still pays one parse (plus
    # its quoted split), never one per question.
    epub_text._declaration_index.cache_clear()
    body = "".join(
        '<p style="'
        + "".join(f"x{j}-{i}:y;" for j in range(100))
        + f'text-align:center">p{i}</p>'
        for i in range(100))
    book = _book(body)
    assert len(book.chapters[0].paragraphs) == 100
    assert {block.align for block in book.chapters[0].blocks} \
        == {"center"}
    info = epub_text._declaration_index.cache_info()
    assert info.misses <= 2 * 100 + 4
    assert info.hits > 10_000


def test_an_unstyled_element_pays_for_no_index():
    epub_text._declaration_index.cache_clear()
    _book("".join(f"<p>p{i}</p>" for i in range(50)))
    info = epub_text._declaration_index.cache_info()
    assert (info.hits, info.misses) == (0, 0)


def test_the_measured_hostile_chapter_costs_about_the_walk():
    # The 2026-12-18 chapter itself: 2,000 paragraphs, an
    # 800-byte unknown-declaration style on each. CPU time,
    # not wall, so a loaded machine cannot flake it: measured
    # about 1.4 seconds of CPU after the index (the plain walk
    # alone is about 0.7), about 22 before it.
    body = "".join(
        f'<p style="{"x:y;" * 200}">palavra {i}</p>'
        for i in range(2_000))
    data = make_book([("c", "c.xhtml", chapter("C", body))])
    start = time.process_time()
    book = extract_epub_text(data)
    assert time.process_time() - start < 10.0
    assert len(book.chapters[0].paragraphs) == 2_000


def test_order_importance_and_families_read_as_the_scan_did():
    # Declaration order across names, !important wherever it
    # sits, invalid statements ignored, case and spacing as a
    # browser reads them.
    book = _book(
        '<p style="x:y;text-align:left;z:w;'
        'text-align:center">Um.</p>'
        '<p style="text-align:center !important;'
        'text-align:left">Dois.</p>'
        '<p style="text-align:right;text-align:bogus">Três.</p>'
        '<p style=" TEXT-ALIGN : CENTER ">Quatro.</p>'
        '<p style="no-colon;:orphan;text-align:justify">'
        "Cinco.</p>")
    assert [block.align for block in book.chapters[0].blocks] \
        == ["center", "center", "right", "center", "justify"]
    # The family readers keep their exact reach: every
    # ``border...`` name (a ``borderxyz: initial`` states the
    # initial border, as the plain scan read it), the margin
    # and padding families, shorthand against longhand in
    # either order.
    assert epub_text._border_declaration(
        "borderxyz:initial") == epub_text._border_declaration(
            "border:initial")
    assert epub_text._border_declaration(
        "x:y;border:solid;z:w;border:none") \
        == ("plain", False)
    assert epub_text._border_declaration(
        "border:none;border:solid") == ("bordered", False)
    assert epub_text._overflow_declarations(
        "overflow:hidden;overflow-x:auto") \
        != epub_text._overflow_declarations(
            "overflow-x:auto;overflow:hidden")
    inset = epub_text._inset_declarations(
        "margin-xyz:5em;margin:1em;margin-left:3em")
    assert inset == epub_text._inset_declarations(
        "margin:1em;margin-left:3em")
    assert epub_text._overflow_declarations(
        "x:y;overflow:hidden;overflow-x:auto") \
        == epub_text._overflow_declarations(
            "overflow:hidden;overflow-x:auto")


def test_quoted_semicolons_and_the_block_bound_are_kept():
    # A semicolon inside a quoted variation axis tag is not a
    # declaration boundary for the case-preserving reading,
    # and the name keeps its stated case.
    value, _important = epub_text._decoration_declaration(
        'x:y;font-variation-settings:"a;b" 1, "GRAD" 2',
        "font-variation-settings", lambda stated: stated,
        preserve_case=True)
    assert value == '"a;b" 1, "GRAD" 2'
    # The 8,192-character bound every reader always applied:
    # a property stated past it states nothing, junk or not.
    assert epub_text._css_declaration(
        "x:y;" * 3_000 + "text-align:center",
        "text-align", {"center"}) == ("", False)
    assert epub_text._css_declaration(
        "text-align:center;" + "x:y;" * 3_000,
        "text-align", {"center"}) == ("center", False)


def test_stylesheet_junk_and_class_junk_stay_bounded():
    # The same readers serve a stylesheet rule's block, so a
    # sheet of junk-heavy rules is parsed once per rule; and a
    # class list is cut while it is split, the first 64 names
    # exactly as before.
    rules = "".join(
        f".k{i}{{{'x:y;' * 150}text-align:center}}"
        for i in range(100))
    body = f"<style>{rules}</style>" + "".join(
        f'<p class="k{i % 100} '
        + " ".join(f"c{j}-{i}" for j in range(80))
        + f'">p{i}</p>'
        for i in range(200))
    start = time.process_time()
    book = _book(body)
    assert time.process_time() - start < 10.0
    assert {block.align for block in book.chapters[0].blocks} \
        == {"center"}
    # A class past the first 64 names still does not match.
    far = _book(
        "<style>.alvo{text-align:center}</style>"
        '<p class="'
        + " ".join(f"c{j}" for j in range(70))
        + ' alvo">Longe.</p>'
        '<p class="alvo">Perto.</p>')
    assert [block.align for block in far.chapters[0].blocks] \
        == ["", "center"]
