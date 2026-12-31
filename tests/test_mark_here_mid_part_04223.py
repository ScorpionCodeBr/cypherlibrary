"""Queue after 0.42.22: a "Mark here" button in parts with no
chapter opening of their own.

A long chapter spans several reading parts; the parts after the
first start mid-chapter and carried no "Mark here" at all, so a
reader who stopped there had to leave the text for the chapter
selector at the end of the part. Now the chapter (or reading
place) that contains the part lends it its control, at the top
of the part and named for that chapter -- the same place the
end-of-part selector already preselects. A part before the
first chapter still gets none: a button that saved a chapter
the reader is not in would be a lie.
"""

import re

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader

from test_epub_text import chapter, make_book
from test_long_book_parts_0411 import total_parts


def _long_epub():
    long_body = "<h1>Capítulo Longo</h1>" + (
        "<p>Uma frase comprida que se repete sem parar, "
        "página após página, dentro do mesmo capítulo.</p>" * 4000)
    return make_book([
        ("c1", "cap1.xhtml", chapter(
            "Capítulo Um",
            "<h1>Capítulo Um</h1><p>Curto.</p>")),
        ("c2", "cap2.xhtml", chapter("Capítulo Longo", long_body)),
        ("c3", "cap3.xhtml", chapter(
            "Capítulo Final",
            "<h1>Capítulo Final</h1><p>Também curto.</p>")),
    ])


def _shelf(data):
    node = Node(name="mark-mid-part")
    record = node.add_work(
        data, Identity.generate(), title="Livro de Teste",
        author="Ana Autora", format="epub",
        license="Public domain")
    return Reader(node), record


def _mark_here_anchors(page):
    return re.findall(
        r'<form class="mark-here"[^>]*>.*?name="chapter" '
        r'value="([^"]+)"', page, re.DOTALL)


def test_every_part_of_a_long_epub_offers_mark_here():
    reader, record = _shelf(_long_epub())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first, pattern=r"Part 1 of (\d+)")
    assert total >= 4  # the long chapter alone spans several parts
    entries, _total = reader._places_of(
        reader.node.records_for(record.work_id),
        reader.node.get_work(record.work_id), record.work_id)
    by_part = {}
    for number in range(1, total + 1):
        page = reader.read_page(
            record.work_id, part=number).decode()
        anchors = _mark_here_anchors(page)
        assert anchors, f"part {number} has no Mark here"
        by_part[number] = anchors
    # The part that opens the long chapter carries its control
    # under the heading; a part in its middle carries exactly
    # one, at the top, for that same chapter.
    long_anchor = entries[1][0]
    middle = [n for n, a in by_part.items()
              if a == [long_anchor] and n > 1]
    assert middle, by_part


def test_mid_part_control_saves_the_containing_chapter():
    reader, record = _shelf(_long_epub())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first, pattern=r"Part 1 of (\d+)")
    entries, _total = reader._places_of(
        reader.node.records_for(record.work_id),
        reader.node.get_work(record.work_id), record.work_id)
    long_anchor = entries[1][0]
    for number in range(2, total):
        page = reader.read_page(
            record.work_id, part=number).decode()
        if _mark_here_anchors(page) == [long_anchor]:
            reader.mark_chapter(record.work_id, long_anchor)
            entry = reader.reading.get(record.work_id)
            assert entry.place == long_anchor
            # And that part now says the place is saved there
            # instead of offering the button again.
            page = reader.read_page(
                record.work_id, part=number).decode()
            assert _mark_here_anchors(page) == []
            assert "You stopped here" in page
            return
    raise AssertionError("no mid-chapter part found")


def test_marking_the_giant_chapter_keeps_the_saved_part():
    # Hidden clients on 0.42.22, technical F2: a part saved by
    # the progress form vanished when the chapter was marked,
    # and Continue fell back to the chapter's first part.
    reader, record = _shelf(_long_epub())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first, pattern=r"Part 1 of (\d+)")
    entries, _total = reader._places_of(
        reader.node.records_for(record.work_id),
        reader.node.get_work(record.work_id), record.work_id)
    long_anchor = entries[1][0]
    reader.save_progress(record.work_id, "reading", "0", "",
                         part=4, part_total=total,
                         base=("none", 0, ""))
    entry = reader.reading.get(record.work_id)
    assert entry.part == 4 and entry.percent == 0
    reader.mark_chapter(record.work_id, long_anchor)
    entry = reader.reading.get(record.work_id)
    assert entry.place == long_anchor
    assert entry.part == 4 and entry.part_total == total
    page = reader.read_page(
        record.work_id, destination="continuar").decode()
    assert f"Part 4 of {total}" in page


def test_a_mark_that_moves_the_position_drops_the_saved_part():
    reader, record = _shelf(_long_epub())
    first = reader.read_page(record.work_id).decode()
    total = total_parts(first, pattern=r"Part 1 of (\d+)")
    entries, _total = reader._places_of(
        reader.node.records_for(record.work_id),
        reader.node.get_work(record.work_id), record.work_id)
    reader.save_progress(record.work_id, "reading", "0", "",
                         part=4, part_total=total,
                         base=("none", 0, ""))
    reader.mark_chapter(record.work_id, entries[2][0])
    entry = reader.reading.get(record.work_id)
    assert entry.place == entries[2][0]
    assert entry.part == 0


def test_place_marks_fallback_unit():
    reader = Reader(Node(name="mark-unit"))
    entries = [("lugar-1", "Place 1", 0), ("lugar-2", "Place 2", 500)]
    named = {"lugar-1": "Place 1", "lugar-2": "Place 2"}
    anchors = {"lugar-1": 1, "lugar-2": 3}
    shown = "<p>Texto do meio, sem lugar nenhum.</p>"
    out = reader._with_place_marks(
        shown, "cl1-x", entries, None, named,
        anchors=anchors, chosen=2)
    assert out.startswith('<form class="mark-here"')
    assert 'value="lugar-1"' in out and shown in out
    # Before the first place there is no containing place.
    out = reader._with_place_marks(
        shown, "cl1-x", entries, None, named,
        anchors=anchors, chosen=0)
    assert out == shown
    # Without part information nothing changes (old callers).
    out = reader._with_place_marks(shown, "cl1-x", entries, None, named)
    assert out == shown


def test_mark_here_fallback_unit():
    reader = Reader(Node(name="mark-unit-epub"))
    entries = [("titulo-1", "I", 0), ("titulo-2", "II", 500)]
    anchors = {"titulo-1": 1, "titulo-2": 4}
    shown = "<p>Meio do capítulo, sem abertura.</p>"
    out = reader._with_mark_here(
        shown, "cl1-x", entries, None,
        anchors=anchors, chosen=3)
    assert out.startswith('<form class="mark-here"')
    assert 'value="titulo-1"' in out and shown in out
    out = reader._with_mark_here(
        shown, "cl1-x", entries, None,
        anchors=anchors, chosen=5)
    assert 'value="titulo-2"' in out and shown in out
    out = reader._with_mark_here(shown, "cl1-x", entries, None)
    assert out == shown
