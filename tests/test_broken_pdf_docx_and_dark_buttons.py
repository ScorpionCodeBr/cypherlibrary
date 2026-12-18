"""A broken PDF or DOCX is never signed, and a dark button is read.

Hidden clients, 2026-12-18, on the exact published artifact: a
``%PDF-1.4`` line followed by garbage, given a typed title, was
signed as a success "ready for other shelves to replicate" -- and
the batch report itself sent the person there, because the broken
file stated no title.  A DOCX that was not even a ZIP signed the
same way.  Beside it, the dark field rules named ``button``, so
``body.theme-dark button`` outranked the gold button ground and
every real button kept near-black ink on a near-black field,
1.07:1, in the dark theme and in the default system theme on a
dark machine.

The frontier matters as much as the refusal.  A scanned PDF has
pages and no text; an encrypted one's pages may sit in object
streams no door can read; a password-protected DOCX is not a ZIP
at all.  Only the provably broken is refused, and the limits --
a PDF truncated after its early pages, a document part that
breaks past its head -- are pinned here as limits, not hidden.
"""

import io
import re
import zipfile
import zlib

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.bulk import plan_bulk_import
from cypherlibrary.cli import main as cli_main
from cypherlibrary.formatcheck import docx_problem, pdf_problem
from cypherlibrary.pdf_text import MAX_OBJECTS, extract_pdf_text
from cypherlibrary.reader import Reader
from cypherlibrary.work import work_id_for
from test_bulk import make_pdf as titled_pdf
from test_pdf_text import book, make_pdf
from test_reader_upload import post_add, request, token_from
from test_stale_tab_reading_size_and_batch_author import (
    computed, multipart)

BROKEN_PDF = b"%PDF-1.4 lixo sem objetos " * 50
INFO_ONLY = (b"%PDF-1.7\n5 0 obj\n<< /Title (Obra Quebrada) "
             b"/Author (Autora) >>\nendobj\ntrailer\n"
             b"<< /Size 6 /Info 5 0 R >>\n%%EOF\n")
TYPED = {"title": "Título Digitado", "author": "Autora Digitada",
         "license": "Dominio publico, declarado", "language": "pt"}


def _object_stream(inner):
    """One object stream packing ``{number: body}``, as a modern
    producer writes the page dictionaries."""
    header, bodies, offset = [], [], 0
    for number in sorted(inner):
        header.append(b"%d %d" % (number, offset))
        bodies.append(inner[number])
        offset += len(inner[number]) + 1
    head = b" ".join(header) + b" "
    raw = head + b"\n".join(bodies)
    packed = zlib.compress(raw)
    return (b"<< /Type /ObjStm /N %d /First %d /Length %d "
            b"/Filter /FlateDecode >>"
            % (len(inner), len(head), len(packed)), packed)


def _docx(parts=None, compression=zipfile.ZIP_DEFLATED):
    parts = {
        "[Content_Types].xml":
            '<?xml version="1.0"?><Types xmlns="http://schemas.'
            'openxmlformats.org/package/2006/content-types"/>',
        "word/document.xml":
            '<?xml version="1.0"?><w:document xmlns:w="http://'
            'schemas.openxmlformats.org/wordprocessingml/2006/'
            'main"><w:body><w:p><w:r><w:t>Um livro.</w:t></w:r>'
            '</w:p></w:body></w:document>',
    } if parts is None else parts
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression) as archive:
        for name, data in parts.items():
            archive.writestr(name, data)
    return buffer.getvalue()


# --- the PDF frontier: the provable, and only the provable ---------

@pytest.mark.parametrize("data", [
    BROKEN_PDF,                                  # the reported case
    b"%PDF-1.4\n%%EOF\n",
    INFO_ONLY,                                   # a title, no document
    b"%PDF-1.7\n1 0 obj\n<< /Type /Catalog /Pages 2 0",  # cut mid-object
    # An encryption mention excuses nothing when the dictionary
    # it names is not in the file.
    INFO_ONLY.replace(b"/Info 5 0 R", b"/Info 5 0 R /Encrypt 9 0 R"),
    b"<html>not a pdf</html>",
])
def test_a_provably_broken_pdf_is_named_as_one(data):
    assert pdf_problem(data)


