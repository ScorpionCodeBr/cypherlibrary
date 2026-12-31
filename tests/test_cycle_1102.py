"""Cycle 1102 (0.42.19): the first-reading queue tells the truth,
and PDF image registration no longer tokenizes twice.

Hidden clients on 0.42.18 measured first readings of 18.9 s
(Os Maias, EPUB) and 21.3 s (Os Sertões, PDF), the PDF's waiting
page showing the counting sentence at every poll and never a
fraction. Profiling the exact books showed the extractor's
progress does flow steadily once a preparation starts -- but
preparations run one at a time, so a book clicked while another
was preparing sat in the queue with a page that claimed it was
already being counted. That page now says the book is waiting
its turn until its worker really starts. The same profiling
showed ``extract_pdf_text`` tokenizing every content stream
twice (once for the text flow, once to list the page's images);
the flow now collects the painting order in the same pass, and
the collected list is pinned equal to the old derivation.
"""

import re
import threading
import time

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary import pdf_text
from cypherlibrary.pdf_text import (
    _PdfObject, _page_flow, _page_images, _xobject_refs,
    extract_pdf_image, extract_pdf_text)
from cypherlibrary.reader import Reader

from test_app_reading_027 import SOURCE_BOOK
from test_pdf_inline_images import book as make_image_book
from test_pdf_text import PAGE_ONE, book as make_pdf_book


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


# ------------------------------------------------- PDF collector

OBJECTS = {5: _PdfObject(body=b"<< >>"), 7: _PdfObject(body=b"<< >>")}
RESOURCES = b"<< /XObject << /Im1 5 0 R /Im2 7 0 R >> >>"

INLINE = (b"q BI /W 2 /H 1 /CS /RGB /BPC 8 ID\n"
          + bytes((255, 0, 0, 0, 255, 0)) + b" EI Q")

CONTENTS = [
    # A shown string mentioning /Im1 Do paints nothing; Im1 and
    # Im2 paint once each, in order; a missing name is skipped.
    b"BT (/Im1 Do) Tj ET /Im1 Do q /Im2 Do Q /Im1 Do /Nope Do",
    # An inline image, then Im2 again (already painted).
    INLINE + b" /Im2 Do",
    # A pathological operand stack: the name is pushed out of
    # the text flow's capped operand list, but the collector
    # (like _page_images) still sees it.
    b" ".join([b"1"] * 70) + b" /Im2 Do",
]


def test_collector_matches_page_images_derivation():
    expected = _page_images(OBJECTS, RESOURCES, CONTENTS)
    xobjects = _xobject_refs(OBJECTS, RESOURCES)
    painted: set = set()
    collector: dict = {}
    for content in CONTENTS:
        _page_flow(content, {}, [10 ** 9], xobjects, painted,
                   collector)
    got = list(collector.items())
    assert [(key, None if inline is None else "inline")
            for key, inline in got] == [
        (key, None if inline is None else "inline")
        for key, inline in expected]
    # The inline entry carries the very object _page_images
    # carries, so serving re-derives the same bytes.
    assert [inline for _, inline in got if inline is not None] == \
        [inline for _, inline in expected if inline is not None]


def test_collector_round_trip_through_extract_and_serve():
    # Im1 is a raw RGB XObject, Im2 a JPEG XObject; the page
    # paints Im1, an inline picture, then Im2. Listing (now
    # collector-fed) and serving (still _page_images-fed) must
    # agree on every index.
    import struct
    import zlib

    def chunk(kind, payload):
        return (struct.pack(">I", len(payload)) + kind + payload
                + struct.pack(">I", zlib.crc32(kind + payload)
                              & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2,
                                        0, 0, 0))
           + chunk(b"IDAT", zlib.compress(b"\x00\x01\x02\x03"))
           + chunk(b"IEND", b""))
    jpeg = b"\xff\xd8\xff\xe0" + b"\x00" * 32 + b"\xff\xd9"
    content = (b"BT (antes) Tj ET /Im1 Do " + INLINE
               + b" /Im2 Do BT (depois) Tj ET")
    pdf = make_image_book(
        [(content, {b"Im1": 20, b"Im2": 21})],
        extra={
            20: (b"<< /Type /XObject /Subtype /Image /Width 1 "
                 b"/Height 1 /ColorSpace /DeviceRGB "
                 b"/BitsPerComponent 8 /Length 3 >>",
                 b"\x01\x02\x03"),
            21: (b"<< /Type /XObject /Subtype /Image /Width 4 "
                 b"/Height 4 /ColorSpace /DeviceRGB "
                 b"/BitsPerComponent 8 /Filter /DCTDecode "
                 b"/Length %d >>" % len(jpeg), jpeg),
        })
    text = extract_pdf_text(pdf)
    page = text.pages[0]
    assert page.lines == ["antes", "depois"]
    assert [(i.index, i.width, i.height) for i in page.images] == [
        (0, 1, 1), (1, 2, 1), (2, 4, 4)]
    for index in range(3):
        assert extract_pdf_image(pdf, index) is not None
    assert extract_pdf_image(pdf, 3) is None
    assert png  # (fixture sanity: the PNG helper above is real)


# ------------------------------------------------- queue honesty

def _epub_work(node, title):
    return node.add_work(
        SOURCE_BOOK, Identity.generate(), title=title,
        author="Ana Autora", format="epub",
        license="Public domain")


def test_queued_preparation_says_waiting_its_turn():
    node = Node(name="cycle-1102-queue")
    first = _epub_work(node, "Primeiro Livro")
    # A different work (a PDF): the same bytes would be the
    # same work ID and the same job, by design.
    second = node.add_work(
        make_pdf_book([PAGE_ONE]), Identity.generate(),
        title="Segundo Livro", author="Ana Autora", format="pdf",
        license="Public domain")
    reader = Reader(node)
    entered = threading.Event()
    release = threading.Event()

    def blocking_read_page(work_id, *args, **kwargs):
        entered.set()
        release.wait(10)
        return b"<html>book</html>"

    reader.read_page = blocking_read_page
    try:
        page_first = reader.preparation_page(first.work_id)
        assert page_first is not None
        assert entered.wait(5)
        text_first = page_first.decode()
        assert "esperando a vez" not in text_first
        assert "Contando" in text_first
        # The running clock still counts from the job's own
        # start (the begun flag must never shadow it).
        assert "Começou há 0 segundos" in text_first

        page_second = reader.preparation_page(second.work_id)
        assert page_second is not None
        text_second = page_second.decode()
        # The queued book's page names the queue, in plain
        # words, and never promises a count that cannot move
        # until the first book finishes.
        assert "esperando a vez" in text_second
        assert "Contando as seções" not in text_second
        assert "Contando as páginas" not in text_second
        name = re.search(r"/preparing/([A-Za-z0-9_-]+)",
                         text_second).group(1)
        status = reader.preparing_status(name)
        assert status is not None
        assert "esperando a vez" in status.decode()
    finally:
        release.set()
    deadline = time.time() + 10
    while time.time() < deadline:
        with reader._preparing_lock:
            jobs = list(reader._preparing_jobs.values())
        if jobs and all(job["event"].is_set() for job in jobs):
            break
        time.sleep(0.05)
    else:
        raise AssertionError("the preparations never finished")
    # Once its turn came, the second book's address serves the
    # page its worker built -- the queue was a wait, not a loss.
    assert reader.preparing_status(name) == b"<html>book</html>"
