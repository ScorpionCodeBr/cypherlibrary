"""A chapter that opens a spine file is still a chapter.

Reproduced on the exact bundled Os Maias: the index read I, II,
IV...X and, in the second volume, I, II, VII -- III of the first
volume and III, IV, V, VI, and VIII of the second were in neither
the index nor the reading. The diagnosis corrected the first
guess about the mechanism. The chapters are not ``h1``/``h2``
there: they are ``h3`` numerals, and the auto-splitter that made
the edition names each file in ``<title>`` for the heading it
opens with. Extraction drops the first text block when it is the
file's title, whatever level it was set in, so the heading left
the flow; a source edition never prints chunk titles, so nothing
showed it again. The same drop took VIII (``h2``) and FIM
(``h3``, under a ``<title>`` saying FIM) from A Ilustre Casa de
Ramires, four chapters from O Primo Basilio, and the whole index
of A Capital Federal and A Escrava Isaura, whose chapters each
open a file.

Extraction now keeps the dropped block whole beside the flow --
the flow, search, and the caps read what they always read -- and
the reader stands it where the edition put it: in the reading of
a source edition, sorted by place into book or source words, and
in the index of every book, under the same heading rule as every
other heading. An ordinary book already prints the file's title,
so there the heading only lends the index its entry and anchor.
Nothing is deduplicated by title: an edition that really states
III twice, or sets a title at a file's end with its text in the
next, keeps both.
"""

import re

import pytest

from cypherlibrary import Identity, Node, extract_epub_text
from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
from cypherlibrary.reader import Reader

from test_book_index_048 import at_anchor, index_labels, index_of, shelf
from test_epub_links import chapter, make_book


# The bundled Os Maias in miniature: h3 numerals, a chunk cut
# exactly at III and named for it in <title>, the source's own
# heading opening the first chunk, the license after the END
# marker in its own.
SPLIT_AT_A_CHAPTER = make_book([
    ("c1", "parte1.xhtml", chapter(
        "The Project Gutenberg eBook of Livro Partido",
        "<h2>The Project Gutenberg eBook of Livro Partido</h2>"
        "<p>This eBook is for the use of anyone anywhere in the "
        "United States and most other parts of the world.</p>"
        "<p>*** START OF THE PROJECT GUTENBERG EBOOK "
        "LIVRO PARTIDO ***</p>"
        "<h3>I</h3><p>ABRE-O-PRIMEIRO.</p>"
        "<h3>II</h3><p>ABRE-O-SEGUNDO, e o arquivo acaba.</p>")),
    ("c2", "parte2.xhtml", chapter(
        "III",
        "<h3>III</h3><p>ABRE-O-TERCEIRO, o capítulo que sumia.</p>"
        "<h3>IV</h3><p>ABRE-O-QUARTO.</p>")),
    ("c3", "parte3.xhtml", chapter(
        "THE FULL PROJECT GUTENBERG™ LICENSE",
        "<p>*** END OF THE PROJECT GUTENBERG EBOOK "
        "LIVRO PARTIDO ***</p>"
        "<h2>THE FULL PROJECT GUTENBERG™ LICENSE</h2>"
        "<p>LICENCA-SENTINELA.</p>")),
])


def test_the_dropped_heading_is_kept_and_the_flow_is_unchanged():
    book = extract_epub_text(SPLIT_AT_A_CHAPTER)
    cut = book.chapters[1]
    assert cut.title == "III"
    assert str(cut.title_heading) == "III"
    assert cut.title_heading.kind == "h3"
    # Search, the caps, and every flow consumer read what they
    # always read: the heading is beside the flow, not back in it.
    assert "III" not in [str(block) for block in cut.blocks]
    assert cut.paragraphs[0].startswith("ABRE-O-TERCEIRO")
    # A heading with words before it stayed in the flow, so no
    # second copy of it exists to restore.
    assert book.chapters[2].title_heading is None


