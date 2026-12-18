"""Search in the book being read reaches the whole book.

Reproduced by hidden clients on the exact published 0.25.0: the
reading page and the record had no search box at all, so finding a
sentence meant leaving the book and rescanning the whole shelf;
and when the shelf search did lead back, highlighting stopped at
the first hundred passages of a part with no continuation -- the
100th Capitú sits at about 29% of Dom Casmurro, so some 71% of
the novel was unreachable by search, for a character's name, the
most natural search there is. Navigation was blind numbers with
no chapter or words, and loose words painted the whole stretch
between them, dialogue included, under a count that disagreed
with the shelf search's without a word of explanation.

Now the reading page carries "Search in this book": this book
only, every occurrence listed a page at a time with its chapter
and its words, each a plain link landing on it, the highlight a
window of a hundred around the one asked for. Quoted is the exact
phrase; loose words list the places they meet, paint the words,
and state the exact phrase's own count beside them.
"""

import http.client
import re

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.fulltext import occurrences_in_text
from cypherlibrary.reader import Reader

from test_epub_links import chapter, make_book

ROMANCE = "\n\n".join(
    f"Passagem numero {i} com Capitú olhando o mar {i}."
    for i in range(1, 346))


def shelf(text=ROMANCE, title="Romance"):
    node = Node(name="in-book")
    record = node.add_work(
        text.encode(), Identity.generate(), title=title,
        author="Autora Exemplo", language="pt",
        license="Public domain", format="txt")
    return node, record


def listing(page):
    found = re.search(
        r'<details class="occurrences".*?</details>', page, re.S)
    assert found
    return found.group(0)


def test_the_reading_page_carries_the_box_and_the_whole_list():
    node, record = shelf()
    reader = Reader(node)
    plain = reader.read_page(record.work_id).decode()
    assert "Search in this book" in plain
    assert 'name="achar"' in plain and "<script" not in plain
    page = reader.read_page(record.work_id, find="capitu",
                            list_page=1).decode()
    # What the list says is what can be reached: 345, fifty at a
    # time, the highlight still one window of a hundred.
    assert "345 occurrences in this book." in page
    assert page.count('id="trecho-') == 100
    assert "List page 1 of 7." in page
    assert listing(page).count("<li>") == 50
    assert "olhando o mar 50." in listing(page)
    last = reader.read_page(record.work_id, find="capitu",
                            list_page=7).decode()
    assert listing(last).count("<li>") == 45
    assert "trecho=345" in listing(last)
    assert "olhando o mar 345." in listing(last)
    # Past the end clamps, never errors.
    assert "List page 7 of 7." in reader.read_page(
        record.work_id, find="capitu", list_page=999).decode()


def test_an_occurrence_past_the_hundredth_lands_on_itself():
    node, record = shelf()
    reader = Reader(node)
    for number in (100, 101, 201, 345):
        page = reader.read_page(record.work_id, find="capitu",
                                passage=number).decode()
        assert (f'<mark class="trecho" id="trecho-{number}">'
                f"Capitú</mark> olhando o mar {number}.") in page
        assert page.count('id="trecho-') <= 100
    # The window around 201 is 201-300, and the list opens on
    # the page that carries it.
    page = reader.read_page(record.work_id, find="capitu",
                            passage=201).decode()
    assert 'id="trecho-300"' in page
    assert 'id="trecho-200"' not in page
    assert "List page 5 of 7." in page
    # A number the book does not have is ignored, not an error.
    page = reader.read_page(record.work_id, find="capitu",
                            passage=99999).decode()
    assert 'id="trecho-1"' in page


def test_occurrences_cross_parts_with_book_wide_numbers():
    filler = "Era uma vez uma biblioteca inteira e calma. " * 100
    text = ("ressaca no comeco.\n\n" + (filler + "\n\n") * 300
            + "ressaca no fim distante.\n")
    assert len(text) > 1_000_000
    node, record = shelf(text, "Longo")
    reader = Reader(node)
    page = reader.read_page(record.work_id, find="ressaca",
                            list_page=1).decode()
    assert "2 occurrences in this book." in page
    assert "part 2" in listing(page)
    assert "trecho=2" in listing(page)
    landed = reader.read_page(record.work_id, find="ressaca",
                              passage=2).decode()
    assert ('<mark class="trecho" id="trecho-2">ressaca</mark>'
            " no fim distante.") in landed


