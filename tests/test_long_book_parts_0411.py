"""A long book can be read to the end, in parts.

Reproduced on the exact published 0.4.10 as a user: a 1,470,021-byte
TXT stopped at about a million characters with only "shown in part;
download..." under it, an eight-chapter EPUB of some three million
characters never showed its eighth chapter, and a full-text search
that found a word near the end led to the cut page without it. The
per-page character cap was bounding the book instead of the page.

Now the whole showing renders (the extractors' own bounds raised
past the longest real novels, still hard bounds) and is split into
reading parts under the same per-page cap, at the book's own
boundaries, with plain previous/next navigation. The chapter index,
the book's own links, a saved place, and a searched passage all lead
to the part that really carries them; a book that fits one page is
unchanged; a part asked for badly clamps instead of erroring.
"""

import io
import re
import time
import zipfile

from cypherlibrary import Identity, Node
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader

FINAL = "ZUMBIDOFINALISSIMO"


def total_parts(first, pattern=r"Part 1 of (\d+)"):
    """The number of parts the first page's own navigation states."""
    return int(re.search(pattern, first).group(1))


def shelf(data, fmt="txt", title="Livro Longo"):
    node = Node(name="parts-0411")
    record = node.add_work(
        data, Identity.generate(), title=title, author="Ana Autora",
        format=fmt, license="Public domain")
    return Reader(node), record


def long_text():
    paragraph = ("Era uma vez uma biblioteca que guardava livros "
                 "inteiros, do comeco ao fim, sem cortar nada. " * 20
                 + "\n\n")
    text = paragraph * (1_470_021 // len(paragraph) + 1)
    return text + f"E assim termina: {FINAL} <script>nao()</script>\n"


def test_a_long_text_reads_to_its_last_word_in_parts():
    reader, record = shelf(long_text().encode())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first)
    assert total > 2  # some 1.47 million characters, capped pages
    assert "Next part" in first and "?parte=2" in first
    assert FINAL not in first
    assert "Shown in part" not in first
    last = reader.read_page(record.work_id, part=total).decode()
    assert f"Part {total} of {total}" in last and "Previous part" in last
    assert FINAL in last
    # The book's words stay escaped, in the last part too.
    assert "<script>nao()" not in last and "&lt;script&gt;" in last
    # The per-page cap still bounds every part's book text (the
    # reading places' small buttons between the stretches are
    # chrome, as an EPUB chapter's are, and are not the book).
    for page in (first, last):
        stretches = re.findall(
            r"<pre[^>]*>(.*?)</pre>", page, re.DOTALL)
        assert stretches
        assert sum(len(stretch) for stretch in stretches) \
            <= reader_module.MAX_READ_CHARS + 100


def test_a_bad_part_number_clamps_instead_of_erroring():
    reader, record = shelf(long_text().encode())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first)
    past = reader.read_page(record.work_id, part=999).decode()
    assert f"Part {total} of {total}" in past and FINAL in past
    before = reader.read_page(record.work_id, part=0).decode()
    assert f"Part 1 of {total}" in before


def search_inside_until_done(reader, query):
    """The results page, however long the search takes.

    A search inside the books that outlives the grace answers
    with its state page and finishes in the background, exactly
    as it should on a slow or busy computer -- so a test that
    read the first answer as the results passed on an idle
    machine and failed under load, for no defect at all. This
    follows the search the way a person does: the state page
    names where the search stands, and asking there again is
    what the page's own updating does, until the answer is no
    longer a state page. The deadline only keeps a search that
    truly never finishes from hanging the suite; it is not a
    speed claim, and no assertion below is softened by it."""
    page = reader.search(query, full_text=True).decode()
    deadline = time.monotonic() + 300
    while True:
        standing = re.search(r"/searching/([A-Za-z0-9_-]+)", page)
        if standing is None:
            return page
        assert time.monotonic() < deadline, \
            "the search inside the books never finished"
        time.sleep(0.05)
        answered = reader.full_text_search_status(standing.group(1))
        assert answered is not None, \
            "the state page named a search that is not there"
        page = answered.decode()


def test_search_leads_to_the_part_with_the_passage(monkeypatch):
    reader, record = shelf(long_text().encode())
    # No grace at all: the slow-search path is taken on purpose,
    # on every machine, instead of only when the computer happens
    # to be busy -- and the results still have to be the results.
    monkeypatch.setattr(reader_module,
                        "FULL_TEXT_SEARCH_GRACE_SECONDS", 0.0)
    results = search_inside_until_done(reader, FINAL)
    assert "Read in the part with this passage" in results
    assert f"achar={FINAL}" in results
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first)
    opened = reader.read_page(record.work_id, find=FINAL).decode()
    assert f"Part {total} of {total}" in opened and FINAL in opened
    # A passage no part carries opens the book normally.
    missing = reader.read_page(
        record.work_id, find="PALAVRAQUEINEXISTE").decode()
    assert f"Part 1 of {total}" in missing


def test_a_short_book_has_no_parts_chrome():
    reader, record = shelf("Um livro curto e inteiro.\n".encode())
    page = reader.read_page(record.work_id).decode()
    assert "Um livro curto e inteiro." in page
    assert '<nav class="reading-parts"' not in page and "Part 1 of" not in page


