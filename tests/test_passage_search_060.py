"""Search inside books answers "where was that sentence?".

Reproduced on the exact published 0.4.15 by hidden clients, and
again on 0.5.0 before this fix: "Read in the part with this
passage" opened the whole book at the top, with no anchor and no
highlight; one 25 MB import ate the whole scan budget in title
order and blinded the classics after it (9 works searched of
about 30, unnamed); and matching was by word fragment, so
"Capitú" matched CAPITULO in 17 works, quotes meant nothing, and
the snippet for "olhos de ressaca" was the English license page.

Now matching is whole-word and accent-insensitive, quotes make a
contiguous phrase, the snippet is the passage itself, the budget
is water-filled so a giant is searched in part and named, and the
reading page marks every passage with plain anchors -- no script.
"""

import io
import re
import zipfile

from cypherlibrary import Identity, Node, node as node_module
from cypherlibrary.fulltext import (
    fair_budgets, find_passages, match_segments, parse_full_text_query,
)
from cypherlibrary.reader import Reader, _mark_html, _plain_with_map

LICENSE = "under the terms of the license de uso. " * 20
BOOK = (LICENSE + "Os olhos de ressaca de Capitú. "
        "E olhos soltos, de novo, ressaca longe.")


def shelf(works):
    node, curator = Node(name="passage"), Identity.generate()
    records = []
    for title, data in works:
        records.append(node.add_work(
            data if isinstance(data, bytes) else data.encode(),
            curator, title=title, author="Autora Exemplo",
            language="pt", license="Public domain", format="txt"))
    return node, records


def test_whole_words_only_no_stemming_accents_still_fold():
    assert match_segments([("", "CAPITULO UM. CAPITULO DOIS.")],
                          "Capitú") is None
    assert match_segments([("", "as ressacas do mar")], "ressaca") is None
    hit = match_segments([("", "Capitú olhou. CAPITULO UM. capitu!")],
                         "capitu")
    assert hit is not None and hit[2] == 2
    # Punctuation, hyphens, and apostrophes are word edges, and a
    # decomposed accent or a ligature is the word it reads as.
    assert match_segments([("", "bem-vindo, d'água")], "vindo agua")
    assert match_segments([("", "a a\u0301gua e o ﬁm")], "água fim")
    assert match_segments([("", "Ο λόγος grego")], "λογος")
    assert match_segments([("", "em 1899 chegou")], "1899")
    assert match_segments([("", "em 18990 chegou")], "1899") is None


def test_quoted_phrase_is_contiguous_in_order_one_segment():
    hit = match_segments([("", BOOK)], '"olhos de ressaca"')
    assert hit is not None and hit[2] == 1
    assert "olhos de ressaca de Capitú" in hit[0]
    assert match_segments([("", "olhos soltos de novo ressaca")],
                          '"olhos de ressaca"') is None
    assert match_segments([("", "ressaca de olhos")],
                          '"olhos de ressaca"') is None
    # Punctuation and line breaks inside the phrase are the book's
    # typesetting; a chapter break is a real break.
    assert match_segments([("", "olhos, de\nressaca!")],
                          '"olhos de ressaca"')
    assert match_segments([("Um", "os olhos de"), ("Dois", "ressaca")],
                          '"olhos de ressaca"') is None
    # Curly quotes, guillemets, an unclosed quote, empty quotes.
    assert match_segments([("", BOOK)], "“olhos de ressaca”")
    assert match_segments([("", BOOK)], "«olhos de ressaca»")
    assert match_segments([("", BOOK)], '"olhos de ressaca')
    assert parse_full_text_query('"" ressaca').terms == ("ressaca",)
    # A phrase plus a loose word: both must hold.
    assert match_segments([("", BOOK)], '"olhos de ressaca" capitú')
    assert match_segments([("", BOOK)], '"olhos de ressaca" ausente') \
        is None
    # No stopwords are invented away: "de" is a word like any other.
    assert match_segments([("", "de de de")], "de")[2] == 3


def test_snippet_is_the_passage_not_the_license_page():
    hit = match_segments([("", BOOK)], "olhos de ressaca")
    assert "olhos de ressaca de Capitú" in hit[0]
    # Words that never meet still match the work, shown at the
    # rarest word instead of the first common one.
    scattered = "de " * 300 + "ressaca " + "de " * 300 + "olhos"
    hit = match_segments([("", scattered)], "olhos de ressaca")
    assert "ressaca" in hit[0] or "olhos" in hit[0]