def test_loose_words_say_what_they_count_and_paint_the_words():
    text = ("Os olhos de ressaca dela.\n\n"
            + "Um capitulo inteiro de mar calmo e ceu limpo. " * 40
            + "\n\nOs olhos de Capitú, quando recebeu o mimo, nao "
              "se descrevem; nao eram obliquos, nem de ressaca.\n")
    node, record = shelf(text)
    reader = Reader(node)
    page = reader.read_page(record.work_id,
                            find="olhos de ressaca").decode()
    assert "2 places in this book where all the words" in page
    assert "the exact phrase appears 1 time" in page
    marks = re.findall(r'<mark class="trecho"[^>]*>([^<]*)</mark>',
                       page)
    # The words, never the paragraph between them.
    assert marks and max(len(mark) for mark in marks) <= 7
    assert "quando recebeu" not in "".join(marks)
    quoted = reader.read_page(record.work_id,
                              find='"olhos de ressaca"').decode()
    assert "1 occurrence in this book." in quoted
    assert re.findall(r'<mark class="trecho"[^>]*>([^<]*)</mark>',
                      quoted) == ["olhos de ressaca"]
    # Words that never meet list nothing dressed up as a passage.
    scattered = shelf("olhos aqui.\n\n" + "mar calmo. " * 400
                      + "\n\nressaca acolá, de longe.\n")
    page = Reader(scattered[0]).read_page(
        scattered[1].work_id, find="olhos de ressaca").decode()
    assert "never appear close together" in page
    assert 'id="trecho-' not in page


def test_zero_is_honest_about_old_spelling():
    # 0.27.0 inverted this on purpose: today's spelling finds
    # the edition's words, shown as printed. A true zero still
    # names the term searched and the old forms that slip through.
    node, record = shelf("A theoria e a pharmacia da bella casa.\n")
    page = Reader(node).read_page(record.work_id,
                                  find="teoria").decode()
    assert "does not appear in this book's own text" not in page
    assert 'id="trecho-1"' in page and "theoria" in page
    zero = Reader(node).read_page(record.work_id,
                                  find="ausente").decode()
    assert "“ausente” does not appear in this book's own text" in zero
    assert "teoria finds theoria, janela finds janella" in zero
    assert "throno, jornaes, machina" in zero


def test_the_list_names_the_chapter_and_escapes_the_book():
    data = make_book([
        ("c1", "cap1.xhtml", chapter(
            "Um", "<h1>CAPITULO I</h1><h2>O comeco</h2>"
            "<p>Capitú apareceu cedo.</p>")),
        ("c2", "cap2.xhtml", chapter(
            "Dois", "<h1>CAPITULO II</h1><h2>O meio</h2>"
            "<p>Capitú &lt;script&gt;alert(1)&lt;/script&gt; "
            "voltou.</p>")),
    ])
    node = Node(name="in-book-epub")
    record = node.add_work(
        data, Identity.generate(), title="Livro", author="Ana",
        format="epub", license="Public domain")
    page = Reader(node).read_page(record.work_id, find="capitu",
                                  list_page=1).decode()
    items = re.findall(r"<li>(.*?)</li>", listing(page), re.S)
    assert len(items) == 2
    assert "comeco" in items[0] or "CAPITULO I" in items[0]
    assert "meio" in items[1] or "CAPITULO II" in items[1]
    assert "<script>alert" not in page
    assert "&lt;script&gt;" in listing(page)


def test_a_bound_that_bites_is_declared(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_BOOK_OCCURRENCES", 10)
    node, record = shelf()
    page = Reader(node).read_page(record.work_id, find="capitu",
                                  list_page=1).decode()
    assert "more than the list carries" in page
    assert "the first 10" in page
    assert "345 occurrences" not in page
    # Loose words too common for the co-occurrence walk say so
    # at the engine, so no caller can present a floor as a total.
    _spans, _more, exact, common = occurrences_in_text(
        "alfa beta gama. " * 2100, "alfa beta", 50_000)
    assert common and exact == 2100


def test_the_route_carries_the_occurrence_and_shrugs_at_junk():
    node, record = shelf()
    server, base = serve_reader_in_thread(node)
    try:
        conn = http.client.HTTPConnection(
            base.split("://", 1)[1], timeout=10)
        conn.request(
            "GET", f"/read/{record.work_id}"
                   "?achar=capitu&trecho=201")
        body = conn.getresponse().read().decode()
        assert 'id="trecho-201"' in body
        conn.request(
            "GET", f"/read/{record.work_id}"
                   "?achar=capitu&trecho=abc&lista=-3")
        response = conn.getresponse()
        assert response.status == 200
        assert 'id="trecho-1"' in response.read().decode()
    finally:
        server.shutdown()


def test_it_speaks_portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)
    node, record = shelf()
    reader = Reader(node)
    assert "Buscar neste livro" in reader.read_page(
        record.work_id).decode()
    page = reader.read_page(record.work_id, find="capitu",
                            list_page=1).decode()
    assert "345 ocorrências neste livro." in page
    assert "Todas, na ordem do livro — capítulo e palavras" in page
    assert "Página 1 de 7 da lista." in page
    assert "Só este livro foi buscado." in page
    loose = reader.read_page(record.work_id,
                             find="capitu olhando").decode()
    assert "a frase exata aparece" in loose
    manual = reader.help_page().decode()
    assert "Buscar neste livro" in manual
    assert "frase exata" in manual and "theoria" in manual
