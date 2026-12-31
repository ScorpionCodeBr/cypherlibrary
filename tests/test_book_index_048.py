"""The book index tells the chapter, and a link lands where it points.

Reproduced on the exact 0.4.7 showing of the bundled
Memorias Posthumas de Braz Cubas: the edition's own contents
links I...CLX collapsed into seven file anchors, so CLX landed
near CAPITULO CXL, twenty chapters early; LIV's own index carried
the chapter titles with no numeral (the body states
``CAPITULO CXXIX`` in a heading of its own, right before the
title), title-page furniture as chapters, and no way to ask for
chapter 55. A link whose fragment is knowable now lands on the
block that carries it, under a name this reader generated; a
fragment that is not knowable -- absent, duplicated, or past the
display budget -- reads as plain text, because a wrong link is
worse than none. A fragment-less file link still jumps to that
chapter's start, as it always did.
"""

import http.client
import json
import re

import pytest

from cypherlibrary import (
    Identity, Node, rendercache, serve_reader_in_thread)
from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
from cypherlibrary.reader import Reader
from cypherlibrary.rendercache import RenderCache, context_digest

from test_epub_links import chapter, make_book


def shelf(data, *, title="Livro com Indice", author="Ana Autora"):
    node = Node(name="book-index-048")
    record = node.add_work(
        data, Identity.generate(), title=title, author=author,
        format="epub", license="Public domain")
    return Reader(node), record


def _plain(markup):
    return re.sub(r"<[^>]+>", "", markup).strip()


def link_href(page, words):
    """The href of the link whose words are exactly ``words``."""
    found = [href for href, inner in re.findall(
        r'<a href="([^"]+)">(.*?)</a>', page, re.S)
        if _plain(inner) == words]
    assert len(found) == 1, (words, found)
    return found[0]


def no_link(page, words):
    return not [inner for _href, inner in re.findall(
        r'<a href="([^"]+)">(.*?)</a>', page, re.S)
        if _plain(inner) == words]


def index_of(page):
    start = page.index('<details class="book-index">')
    return page[start:page.index("</details>", start)]


def index_labels(page):
    # An index entry leads to its chapter's part: in the part
    # that carries the chapter it stays a plain fragment, from
    # any other part it is a ``?parte=<n>#titulo-<k>`` link.
    # Either way the entry's anchor is the chapter's.
    return [_plain(inner) for _href, inner in re.findall(
        r'<li class="lvl-[0-9]"><a href="(?:[^"]*\?parte=[0-9]+)?'
        r'#(titulo-[0-9]+)">(.*?)</a>',
        index_of(page), re.S)]


def all_pages(reader, work_id):
    """Every reading part of a long book, in order: the first
    part's navigation names them all (``?parte=<n>`` up to the
    total), and each part is fetched through the reader exactly
    as a person following that navigation would."""
    first = reader.read_page(work_id).decode()
    total = max((int(number) for number in
                 re.findall(r"\?parte=(\d+)", first)), default=1)
    return [first] + [
        reader.read_page(work_id, part=number).decode()
        for number in range(2, total + 1)]


def link_across_pages(pages, words):
    """(source part, href) of the one link whose words are
    exactly ``words``, wherever in the book it stands."""
    found = [(number, href)
             for number, source in enumerate(pages, 1)
             for href, inner in re.findall(
                 r'<a href="([^"]+)">(.*?)</a>', source, re.S)
             if _plain(inner) == words]
    assert len(found) == 1, (words, found)
    return found[0]


def landed_at(pages, source_part, href):
    """(page, anchor) an in-book href leads to: a plain fragment
    stays in its own part; a ``?parte=<n>#anchor`` href leads to
    the part it names, which is the page the anchor check must
    read."""
    part_link = re.fullmatch(r"/read/[^?]+\?parte=(\d+)#(.+)", href)
    if part_link:
        return pages[int(part_link.group(1)) - 1], part_link.group(2)
    assert href.startswith("#"), href
    return pages[source_part - 1], href[1:]


def at_anchor(page, anchor, span=400):
    # The "Mark here" control assembled under a chapter title is
    # the reader's, not the book's; the span still measures how
    # close the book's own words stand to their anchor.
    page = re.sub(r'<form class="mark-here".*?</form>', "", page,
                  flags=re.S)
    page = re.sub(r'<p class="mark-here">.*?</p>', "", page,
                  flags=re.S)
    at = page.index(f'id="{anchor}"')
    return page[at:at + span]