def test_a_chapter_cut_at_a_file_returns_to_reading_and_index():
    reader, record = shelf(SPLIT_AT_A_CHAPTER, title="Livro Partido")
    page = reader.read_page(record.work_id).decode()
    assert index_labels(page) == ["I", "II", "III", "IV"]
    # The reading carries the heading itself, once, where the
    # edition put it -- not only an index entry pointing at prose.
    book_at = page.index("ABRE-O-SEGUNDO")
    reading = page[book_at:page.index("ABRE-O-QUARTO")]
    assert ">III<" in reading
    assert reading.index(">III<") < reading.index("ABRE-O-TERCEIRO")
    anchors = re.findall(
        r'href="#(titulo-[0-9]+)"', index_of(page))
    assert len(anchors) == len(set(anchors)) == 4
    assert "ABRE-O-TERCEIRO" in at_anchor(page, anchors[2], 300)
    # Sorted by place, not by words: the source's own opening
    # heading and its license stay with the source's words and
    # never become chapters.
    source = page[page.index('<details class="source-rights">'):]
    assert "The Project Gutenberg eBook of Livro Partido" in source
    assert "Gutenberg" not in index_of(page)
    assert "LICENSE" not in index_of(page)


def test_one_chapter_per_file_gets_a_real_index_printed_once():
    # The well-made ordinary book: every chapter opens its file
    # in h1, so every chapter used to leave the flow. The real
    # index replaces the spine list, and each title still stands
    # once in the reading, as the chapter title it already was.
    data = make_book([
        ("c1", "um.xhtml", chapter(
            "A Chegada",
            "<h1>A Chegada</h1><p>CHEGA-SENTINELA.</p>"
            "<h3>A estação</h3><p>ESTACAO-SENTINELA.</p>")),
        ("c2", "dois.xhtml", chapter(
            "A Casa",
            "<h1>A Casa</h1><p>CASA-SENTINELA.</p>")),
        ("c3", "tres.xhtml", chapter(
            "A Partida",
            "<h1>A Partida</h1><p>PARTE-SENTINELA.</p>")),
    ])
    reader, record = shelf(data)
    page = reader.read_page(record.work_id).decode()
    assert index_labels(page) == [
        "A Chegada", "A estação", "A Casa", "A Partida"]
    assert '<h2 class="reading-contents">Contents</h2>' not in page
    for position, title in enumerate(
            ("A Chegada", "A Casa", "A Partida")):
        # Above its chapter once, as the title it already was:
        # never a heading printed again to carry an anchor. (The
        # index and the "chapter where you stopped" choices name
        # it too, which is the point.)
        assert page.count(
            f'<h2 id="chapter-{position}">{title}</h2>') == 1
        assert not re.search(
            rf"<h[13456][ >][^<]*{re.escape(title)}<", page), title
    anchors = re.findall(r'href="#(titulo-[0-9]+)"', index_of(page))
    for anchor in anchors:
        assert f'id="{anchor}"' in page
    assert "CASA-SENTINELA" in at_anchor(page, anchors[2], 300)


def test_a_repeated_title_and_an_orphan_title_both_stay():
    # An edition may really state III twice and repeat a long
    # title, and a splitter may leave a title at a file's end
    # with its text in the next. Nothing here deduplicates by
    # title, and a file named only in <title>, with no heading
    # in its words, invents no chapter.
    data = make_book([
        ("c1", "um.xhtml", chapter(
            "Começo",
            "<h3>I</h3><p>Um.</p>"
            "<h3>III</h3><p>O primeiro três.</p>"
            "<h3>A carta de sempre</h3><p>A carta.</p>")),
        ("c2", "dois.xhtml", chapter(
            "III",
            "<h3>III</h3><p>O segundo três, como impresso.</p>"
            "<h3>A carta de sempre</h3><p>A carta outra vez.</p>"
            "<h3>Título órfão</h3>")),
        ("c3", "tres.xhtml", chapter(
            "Nome Só No Arquivo",
            "<p>O texto do órfão, no arquivo seguinte.</p>"
            "<h3>V</h3><p>Cinco.</p>")),
    ])
    reader, record = shelf(data)
    page = reader.read_page(record.work_id).decode()
    labels = index_labels(page)
    # Every entry stays, in order, none deduplicated; since
    # 0.20.0 the index itself carries the selector's naming, so
    # a repeated label gains the heading above its run or its
    # position instead of standing bare twice.
    assert labels == [
        "I", "III", "A carta de sempre (1 of 2 with this name)",
        "A carta de sempre · III",
        "A carta de sempre (2 of 2 with this name)",
        "Título órfão", "V"]
    assert "Nome Só No Arquivo" not in index_of(page)
    anchors = re.findall(r'href="#(titulo-[0-9]+)"', index_of(page))
    assert len(anchors) == len(set(anchors)) == 7
    for anchor in anchors:
        assert f'id="{anchor}"' in page


