"""Response speed is quality: hostile input inside the declared
caps must not cost quadratic time.

Three patterns did, each measured before it was replaced (a shared
machine, so every time is a ceiling): an SVG style full of unclosed
comment marks (48 KB, most of nine seconds, against a two-megabyte
SVG cap), a PDF ToUnicode stream of unclosed sections (104 KB,
thirteen seconds; 88 KB of unclosed array rows, ten, against an
eight-megabyte stream cap), and a maximum-length catalog title that
is one long word with an apostrophe elsewhere in the field (a
hundred such records, most of fifteen seconds of a first search).
Each replacement is one pass, and each test below holds it to the
pattern it replaced on small inputs first -- same answers, only the
cost changes -- then to a generous clock on an input the old shape
could not finish in minutes. The clocks are ceilings for a loaded
machine, not benchmarks: the new shapes finish these in well under
a second unloaded.
"""

import itertools
import re
import time

from cypherlibrary.epub_text import (
    _clean_emphasis, _clean_emphasis_uncached, _sanitize_svg,
    _without_css_comments)
from cypherlibrary.pdf_text import _bfrange_arrays, _marked_sections
from cypherlibrary.search import _apostrophe_words, _field_tokens

_CEILING = 5.0


def _timed(work):
    start = time.perf_counter()
    answer = work()
    assert time.perf_counter() - start < _CEILING
    return answer


def test_svg_comments_answer_what_the_lazy_pattern_answered():
    old = re.compile(r"/\*.*?\*/", re.DOTALL)
    alphabet = ["a", "/*", "*/", "/", "*", " ", '"/*"', ";"]
    for count in range(5):
        for pieces in itertools.product(alphabet, repeat=count):
            text = "".join(pieces)
            assert _without_css_comments(text) == old.sub("", text), text


def test_an_svg_style_of_unclosed_comments_reads_at_once():
    style = "/*x" * 80_000  # 240 KB, inside the SVG cap
    assert _timed(lambda: _without_css_comments(style)) == style
    svg = ('<svg xmlns="http://www.w3.org/2000/svg"><style>' + style
           + "</style><rect/></svg>").encode()
    assert _timed(lambda: _sanitize_svg(svg)) is not None
    # A closed comment still goes, wherever it sits.
    assert _without_css_comments("a/* gone */b/*x") == "ab/*x"


def test_cmap_sections_answer_what_the_lazy_pattern_answered():
    alphabet = [b"a", b"beginbfchar", b"endbfchar", b"begin", b"\n"]
    for count in range(5):
        for pieces in itertools.product(alphabet, repeat=count):
            text = b" ".join(pieces)
            assert _marked_sections(
                text, b"beginbfchar", b"endbfchar") == re.findall(
                    rb"beginbfchar(.*?)endbfchar", text, re.DOTALL), text


def test_bfrange_arrays_answer_what_the_pattern_answered():
    old = re.compile(
        rb"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>\s*\[([^\]]*)\]",
        re.DOTALL)
    samples = [
        b"", b"<00> <02> [<0041> <0042> <0043>]",
        b"<00><ff>[<0041>] <10> <1f> [<0050>]",
        b"<00> <ff> [ unclosed",
        b"<00> <ff> [ <10> <1f> [<0050>] trailing ]",
        b"junk <zz> <ff> [x] <00> <ff>\n[<0041>]",
        b"<00> <ff> []<01> <02> [a]b]",
    ]
    for section in samples:
        assert _bfrange_arrays(section) == old.findall(section), section


def test_a_cmap_of_unclosed_marks_reads_at_once():
    assert _timed(lambda: _marked_sections(
        b"beginbfchar x" * 80_000, b"beginbfchar", b"endbfchar")) == []
    assert _timed(lambda: _bfrange_arrays(
        b"<00> <ff> [" * 80_000)) == []
    # Closed sections after unclosed marks still read as before:
    # the first opening owns everything to the first closing.
    text = b"beginbfchar <00> <0041> beginbfchar endbfchar"
    assert _marked_sections(text, b"beginbfchar", b"endbfchar") == [
        b" <00> <0041> beginbfchar "]


def test_apostrophe_words_answer_what_the_pattern_answered():
    old = re.compile(r"[^\W_]+(?:['’ʼ][^\W_]+)+", re.UNICODE)
    alphabet = ["ab", "'", "’", " ", "_", "3", "''", "-"]
    for count in range(5):
        for pieces in itertools.product(alphabet, repeat=count):
            text = "".join(pieces)
            assert _apostrophe_words(text) == old.findall(text), text


def test_maximum_titles_with_an_apostrophe_search_at_once():
    # One long word at the field cap, an apostrophe elsewhere: the
    # old pattern retried from every character of the word.
    title = "a" * 1998 + " '"
    answers = _timed(lambda: [_field_tokens(title) for _ in range(500)])
    assert answers[0] == ["a" * 1998]
    # The glued spelling a person types still meets the field.
    assert "davila" in _field_tokens("d'Ávila")
    assert "lhomme" in _field_tokens("l’homme")


def test_remembered_emphasis_is_the_cleaned_emphasis():
    for asked in (frozenset(), frozenset({"em"}),
                  frozenset({"em", "strong", "lang:pt-BR", "junk"}),
                  frozenset({"writing-vertical-rl", "u"})):
        assert _clean_emphasis(asked) == _clean_emphasis_uncached(asked)
        # And again, from the remembering.
        assert _clean_emphasis(asked) == _clean_emphasis_uncached(asked)
    assert _clean_emphasis(None) == frozenset()
    assert _clean_emphasis("em") == frozenset()