LINKED = make_book([
    ("c1", "cap1.xhtml", chapter(
        "Um",
        "<h1>Um</h1>"
        '<p>Veja <a href="#nota1">a nota</a>, '
        '<a href="cap2.xhtml#meio">o meio</a>, '
        '<a href="cap2.xhtml#ausente">o ausente</a>, '
        '<a href="cap2.xhtml">o arquivo</a>, '
        '<a href="cap2.xhtml#titulo2">o titulo</a>, '
        '<a href="cap2.xhtml#secao">a secao</a> e '
        '<a href="https://example.invalid/x">o fora</a>.</p>'
        '<p id="nota1">1. A nota certa.</p>')),
    ("c2", "cap2.xhtml", chapter(
        "Dois",
        '<h1 id="titulo2">Dois</h1>'
        "<p>Comeco do segundo arquivo, longe do meio.</p>"
        '<div id="secao"><h4>Secao do meio</h4>'
        "<p>Texto da secao.</p></div>"
        '<h5><a id="meio">CAPITULO IX</a></h5>'
        "<h4>O meio certo</h4><p>Fim.</p>")),
])


def test_a_fragment_lands_on_the_block_that_carries_it():
    reader, record = shelf(LINKED)
    page = reader.read_page(record.work_id).decode()
    note = link_href(page, "a nota")
    assert re.fullmatch(r"#alvo-[0-9]+", note), note
    assert "A nota certa" in at_anchor(page, note[1:])
    middle = link_href(page, "o meio")
    assert re.fullmatch(r"#alvo-[0-9]+", middle), middle
    landed = at_anchor(page, middle[1:])
    assert "CAPITULO IX" in landed and "O meio certo" in landed
    # A container's own name lands on its first block.
    section = link_href(page, "a secao")
    assert "Secao do meio" in at_anchor(page, section[1:])
    assert len({note, middle, section}) == 3
    # A fragment the book does not carry is words only: pointing
    # at the file's start would be a wrong link wearing a right
    # one's clothes. Outside the book stays words too.
    assert no_link(page, "o ausente")
    assert no_link(page, "o fora")
    assert "example.invalid" not in page
    # What worked keeps working: a fragment-less file link jumps
    # to that chapter, and a name on the dropped title heading
    # is that chapter's start, exactly.
    assert link_href(page, "o arquivo") == "#chapter-1"
    assert link_href(page, "o titulo") == "#chapter-1"
    assert "<script" not in page


def test_hostile_and_duplicate_fragments_never_inject_or_guess():
    data = make_book([("c1", "cap1.xhtml", chapter(
        "Um",
        "<h1>Um</h1>"
        '<p><a href="#a%22b">aspas</a> '
        '<a href="#dup">duplicado</a> '
        '<a href="#%3Cscript%3Ealert(1)%3C/script%3E">roteiro</a> '
        '<a href="#nota">certo</a></p>'
        '<p id="a&quot;b">ALVO-ASPAS</p>'
        '<p id="dup">primeiro duplicado</p>'
        '<p id="dup">segundo duplicado</p>'
        '<p id="nota">ALVO-CERTO</p>'))])
    reader, record = shelf(data)
    page = reader.read_page(record.work_id).decode()
    # The book's own names never reach the page; only names this
    # reader generated do, so a quote in a name cannot break out
    # of an attribute.
    quotes = link_href(page, "aspas")
    assert re.fullmatch(r"#alvo-[0-9]+", quotes)
    assert "ALVO-ASPAS" in at_anchor(page, quotes[1:])
    assert 'a"b' not in page and "<script" not in page
    # One name on two blocks names neither of them honestly.
    assert no_link(page, "duplicado")
    assert no_link(page, "roteiro")
    assert "ALVO-CERTO" in at_anchor(
        page, link_href(page, "certo")[1:])