def test_the_parts_speak_portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader, record = shelf(long_text().encode())
    page = reader.read_page(record.work_id).decode()
    total = total_parts(page, r"Parte 1 de (\d+)")
    assert total > 2
    for words in (f"Parte 1 de {total}", "Próxima parte",
                  "você lê ele em partes",
                  "sem nada cortado no final"):
        assert words in page, words
    last = reader.read_page(record.work_id, part=total).decode()
    assert "Parte anterior" in last and FINAL in last


CONTAINER = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf"
    media-type="application/oebps-package+xml"/></rootfiles>
</container>"""

NAMES = ["Um", "Dois", "Tres", "Quatro", "Cinco", "Seis", "Sete", "Oito"]


def long_epub():
    paragraph = ("<p>" + "A historia segue longa e inteira, "
                 "capitulo apos capitulo, sem perder o fio. " * 40
                 + "</p>")
    chapters = []
    for number, name in enumerate(NAMES, 1):
        ending = f"<p>O fecho de tudo: {FINAL}.</p>" if number == 8 else ""
        chapters.append((
            f"c{number}", f"cap{number}.xhtml",
            '<?xml version="1.0" encoding="utf-8"?>'
            '<html xmlns="http://www.w3.org/1999/xhtml">'
            f"<head><title>Capitulo {name}</title></head><body>"
            f"<h4>Capitulo {name} da historia</h4>" + paragraph * 200 + ending
            + "</body></html>"))
    manifest = "".join(
        f'<item id="{cid}" href="{href}" '
        'media-type="application/xhtml+xml"/>'
        for cid, href, _ in chapters)
    spine = "".join(f'<itemref idref="{cid}"/>' for cid, _, _ in chapters)
    opf = f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>Romance Longo</dc:title></metadata>
  <manifest>{manifest}</manifest><spine>{spine}</spine>
</package>"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", CONTAINER)
        archive.writestr("OEBPS/content.opf", opf)
        for _, href, content in chapters:
            archive.writestr("OEBPS/" + href, content)
    return buffer.getvalue()


def test_an_eight_chapter_epub_reaches_its_eighth_chapter():
    reader, record = shelf(long_epub(), fmt="epub",
                           title="Romance Longo")
    first = reader.read_page(record.work_id).decode()
    total = int(re.search(r"Part 1 of (\d+)", first).group(1))
    assert total >= 3  # some three million characters, capped pages
    assert FINAL not in first
    # The index on the first part promises the late chapter and
    # leads to the part that carries it.
    assert "Capitulo Oito" in first
    assert re.search(r'href="/read/[^"]+\?parte=\d+#titulo-\d+"', first)
    last = reader.read_page(record.work_id, part=total).decode()
    assert FINAL in last
    # Asking the index for the last chapter lands in its part.
    anchor, _page = reader.chapter_jump(record.work_id, "Oito")
    assert anchor
    where = reader.read_part_for_anchor(record.work_id, anchor)
    assert where and where > 1
    landed = reader.read_page(record.work_id, part=where).decode()
    assert f'id="{anchor}"' in landed
    # A saved place in a late chapter continues in that part.
    reader.mark_chapter(record.work_id, anchor)
    continued = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert 'id="continuar"' in continued
    assert f'id="{anchor}"' in continued
    # And a searched passage near the end opens its part.
    found = reader.read_page(record.work_id, find=FINAL).decode()
    assert FINAL in found


def _pdf(pages):
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    kids = []
    for number, text in enumerate(pages, 1):
        page_obj, content_obj = 10 + (number - 1) * 2, 11 + (number - 1) * 2
        kids.append(b"%d 0 R" % page_obj)
        objects[page_obj] = (
            b"<< /Type /Page /Parent 2 0 R /Contents %d 0 R "
            b"/Resources << /Font << /F1 3 0 R >> >> >>" % content_obj)
        content = b"BT /F1 12 Tf (" + text.encode() + b") Tj ET"
        objects[content_obj] = (
            b"<< /Length %d >>" % len(content), content)
    objects[2] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (
        b" ".join(kids), len(pages))
    out = [b"%PDF-1.7\n"]
    for number in sorted(objects):
        value = objects[number]
        out.append(b"%d 0 obj\n" % number)
        if isinstance(value, tuple):
            out.append(value[0] + b"\nstream\n" + value[1]
                       + b"\nendstream\n")
        else:
            out.append(value + b"\n")
        out.append(b"endobj\n")
    out.append(b"trailer\n<< /Root 1 0 R >>\n%%EOF\n")
    return b"".join(out)


def test_a_long_pdf_splits_at_its_pages(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 2000)
    pages = [f"Pagina {n} " + "palavras da pagina " * 30
             for n in range(1, 11)]
    pages[-1] += f" {FINAL}"
    reader, record = shelf(_pdf(pages), fmt="pdf", title="PDF Longo")
    first = reader.read_page(record.work_id).decode()
    total = int(re.search(r"Part 1 of (\d+)", first).group(1))
    assert total > 1 and FINAL not in first
    last = reader.read_page(record.work_id, part=total).decode()
    assert FINAL in last and 'id="page-10"' in last
