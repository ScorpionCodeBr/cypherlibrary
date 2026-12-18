"""A non-book never enters in silence.

Reproduced over real HTTP before this slice: an ``.exe`` and a
``.zip`` posted to Add a book answered 303, signed and ready to
replicate, with no word said and a card that dressed the program
as a book (``· exe``). The same round's human leftovers were
reproduced beside it: raw two-word 403s with no page and no way
back, an over-the-limit file sent to a terminal command in
English carrying an absolute path, and ``year from precisa ser
um ano`` in the Portuguese search.

Now a file that is not a known book or document format asks a
separate question first -- file and typed fields kept on this
machine, only the ticked box confirms -- known formats keep
entering with no friction, and the card and record label the
real format honestly. It is a question, not a security gate: an
owner may mean it, and the download stays a plain ``.bin``
attachment either way.
"""

import http.client
import io
import re
import urllib.parse
import zipfile

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.cli import main as cli_main
from cypherlibrary.formatcheck import (
    NonBookConfirmationNeeded, non_book_kind)
from cypherlibrary.reader import MAX_UPLOAD_BYTES, Reader
from cypherlibrary.work import work_id_for
from test_reader_upload import BOUNDARY, post_add, request, token_from

EXE = b"MZ\x90\x00" + bytes(500)
ZIP = b"PK\x03\x04" + bytes(300)


def _docx():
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


DOCX = _docx()
TEXT = "Um livro comum, com palavras.\n".encode()
FIELDS = {"title": "Arquivo Guardado", "author": "Uma Autora",
          "year": "2020", "language": "pt",
          "license": "Dominio publico, declarado",
          "tags": "guardado"}