def test_a_sloppy_html_chapter_keeps_its_places():
    sloppy = (
        "<html><head><title>Um</title></head><body><h1>Um</h1>"
        '<p>Veja <a href="#fim">o fim</a> e '
        '<a href="#nada">o nada</a>.'
        "<p>Meio sem fechar"
        '<p id="fim">O FIM CERTO'
        "</body></html>")
    reader, record = shelf(make_book([("c1", "cap1.xhtml", sloppy)]))
    page = reader.read_page(record.work_id).decode()
    assert "O FIM CERTO" in at_anchor(
        page, link_href(page, "o fim")[1:])
    assert no_link(page, "o nada")


def test_a_target_past_one_page_leads_to_its_part(monkeypatch):
    from cypherlibrary import reader as reader_module
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 600)
    data = make_book([("c1", "cap1.xhtml", chapter(
        "Um",
        "<h1>Um</h1>"
        '<p><a href="#cedo">cedo</a> <a href="#tarde">tarde</a></p>'
        '<p id="cedo">ALVO-CEDO</p>'
        f"<p>{'texto ' * 300}</p>"
        '<p id="tarde">ALVO-TARDE</p>'))])
    reader, record = shelf(data)
    page = reader.read_page(record.work_id).decode()
    assert "ALVO-TARDE" not in page
    assert "ALVO-CEDO" in at_anchor(
        page, link_href(page, "cedo")[1:])
    # Since 0.4.11 the cap bounds the page, not the book: the late
    # target lives in a later part and the book's own link leads
    # there -- never an anchor the part does not carry, and never
    # words only for a place the book really has.
    href = link_href(page, "tarde")
    where, anchor = re.fullmatch(
        r"/read/[^?]+\?parte=(\d+)#(alvo-[0-9]+)", href).groups()
    landed = reader.read_page(
        record.work_id, part=int(where)).decode()
    assert "ALVO-TARDE" in at_anchor(landed, anchor)
    for same in re.findall(r'href="#(alvo-[0-9]+)"', page):
        assert f'id="{same}"' in page


INDEXED = make_book([("c1", "livro.xhtml", chapter(
    "Livro",
    "<p>Abre o livro.</p>"
    "<h5>CAPITULO I</h5><h4>A abertura</h4><p>Texto um.</p>"
    "<h3>Capítulo 12</h3><h4>O meio da feira</h4><p>Texto doze.</p>"
    "<p>Capítulo 13</p><h4>Depois da feira</h4><p>Texto treze.</p>"
    "<h5>CAPITULO XIV</h5><h4>..........</h4><p>Texto catorze.</p>"
    "<h4>Sem numero nenhum</h4><p>Texto solto.</p>"
    "<h3>Parte 12</h3><p>Texto da parte.</p>"))])


def test_the_index_carries_the_numeral_the_body_states():
    reader, record = shelf(INDEXED)
    page = reader.read_page(record.work_id).decode()
    assert index_labels(page) == [
        "CAPITULO I — A abertura",
        "Capítulo 12 — O meio da feira",
        "Capítulo 13 — Depois da feira",
        # The dots are no title, but the chapter is still a
        # chapter: the declaration stands as its own entry.
        "CAPITULO XIV",
        # No numeral is invented where the body states none.
        "Sem numero nenhum",
        "Parte 12",
    ]
    # Every entry lands on an anchor the page carries, the
    # merged ones on the declaration itself, so the reader sees
    # the numeral at the top of the screen.
    for anchor in re.findall(r'href="#(titulo-[0-9]+)"',
                             index_of(page)):
        assert f'id="{anchor}"' in page
    assert "CAPITULO I" in at_anchor(page, "titulo-1")
    # The place selector speaks the same labels.
    options = re.findall(r"<option [^>]*>(.*?)</option>", page, re.S)
    assert "Capítulo 12 — O meio da feira" in [
        _plain(option) for option in options]


def test_title_page_furniture_is_not_a_chapter_but_a_chapter_is():
    data = make_book([("c1", "livro.xhtml", chapter(
        "Capa",
        "<h1>MEMORIAS POSTHUMAS</h1><h3>DE</h3>"
        "<h1>BRAZ CUBAS</h1><h3>POR</h3><h2>MACHADO DE ASSIS</h2>"
        "<h5>1881</h5>"
        "<p>Frontispicio.</p>"
        "<h4>Memorias de verdade</h4><p>Texto um.</p>"
        "<h5>CAPITULO II</h5><h4>Segundo</h4><p>Texto dois.</p>"
        "<h4>Terceiro</h4><p>Texto tres.</p>"))])
    reader, record = shelf(
        data, title="Memórias Póstumas de Brás Cubas",
        author="Machado de Assis")
    page = reader.read_page(record.work_id).decode()
    # Old spelling and all: the title page's own words, split
    # across headings before any body text, are not chapters.
    # A real heading after the body begins is kept even when it
    # shares a word with the title.
    assert index_labels(page) == [
        "Memorias de verdade", "CAPITULO II — Segundo", "Terceiro"]


