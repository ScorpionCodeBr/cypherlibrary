"""A part asked for outside the book is named, never silent.

Reproduced by the hidden clients on the exact published 0.40.4:
``?parte=999`` on a book with a handful of parts landed on the
last part with no word that anything had been clamped — the
reader could not tell a mistyped/stale link from LIV losing
their place. The clamp stays (never an error page for a page
number); the page now says which part was asked for, how many
parts the book really has, and which part is being shown. Part
0 names the first part instead. An in-range ask says nothing.
"""

import io
import re
import zipfile

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader


def shelf(data, fmt="txt", title="Livro Longo"):
    node = Node(name="part-notice")
    record = node.add_work(
        data, Identity.generate(), title=title, author="Ana Autora",
        format=fmt, license="Public domain")
    return Reader(node), record


def long_text():
    paragraph = ("Era uma vez uma biblioteca que guardava livros "
                 "inteiros, do comeco ao fim, sem cortar nada. " * 20
                 + "\n\n")
    text = paragraph * (1_470_021 // len(paragraph) + 1)
    return text + "E assim termina: ZUMBIDOFINALISSIMO\n"


def total_parts(first):
    return int(re.search(r"Part 1 of (\d+)", first).group(1))


def test_a_part_past_the_end_names_the_ask_and_the_book():
    reader, record = shelf(long_text().encode())
    total = total_parts(reader.read_page(record.work_id).decode())
    assert total > 2
    page = reader.read_page(record.work_id, part=999).decode()
    assert f"Part {total} of {total}" in page
    assert "ZUMBIDOFINALISSIMO" in page
    assert (f"You asked for part 999, but this book has only "
            f"{total} parts — you are on the last part "
            f"(part {total}).") in page


def test_part_zero_names_the_first_part():
    reader, record = shelf(long_text().encode())
    total = total_parts(reader.read_page(record.work_id).decode())
    page = reader.read_page(record.work_id, part=0).decode()
    assert f"Part 1 of {total}" in page
    assert ("You asked for part 0, but a book's parts start "
            f"at 1 — you are on the first part (part 1 of "
            f"{total}).") in page


def test_a_part_ask_that_is_not_a_number_is_named():
    reader, record = shelf(long_text().encode())
    total = total_parts(reader.read_page(record.work_id).decode())
    for ask in ("abc", "-1", "2.5"):
        page = reader.read_page(
            record.work_id, part_ask=ask).decode()
        assert f"Part 1 of {total}" in page
        assert (f"You asked for part “{ask}”, but a book's "
                f"parts are numbered from 1 — you are on the "
                f"first part (part 1 of {total}).") in page


def test_a_part_ask_is_escaped_and_bounded():
    reader, record = shelf(long_text().encode())
    page = reader.read_page(
        record.work_id, part_ask="<script>" + "x" * 100).decode()
    assert "<script>" not in page
    assert "&lt;script&gt;" in page
    assert "x" * 60 not in page


def test_an_in_range_part_says_nothing():
    reader, record = shelf(long_text().encode())
    total = total_parts(reader.read_page(record.work_id).decode())
    for part in (1, 2, total):
        page = reader.read_page(record.work_id, part=part).decode()
        assert "You asked for part" not in page
    first = reader.read_page(record.work_id).decode()
    assert "You asked for part" not in first


def test_a_one_part_book_names_an_out_of_range_ask():
    reader, record = shelf("Um livro curto e inteiro.\n".encode(),
                           title="Livro Curto")
    page = reader.read_page(record.work_id, part=5).decode()
    assert "Um livro curto e inteiro." in page
    assert ("You asked for part 5, but this book has only "
            "1 part — you are on the last part (part 1).") in page


def small_epub():
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            '<?xml version="1.0"?>'
            '<container version="1.0" '
            'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="OEBPS/content.opf" '
            'media-type="application/oebps-package+xml"/></rootfiles>'
            '</container>')
        archive.writestr(
            "OEBPS/content.opf",
            '<?xml version="1.0"?>'
            '<package xmlns="http://www.idpf.org/2007/opf" '
            'unique-identifier="id" version="2.0">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
            '<dc:title>Livro Curto</dc:title>'
            '<dc:creator>Ana Autora</dc:creator>'
            '<dc:language>pt</dc:language>'
            '<dc:identifier id="id">x</dc:identifier></metadata>'
            '<manifest><item id="c1" href="c1.xhtml" '
            'media-type="application/xhtml+xml"/></manifest>'
            '<spine><itemref idref="c1"/></spine></package>')
        archive.writestr(
            "OEBPS/c1.xhtml",
            '<?xml version="1.0"?>'
            '<html xmlns="http://www.w3.org/1999/xhtml"><body>'
            '<p>Um capitulo curto e inteiro.</p></body></html>')
    return buffer.getvalue()


def test_the_epub_reading_names_an_out_of_range_ask():
    reader, record = shelf(small_epub(), fmt="epub")
    page = reader.read_page(record.work_id, part=5).decode()
    assert "Um capitulo curto e inteiro." in page
    assert ("You asked for part 5, but this book has only "
            "1 part — you are on the last part (part 1).") in page


def test_the_notice_speaks_portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")
    reader, record = shelf(long_text().encode())
    first = reader.read_page(record.work_id).decode()
    total = int(re.search(r"Parte 1 de (\d+)", first).group(1))
    page = reader.read_page(record.work_id, part=999).decode()
    assert (f"Você pediu a parte 999, mas este livro tem só "
            f"{total} partes — você está na última parte "
            f"(parte {total}).") in page
    zero = reader.read_page(record.work_id, part=0).decode()
    assert ("Você pediu a parte 0, mas as partes de um livro "
            "começam em 1 — você está na primeira parte "
            f"(parte 1 de {total}).") in zero
    words = reader.read_page(
        record.work_id, part_ask="abc").decode()
    assert ("Você pediu a parte “abc”, mas as partes de um "
            "livro são numeradas a partir de 1 — você está na "
            f"primeira parte (parte 1 de {total}).") in words
