"""The book says it ended, and offers to finish it.

Reproduced as a user on 0.26.0: a TXT in parts ended with only
"previous part" and a progress form still saying 0%, want to read;
a one-part book said nothing either. Whoever read to the end had to
discover the status selector alone, and a marked place near the end
sat at 99% forever. Now the real last part -- and only it -- says
the book ended, offers one finish button with what it keeps and
what it lets go said before the click, and leads back to the shelf,
the beginning, and the record. A cut, skipped, damaged, broken, or
empty showing never pretends to be the whole book.
"""

import io
import json
import re
import urllib.parse
import zipfile

import pytest

from cypherlibrary import Identity, Node, ReadingState, serve_reader_in_thread
from cypherlibrary import reader as reader_module
from cypherlibrary.reader import Reader
from test_long_book_parts_0411 import _pdf
from test_reader_upload import request


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def shelf(data, fmt="txt", title="Livro do Fim"):
    node = Node(name="fim")
    record = node.add_work(
        data, Identity.generate(), title=title, author="Ana Autora",
        format=fmt, license="Public domain")
    return node, Reader(node), record


def long_text():
    return ((("Palavra do livro inteiro. " * 80 + "\n\n") * 10)
            + "ULTIMA FRASE.").encode()


def last_part(reader, work_id):
    first = reader.read_page(work_id).decode()
    match = re.search(r"Parte 1 de (\d+)", first)
    total = int(match.group(1)) if match else 1
    return total, reader.read_page(work_id, part=total).decode()


def epub(chapters):
    items, spine, files = [], [], {}
    for number, (title, body) in enumerate(chapters, 1):
        items.append(f'<item id="c{number}" href="c{number}.xhtml" '
                     'media-type="application/xhtml+xml"/>')
        spine.append(f'<itemref idref="c{number}"/>')
        files[f"OEBPS/c{number}.xhtml"] = (
            '<?xml version="1.0" encoding="utf-8"?>'
            '<html xmlns="http://www.w3.org/1999/xhtml">'
            f"<head><title>{title}</title></head><body>"
            f"<h2>{title}</h2>{body}</body></html>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr(
            "META-INF/container.xml",
            '<?xml version="1.0"?><container version="1.0" '
            'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
            '<rootfiles><rootfile full-path="OEBPS/content.opf" '
            'media-type="application/oebps-package+xml"/>'
            "</rootfiles></container>")
        archive.writestr(
            "OEBPS/content.opf",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
            '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
            "<dc:title>Livro do Fim</dc:title></metadata>"
            f"<manifest>{''.join(items)}</manifest>"
            f"<spine>{''.join(spine)}</spine></package>")
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def test_only_the_last_part_says_the_book_ended(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 2000)
    _, reader, record = shelf(long_text())
    total, last = last_part(reader, record.work_id)
    assert total > 1 and "ULTIMA FRASE." in last
    for part in range(1, total):
        page = reader.read_page(record.work_id, part=part).decode()
        assert '<section class="book-end">' not in page and "chegou ao fim" not in page
    assert '<section class="book-end">' in last
    assert "<h2>Você chegou ao fim de Livro do Fim</h2>" in last
    assert ">Terminei este livro</button>" in last
    assert 'name="finish" value="1"' in last
    assert 'href="/shelf"' in last and "Voltar à sua prateleira" in last
    assert "?parte=1" in last and "Reler do começo" in last
    assert f'href="/work/{record.work_id}"' in last
    # After the words, before the manual percent form.
    assert last.index("ULTIMA FRASE.") < last.index('<section class="book-end">') \
        < last.index("Sua leitura")


def test_a_one_part_book_epub_and_pdf_all_end_out_loud():
    _, reader, record = shelf("Curto e inteiro. Fim.".encode())
    assert "Você chegou ao fim de Livro do Fim" in \
        reader.read_page(record.work_id).decode()
    _, reader, record = shelf(epub([
        ("Um", "<p>O começo da história.</p>"),
        ("Dois", "<p>E a história acaba aqui.</p>")]), fmt="epub")
    page = reader.read_page(record.work_id).decode()
    assert "acaba aqui" in page
    assert "Você chegou ao fim de Livro do Fim" in page
    _, reader, record = shelf(
        _pdf(["Pagina um do livro", "Pagina final do livro"]), fmt="pdf")
    page = reader.read_page(record.work_id).decode()
    assert "Pagina final" in page
    assert "Você chegou ao fim de Livro do Fim" in page


def test_finishing_keeps_the_note_and_says_the_place_goes_first():
    _, reader, record = shelf("Um livro inteiro. Fim.".encode())
    reader.reading.set(
        record.work_id, "reading", 42, "relendo o capítulo do rio",
        place="titulo-3", place_label="Capítulo III")
    page = reader.read_page(record.work_id).decode()
    assert "O seu progresso salvo (42%) passa para 100%." in page
    assert "A nota do seu marcador fica exatamente como está." in page
    assert "O lugar exato que você marcou (Capítulo III) é deixado" in page
    entry = reader.finish_reading(record.work_id)
    assert (entry.status, entry.percent) == ("finished", 100)
    assert entry.note == "relendo o capítulo do rio"  # as promised
    assert entry.place == "" and entry.part == 0      # as said, before
    # Already finished is a state, not the same offer again.
    page = reader.read_page(record.work_id).decode()
    assert "Você já marcou este livro como terminado (100%)." in page
    assert ">Terminei este livro</button>" not in page
    assert "Voltar à sua prateleira" in page


