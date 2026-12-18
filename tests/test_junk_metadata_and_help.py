"""A producer placeholder is a blank, not a declaration -- and the
manual knows what the product does.

Hidden-client findings (2026-12-18): an EPUB whose dc:creator was
"Unknown" counted as a declared author, so it beat the author a
person typed for a whole batch and was signed as Unknown, with the
report praising "title and author from the file itself"; a
600-character batch author was signed past the field's own
maxlength, year 0 was accepted in silence, and /help mentioned
none of the batch, the two versions, the extra-large book, 42,5,
or the chapter index.  These tests hold the repairs -- including
the line that matters most: "Anonymous" is a real bibliographic
claim and is never treated as junk, and nothing a person types is
ever filtered.
"""

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.metadata import extract_epub_metadata, extract_pdf_metadata
from cypherlibrary.reader import MAX_ADD_FIELD_CHARS, MAX_BATCH_FILES, Reader

from test_pdf_metadata import XMP, make_pdf
from test_stale_tab_reading_size_and_batch_author import (
    BATCH, get, hidden, make_epub, multipart, request)


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="junk-shelf", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    yield node, base
    server.shutdown()


def portuguese(tmp_path, monkeypatch, name="pt"):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    return Reader(Node(name=name, path=tmp_path / name))


# --- what a file states, and what it does not ------------------------

@pytest.mark.parametrize("creator", [
    "Unknown", "[UNKNOWN]", "unknown author", "Author Unknown",
    "autor desconhecido", "Autora Desconhecida", "desconhecido",
    "não informado", "sem autor", "autor desconocido",
    "N/A", "n.a.", "None", "null", "TBD", "-", "—", "?", "...",
])
def test_a_placeholder_author_states_no_author(creator):
    found = extract_epub_metadata(make_epub("Obra Real", creator))
    assert found.title == "Obra Real"
    assert found.author == ""
    assert found.junk_author == creator  # kept, to be said aloud


@pytest.mark.parametrize("creator", [
    # An anonymous work is a fact, not an unfilled field: the
    # Cartas Chilenas are catalogued exactly so.
    "Anônimo", "Anonymous", "anonimo", "s.n.", "Vários autores",
    "Various Authors", "et al.",
    # And a real name that merely contains a junk word, whole-field
    # comparison only.
    "John Unknown", "Desconhecido, José", "None of the Above",
    "Machado de Assis",
])
def test_anonymous_and_real_names_are_never_junk(creator):
    found = extract_epub_metadata(make_epub("Obra Real", creator))
    assert found.author == creator
    assert found.junk_author == ""


@pytest.mark.parametrize("title", [
    "untitled", "Untitled", "Untitled 2", "untitled document",
    "sem título", "Sem Título (1)", "documento sem título",
    "sin título", "Document1", "Documento2", "Unknown", "-",
])
def test_a_placeholder_title_states_no_title(title):
    found = extract_epub_metadata(make_epub(title, "Autora Real"))
    assert found.title == ""
    assert found.junk_title == title
    assert found.author == "Autora Real"


@pytest.mark.parametrize("title", [
    "Document", "Untitled Poems", "Sem Título e Outras Histórias",
    "O Desconhecido", "Unknown Lands", "Dom Casmurro",
])
def test_a_real_title_is_never_junk(title):
    found = extract_epub_metadata(make_epub(title, "Autora"))
    assert found.title == title and found.junk_title == ""


def test_a_placeholder_beside_a_real_name_drops_alone():
    # Converters leave "Unknown" next to the actual author, and a
    # junk first title next to a real second one.
    epub = make_epub(
        "untitled</dc:title><dc:title>Obra Real",
        "Unknown</dc:creator><dc:creator>Autora Real")
    found = extract_epub_metadata(epub)
    assert (found.title, found.author) == ("Obra Real", "Autora Real")
    assert found.junk_title == found.junk_author == ""


def test_pdf_placeholders_in_xmp_and_info():
    junk = extract_pdf_metadata(make_pdf(
        b"/Title (untitled) /Author (Unknown)"))
    assert junk.title == junk.author == ""
    assert (junk.junk_title, junk.junk_author) == ("untitled", "Unknown")
    # A junk XMP packet never blocks the real Info dictionary.
    xmp = XMP.replace(b"XMP Title", b"untitled").replace(
        b"First Author", b"Unknown").replace(b"Second Author", b"N/A")
    found = extract_pdf_metadata(make_pdf(
        b"/Title (Info Title) /Author (Info Author)", xmp=xmp))
    assert (found.title, found.author) == ("Info Title", "Info Author")
    # Anonymous in a PDF stands too.
    kept = extract_pdf_metadata(make_pdf(
        b"/Title (Panfleto) /Author (Anonymous)"))
    assert kept.author == "Anonymous"


