"""The remembered sentence wins, and the small frictions close.

Reproduced by hidden clients on the published 0.9.1: unquoted
"conselheiro Vale morreu" put a book repeating the common words
first with "256 occurrences" (the words summed, read as relevance),
"apoplexia fulminante" showed a snippet without "apoplexia", and
the place was the spine file's first heading, never CAPITULO I. A
received program's page repeated no warning and offered reading
progress; an empty search said "0 works match"; capitulo=-1 jumped
silently to chapter I; the trash rounded one file two ways; and
the books shelf offered no order of its own.
"""

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.catalog import CatalogRecord
from cypherlibrary.fulltext import match_segments
from cypherlibrary.i18n import display_size
from cypherlibrary.reader import Reader
from cypherlibrary.search import SearchFilters

from test_book_index_048 import INDEXED


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def _shelf(works):
    node, curator = Node(name="adjacency"), Identity.generate()
    for title, text in works:
        node.add_work(text.encode(), curator, title=title,
                      author="Autora", language="pt",
                      license="Public domain", format="txt")
    return node


def test_adjacency_beats_raw_counts_and_count_is_honest():
    node = _shelf([
        # The common words everywhere, the sentence nowhere.
        ("Repetido", ("vale morreu conselheiro solto. " * 5
                      + "vale " * 200 + "morreu " * 200)),
        ("Certo", "Era uma vez. O conselheiro Vale morreu cedo."),
        ("Perto", "O conselheiro, depois de muito vale, morreu."),
        ("Longe", "conselheiro " + "pedra " * 300
         + "vale " + "pedra " * 300 + "morreu"),
    ])
    report = node.search_full_text("conselheiro Vale morreu")
    titles = [h.record.title for h in report.hits]
    assert titles[0] == "Certo"
    assert titles[-1] == "Longe"
    by_title = {h.record.title: h for h in report.hits}
    assert by_title["Certo"].kind == "exact"
    assert by_title["Certo"].occurrences == 1  # the phrase, not a sum
    assert by_title["Longe"].kind == "scattered"
    assert by_title["Longe"].occurrences == 0
    # Quoted and whole-word rules unchanged.
    assert [h.record.title for h in node.search_full_text(
        '"conselheiro Vale morreu"').hits] == ["Certo"]
    assert node.search_full_text("conselheiros").hits == []
    # The page says what the number is, in Portuguese.
    page = Reader(node).search(
        "conselheiro Vale morreu", full_text=True).decode()
    assert "a frase exata aparece 1 vez" in page
    assert "não aparecem juntas num mesmo trecho" in page
    assert "256 ocorrências" not in page


def test_wide_passage_snippet_holds_every_word_no_replacements():
    text = ("apoplexia " + "palavra comum da casa " * 20
            + "fulminante ao longo do\ufffd\ufffd\ufffd fim")
    snippet, _where, _n, _rank, kind = match_segments(
        [("CAPITULO I", text)], "apoplexia fulminante")
    assert kind == "near"
    assert "apoplexia" in snippet and "fulminante" in snippet
    assert "\ufffd" not in snippet


def test_real_helena_names_its_chapter_not_the_license():
    from cypherlibrary.classics_bundled import BUNDLED_CLASSICS, unpack
    from cypherlibrary.fulltext import extract_segments
    entry = next(e for e in BUNDLED_CLASSICS if e[0] == "Helena")
    segments = extract_segments("epub", unpack(entry))
    for query in ("conselheiro Vale morreu", "apoplexia fulminante"):
        snippet, where, count, _rank, kind = match_segments(
            segments, query)
        assert where == "CAPITULO I", query
        assert kind == "exact" and count == 1
        assert "Gutenberg" not in where