@pytest.fixture(autouse=True)
def _no_language_pin(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="asks-first", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    yield node, base
    server.shutdown()


def _pending(page):
    match = re.search(r'name="pending" value="([A-Za-z0-9_-]+)"', page)
    assert match, "confirmation carries the kept file's name"
    return match.group(1)


def _confirm(base, token, name, ticked=True):
    fields = {"token": token, "pending": name}
    if ticked:
        fields["confirm_non_book"] = "1"
    return request(
        base, "POST", "/add/confirm",
        body=urllib.parse.urlencode(fields).encode(),
        headers={"Content-Type": "application/x-www-form-urlencoded"})


def test_an_exe_asks_first_and_nothing_is_signed_until_the_box(shelf):
    node, base = shelf
    token, _ = token_from(base)
    status, _, body = post_add(
        base, {"token": token, **FIELDS}, "livro.exe", EXE)
    page = body.decode()
    assert status == 200
    assert "Isto não é um formato de livro" in page
    assert "parece um programa, não um livro" in page
    assert "Nada foi adicionado ainda" in page
    assert ("Sei que este arquivo não é um formato de livro "
            "conhecido e quero guardá-lo") in page
    # Everything typed is shown back; the file was not lost either.
    for words in ("Arquivo Guardado", "Uma Autora", "2020",
                  "Dominio publico, declarado", "guardado",
                  "livro.exe", ".exe — não é um formato de livro"):
        assert words in page
    assert not node.records and not node.has_work(work_id_for(EXE))

    name = _pending(page)
    # The button alone confirms nothing, and the kept file survives
    # the refusal so the person can still decide.
    status, _, body = _confirm(base, token, name, ticked=False)
    assert status == 400 and "marque a caixa" in body.decode()
    assert not node.records

    status, headers, _ = _confirm(base, token, name)
    work_id = work_id_for(EXE)
    assert status == 303
    assert headers["Location"] == f"/work/{work_id}?added=1"
    record = node.records_for(work_id)[0]
    assert record.format == "exe" and record.title == "Arquivo Guardado"
    assert record.license == "Dominio publico, declarado"

    # Card and record say what it is; the download stays a safe
    # .bin attachment, never a program that opens by itself.
    for path in ("/search?q=Guardado", f"/work/{work_id}"):
        status, _, body = request(base, "GET", path)
        assert status == 200
        assert ".exe — não é um formato de livro conhecido" \
            in body.decode()
    status, headers, data = request(base, "GET", f"/download/{work_id}")
    assert status == 200 and data == EXE
    assert headers["Content-Disposition"].endswith('.bin"')
    assert headers["Content-Type"] == "application/octet-stream"

    # A replayed confirmation adds nothing; the exact duplicate
    # signs nothing new, so it needs no confirmation at all.
    status, _, body = _confirm(base, token, name)
    assert status == 400 and "não vale mais" in body.decode()
    status, headers, _ = post_add(
        base, {"token": token, **FIELDS}, "livro.exe", EXE)
    assert status == 303 and headers["Location"].endswith("?already=1")
    assert len(node.records_for(work_id)) == 1


def test_archive_other_and_no_extension_each_say_what_they_are(shelf):
    node, base = shelf
    token, _ = token_from(base)
    for filename, data, words in (
            ("livros.zip", ZIP, "pacote compactado"),
            ("foto.jpg", b"\xff\xd8\xff\xe0" + bytes(200),
             "não é um formato conhecido"),
            ("sem-extensao", bytes(120), "sem formato declarado")):
        status, _, body = post_add(
            base, {"token": token, **FIELDS}, filename, data)
        assert status == 200 and words in body.decode(), filename
    assert not node.records
    # An invented confirmation name is the same plain nothing.
    status, _, body = _confirm(base, token, "A" * 40)
    assert status == 400 and "não vale mais" in body.decode()


def test_known_formats_keep_no_friction_and_gates_come_first(shelf):
    node, base = shelf
    token, _ = token_from(base)
    status, _, _ = post_add(
        base, {"token": token, **FIELDS}, "livro.txt", TEXT)
    assert status == 303
    status, _, _ = post_add(
        base, {"token": token, **FIELDS, "title": "Documento"},
        "documento.docx", DOCX)
    assert status == 303  # a whole document, no extra question
    # The file is named before anything is demanded (hidden
    # clients, 2026-12-18: a program with no title first heard
    # "give the work a title"): a blank license no longer hides
    # what the file is -- the confirmation names it, and asks for
    # the missing words only from whoever decides to keep it.
    fields = {**FIELDS, "license": ""}
    status, _, body = post_add(
        base, {"token": token, **fields}, "livro.exe", EXE)
    page = body.decode()
    assert status == 200 and "parece um programa" in page
    assert "guardar mesmo assim" in page
    assert 'name="license"' in page and 'name="title"' not in page
    assert not node.records_for(work_id_for(EXE))
    # A false readable claim is still refused, never confirmable.
    status, _, body = post_add(
        base, {"token": token, **FIELDS}, "livro.epub", EXE)
    assert status == 400 and "guardar mesmo assim" not in body.decode()
    # A program renamed as a DOCX is a false claim now, refused
    # like a false EPUB and never confirmable under that name; a
    # known format nobody here opens is still caught by its
    # insides and asked about.
    status, _, body = post_add(
        base, {"token": token, **FIELDS}, "disfarce.docx", EXE)
    assert status == 400
    assert "não é um documento DOCX" in body.decode()
    assert "guardar mesmo assim" not in body.decode()
    status, _, body = post_add(
        base, {"token": token, **FIELDS}, "disfarce.mobi", EXE)
    assert status == 200
    assert "parece um programa" in body.decode()


def test_non_book_judgement_is_one_and_honest():
    for known in ("epub", "pdf", "txt", "md", "docx", "odt", "rtf",
                  "mobi", "azw3", "html", "djvu", "cbz", "fb2"):
        assert non_book_kind("." + known, ZIP) == "", known
    assert non_book_kind(".exe") == "program"
    assert non_book_kind(".docx", EXE) == "program"
    assert non_book_kind(".docx", b"\x7fELF" + bytes(60)) == "program"
    assert non_book_kind(".zip") == "archive"
    assert non_book_kind(".jpg") == "other"
    assert non_book_kind("") == "other"
    # Prose that happens to start with two letters is not a program.
    assert non_book_kind(".txt", b"MZ e as iniciais da autora.\n") == ""
    reader = Reader(Node(name="unit"))
    with pytest.raises(NonBookConfirmationNeeded) as caught:
        reader.add_upload(dict(FIELDS), "x.exe", EXE)
    assert caught.value.kind == "program"
    work_id, already = reader.add_upload(
        dict(FIELDS), "x.exe", EXE, confirmed_non_book=True)
    assert not already and reader.node.has_work(work_id)


def test_403s_are_pages_with_a_way_back_and_no_leak(shelf):
    node, base = shelf
    token, _ = token_from(base)
    status, headers, body = post_add(
        base, {"token": "forged", "title": "X"}, "x.txt", TEXT)
    page = body.decode()
    assert status == 403
    assert headers["Content-Type"].startswith("text/html")
    assert "Este formulário não vale mais" in page
    assert "Nada foi mudado" in page and 'href="/shelf"' in page
    assert token not in page and not node.records
    status, headers, body = request(
        base, "GET", "/", headers={"Host": "evil.example"})
    page = body.decode()
    assert status == 403
    assert "Este endereço não é a sua prateleira" in page
    assert "Nada foi mostrado" in page and token not in page


def test_over_the_limit_speaks_human_without_a_terminal(shelf, tmp_path):
    _, base = shelf
    _, add_page = token_from(base)
    assert "128 MiB" in add_page
    for gone in ("big-book", "--data", str(tmp_path),
                 "qualquer arquivo", "linha de comando"):
        assert gone not in add_page
    conn = http.client.HTTPConnection(base.split("://", 1)[1], timeout=10)
    conn.putrequest("POST", "/add")
    conn.putheader("Content-Type",
                   f"multipart/form-data; boundary={BOUNDARY}")
    conn.putheader("Content-Length", str(MAX_UPLOAD_BYTES + 2_000_000))
    conn.endheaders()
    response = conn.getresponse()
    page = response.read().decode()
    conn.close()
    assert response.status == 413
    assert "grande demais para esta página (mais de 128 MiB)" in page
    assert "cópia menor" in page and "Ajuda" in page
    assert "linha de comando" not in page and "--data" not in page


def test_search_errors_name_the_year_and_page_in_portuguese(shelf):
    _, base = shelf
    for path, words in (
            ("/search?q=x&year_from=abc",
             "o ano inicial precisa ser um ano"),
            ("/search?q=x&year_to=abc",
             "o ano final precisa ser um ano"),
            ("/search?q=x&page=abc",
             "o número da página precisa ser um número inteiro")):
        status, _, body = request(base, "GET", path)
        page = body.decode()
        assert status == 200 and words in page, path
        assert "year from" not in page and "year to" not in page


def test_cli_add_warns_on_stderr_and_still_obeys_the_operator(
        tmp_path, capsys):
    program = tmp_path / "livro.exe"
    program.write_bytes(EXE)
    assert cli_main(["--data", str(tmp_path / "shelf"), "add",
                     str(program), "--title", "Guardado"]) == 0
    assert "not a known book or document format (program)" \
        in capsys.readouterr().err
    book = tmp_path / "livro.txt"
    book.write_bytes(TEXT)
    assert cli_main(["--data", str(tmp_path / "shelf"), "add",
                     str(book), "--title", "Livro"]) == 0
    assert "Warning" not in capsys.readouterr().err


def test_trash_states_its_total(tmp_path):
    node = Node(name="trash", path=tmp_path / "shelf")
    reader = Reader(node)
    work_id, _ = reader.add_upload(
        dict(FIELDS), "livro.txt", TEXT * 400)
    reader.remove_work(work_id)
    page = reader.removed_page().decode()
    assert "A lixeira local guarda" in page
    assert "ao todo neste computador" in page
    assert "Apagar" in page  # the confirmed way out stays offered


def test_kept_file_expires_is_bounded_and_claimed_once(monkeypatch):
    import cypherlibrary.reader as reader_module
    reader = Reader(Node(name="pending"))
    name = reader.stash_pending_upload(dict(FIELDS), "x.exe", EXE,
                                       "program")
    assert reader.non_book_confirmation_page(name) is not None
    real = reader_module.time.monotonic
    monkeypatch.setattr(
        reader_module.time, "monotonic",
        lambda: real() + reader_module.PENDING_UPLOAD_SECONDS + 1)
    assert reader.non_book_confirmation_page(name) is None
    monkeypatch.undo()
    names = [reader.stash_pending_upload(dict(FIELDS), f"{i}.exe",
                                         EXE, "program")
             for i in range(reader_module.MAX_PENDING_UPLOADS + 2)]
    assert len(reader._pending_uploads) == \
        reader_module.MAX_PENDING_UPLOADS
    assert reader._pending_upload(names[-1], claim=True) is not None
    assert reader._pending_upload(names[-1], claim=True) is None


def test_confirmation_also_speaks_english(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    reader = Reader(Node(name="en"))
    name = reader.stash_pending_upload(dict(FIELDS), "x.exe", EXE,
                                       "program")
    page = reader.non_book_confirmation_page(name).decode()
    assert "This is not a book format" in page
    assert "I know this file is not a known book format" in page
    assert ".exe — not a known book format" in page