def test_there_is_no_year_zero_in_a_file():
    assert extract_epub_metadata(
        make_epub("Obra", "A", date="0000")).year is None
    assert extract_epub_metadata(
        make_epub("Obra", "A", date="1899")).year == 1899
    assert extract_epub_metadata(
        make_epub("Obra", "A", date="-400")).year == -400


# --- the batch, over real HTTP ----------------------------------------

def post_batch(base, fields, files):
    token = hidden(get(base, "/add"), "token")
    body, kind = multipart(
        {"token": token, "batch": "1", "kind": "", "language": "",
         "tags": "", "license": "Public domain",
         "confirm_shared_license": "1", **fields},
        [("books", name, data) for name, data in files])
    return request(base, "POST", "/add", body=body,
                   headers={"Content-Type": kind})


def test_unknown_never_beats_the_author_you_typed(shelf):
    node, base = shelf
    status, _, raw = post_batch(
        base, {"author": "Autora Digitada", "year": "2020"},
        [("x.epub", make_epub("Obra Real", "Unknown", date="2006")),
         ("y.pdf", make_pdf(b"/Title (Obra PDF) /Author (N/A)")),
         ("z.epub", make_epub("Cartas", "Anônimo"))])
    page = raw.decode()
    assert status == 200, page
    records = {r.title: r for r in node.records.values()}
    # The typed author fills the blanks the placeholders left...
    assert records["Obra Real"].author == "Autora Digitada"
    assert records["Obra Real"].year == 2006  # declared, kept
    assert records["Obra PDF"].author == "Autora Digitada"
    # ...and an anonymous work stays anonymous: declared wins.
    assert records["Cartas"].author == "Anônimo"
    # The report says what the file said and what was done, never
    # "title and author from the file itself" for a placeholder.
    assert "“Unknown”" in page and "counted as no author" in page
    assert "“N/A”" in page
    assert "did not replace" in page  # the anonymous one


def test_placeholder_without_a_typed_author_enters_unnamed_aloud():
    node = Node("shelf")
    reader = Reader(node)
    report = reader.add_many_uploads(dict(BATCH), [
        ("x.epub", make_epub("Obra Real", "autor desconhecido"))])
    assert report[0]["status"] == "added"
    assert "“autor desconhecido”" in report[0]["reason"]
    assert "entered without an author" in report[0]["reason"]
    assert list(node.records.values())[0].author == ""
    page = reader.batch_report_page(report).decode()
    assert "without an author" in page  # counted, too


def test_untitled_is_refused_in_a_batch_and_asked_for_singly():
    node = Node("shelf")
    reader = Reader(node)
    report = reader.add_many_uploads(dict(BATCH), [
        ("x.epub", make_epub("untitled", "Autora Real")),
        ("um.txt", b"um\n")])
    assert [row["status"] for row in report] == ["refused", "added"]
    assert "“untitled”" in report[0]["reason"]
    assert "never guesses" in report[0]["reason"]
    assert "untitled" not in {r.title for r in node.records.values()}
    # Singly, the refusal names the placeholder and asks...
    with pytest.raises(ValueError) as caught:
        reader.add_upload(
            {"license": "Public domain"}, "x.epub",
            make_epub("untitled", "Autora Real"))
    assert "“untitled”" in str(caught.value)
    # ...and a work really called so enters the moment a person
    # types it: typed fields are never filtered.
    reader.add_upload(
        {"license": "Public domain", "title": "Untitled",
         "author": "Unknown"}, "x.epub",
        make_epub("untitled", "Autora Real"))
    typed = {r.title: r for r in node.records.values()}["Untitled"]
    assert typed.author == "Unknown"  # the person's claim, standing


def test_single_junk_author_signs_no_unknown():
    node = Node("shelf")
    Reader(node).add_upload(
        {"license": "Public domain"}, "x.epub",
        make_epub("Obra Real", "Unknown"))
    assert list(node.records.values())[0].author == ""