def test_scanned_encrypted_and_strange_pdfs_still_enter():
    scanned = book([b"q 612 0 0 792 0 0 cm /Im1 Do Q"])
    assert not extract_pdf_text(scanned).has_text  # pages, no text
    assert pdf_problem(scanned) == ""

    # Encrypted, its page dictionaries inside an object stream no
    # door can read: the objects and the encryption dictionary
    # itself are what a whole file can show, and they are enough.
    encrypted = make_pdf(
        {7: (b"<< /Type /ObjStm /N 3 /First 20 /Length 40 "
             b"/Filter /FlateDecode >>", bytes(range(40))),
         9: b"<< /Filter /Standard /V 5 /R 6 /Length 256 >>"},
        trailer_extra=b"/Encrypt 9 0 R")
    assert pdf_problem(encrypted) == ""

    # The page dictionaries packed in a readable object stream,
    # a page that omits the optional /Type, and the junk some
    # producers leave before the header.
    packed = make_pdf({7: _object_stream({
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        3: b"<< /Parent 2 0 R /MediaBox [0 0 612 792] >>"})})
    assert pdf_problem(packed) == ""
    assert pdf_problem(b"producer junk\r\n" * 20 + scanned) == ""

    # What the scan could not see whole is not provably broken:
    # an object stream that would not expand, and a file past the
    # object cap, may hold their pages exactly where nobody saw.
    unseen = make_pdf(
        {7: (b"<< /Type /ObjStm /N 3 /First 20 /Length 40 "
             b"/Filter /FlateDecode >>", bytes(range(40)))})
    assert pdf_problem(unseen) == ""
    many = b"%PDF-1.7\n" + b"".join(
        b"%d 0 obj\n<< /N %d >>\nendobj\n" % (n, n)
        for n in range(1, MAX_OBJECTS + 2))
    assert pdf_problem(many) == ""

    # The honest limit, pinned: a file truncated after its early
    # pages still has a document to show, and meets the reader's
    # page rather than a refusal invented at the door.
    whole = book([b"BT (Um) Tj ET", b"BT (Dois) Tj ET"])
    assert pdf_problem(whole[:len(whole) - 40]) == ""


# --- the DOCX frontier -----------------------------------------------

def test_a_broken_or_renamed_docx_is_named_as_one():
    whole = _docx()
    stored = _docx(compression=zipfile.ZIP_STORED)
    # One flipped byte inside the document part: the package
    # lists it, the part does not read whole.
    at = stored.index(b"Um livro.")
    flipped = stored[:at] + b"X" + stored[at + 1:]
    for data in (
            b"nao zip " * 90,                    # the reported case
            b"MZ\x90\x00" + bytes(500),          # a program
            _docx({"word/document.xml": "<x/>"}),  # no content types
            _docx({"[Content_Types].xml": "<Types/>",
                   "xl/workbook.xml": "<workbook/>"}),  # a spreadsheet
            _docx({"[Content_Types].xml": "<Types/>",
                   "word/document.xml": "not xml at all"}),
            whole[:len(whole) // 2],             # cut before its directory
            flipped,
            b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(600),  # old binary
    ):
        assert docx_problem(data), data[:24]


def test_a_whole_protected_or_unusual_docx_still_enters():
    assert docx_problem(_docx()) == ""
    # The main part its own relationships name, not the usual path.
    assert docx_problem(_docx({
        "[Content_Types].xml": "<Types/>",
        "_rels/.rels":
            '<Relationships xmlns="http://schemas.openxmlformats.'
            'org/package/2006/relationships"><Relationship Id="r1" '
            'Type="http://schemas.openxmlformats.org/officeDocument'
            '/2006/relationships/officeDocument" '
            'Target="word/livro.xml"/></Relationships>',
        "word/livro.xml": "<w:document/>"})) == ""
    # Password-protected: an encrypted compound file, never a ZIP.
    protected = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(300)
                 + "EncryptionInfo".encode("utf-16-le") + bytes(60)
                 + "EncryptedPackage".encode("utf-16-le") + bytes(300))
    assert docx_problem(protected) == ""
    assert docx_problem(_docx({
        "[Content_Types].xml": "<Types/>",
        "word/document.xml":
            "<w:document/>".encode("utf-16")})) == ""