def test_go_to_a_chapter_by_number_numeral_or_words(monkeypatch):
    reader, record = shelf(INDEXED)
    page = reader.read_page(record.work_id).decode()
    # The form rides in the index, plain GET, no script.
    assert f'action="/read/{record.work_id}/chapter"' in index_of(page)
    assert 'name="capitulo"' in index_of(page)
    assert "<script" not in page

    def jump(query):
        return reader.chapter_jump(record.work_id, query)

    # 12 is the chapter, not the part of the same number; asking
    # for the part by name gets the part. Roman and Arabic are
    # the same number, whichever the body stated.
    assert jump("12") == ("titulo-2", None)
    assert jump("XII") == ("titulo-2", None)
    assert jump("parte 12") == ("titulo-6", None)
    assert jump("capitulo 13") == ("titulo-3", None)
    assert jump("14") == ("titulo-4", None)
    assert jump("1") == ("titulo-1", None)
    assert jump("meio da feira") == ("titulo-2", None)
    assert jump("sem numero") == ("titulo-5", None)
    # Several matches are a choice, not a guess; none is said
    # plainly; neither ever leaves this book.
    anchor, choice = jump("feira")
    assert anchor is None
    choice = choice.decode()
    assert "O meio da feira" in choice
    assert "Depois da feira" in choice
    assert f'href="/read/{record.work_id}#titulo-2"' in choice
    anchor, missing = jump("999")
    assert anchor is None and "999" in missing.decode()
    anchor, hostile = jump('"><script>alert(1)</script>')
    assert anchor is None
    assert "<script" not in hostile.decode()
    assert reader.chapter_jump("cl1-" + "0" * 64, "1") is None
    # The new chrome speaks Portuguese first, like the rest.
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    reader, record = shelf(INDEXED)
    page = reader.read_page(record.work_id).decode()
    assert "Ir ao capítulo" in index_of(page)
    assert "55, CXXIX ou parte do título" in page
    assert "pula" in page and "jump to the place" not in page
    _anchor, missing = reader.chapter_jump(record.work_id, "999")
    assert "Nenhum capítulo" in missing.decode()
    assert "Voltar ao livro" in missing.decode()