def test_hostile_query_and_book_are_data_never_pattern():
    text = "a+ (a+)+$ .* [x] ressaca <script>alert(1)</script>"
    assert match_segments([("", text)], "(a+)+$") is not None
    assert match_segments([("", text)], '".*+?[]()|\\\\"') is None
    spans, _more = find_passages(text, 'ressaca" <script>')
    assert spans  # broken quote plus markup: words, nothing else
    node, (record,) = shelf([("Hostil", text + " ressaca de novo")])
    page = Reader(node).read_page(record.work_id,
                                  find="ressaca").decode()
    assert "<script>alert" not in page and "&lt;script&gt;" in page
    assert '<mark class="trecho" id="trecho-1">ressaca</mark>' in page
    # The query comes back in the box and the strip, escaped
    # like any other words: data a person can correct, never
    # markup the page runs.
    page = Reader(node).read_page(
        record.work_id, find='<img src=x onerror=alert(1)>').decode()
    assert "<img src=x" not in page
    assert 'value="&lt;img src=x onerror=alert(1)&gt;"' in page


def test_fair_budgets_water_fill_and_never_pass_the_total():
    assert fair_budgets([25_000_000] + [500_000] * 30, 20_000_000) == \
        [5_000_000] + [500_000] * 30
    assert fair_budgets([30_000_000], 20_000_000) == [20_000_000]
    assert fair_budgets([10, 100], 50) == [10, 40]
    assert fair_budgets([0, 5], 100) == [0, 5]
    budgets = fair_budgets([10**7] * 500, 20_000_000)
    assert sum(budgets) == 20_000_000 and min(budgets) == 40_000


def test_one_giant_book_blinds_nobody_and_is_named(monkeypatch):
    monkeypatch.setattr(node_module, "MAX_TOTAL_TEXT_CHARS", 100_000)
    node, _records = shelf(
        [("AAA Gigante", "a " * 150_000)]
        + [(f"Livro {i}", f"farol numero {i}") for i in range(5)])
    report = node.search_full_text("farol")
    assert report.scanned == 6
    assert len(report.hits) == 5
    assert [r.title for r in report.partial] == ["AAA Gigante"]
    assert report.unsearched == [] and report.truncated
    page = Reader(node).search("farol", full_text=True).decode()
    assert "Searched only in part: AAA Gigante" in page
    assert "never blinds the rest" in page


def test_works_past_the_count_cap_are_named(monkeypatch):
    monkeypatch.setattr(node_module, "MAX_WORKS_SCANNED", 2)
    node, _records = shelf([(f"Livro {i}", f"farol {i}")
                            for i in range(4)])
    report = node.search_full_text("farol")
    assert report.scanned == 2
    assert [r.title for r in report.unsearched] == ["Livro 2", "Livro 3"]
    page = Reader(node).search("farol", full_text=True).decode()
    assert "Not searched this time" in page and "Livro 3" in page


def test_reading_page_lands_on_the_highlighted_passage():
    node, (record,) = shelf([("Livro", "era uma vez. " * 200
                              + "a ressaca chegou. depois ressaca "
                                "de novo. fim.")])
    results = Reader(node).search("ressaca", full_text=True).decode()
    assert "achar=ressaca#trecho-1" in results
    assert "2 occurrences" in results
    page = Reader(node).read_page(record.work_id,
                                  find="ressaca").decode()
    assert '<mark class="trecho" id="trecho-1">ressaca</mark>' in page
    assert '<mark class="trecho" id="trecho-2">ressaca</mark>' in page
    assert "2 passages from your search highlighted" in page
    # No blind numbers any more: the occurrence list names each
    # passage by its place and its words (test_search_in_this_book).
    assert '<a href="#trecho-2">2</a>' not in page
    assert "trecho=2" in page and "2 occurrences in this book." in page
    assert "<script" not in page
    # A word this reading does not carry is said so, not dropped
    # silently at the top of the book.
    missing = Reader(node).read_page(record.work_id,
                                     find="inexistente").decode()
    assert "does not appear in this book's own text" in missing


def test_highlight_cap_counts_honestly():
    node, (record,) = shelf([("Muitos", "ressaca " * 150)])
    page = Reader(node).read_page(record.work_id,
                                  find="ressaca").decode()
    assert page.count('id="trecho-') == 100
    assert "further passages in this part beyond these" in page


