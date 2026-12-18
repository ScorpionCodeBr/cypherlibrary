"""The wrong file at the door: a name is a claim, checked first.

A photo renamed ``book.epub`` used to enter whenever a title was
typed -- the metadata failure was swallowed, the work was signed
and replicable, and it would never open on any shelf. Every door a
person adds a file through (the reader's Add a book, the CLI
``add``, bulk ``add-many``) now holds the bytes to the readable
format their name claims, with the reader's own gates, and refuses
in plain words while the person can still pick the right file.

The other half matters as much: only a false claim is refused.
Any other file still enters under its real name, and a Portuguese
text saved years ago in Windows-1252 -- or a Notepad "Unicode"
UTF-16 file -- is a legitimate book that must read and search as
its words, not as replacement characters.
"""

import io
import zipfile

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.bulk import plan_bulk_import
from cypherlibrary.cli import main
from cypherlibrary.formatcheck import (
    ClaimedFormatError,
    check_claimed_format,
    decode_plain_text,
    plain_text_problem,
)
from cypherlibrary.reader import Reader
from cypherlibrary.work import work_id_for
from test_bulk import make_pdf
from test_reader_upload import make_epub, post_add, token_from

JPEG = (b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01"
        b"\x00\x00" + bytes(range(256)) * 8 + b"\xff\xd9")
PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + bytes(range(256)) * 4
TEXT = b"Isto e um texto comum, sem cabecalho nenhum.\n" * 20
CONTROLS = bytes([1, 2, 3, 4, 5, 6, 7, 14, 15, 16]) * 50
LEGACY_WORDS = ("Capítulo um.\nO coração da mãe não esquece a "
                "“lição” — nunca.\n")
CP1252 = LEGACY_WORDS.encode("cp1252")
TYPED = {"title": "Título Digitado", "author": "Alguém",
         "license": "Public domain"}


def _zip_bytes():
    # A whole DOCX package: the door now checks the document is
    # there, so a lone part in a ZIP is a broken one.
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.'
            'openxmlformats.org/package/2006/content-types"/>')
        archive.writestr(
            "word/document.xml",
            '<?xml version="1.0"?><w:document xmlns:w="http://'
            'schemas.openxmlformats.org/wordprocessingml/2006/'
            'main"><w:body/></w:document>')
    return buffer.getvalue()


DOCX = _zip_bytes()


def _epub_without_metadata():
    container = (
        '<?xml version="1.0"?>\n<container version="1.0" '
        'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles>'
        "</container>")
    opf = ('<?xml version="1.0" encoding="UTF-8"?>'
           '<package xmlns="http://www.idpf.org/2007/opf" '
           'version="3.0"><metadata '
           'xmlns:dc="http://purl.org/dc/elements/1.1/"/>'
           "<manifest/><spine/></package>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", container)
        archive.writestr("OEBPS/content.opf", opf)
    return buffer.getvalue()


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="wrong-file", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    yield node, base
    server.shutdown()


# -- the app refuses, and nothing is signed -------------------------

@pytest.mark.parametrize("filename,data", [
    ("foto.epub", JPEG),          # the reported case
    ("foto.EPUB", JPEG),          # case does not sneak past
    ("documento.epub", DOCX),     # a ZIP, but no EPUB package
    ("texto.pdf", TEXT),
    ("foto.pdf", JPEG),
    ("foto.txt", JPEG),
    ("imagem.md", PNG),
    ("documento.txt", DOCX),
    ("binario.txt", CONTROLS),
    ("livro.txt", make_pdf()),    # a real PDF under a text name
])
def test_app_refuses_a_false_claim_even_with_a_typed_title(
        tmp_path, filename, data):
    node = Node(name="door", path=tmp_path / "shelf")
    with pytest.raises(ValueError, match="nothing was added"):
        Reader(node).add_upload(dict(TYPED), filename, data)
    work_id = work_id_for(data)
    assert not node.has_work(work_id)
    assert node.records_for(work_id) == []
    assert not node.pinned
    # Refused before the curator identity is even minted.
    assert not (node.path / "curator.key").exists()


def test_refusal_page_keeps_what_the_person_typed(shelf):
    node, base = shelf
    token, _ = token_from(base)
    status, _, body = post_add(base, {
        "token": token, "title": "Título Digitado",
        "author": "Autora Digitada", "license": "Public domain",
    }, "foto.epub", JPEG)
    page = body.decode()
    assert status == 400
    assert "not an EPUB LIV can open" in page
    assert "Check that you picked the right file" in page
    assert 'value="Título Digitado"' in page
    assert 'value="Autora Digitada"' in page
    assert 'value="Public domain"' in page
    assert not node.pinned