def test_non_book_page_warns_in_every_state_and_asks_no_progress():
    node, curator = Node(name="ficha"), Identity.generate()
    program = node.add_work(
        b"MZ\x90\x00" + bytes(300), curator, title="Programa",
        author="Alguém", language="pt", format="exe",
        license="Declared public domain")
    book = node.add_work(
        "Um livro comum.\n".encode(), curator, title="Livro",
        author="Autora", language="pt", format="txt",
        license="Public domain")
    reader = Reader(node)
    held = reader.work_page(program.work_id).decode()  # network off
    assert "parece um programa, não um livro" in held
    assert "nunca executa" in held and ".bin" in held
    assert "não é uma garantia" in held
    assert "/progress/" not in held and "Sua leitura" not in held
    # Catalog only, offline: the receiver hears it before any network.
    other = Node(name="recebe")
    other.records["r"] = program
    offline = Reader(other).work_page(program.work_id).decode()
    assert "nunca executa" in offline and ".bin" in offline
    assert "/progress/" not in offline
    # A book keeps its reading form and gets no warning.
    page = reader.work_page(book.work_id).decode()
    assert "/progress/" in page and "nunca executa" not in page


def test_empty_search_asks_for_a_word_filters_still_browse():
    node = _shelf([("Livro", "palavras da casa")])
    reader = Reader(node)
    for query in ("", "   ", "!!!"):
        page = reader.search(query).decode()
        assert "Digite uma palavra para buscar" in page
        assert "0 obras combinam" not in page
    inside = reader.search("", full_text=True).decode()
    assert "Digite uma palavra para buscar" in inside
    # Filters alone are a real browse, untouched.
    page = reader.search(
        "", filters=SearchFilters(languages=("pt",))).decode()
    assert "Livro" in page


def test_signed_chapter_number_misses_plainly():
    node = Node(name="capitulos")
    record = node.add_work(
        INDEXED, Identity.generate(), title="Livro com Indice", author="Ana Autora",
        format="epub", license="Public domain")
    reader = Reader(node)
    anchor, _page = reader.chapter_jump(record.work_id, "1")
    assert anchor
    for asked in ("-1", "+1", "capítulo -1", "−1"):
        anchor, page = reader.chapter_jump(record.work_id, asked)
        assert anchor is None, asked
        assert asked in page.decode()


def test_trash_one_size_for_one_file(tmp_path):
    node = Node(name="trash", path=tmp_path / "shelf")
    record = node.add_work(
        ("Texto único da casa. " * 10000).encode(),
        Identity.generate(), title="Único", author="Ana",
        format="txt", language="pt")
    reader = Reader(node)
    reader.remove_work(record.work_id)
    size = display_size("pt-BR", node.trash_size(record.work_id))
    removed = reader.removed_page().decode()
    # Total and card are the same file, so the same words.
    assert removed.count(size) >= 2
    assert size in reader.trash_delete_page(record.work_id).decode()


def test_books_order_by_author_title_year_and_recent():
    node = Node()
    rows = [("Zelo", "Ana", 1900, 1700000003),
            ("Alfa", "Zeca", 1850, 1700000001),
            ("Meio", "Bruno", None, 1700000002)]
    for i, (title, author, year, made) in enumerate(rows):
        node.records[f"r{i}"] = CatalogRecord(
            work_id="cl1-%064x" % (7000 + i), title=title,
            author=author, format="txt", year=year,
            curator="c" * 64, signature="b" * 128, created_at=made)
    reader = Reader(node)
    page = reader.home().decode()
    assert "Ordenar por:" in page
    for value in ("author", "title", "year", "recent"):
        assert f"/shelf?sort={value}" in page
    title = reader.home(sort="title").decode()
    assert title.index("Alfa") < title.index("Meio") < title.index("Zelo")
    year = reader.home(sort="year").decode()
    # Oldest stated first; no year last, never year zero.
    assert year.index("Alfa") < year.index("Zelo") < year.index("Meio")
    assert "sem ano declarado vêm por último" in year
    recent = reader.home(sort="recent").decode()
    assert recent.index("Zelo") < recent.index("Meio") \
        < recent.index("Alfa")
    # An unknown order is the grouped shelf, not an error.
    assert "ordem alfabética por autor" in \
        reader.home(sort="lixo").decode()
