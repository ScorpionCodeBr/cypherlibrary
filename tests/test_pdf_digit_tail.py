"""A PDF that is one long run of digits must not hang the reader.

Reproduced by the hidden technical client on the exact published
0.40.6: ``"%PDF-" + "9" * 100_000`` held ``add`` for over 45 s,
and a 2 MB version left the reader at 100% CPU for over five
minutes, answering nothing at all. The object-header scan's
unbounded digit runs made the regex engine retry every split of
the run at every position (~O(n^2)). Object numbers were always
bounded to 10 digits by ``_bounded_int``; the scan now states the
same bound, so a digit tail is one linear pass — and a header
stating more digits is refused whole, never matched by its tail.
"""

import time

from cypherlibrary import extract_pdf_text
from cypherlibrary.pdf_text import PdfTextError

from tests.test_pdf_text import book


def test_a_digit_tail_is_refused_fast():
    data = b"%PDF-" + b"9" * 200_000
    started = time.monotonic()
    try:
        extract_pdf_text(data)
    except PdfTextError:
        pass
    assert time.monotonic() - started < 5.0


def test_a_digit_tail_after_a_real_book_costs_nothing():
    data = book([b"BT /F1 24 Tf (Texto real) Tj ET"]) \
        + b"9" * 200_000
    started = time.monotonic()
    text = extract_pdf_text(data)
    assert time.monotonic() - started < 5.0
    assert any("Texto real" in line for page in text.pages for line in page.lines)


def test_an_overlong_object_number_is_refused_whole():
    # An 11-digit object number was always skipped (more digits
    # than _bounded_int accepts); it must not be read as its
    # 10-digit tail either.
    data = book([b"BT /F1 24 Tf (Visivel) Tj ET"])
    poisoned = data.replace(b"10 0 obj", b"10000000000 0 obj")
    assert poisoned != data
    try:
        text = extract_pdf_text(poisoned)
        pages = [line for page in text.pages for line in page.lines]
    except PdfTextError:
        pages = []
    assert not any("Visivel" in page for page in pages)