def test_refusal_speaks_portuguese_on_the_page(tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    node = Node(name="porta", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    try:
        token, _ = token_from(base)
        status, _, body = post_add(
            base, {"token": token, **TYPED}, "foto.epub", JPEG)
        page = body.decode()
        assert status == 400
        assert ("esse arquivo tem nome de EPUB, mas não é um EPUB "
                "que o LIV consiga abrir") in page
        assert "Confira se você escolheu o arquivo certo" in page
        assert "nothing was added" not in page
        status, _, body = post_add(
            base, {"token": token, **TYPED}, "foto.txt", JPEG)
        page = body.decode()
        assert status == 400
        assert "esse arquivo tem nome de .txt, mas por dentro " \
               "não é texto" in page
        status, _, body = post_add(
            base, {"token": token, **TYPED}, "texto.pdf", TEXT)
        assert status == 400
        assert "esse arquivo tem nome de PDF" in body.decode()
        assert not node.pinned
    finally:
        server.shutdown()


# -- the real books still enter --------------------------------------

def test_valid_epub_and_pdf_enter_typed_or_prefilled():
    node = Node(name="real")
    reader = Reader(node)
    # Typed fields win, exactly as before the gate.
    work_id, _ = reader.add_upload(dict(TYPED), "dom.epub", make_epub())
    assert node.records_for(work_id)[0].title == "Título Digitado"
    # A sound package that states no metadata at all.
    work_id, _ = reader.add_upload(
        dict(TYPED), "sem-ficha.epub", _epub_without_metadata())
    assert node.has_work(work_id)
    work_id, _ = reader.add_upload(dict(TYPED), "paper.pdf", make_pdf())
    assert node.records_for(work_id)[0].format == "pdf"
    # A header and little else used to enter here, and the hidden
    # clients signed one as a success: the frontier and its
    # exemptions (scanned, encrypted, unseen whole) live in
    # test_broken_pdf_docx_and_dark_buttons.py.
    for data in (b"%PDF-1.4\n%%EOF\n",
                 b"%PDF-1.7\ntrailer\n<< /Encrypt 9 0 R >>\n%%EOF\n"):
        with pytest.raises(ValueError, match="nothing was added"):
            reader.add_upload(dict(TYPED), "x.pdf", data)
        assert not node.has_work(work_id_for(data))
    # Broken/hostile XMP does not turn a real PDF away; it only
    # loses the prefill.
    hostile_xmp = make_pdf().replace(
        b"%%EOF",
        b"<x:xmpmeta><!DOCTYPE x [<!ENTITY b \"b\">]>"
        b"</x:xmpmeta>\n%%EOF", 1)
    work_id, _ = reader.add_upload(dict(TYPED), "xmp.pdf", hostile_xmp)
    assert node.has_work(work_id)


def test_any_other_file_still_enters_under_its_real_name():
    # A known document enters with no friction; a non-book is no
    # longer silent (test_non_book_asks_first.py) -- confirmed, it
    # still enters under its real name, never refused.
    from cypherlibrary.formatcheck import NonBookConfirmationNeeded
    node = Node(name="any")
    reader = Reader(node)
    work_id, already = reader.add_upload(
        dict(TYPED), "documento.docx", DOCX)
    assert node.has_work(work_id) and not already
    assert node.records_for(work_id)[0].format == "docx"
    for filename, data, fmt in [
            ("foto.jpg", JPEG, "jpg"),
            ("sem-extensao", PNG, ""),
            ("arquivo.bin", CONTROLS, "bin")]:
        with pytest.raises(NonBookConfirmationNeeded):
            reader.add_upload(dict(TYPED), filename, data)
        work_id, already = reader.add_upload(
            dict(TYPED), filename, data, confirmed_non_book=True)
        assert node.has_work(work_id) and not already
        assert node.records_for(work_id)[0].format == fmt


# -- legacy text is a book, shown and found as its words -------------

def test_windows_1252_text_reads_and_searches_correctly():
    node = Node(name="legado")
    reader = Reader(node)
    work_id, _ = reader.add_upload(dict(TYPED), "legado.txt", CP1252)
    page = reader.read_page(work_id).decode()
    assert "O coração da mãe não esquece a “lição” — nunca." in page
    assert "\ufffd" not in page
    report = node.search_full_text("coração")
    assert [hit.record.work_id for hit in report.hits] == [work_id]
    assert "coração" in report.hits[0].snippet


@pytest.mark.parametrize("data", [
    LEGACY_WORDS.encode("utf-8"),
    b"\xef\xbb\xbf" + LEGACY_WORDS.encode("utf-8"),
    LEGACY_WORDS.encode("utf-16"),      # Notepad "Unicode", with BOM
    LEGACY_WORDS.encode("utf-32"),
    CP1252,
])
def test_every_honest_text_encoding_enters_and_reads(data):
    node = Node(name="codificacoes")
    reader = Reader(node)
    work_id, _ = reader.add_upload(dict(TYPED), "livro.md", data)
    page = reader.read_page(work_id).decode()
    assert "coração da mãe" in page and "\ufffd" not in page
    assert node.search_full_text("coração").total_hits == 1


def test_text_detection_judges_binary_not_encoding():
    # Old overstrike manuals, a saved terminal log, a stray bell,
    # base64, and prose about PDF headers are all text.
    assert plain_text_problem(b"n\x08na\x08am\x08me\x08e\n" * 50) == ""
    assert plain_text_problem(b"\x1b[1mbold\x1b[0m\n" * 50) == ""
    assert plain_text_problem(b"prose " * 200 + b"\x07\x07") == ""
    assert plain_text_problem(b"aGVsbG8gd29ybGQ=\n" * 50) == ""
    assert plain_text_problem(
        b"The %PDF- header sits in the first bytes.\n" * 10) == ""
    assert plain_text_problem(CP1252) == ""
    # UTF-16 without a mark is NUL-riddled and honestly refused.
    assert "NUL" in plain_text_problem(
        "coração ".encode("utf-16-le") * 20)
    # A binary a peer claims is TXT keeps the old showing, never
    # dressed up as legacy prose.
    assert "\ufffd" in decode_plain_text(JPEG)
    with pytest.raises(ClaimedFormatError) as caught:
        check_claimed_format(".txt", JPEG)
    assert caught.value.claim == "txt"
    assert "JPEG" in str(caught.value)
    with pytest.raises(ClaimedFormatError) as caught:
        check_claimed_format(".docx", JPEG)
    assert caught.value.claim == "docx"
    assert check_claimed_format(".docx", DOCX) is None
    assert check_claimed_format("", JPEG) is None


# -- the CLI door ------------------------------------------------------

def _cli_add(tmp_path, name, data, *extra):
    path = tmp_path / name
    path.write_bytes(data)
    return main(["--data", str(tmp_path / "shelf"), "add", str(path),
                 *extra])


@pytest.mark.parametrize("name,data,words", [
    ("falso.epub", JPEG, "not an EPUB LIV can open"),
    ("falso.pdf", TEXT, "no %PDF- header"),
    ("falso.txt", JPEG, "not plain text"),
    ("falso.md", PNG, "not plain text"),
])
def test_cli_add_refuses_a_false_claim_with_a_title(
        tmp_path, capsys, name, data, words):
    assert _cli_add(tmp_path, name, data,
                    "--title", "Typed Title") == 1
    assert words in capsys.readouterr().err
    node = Node(name="after", path=tmp_path / "shelf")
    assert not node.pinned
    assert node.records_for(work_id_for(data)) == []
    assert not (tmp_path / "shelf" / "curator.key").exists()


def test_cli_add_real_books_and_any_file(tmp_path, capsys):
    assert _cli_add(tmp_path, "dom.epub", make_epub(),
                    "--title", "Typed") == 0
    # The metadata flag reuses the gate's extraction and still works.
    assert _cli_add(tmp_path, "outro.epub", _epub_without_metadata(),
                    "--use-epub-metadata", "--title", "Typed") == 0
    assert _cli_add(tmp_path, "paper.pdf", make_pdf(),
                    "--use-pdf-metadata") == 0
    assert _cli_add(tmp_path, "legado.txt", CP1252,
                    "--title", "Legado") == 0
    assert _cli_add(tmp_path, "documento.docx", DOCX,
                    "--title", "Documento") == 0
    assert _cli_add(tmp_path, "sem-extensao", JPEG,
                    "--title", "Foto") == 0
    capsys.readouterr()
    # A real EPUB named .pdf is still a false claim, metadata flag
    # or not: the name is what the shelf would sign it as.
    assert _cli_add(tmp_path, "trocado.pdf", make_epub(),
                    "--use-epub-metadata") == 1
    assert "no %PDF- header" in capsys.readouterr().err


def test_cli_metadata_flag_on_an_unclaimed_name_keeps_its_bar(
        tmp_path, capsys):
    # No readable claim in the name, but the operator explicitly
    # asked for EPUB metadata from a photo: refused as before.
    assert _cli_add(tmp_path, "foto.bin", JPEG,
                    "--use-epub-metadata", "--title", "Typed") == 1
    assert "Refused EPUB metadata" in capsys.readouterr().err


# -- bulk --------------------------------------------------------------

def test_bulk_skips_binary_text_and_keeps_legacy_text(tmp_path):
    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "foto.txt").write_bytes(JPEG)
    (folder / "foto.epub").write_bytes(JPEG)
    (folder / "texto.pdf").write_bytes(TEXT)
    (folder / "legado.txt").write_bytes(CP1252)
    (folder / "notepad.md").write_bytes(LEGACY_WORDS.encode("utf-16"))
    plan = plan_bulk_import(folder, held_work_ids=set())
    by_name = {item.path.name: item for item in plan.items}
    assert not by_name["foto.txt"].ready
    assert "not plain text" in by_name["foto.txt"].reason
    assert "JPEG" in by_name["foto.txt"].reason
    assert not by_name["foto.epub"].ready
    assert not by_name["texto.pdf"].ready
    assert by_name["legado.txt"].ready
    assert by_name["notepad.md"].ready