def test_a_hostile_opening_heading_is_words_only():
    data = make_book([
        ("c1", "um.xhtml", chapter(
            "Um", "<h3>I</h3><p>Um.</p><h3>II</h3><p>Dois.</p>")),
        ("c2", "dois.xhtml", chapter(
            "Capítulo Mau",
            '<h3><a href="https://example.invalid/x">'
            "Capítulo Mau</a></h3><p>MAU-SENTINELA.</p>"
            "<h3>IV</h3><p>Quatro.</p>")),
    ])
    reader, record = shelf(data)
    page = reader.read_page(record.work_id).decode()
    assert "Capítulo Mau" in index_labels(page)
    # The link inside the dropped heading was never in the flow
    # the book's vetting walks, so its address goes nowhere.
    assert "example.invalid" not in page
    assert "<script" not in page


def _bundled_showing(title):
    entry = next(item for item in BUNDLED_CLASSICS if item[0] == title)
    node = Node(name="chapter-opens-a-file")
    record = node.add_work(
        unpack(entry), Identity.generate(), title=entry[0],
        author=entry[1], format="epub", license="Public domain")
    reader = Reader(node)
    html, entries, total = reader._epub_body(
        unpack(entry), record.work_id)
    return html, entries, total


@pytest.fixture(scope="module")
def maias():
    return _bundled_showing("Os Maias")


@pytest.fixture(scope="module")
def ramires():
    return _bundled_showing("A Ilustre Casa de Ramires")


def test_the_bundled_maias_has_every_chapter_of_both_volumes(maias):
    html, entries, _total = maias
    labels = [label for _anchor, label, _at in entries]
    # The oracle is the edition's own NCX, read in the diagnosis
    # and pinned here as a literal: eighteen chapters, I-X in
    # the first volume and I-VIII in the second, in order. The
    # entries are also what "mark where you stopped" offers.
    numerals = [label for label in labels
                if re.fullmatch(r"[IVX]+", label)]
    assert numerals == [
        "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X",
        "I", "II", "III", "IV", "V", "VI", "VII", "VIII"]
    assert labels.index("FIM DO PRIMEIRO VOLUME") < len(labels) - 9
    assert len(entries) == 32
    anchors = [anchor for anchor, _label, _at in entries]
    assert len(set(anchors)) == len(anchors)
    for anchor in anchors:
        assert f'id="{anchor}"' in html
    # A returned chapter lands on its own first words, in the
    # right volume: the second volume's III opens with Carlos
    # leaving after an early lunch, not the first volume's.
    thirds = [anchor for anchor, label, _at in entries
              if label == "III"]
    assert len(thirds) == 2
    assert "Mas esse anno passou" in at_anchor(html, thirds[0], 400)
    assert "Carlos, que almoçára cedo" in at_anchor(
        html, thirds[1], 400)
    # The source's furniture is still not a chapter.
    assert not any("Gutenberg" in label for label in labels)


def test_the_bundled_ramires_regains_viii_and_fim(ramires):
    html, entries, _total = ramires
    labels = [label for _anchor, label, _at in entries]
    numerals = [label for label in labels
                if re.fullmatch(r"[IVX]+", label)]
    assert numerals == [
        "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX",
        "X", "XI", "XII"]
    # FIM was the same drop, not a second bug: an h3 opening its
    # file under a <title> saying FIM.
    assert labels[-1] == "FIM"
    eighth = next(anchor for anchor, label, _at in entries
                  if label == "VIII")
    assert "Ao fim da semana Gonçalo" in at_anchor(html, eighth, 400)
    for anchor, _label, _at in entries:
        assert f'id="{anchor}"' in html