# --- over real HTTP, in Portuguese ------------------------------------

@pytest.fixture()
def shelf(tmp_path, monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    node = Node(name="broken-door", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    yield node, base
    server.shutdown()


def test_broken_pdf_and_docx_are_refused_named_and_unsigned(shelf):
    node, base = shelf
    token, _ = token_from(base)
    for filename, data, words in (
            ("obra-quebrada.pdf", BROKEN_PDF,
             "esse PDF está quebrado ou incompleto"),
            ("obra-quebrada.docx", b"nao zip " * 90,
             "não é um documento DOCX que o LIV consiga conferir")):
        status, _, body = post_add(
            base, {"token": token, **TYPED}, filename, data)
        page = body.decode()
        assert status == 400, filename
        assert f"“{filename}”" in page  # the file, named
        assert words in page and "nada foi adicionado" in page
        # No operator English, and nothing typed was eaten.
        assert "no readable" not in page and "ZIP package" not in page
        for kept in ("Título Digitado", "Autora Digitada",
                     "Dominio publico, declarado"):
            assert f'value="{kept}"' in page
        assert not node.has_work(work_id_for(data))
    assert not node.records and not node.pinned
    assert not (node.path / "curator.key").exists()

    # A hostile name is named, never run.
    status, _, body = post_add(
        base, {"token": token, **TYPED},
        "quebrado<script>.pdf", BROKEN_PDF)
    assert status == 400
    assert "quebrado&lt;script&gt;.pdf" in body.decode()
    assert "quebrado<script>" not in body.decode()

    # And the whole documents the refusal must not cost: a scanned
    # PDF with no text at all, and a real DOCX.
    for filename, data in (
            ("escaneado.pdf", book([b"q /Im1 Do Q"])),
            ("documento.docx", _docx())):
        status, _, _ = post_add(
            base, {"token": token, **TYPED,
                   "title": f"Obra {filename}"}, filename, data)
        assert status == 303, filename
    assert len(node.records) == 2


def test_the_batch_never_sends_a_broken_file_to_the_single_form(shelf):
    node, base = shelf
    token, _ = token_from(base)
    body, kind = multipart(
        {"token": token, "batch": "1", "kind": "",
         "license": "Dominio publico, declarado",
         "confirm_shared_license": "1"},
        [("books", "bom.txt", "Um conto inteiro.\n".encode()),
         ("books", "quebrado.pdf", BROKEN_PDF),
         ("books", "quebrado.docx", b"nao zip " * 90),
         ("books", "sem-titulo.pdf", titled_pdf(b""))])
    status, _, raw = request(
        base, "POST", "/add", body=body,
        headers={"Content-Type": kind})
    page = raw.decode()
    assert status == 200
    rows = {name: page[page.index(name):page.index(name) + 500]
            for name in ("bom.txt", "quebrado.pdf", "quebrado.docx",
                         "sem-titulo.pdf")}
    assert "quebrado ou incompleto" in rows["quebrado.pdf"]
    assert "sozinho" not in rows["quebrado.pdf"]
    assert "não é um documento DOCX" in rows["quebrado.docx"]
    assert "sozinho" not in rows["quebrado.docx"]
    # A whole PDF that states no title is still sent to the single
    # form -- and that form now takes it, which is the point.
    assert "adicione ele sozinho" in rows["sem-titulo.pdf"]
    assert len(node.records) == 1  # the neighbour entered alone
    assert not node.has_work(work_id_for(BROKEN_PDF))


# --- every other door a person signs through --------------------------

def test_cli_folder_and_fetch_list_hold_the_same_frontier(
        tmp_path, capsys):
    for name, data in (("quebrado.pdf", BROKEN_PDF),
                       ("quebrado.docx", b"nao zip " * 90)):
        path = tmp_path / name
        path.write_bytes(data)
        assert cli_main(["--data", str(tmp_path / "shelf"), "add",
                         str(path), "--title", "Typed"]) == 1
        assert "nothing was added" in capsys.readouterr().err
    assert not Node(name="after", path=tmp_path / "shelf").records

    folder = tmp_path / "books"
    folder.mkdir()
    (folder / "quebrado.pdf").write_bytes(INFO_ONLY)
    (folder / "inteiro.pdf").write_bytes(titled_pdf())
    plan = plan_bulk_import(folder, license="Public domain")
    by_name = {item.path.name: item for item in plan.items}
    assert not by_name["quebrado.pdf"].ready
    assert "broken or incomplete PDF" in by_name["quebrado.pdf"].reason
    assert "singly" not in by_name["quebrado.pdf"].reason
    assert by_name["inteiro.pdf"].ready

    from cypherlibrary.fetchlist import apply_fetch_list
    from test_fetchlist import Shelf, local_plan
    remote = Shelf({"/quebrado.pdf": BROKEN_PDF,
                    "/inteiro.pdf": titled_pdf()})
    try:
        node = Node(name="fetching", path=tmp_path / "fetch-shelf")
        plan = local_plan([
            {"url": f"{remote.base}/quebrado.pdf", "title": "Broken",
             "license": "Public domain"},
            {"url": f"{remote.base}/inteiro.pdf", "title": "Whole",
             "license": "Public domain"}])
        report = apply_fetch_list(
            node, Identity.generate(),
            plan, allow_http=True, allow_private=True)
        assert [title for title, _ in report.added] == ["Whole"]
        assert "do not match the stated pdf" in report.skipped[0][1]
    finally:
        remote.close()


def test_a_reader_call_refuses_before_the_key_is_minted(tmp_path):
    node = Node(name="direct", path=tmp_path / "shelf")
    with pytest.raises(ValueError, match="broken or incomplete"):
        Reader(node).add_upload(dict(TYPED), "x.pdf", INFO_ONLY)
    assert not node.records
    assert not (node.path / "curator.key").exists()


# --- the dark buttons, by the cascade that is served ------------------

def _contrast(one, other):
    def luminance(colour):
        channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        linear = [c / 12.92 if c <= 0.04045
                  else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return (0.2126 * linear[0] + 0.7152 * linear[1]
                + 0.0722 * linear[2])
    high, low = sorted((luminance(one), luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def _resolved(css, classes, element):
    """The element's winning declarations, variables filled from
    the body the same cascade computes -- not the variables read
    on their own, which is how the field rule hid."""
    body = computed(css, classes, "body")
    out = {}
    for name, value in computed(css, classes, element).items():
        match = re.fullmatch(r"var\((--[\w-]+)\)", value)
        out[name] = body[match.group(1)] if match else value
    return out


def test_every_theme_serves_a_button_a_person_can_read(shelf):
    _, base = shelf
    status, _, body = request(base, "GET", "/add")
    page = body.decode()
    assert status == 200 and "<button" in page
    css = re.search(r"<style>(.*?)</style>", page, re.S).group(1)
    screen = css.split("@media")[0]
    dark_system = css[css.index("@media (prefers-color-scheme:dark){")
                      + len("@media (prefers-color-scheme:dark){"):
                      css.index("@media (forced-colors")]
    dark_system = dark_system.rsplit("}", 1)[0]  # the media block itself

    themes = {
        "light": (screen, {"theme-light"}),
        "dark": (screen, {"theme-dark"}),
        "system on a light machine": (screen, {"theme-system"}),
        "system on a dark machine": (screen + dark_system,
                                     {"theme-system"}),
    }
    measured = {}
    for name, (cascade, classes) in themes.items():
        button = _resolved(cascade, classes, "button")
        measured[name] = _contrast(button["color"],
                                   button["background"])
        # WCAG AA for ordinary text, with the real margin kept:
        # the broken cascade computed 1.07:1 here.
        assert measured[name] >= 4.5, (name, button, measured[name])
    assert measured["dark"] == pytest.approx(7.97, abs=0.05)
    assert measured["system on a dark machine"] == \
        pytest.approx(measured["dark"], abs=0.01)

    # The fields the rule was for keep their dark ground; only the
    # button left it.
    for cascade, classes in (themes["dark"],
                             themes["system on a dark machine"]):
        field = _resolved(cascade, classes, "input")
        button = _resolved(cascade, classes, "button")
        assert field["background"] == "#0c2117"
        assert button["background"] != field["background"]
