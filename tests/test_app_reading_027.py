"""Reading a classic in the installed app: book first, real index.

The bundled classics come from a public-domain source edition whose
EPUBs open with English boilerplate, close with a full license, and
split the spine into auto-sized chunks with artifact titles
("Cover", a random mid-book heading, the license). The reader used
to show all of that as the book's contents and chapter titles, so
the book itself started screens down. Now, on a strict detection
(the source's own START marker early in the book, with its opening
"This eBook is for the use of anyone" note before it), the opening
notes and the license move whole to a collapsed "Source and rights"
section at the end, the chunk titles go away (their anchors stay),
and the index is built from the headings the book itself carries.
A book that merely talks about that source is not mangled, a book
with too few headings keeps the plain spine contents, and saved
progress shows at the top with an honestly approximate way back in.
Presentation only: the verified bytes never change.
"""

import io
import re
import zipfile

from cypherlibrary import Identity, Node
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader

CONTAINER = """<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
  <rootfiles><rootfile full-path="OEBPS/content.opf"
    media-type="application/oebps-package+xml"/></rootfiles>
</container>"""


def make_book(chapters):
    manifest = "".join(
        f'<item id="{cid}" href="{href}" '
        'media-type="application/xhtml+xml"/>'
        for cid, href, _ in chapters
    )
    spine = "".join(
        f'<itemref idref="{cid}"/>' for cid, _, _ in chapters)
    opf = f"""<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0">
  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>Meu Livro</dc:title></metadata>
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


def chapter(title, body):
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<html xmlns="http://www.w3.org/1999/xhtml">'
        f"<head><title>{title}</title></head><body>{body}</body></html>"
    )


def read(data, *, title="Meu Livro", author="Ana Autora",
         progress=None, **ask):
    node = Node(name="reading-027")
    record = node.add_work(
        data, Identity.generate(), title=title, author=author,
        format="epub", license="Public domain")
    reader = Reader(node)
    if progress is not None:
        reader.reading.set(record.work_id, *progress)
    return reader.read_page(record.work_id, **ask).decode()


SOURCE_BOOK = make_book([
    ("c0", "cover.xhtml", chapter(
        "Cover", "<p>CAPA-SENTINELA</p>")),
    ("c1", "body1.xhtml", chapter(
        "The Project Gutenberg eBook of Meu Livro",
        "<p>This eBook is for the use of anyone anywhere in the "
        "United States and most other parts of the world.</p>"
        "<p>Title: Meu Livro</p><p>Author: Ana Autora</p>"
        "<p>Credits: CREDITOS-SENTINELA</p>"
        "<p>*** START OF THE PROJECT GUTENBERG EBOOK "
        "MEU LIVRO ***</p>"
        "<h1>Meu Livro</h1><h3>por</h3><h2>Ana Autora</h2>"
        "<h4>....</h4>"
        "<h4>Capítulo Um</h4><p>ABERTURA-DO-LIVRO, a história "
        "começa aqui.</p>"
        "<h4>Capítulo Dois</h4><h4>Capítulo Dois</h4>"
        "<p>MEIO-DO-LIVRO, a história segue.</p>")),
    ("c2", "body2.xhtml", chapter(
        "a história segue",
        "<h4>Capítulo Três</h4><p>FECHO-DO-LIVRO, fim.</p>"
        "<p>*** END OF THE PROJECT GUTENBERG EBOOK MEU LIVRO *** "
        "Updated editions will replace the previous one.</p>"
        "<h2>THE FULL PROJECT GUTENBERG™ LICENSE</h2>"
        "<p>LICENCA-SENTINELA, os termos inteiros.</p>")),
])


def _region(page, opening):
    start = page.index(opening)
    return page[start:page.index("</details>", start)]


def test_source_boilerplate_moves_whole_to_the_end():
    page = read(SOURCE_BOOK)
    source_at = page.index('<details class="source-rights">')
    before, source = page[:source_at], page[source_at:]
    # The book itself, in order, before the source section.
    for sentinel in ("ABERTURA-DO-LIVRO", "MEIO-DO-LIVRO",
                     "FECHO-DO-LIVRO"):
        assert sentinel in before
        assert page.count(sentinel) == 1
    assert (before.index("ABERTURA-DO-LIVRO")
            < before.index("MEIO-DO-LIVRO")
            < before.index("FECHO-DO-LIVRO"))
    # Opening notes and license: only inside the collapsed section
    # at the end, nothing dropped, nothing shown twice.
    for sentinel in (
            "CAPA-SENTINELA", "This eBook is for the use of anyone",
            "CREDITOS-SENTINELA",
            "*** START OF THE PROJECT GUTENBERG EBOOK MEU LIVRO ***",
            "*** END OF THE PROJECT GUTENBERG EBOOK MEU LIVRO ***",
            "THE FULL PROJECT GUTENBERG™ LICENSE",
            "LICENCA-SENTINELA"):
        assert sentinel not in before, sentinel
        assert sentinel in source, sentinel
        assert page.count(sentinel) == 1, sentinel
    assert "Source and rights" in source
    # The auto-split chunk titles are gone; their anchors stay, so
    # the book's own internal links still land somewhere real.
    assert '<h2 id="chapter-' not in page
    assert ">Cover<" not in page
    for position in range(3):
        assert f'id="chapter-{position}"' in page


def test_index_is_the_books_own_headings():
    page = read(SOURCE_BOOK)
    index = _region(page, '<details class="book-index">')
    # Honest count (the consecutive duplicate counts once) and the
    # old-edition caveat, near the top, before the book text.
    assert "3 parts and chapters" in index
    assert "mark only part of the chapters" in index
    assert page.index("book-index") < page.index("ABERTURA-DO-LIVRO")
    for heading in ("Capítulo Um", "Capítulo Dois", "Capítulo Três"):
        assert heading in index
    # Title page furniture is not a chapter.
    for furniture in ("....", ">por<", "Meu Livro", "Ana Autora",
                      "LICENSE"):
        assert furniture not in index, furniture
    # No spine contents beside the real index, and every index link
    # resolves to an anchor the page actually carries.
    assert '<h2 class="reading-contents">Contents</h2>' not in page
    anchors = re.findall(r'href="#(titulo-[0-9]+)"', index)
    assert len(anchors) == 3
    for anchor in anchors:
        assert f'id="{anchor}"' in page


def test_a_book_merely_discussing_the_source_is_not_mangled():
    # The START marker quoted in prose, without the source's own
    # opening note before it: not a source edition, so nothing
    # moves and the spine keeps its titles.
    data = make_book([
        ("c1", "um.xhtml", chapter(
            "Um",
            "<p>Este ensaio fala do Project Gutenberg e cita a "
            "marca dele:</p>"
            "<p>*** START OF THE PROJECT GUTENBERG EBOOK "
            "EXEMPLO ***</p><p>DEPOIS-DA-CITACAO</p>")),
        ("c2", "dois.xhtml", chapter(
            "Dois", "<p>FIM-DO-ENSAIO</p>")),
    ])
    page = read(data, title="Ensaio")
    assert "source-rights" not in page.split("</style>", 1)[1]
    assert '<h2 class="reading-contents">Contents</h2>' in page
    assert '<h2 id="chapter-0">' in page
    assert (page.index("cita a marca")
            < page.index("DEPOIS-DA-CITACAO")
            < page.index("FIM-DO-ENSAIO"))


def test_too_few_headings_keeps_the_spine_contents():
    data = make_book([
        ("c1", "um.xhtml", chapter(
            "Um", "<p>Abre.</p><h3>Só Um Título</h3><p>Texto.</p>")),
        ("c2", "dois.xhtml", chapter(
            "Dois", "<p>Segue.</p><h3>Outro Título</h3><p>Fim.</p>")),
    ])
    page = read(data)
    assert '<h2 class="reading-contents">Contents</h2>' in page
    assert '<a href="#chapter-0">Um</a>' in page
    assert '<a href="#chapter-1">Dois</a>' in page
    assert '<details class="book-index">' not in page


def _four_parts():
    body = "<p>Inicio.</p>" + "".join(
        f"<h3>Parte {n}</h3><p>{'texto ' * 200}</p>"
        for n in (1, 2, 3, 4))
    return make_book([("c1", "livro.xhtml", chapter("Livro", body))])


def test_progress_strip_and_approximate_continue():
    page = read(_four_parts(),
                progress=("reading", 60, "parei na feira"))
    strip_at = page.index('class="reading-strip"')
    strip = page[strip_at:page.index("</p>", strip_at)]
    # At the top, before the book; percent, status, and the note,
    # kept only on this machine.
    assert strip_at < page.index("<article")
    assert "60%" in strip and "reading" in strip
    assert "parei na feira" in strip
    assert "Kept only on this machine" in strip
    # 60% of the characters falls inside part 3 (the parts are
    # equal), so the way back in is part 3's heading — labelled
    # approximate, because the percent was typed, not tracked.
    assert '<a href="#titulo-3">' in strip
    assert "Parte 3" in strip
    assert "approximate" in strip
    assert "you typed" in strip
    assert 'id="titulo-3"' in page


def test_no_entry_no_strip_and_finished_offers_no_continue():
    assert 'class="reading-strip"' not in read(_four_parts())
    page = read(_four_parts(), progress=("finished", 100, ""))
    strip_at = page.index('class="reading-strip"')
    strip = page[strip_at:page.index("</p>", strip_at)]
    assert "100%" in strip
    assert "titulo-" not in strip


def test_progress_strip_on_a_plain_text_work():
    node = Node(name="reading-027-txt")
    record = node.add_work(
        "Era uma vez.\n".encode(), Identity.generate(),
        title="Texto", format=".txt", license="CC0")
    reader = Reader(node)
    reader.reading.set(record.work_id, "reading", 25, "capítulo 2")
    page = reader.read_page(record.work_id).decode()
    strip_at = page.index('class="reading-strip"')
    assert strip_at < page.index("<article")
    assert "25%" in page[strip_at:page.index("</p>", strip_at)]


def test_hostile_heading_text_is_escaped_in_index_and_strip():
    body = ("<p>Abre.</p>"
            "<h3>Cap &lt;script&gt;alert(1)&lt;/script&gt;</h3>"
            f"<p>{'texto ' * 200}</p>"
            "<h3>Segundo</h3>" f"<p>{'texto ' * 200}</p>"
            "<h3>Terceiro</h3><p>Fim.</p>")
    data = make_book([("c1", "livro.xhtml", chapter("Livro", body))])
    page = read(data, progress=("reading", 10, ""))
    assert "<script" not in page
    index = _region(page, '<details class="book-index">')
    assert "Cap &lt;script&gt;alert(1)&lt;/script&gt;" in index
    strip_at = page.index('class="reading-strip"')
    assert "&lt;script&gt;" in page[strip_at:page.index("</p>",
                                                         strip_at)]


def test_source_edition_with_too_few_headings_gets_no_fake_list():
    data = make_book([
        ("c0", "cover.xhtml", chapter("Cover", "<p>Capa.</p>")),
        ("c1", "body.xhtml", chapter(
            "The Project Gutenberg eBook of Curto",
            "<p>This eBook is for the use of anyone anywhere.</p>"
            "<p>*** START OF THE PROJECT GUTENBERG EBOOK "
            "CURTO ***</p>"
            "<h4>Único Título</h4><p>O-LIVRO-CURTO inteiro.</p>"
            "<p>*** END OF THE PROJECT GUTENBERG EBOOK CURTO *** "
            "Updated editions will replace the previous one.</p>"
            "<p>LICENCA-CURTA</p>")),
    ])
    page = read(data, title="Curto")
    # Neither a fake index nor the artifact chunk titles back; the
    # book still comes first and the license still closes it.
    assert '<details class="book-index">' not in page
    assert '<h2 class="reading-contents">Contents</h2>' not in page
    assert ">Cover<" not in page
    assert page.index("O-LIVRO-CURTO") < page.index("LICENCA-CURTA")


def test_a_long_book_serves_the_book_first_in_parts(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 4000)
    body = ("<p>This eBook is for the use of anyone anywhere.</p>"
            "<p>*** START OF THE PROJECT GUTENBERG EBOOK "
            "LONGO ***</p>"
            + "".join(
                f"<h4>Capítulo {n}</h4><p>{'texto ' * 200}</p>"
                for n in range(1, 7))
            + "<p>*** END OF THE PROJECT GUTENBERG EBOOK LONGO *** "
              "Updated editions will replace the previous one.</p>"
              "<p>LICENCA-LONGA</p>")
    data = make_book([("c1", "longo.xhtml", chapter("Longo", body))])
    page = read(data, title="Longo")
    # Since 0.4.11 the cap bounds the page, not the book: the book
    # reads in parts, the license closes the last part instead of
    # eating the first page's room or being lost, and every index
    # entry leads to a part that carries its heading.
    total = int(re.search(r"Part 1 of (\d+)", page).group(1))
    assert total > 1 and "Shown in part" not in page
    assert "LICENCA-LONGA" not in page
    assert "LICENCA-LONGA" in read(data, title="Longo", part=total)
    index = _region(page, '<details class="book-index">')
    for anchor in re.findall(r'href="#(titulo-[0-9]+)"', index):
        assert f'id="{anchor}"' in page
    for where, anchor in re.findall(
            r'href="/read/[^"]+\?parte=(\d+)#(titulo-[0-9]+)"', index):
        assert f'id="{anchor}"' in read(
            data, title="Longo", part=int(where))


def test_the_new_chrome_speaks_portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    page = read(SOURCE_BOOK, progress=("reading", 50, "no meio"))
    for words in ("Fonte e direitos", "Índice do livro",
                  "partes e capítulos",
                  "marcam só parte dos capítulos",
                  "Continuar de onde você parou (aproximado)",
                  "que você digitou",
                  "Guardado só nesta máquina"):
        assert words in page, words
    for leftover in ("Source and rights", "Book index",
                     "Continue from where you stopped"):
        assert leftover not in page