def test_a_cut_epub_never_fakes_a_whole_end(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_SHOWING_CHARS", 400)
    _, reader, record = shelf(epub([
        ("Um", "<p>" + "história longa " * 200 + "</p>"),
        ("Dois", "<p>o fecho que não cabe</p>")]), fmt="epub")
    _, page = last_part(reader, record.work_id)
    assert "Mostrado em parte" in page
    assert "Este é o fim do que o LIV consegue mostrar de " \
           "Livro do Fim aqui" in page
    assert "Você chegou ao fim de" not in page
    assert "o livro em si continua" in page
    assert "não que esta página mostrou ele inteiro" in page
    # The reader may still decide they finished it elsewhere.
    assert ">Terminei este livro</button>" in page


def test_skipped_and_unreadable_notes_qualify_the_end():
    _, reader, _ = shelf(b"x")
    assert reader._showing_end("<p>inteiro</p>") == "whole"
    for note in ('<p class="meta">capítulo pulado: ilegível</p>',
                 '<p class="meta">parte desta página não pôde ser '
                 'lida: falta um fluxo</p>'):
        assert reader._showing_end("<p>x</p>" + note) == "partial"
    # The book's own words in its own paragraph are not chrome.
    assert reader._showing_end(
        "<p>capítulo pulado: disse o narrador</p>") == "whole"


def test_damaged_text_ends_damaged_and_broken_files_get_no_end():
    good = ("Texto bom, coração. A mãe não esquece a lição.\n" * 50)
    damaged = good.encode() + b"\xff\xfe\x80\x81" * 5 \
        + "Fim bom.\n".encode()
    _, reader, record = shelf(damaged)
    page = reader.read_page(record.work_id).decode()
    assert "com lugares que não puderam ser lidos" in page
    assert "não uma promessa de que toda palavra" in page
    for data, fmt in ((b"isto nao e epub", "epub"),
                      (b"isto nao e pdf", "pdf"),
                      (b"   \n\n  ", "txt")):
        _, reader, record = shelf(data, fmt=fmt)
        page = reader.read_page(record.work_id).decode()
        assert '<section class="book-end">' not in page, fmt


def test_an_old_reading_file_still_finishes_with_its_note(tmp_path):
    _, reader, record = shelf("Livro antigo, estado antigo.".encode())
    # An entry from before places and parts existed.
    (tmp_path / "reading.json").write_text(json.dumps([{
        "work_id": record.work_id, "status": "reading",
        "percent": 70, "note": "página 340", "updated": 1}]))
    reader.reading = ReadingState(tmp_path)
    assert "O seu progresso salvo (70%)" in \
        reader.read_page(record.work_id).decode()
    reader.finish_reading(record.work_id)
    entry = ReadingState(tmp_path).get(record.work_id)
    assert (entry.status, entry.percent, entry.note) == \
        ("finished", 100, "página 340")


def test_the_finish_click_over_http_needs_the_token(monkeypatch):
    monkeypatch.setattr(reader_module, "MAX_READ_CHARS", 2000)
    node, reader, record = shelf(long_text())
    total, _ = last_part(reader, record.work_id)
    server, base = serve_reader_in_thread(node)
    try:
        _, _, page = request(
            base, "GET", f"/read/{record.work_id}?parte={total}")
        page = page.decode() if isinstance(page, bytes) else page
        token = re.search(r'name="token" value="([^"]+)"', page).group(1)
        form = {"finish": "1", "return_to": "read",
                "parte": str(total), "partes": str(total),
                # Tampered extras carry nothing: the state is the truth.
                "note": "nota forjada", "percent": "3"}
        status, _, _ = request(base, "POST",
                               f"/progress/{record.work_id}",
                               urllib.parse.urlencode(form))
        assert status == 403
        status, headers, _ = request(
            base, "POST", f"/progress/{record.work_id}",
            urllib.parse.urlencode({**form, "token": token}))
        assert status == 303
        assert headers["Location"] == \
            f"/read/{record.work_id}?parte={total}"
        _, _, page = request(
            base, "GET", f"/read/{record.work_id}?parte={total}")
        page = page.decode() if isinstance(page, bytes) else page
        assert "Você já marcou este livro como terminado" in page
        assert "nota forjada" not in page
    finally:
        server.shutdown()


def test_the_end_speaks_english_and_escapes_the_title(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "en")
    _, reader, record = shelf(
        "A whole book. The end.".encode(),
        title="Ends <script>nao()</script> & Co")
    page = reader.read_page(record.work_id).decode()
    assert "You have reached the end of Ends &lt;script&gt;" in page
    assert "<script>nao()" not in page
    assert ">I finished this book</button>" in page
    assert "Read it again from the beginning" in page