def test_go_to_a_chapter_over_http_only_redirects_inside_the_book():
    node = Node(name="book-index-048-http")
    record = node.add_work(
        INDEXED, Identity.generate(), title="Livro com Indice",
        author="Ana Autora", format="epub",
        license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        conn = http.client.HTTPConnection(
            base.split("://", 1)[1], timeout=5)
        conn.request(
            "GET", f"/read/{record.work_id}/chapter?capitulo=12")
        response = conn.getresponse()
        response.read()
        assert response.status == 303
        assert response.getheader("Location") == (
            f"/read/{record.work_id}#titulo-2")
        # A hostile question is a page on this shelf, never a
        # redirect the question chose.
        conn.request(
            "GET", f"/read/{record.work_id}/chapter"
                   "?capitulo=https%3A%2F%2Fexample.invalid%2F")
        response = conn.getresponse()
        body = response.read().decode()
        assert response.status == 200
        assert response.getheader("Location") is None
        assert "<script" not in body
        conn.request("GET", "/read/nao-e-um-livro/chapter?capitulo=1")
        assert conn.getresponse().status == 404
    finally:
        server.shutdown()


def test_the_old_showing_is_never_served_again(tmp_path):
    # The showing changed -- links land elsewhere, the index
    # reads differently -- so the renderer stamp moved, and a
    # showing kept by the old renderer (or by a release that
    # rendered it) is rebuilt, never served with its wrong links.
    assert rendercache.RENDERER_VERSION == "renderer/12"
    for stamp in ("renderer/1", "renderer/2", "renderer/3",
                  "renderer/4", "renderer/5", "renderer/6", "renderer/7",
                  "renderer/8", "renderer/9", "renderer/10",
                  "renderer/11",
                  "0.4.4", "0.4.5", "0.4.6"):
        path = tmp_path / stamp.replace("/", "-")
        cache = RenderCache(path)
        work = "cl1-" + "a" * 64
        cache.put(work, "epub", "pt-BR", context_digest("T", "A"),
                  "<p>livro</p>", [("titulo-1", "Capítulo", 0)], 5)
        cache.save_if_dirty()
        cache_file = path / "render_cache.json"
        data = json.loads(cache_file.read_text(encoding="utf-8"))
        entry = data["entries"][0]
        entry["version"] = stamp
        entry["mac"] = rendercache._entry_mac(
            cache._key, entry["work_id"], entry["kind"],
            entry["lang"], entry["context"], stamp, entry["html"],
            [tuple(item) for item in entry["entries"]],
            entry["total"])
        cache_file.write_text(json.dumps(data), encoding="utf-8")
        assert len(RenderCache(path)) == 0, stamp


@pytest.fixture(scope="module")
def braz_cubas():
    entry = next(item for item in BUNDLED_CLASSICS
                 if "Cubas" in item[0])
    node = Node(name="book-index-048-classic")
    record = node.add_work(
        unpack(entry), Identity.generate(), title=entry[0],
        author=entry[1], format="epub", license="Public domain")
    reader = Reader(node)
    return reader, record, reader.read_page(record.work_id).decode()


def test_the_bundled_classic_contents_land_on_their_chapters(braz_cubas):
    reader, record, _page = braz_cubas
    # The book reads in parts now, and the edition's own
    # contents stand in a late one: every part is walked in
    # order, and each contents link is followed to the part it
    # names (a plain fragment stays in its own part).
    pages = all_pages(reader, record.work_id)
    # The edition's own contents: CLX used to land near CXL,
    # twenty chapters early, because only the file survived.
    source, last = link_across_pages(pages, "CLX")
    assert re.fullmatch(
        r"(?:/read/[^?]+\?parte=[0-9]+)?#alvo-[0-9]+", last), last
    landed_page, anchor = landed_at(pages, source, last)
    landed = at_anchor(landed_page, anchor, 600)
    assert "CAPITULO CLX" in landed and "Das negativas" in landed
    source, earlier = link_across_pages(pages, "CXL")
    landed_page, anchor = landed_at(pages, source, earlier)
    assert "CAPITULO CXL" in at_anchor(landed_page, anchor, 600)
    assert earlier != last
    # Every contents numeral the edition links lands on a
    # distinct place the part it leads to carries -- no
    # seven-anchor pile-up.
    numerals = {}
    sources = {}
    for number, source_page in enumerate(pages, 1):
        for href, inner in re.findall(
                r'<a href="([^"]+)">(.*?)</a>', source_page, re.S):
            words = _plain(inner)
            if re.fullmatch(r"[IVXLC]+", words):
                numerals.setdefault(words, href)
                sources.setdefault(words, number)
    assert len(numerals) == 160
    # 159 places for 160 numerals, and the one share is the
    # edition's own doing: its contents link CXXVII at
    # #CAPITULO_CXXVIII. Faithful is the promise; LIV's index
    # below still tells the two chapters apart.
    assert len(set(numerals.values())) == 159
    assert numerals["CXXVII"] == numerals["CXXVIII"]
    for words, href in numerals.items():
        assert re.fullmatch(
            r"(?:/read/[^?]+\?parte=[0-9]+)?#alvo-[0-9]+", href), href
        landed_page, anchor = landed_at(pages, sources[words], href)
        assert f'id="{anchor}"' in landed_page


def test_the_bundled_classic_index_says_which_chapter(braz_cubas):
    reader, record, page = braz_cubas
    labels = index_labels(page)
    assert "CAPITULO I — Obito do autor" in labels
    assert "CAPITULO CXXIX — Sem remorsos" in labels
    assert "CAPITULO CLX — Das negativas" in labels
    # The chapter whose title is a row of dots, and the one whose
    # title the edition set as a plain paragraph, are findable
    # by their numerals instead of missing.
    assert "CAPITULO LIII" in labels
    assert "CAPITULO CLVI" in labels
    for furniture in ("MEMORIAS POSTHUMAS", "DE", "BRAZ CUBAS",
                      "POR", "MACHADO DE ASSIS"):
        assert furniture not in labels, furniture
    # AO LEITOR, the 160 chapters (CXXIV by its title alone: the
    # edition sets it under a misspelled "CAPIULO", and no numeral
    # is invented out of a typo), and FIM, which is a real heading
    # and stays.
    assert len(labels) == 162
    assert "CAPITULO CXXVII — Formalidade" in labels
    # A chapter really titled with a number keeps it as its title.
    assert "CAPITULO LXXXIII — 13" in labels
    assert "Vá de intermedio" in labels
    # Chapter 55 and CXXIX, asked for plainly, are one jump each.
    # Each jump's anchor stands in the part the reader says
    # carries it, so the check reads that part, not the first.
    anchor, _ = reader.chapter_jump(record.work_id, "55")
    where = reader.read_part_for_anchor(record.work_id, anchor)
    landed = reader.read_page(record.work_id, part=where).decode()
    assert "CAPITULO LV" in at_anchor(landed, anchor, 600)
    anchor, _ = reader.chapter_jump(record.work_id, "CXXIX")
    where = reader.read_part_for_anchor(record.work_id, anchor)
    landed = reader.read_page(record.work_id, part=where).decode()
    landed = at_anchor(landed, anchor, 600)
    assert "CAPITULO CXXIX" in landed and "Sem remorsos" in landed
    options = [_plain(option) for option in re.findall(
        r"<option [^>]*>(.*?)</option>", page, re.S)]
    assert "CAPITULO CXXIX — Sem remorsos" in options


def test_an_empty_anchor_and_a_named_row_keep_their_places():
    # The shapes the bundled classics really carry: a chapter or
    # page anchor in an empty heading right before the words, and
    # an errata list naming each table row.
    data = make_book([("c1", "cap1.xhtml", chapter(
        "Um",
        "<h1>Um</h1>"
        '<p><a href="#chap02">o capitulo</a> '
        '<a href="#e2">a errata</a> '
        '<a href="#pagina">a pagina</a></p>'
        "<p>Texto do primeiro capitulo.</p>"
        '<h4><a id="chap02"/></h4>'
        "<h4>II — O SEGUNDO</h4><p>Texto do segundo.</p>"
        '<p><span><a id="pagina"/></span></p>'
        "<p>PAGINA-CERTA</p>"
        "<table>"
        '<tr><td><a id="e1"/>um</td><td>primeira</td></tr>'
        '<tr><td><a id="e2"/>dois</td><td>ERRATA-CERTA</td></tr>'
        "</table>"))])
    reader, record = shelf(data)
    page = reader.read_page(record.work_id).decode()
    assert "O SEGUNDO" in at_anchor(
        page, link_href(page, "o capitulo")[1:])
    assert "PAGINA-CERTA" in at_anchor(
        page, link_href(page, "a pagina")[1:])
    landed = at_anchor(page, link_href(page, "a errata")[1:], 600)
    assert "ERRATA-CERTA" in landed
    assert "primeira" not in landed


def test_a_numeral_standing_alone_is_still_the_chapter():
    # Dom Casmurro's shape: the numeral in a heading of its own,
    # no word for chapter anywhere, and a year on the title page
    # that is no chapter at all.
    data = make_book([("c1", "livro.xhtml", chapter(
        "Livro",
        "<h5>1899</h5><p>Frontispicio.</p>"
        '<h5><a id="I">I</a></h5><h4>Do titulo.</h4>'
        "<p>Texto um.</p>"
        "<h5>II</h5><h4>Do livro.</h4><p>Texto dois.</p>"
        "<h4>D. Gloria.</h4><p>Texto dela.</p>"
        "<h3>III</h3><p>Texto tres, sem titulo.</p>"))])
    reader, record = shelf(data)
    page = reader.read_page(record.work_id).decode()
    assert index_labels(page) == [
        "I — Do titulo.", "II — Do livro.", "D. Gloria.", "III"]
    assert reader.chapter_jump(record.work_id, "2") == ("titulo-2", None)
    assert reader.chapter_jump(record.work_id, "III") == (
        "titulo-4", None)
    # D. Gloria is a person, not chapter 500.
    anchor, _page = reader.chapter_jump(record.work_id, "500")
    assert anchor is None