def test_passages_across_parts_lead_to_each_other():
    filler = "Era uma vez uma biblioteca inteira e calma. " * 100
    text = ("ressaca no comeco.\n\n" + (filler + "\n\n") * 300
            + "ressaca no fim.\n")
    assert len(text) > 1_000_000
    node, (record,) = shelf([("Longo", text)])
    page = Reader(node).read_page(record.work_id,
                                  find="ressaca").decode()
    assert 'id="trecho-1"' in page and "Passages also in:" in page
    assert "#trecho-1" in page
    # Parts are 60,000 chars now, so this book has many of them
    # and the last passage sits in the last part, not part 2:
    # the cross-part link on this page names that part and that
    # passage, and following it is how the reader gets there.
    lead = re.search(r"parte=(\d+)[^\"]*trecho=2#trecho-2", page)
    assert lead is not None
    last_part = int(lead.group(1))
    assert last_part > 2
    last = Reader(node).read_page(record.work_id, part=last_part,
                                  find="ressaca").decode()
    # The passages lead to each other: from the last part, the
    # first passage is one plain link away too.
    assert "trecho=1#trecho-1" in last
    # Numbers are the book's, not the part's: this is the second
    # ressaca of the book, and the list calls it 2 as well.
    assert '<mark class="trecho" id="trecho-2">ressaca</mark> no fim' \
        in last


def test_markup_marking_skips_chrome_entities_and_tags():
    markup = ('<details class="book-index"><summary>Index</summary>'
              '<ul><li><a href="#titulo-1">Olhos de ressaca</a></li>'
              '</ul></details>'
              '<p>peixe &amp; sal.</p>'
              '<p>Os <em>olhos</em> de ressaca de Capitú.</p>')
    plain, chunks = _plain_with_map(markup)
    assert find_passages(plain, "amp")[0] == []
    spans, _more = find_passages(plain, '"olhos de ressaca"')
    assert len(spans) == 1  # the chapter, not the collapsed index
    shown = _mark_html(markup, chunks, spans)
    assert shown.count('id="trecho-1"') == 1
    assert '<em><mark class="trecho" id="trecho-1">olhos</mark></em>' \
        in shown
    assert "&amp;" in shown and "<details" in shown


def make_epub(paragraph):
    container = (
        '<?xml version="1.0"?><container version="1.0" '
        'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles>'
        '</container>')
    opf = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        "<dc:title>Livro</dc:title></metadata>"
        '<manifest><item id="c1" href="cap1.xhtml" '
        'media-type="application/xhtml+xml"/></manifest>'
        '<spine><itemref idref="c1"/></spine></package>')
    chapter = (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<html xmlns="http://www.w3.org/1999/xhtml">'
        "<head><title>Capítulo Um</title></head>"
        f"<body><p>{paragraph}</p></body></html>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", container)
        archive.writestr("OEBPS/content.opf", opf)
        archive.writestr("OEBPS/cap1.xhtml", chapter)
    return buffer.getvalue()


def test_epub_phrase_across_emphasis_is_highlighted():
    node, curator = Node(name="epub-passage"), Identity.generate()
    record = node.add_work(
        make_epub("Era uma vez. Os <em>olhos</em> de ressaca "
                  "de Capitú. Fim."),
        curator, title="Epub", author="Autora Exemplo", language="pt",
        license="Public domain", format="epub")
    report = node.search_full_text('"olhos de ressaca"')
    assert [h.record.title for h in report.hits] == ["Epub"]
    page = Reader(node).read_page(
        record.work_id, find='"olhos de ressaca"').decode()
    assert 'id="trecho-1"' in page and "<mark" in page
    assert "1 passage from your search highlighted" in page


def test_the_passage_speaks_portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    node, (record,) = shelf([("Livro", BOOK)])
    reader = Reader(node)
    results = reader.search('"olhos de ressaca"',
                            full_text=True).decode()
    assert "1 ocorrência" in results
    assert "Com aspas, você encontra a frase exata" in results
    assert "Ler na parte deste trecho" in results
    assert "#trecho-1" in results
    page = reader.read_page(record.work_id,
                            find='"olhos de ressaca"').decode()
    assert "1 trecho da sua busca destacado nesta parte." in page
    assert ('<mark class="trecho" id="trecho-1">olhos de ressaca'
            '</mark>') in page