def test_batch_author_cap_and_year_zero_refuse_at_the_form(shelf):
    node, base = shelf
    status, _, raw = post_batch(
        base, {"author": "A" * 600, "year": "1899",
               "license": "Licenca Marcadora",
               "tags": "etiqueta-marcadora"},
        [("a.txt", b"um\n")])
    page = raw.decode()
    assert status == 400 and not node.records
    batch = page[page.index('id="batch"'):]
    assert f"at most {MAX_ADD_FIELD_CHARS} characters" in batch
    # The page's own maxlength and the real cap are one number.
    assert f'maxlength="{MAX_ADD_FIELD_CHARS}"' in batch
    for marker in ("Licenca Marcadora", "etiqueta-marcadora", "1899",
                   "A" * 600):
        assert marker in batch, marker[:30]
    # Exactly at the cap is a real, if long, author.
    reader = Reader(Node("cap"))
    report = reader.add_many_uploads(
        dict(BATCH, author="A" * MAX_ADD_FIELD_CHARS),
        [("a.txt", b"um\n")])
    assert report[0]["status"] == "added"
    # A long author a *file* declares keeps the catalog's limit:
    # it was never typed into that field.
    node2 = Node("long")
    Reader(node2).add_many_uploads(dict(BATCH), [
        ("x.epub", make_epub("Obra", "B" * 600))])
    assert len(list(node2.records.values())[0].author) == 600
    # Year 0, in both forms, refused aloud with the way out.
    status, _, raw = post_batch(
        base, {"author": "Autora Marcadora", "year": "0"},
        [("a.txt", b"um\n")])
    page = raw.decode()
    assert status == 400 and not node.records
    assert "no year 0" in page and "Autora Marcadora" in page
    with pytest.raises(ValueError) as caught:
        Reader(Node("one")).add_upload(
            {"license": "Public domain", "title": "Obra",
             "year": "0"}, "a.txt", b"um\n")
    assert "no year 0" in str(caught.value)


def test_junk_words_in_portuguese(tmp_path, monkeypatch):
    reader = portuguese(tmp_path, monkeypatch)
    report = reader.add_many_uploads(
        dict(BATCH, author="Autora Digitada"), [
            ("x.epub", make_epub("Obra Real", "Unknown")),
            ("y.epub", make_epub("untitled", "Autora"))])
    assert "contou como sem autor" in report[0]["reason"]
    assert "autor do lote que você digitou foi usado" in report[0]["reason"]
    assert "nunca adivinha" in report[1]["reason"]
    assert "placeholder" not in " ".join(r["reason"] for r in report)
    with pytest.raises(ValueError) as caught:
        reader.add_many_uploads(
            dict(BATCH, author="A" * 600), [("a.txt", b"um\n")])
    assert "nada foi adicionado" in str(caught.value)
    assert "500 caracteres" in str(caught.value)
    with pytest.raises(ValueError) as caught:
        reader.add_many_uploads(
            dict(BATCH, year="0"), [("a.txt", b"um\n")])
    assert "não existe ano 0" in str(caught.value)
    form = reader.add_page().decode()
    assert "conta como branco" in form  # the form tells it too


# --- the manual ---------------------------------------------------------

def test_help_knows_the_product(shelf):
    _, base = shelf
    page = get(base, "/help")
    for marker in (
            f"up to {MAX_BATCH_FILES} EPUB", "one batch",
            "report file by file", "author of all these files",
            "“Unknown”", "“untitled”", "never guesses a title",
            "two versions", "newer version", "Keep as a new draft",
            "nothing saves by itself while you type",
            "42,5", "43%", "Book index", "Go to a chapter", "CXXIX",
            "Extra large", "Sans-serif",
            "never smaller than the text"):
        assert marker in page, marker
    # The old falsehood -- the book's own sizes win -- is gone, and
    # no live network is promised: off until switched on, as ever.
    assert "remain the book's, and your browser's zoom" not in page
    assert "off until you switch it on" in page


def test_help_in_portuguese_whole(tmp_path, monkeypatch):
    page = portuguese(tmp_path, monkeypatch).help_page().decode()
    for marker in (
            "Vários arquivos de uma vez", f"até {MAX_BATCH_FILES} arquivos",
            "relatório arquivo a arquivo", "autor de todos estes arquivos",
            "“Unknown”", "“autor desconhecido”", "“untitled”",
            "duas versões aparecem", "versão mais nova",
            "Guardar como rascunho novo",
            "nada se salva sozinho enquanto você digita",
            "42,5", "43%", "arredondamento",
            "Índice do livro", "Ir ao capítulo",
            "Extragrande", "Sem serifa",
            "nunca menores que o texto",
            "chegam ao livro mesmo"):
        assert marker in page, marker
    # No new sentence left in English, no jargon, no old falsehood.
    for leftover in ("Several files", "Inside a long book",
                     "two versions appear", "placeholder",
                     "continuam sendo do livro, e o zoom",
                     "Your reading progress"):
        assert leftover not in page, leftover
