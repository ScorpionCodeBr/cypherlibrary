"""Hidden clients on 0.42.23 (all three personas, HIGH): an EPUB
whose headings earn no index -- a single giant chapter, a book
whose chapters carry no headings -- reached the reading page
with no entries at all: zero "Mark here" controls in every part,
no place selector, and a saved percent whose Continue could only
land at the top of the book. The TXT of the same shelf had
places through the text; the EPUB had none.

Now such an EPUB earns the same generated reading places every
other format gets: a place at a paragraph start every few pages,
deterministic in the verified bytes, so every part carries a
working "Mark here", the end-of-part selector names places (and
says they are places, not chapters), and Continue lands at the
marked place in its own part.
"""

import re

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader

from test_epub_text import chapter, make_book
from test_long_book_parts_0411 import total_parts


def _one_giant_chapter_epub():
    paragraphs = "".join(
        f"<p>MarcadorUnico {number:04d} — uma frase comprida "
        "que se repete sem parar, página após página, dentro "
        "do mesmo capítulo enorme.</p>"
        for number in range(1, 2401))
    return make_book([
        ("c1", "cap1.xhtml", chapter("Capítulo Único", paragraphs)),
    ])


def _shelf(data):
    node = Node(name="epub-places")
    record = node.add_work(
        data, Identity.generate(), title="Livro de Teste",
        author="Ana Autora", format="epub",
        license="Public domain")
    return Reader(node), record


def _mark_here_anchors(page):
    return re.findall(
        r'<form class="mark-here"[^>]*>.*?name="chapter" '
        r'value="([^"]+)"', page, re.DOTALL)


def test_single_chapter_epub_earns_reading_places():
    reader, record = _shelf(_one_giant_chapter_epub())
    entries, total = reader._places_of(
        reader.node.records_for(record.work_id),
        reader.node.get_work(record.work_id), record.work_id)
    assert entries, "a giant one-chapter EPUB earned no places"
    assert all(anchor.startswith("ponto-")
               for anchor, _label, _at in entries)
    assert total > 100_000


def test_every_part_offers_mark_here_and_selector_names_places():
    reader, record = _shelf(_one_giant_chapter_epub())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first, pattern=r"Part 1 of (\d+)")
    assert total >= 4
    for number in range(1, total + 1):
        page = reader.read_page(
            record.work_id, part=number).decode()
        anchors = _mark_here_anchors(page)
        assert anchors, f"part {number} has no Mark here"
        assert all(a.startswith("ponto-") for a in anchors)
    # The end-of-part selector offers the places and says what
    # they are -- never dressed as chapters the book does not
    # have.
    assert 'name="chapter"' in first
    assert "puts reading places through the text" in first


def test_marking_a_place_mid_book_continue_lands_there():
    reader, record = _shelf(_one_giant_chapter_epub())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first, pattern=r"Part 1 of (\d+)")
    middle = total // 2
    page = reader.read_page(record.work_id, part=middle).decode()
    anchors = _mark_here_anchors(page)
    assert anchors
    reader.mark_chapter(record.work_id, anchors[0])
    entry = reader.reading.get(record.work_id)
    assert entry.place == anchors[0]
    assert 0 < entry.percent < 100
    landed = reader.read_page(
        record.work_id, destination="continuar").decode()
    # The Continue page is the marked place's own part and
    # carries the span that names where the reader stopped.
    assert 'id="continuar"' in landed
    part_match = re.search(r"Part (\d+) of", landed)
    assert part_match and int(part_match.group(1)) == middle


def test_places_survive_the_render_cache():
    # The kept showing is the preparation gate: a book whose
    # showing is not kept is prepared again on every opening,
    # forever. The render cache used to accept only chapter
    # (titulo-N) anchors in kept entries, so a places book's
    # showing was silently never kept and /read never fell
    # through to the book (found by the 0.42.24 acceptance on
    # the exact .pyz: the job's own page served the book, a
    # direct opening prepared again). Now the places are kept
    # like chapters, and no second preparation is offered.
    reader, record = _shelf(_one_giant_chapter_epub())
    data = reader.node.get_work(record.work_id)
    _html, entries, _total = reader._epub_body(
        data, record.work_id)
    assert entries
    kept = reader.node.render_cache.get(
        record.work_id, "epub", reader.lang,
        reader._showing_context(record.work_id, "epub"))
    assert kept is not None, "the places showing was not kept"
    assert kept[1] == entries
    assert reader.preparation_page(record.work_id) is None


def test_indexed_epub_keeps_its_chapters_untouched():
    # A book with a real heading index keeps chapter anchors
    # and gains no generated places: the fallback is only for
    # books the index could not serve.
    body = "<h1>Capítulo Longo</h1>" + (
        "<p>Uma frase comprida que se repete sem parar.</p>"
        * 4000)
    data = make_book([
        ("c1", "cap1.xhtml", chapter(
            "Capítulo Um",
            "<h1>Capítulo Um</h1><p>Curto.</p>")),
        ("c2", "cap2.xhtml", chapter("Capítulo Longo", body)),
        ("c3", "cap3.xhtml", chapter(
            "Capítulo Final",
            "<h1>Capítulo Final</h1><p>Também curto.</p>")),
    ])
    reader, record = _shelf(data)
    entries, _total = reader._places_of(
        reader.node.records_for(record.work_id),
        reader.node.get_work(record.work_id), record.work_id)
    assert entries
    assert all(anchor.startswith("titulo-")
               for anchor, _label, _at in entries)
