"""A library in one pass, and a way out of a fork.

Hidden clients found importing was one file at a time in the window,
a forked collection of your own was a dead end while whoever followed
it lost the follow in silence, a duplicate collection name entered
without a question (and the twins were indistinguishable on a work's
page), and a double click on a work's page showed an error after the
success. These tests hold the repairs: a bounded batch with one
explicit shared rights claim and a per-file report, "continue from
this version" as a new signed series, a paused follow that says so,
a duplicate name that asks first, and idempotent add/remove that
still refuses a genuinely stale tab.
"""

import http.client
import io
import re
import urllib.parse
import zipfile

import pytest

from cypherlibrary import Identity, Node
from cypherlibrary.catalog import Collection
from cypherlibrary.reader import (MAX_BATCH_FILES, Reader,
                                  serve_reader_in_thread)
from cypherlibrary.work import work_id_for

BATCH = {"license": "Public domain", "confirm_shared_license": "1",
         "language": "", "tags": "minha biblioteca", "kind": ""}


def make_epub(title="Dom Casmurro"):
    opf = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{title}</dc:title>"
        "<dc:creator>Machado de Assis</dc:creator>"
        "<dc:language>pt-BR</dc:language>"
        "<dc:rights>Rights the file claims</dc:rights>"
        "</metadata><manifest/><spine/></package>")
    container = (
        '<?xml version="1.0"?>'
        '<container version="1.0" '
        'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles>'
        "</container>")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip")
        archive.writestr("META-INF/container.xml", container)
        archive.writestr("OEBPS/content.opf", opf)
    return buffer.getvalue()


def make_pdf(title=b"Paper Title"):
    # A whole document, page tree and all: an information
    # dictionary alone is the broken PDF the door now refuses.
    return (b"%PDF-1.7\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\n"
            b"endobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R "
            b"/MediaBox [0 0 612 792] >>\nendobj\n"
            b"5 0 obj\n<< /Title (" + title +
            b") /Author (Jane Doe) >>\nendobj\n"
            b"trailer\n<< /Size 6 /Root 1 0 R /Info 5 0 R >>\n"
            b"%%EOF\n")


def test_batch_adds_metadata_and_filename_titles_with_a_report():
    node = Node("shelf")
    reader = Reader(node)
    epub, pdf = make_epub(), make_pdf()
    text = "Um conto inteiro.\n".encode()
    report = reader.add_many_uploads(dict(BATCH), [
        ("dom.epub", epub),
        ("paper.pdf", pdf),
        ("meu-conto_curto.txt", text),
        ("copia.epub", epub),                # same bytes, same batch
        ("quebrado.epub", b"not an epub"),   # false claim
        ("sem-titulo.pdf", make_pdf(b"")),   # states no title
        ("programa.exe", b"MZ\x00\x00binary"),
        ("vazio.txt", b""),
        ("documento.docx", b"PK\x03\x04whatever"),
    ])
    by_name = {item["filename"]: item for item in report}
    assert by_name["dom.epub"]["status"] == "added"
    assert by_name["paper.pdf"]["status"] == "added"
    assert by_name["meu-conto_curto.txt"]["status"] == "added"
    assert by_name["copia.epub"]["status"] == "already"
    for name in ("quebrado.epub", "sem-titulo.pdf", "programa.exe",
                 "vazio.txt", "documento.docx"):
        assert by_name[name]["status"] == "refused", name
        assert by_name[name]["reason"], name
    # One bad file signed no junk and stopped no neighbour.
    assert len(node.records) == 3
    record = node.records_for(work_id_for(epub))[0]
    assert record.title == "Dom Casmurro"
    assert record.author == "Machado de Assis"
    # The shared claim the person ticked is what was signed, never
    # the rights a file states about itself.
    assert record.license == "Public domain"
    assert "minha biblioteca" in record.tags
    assert node.records_for(work_id_for(pdf))[0].title == "Paper Title"
    text_record = node.records_for(work_id_for(text))[0]
    assert text_record.title == "meu conto curto"
    assert "filename" in by_name["meu-conto_curto.txt"]["reason"]
    # The same batch again is all duplicates, nothing re-signed.
    again = reader.add_many_uploads(
        dict(BATCH), [("dom.epub", epub), ("meu-conto_curto.txt", text)])
    assert [item["status"] for item in again] == ["already", "already"]
    assert len(node.records) == 3
    page = reader.batch_report_page(report).decode()
    assert "dom.epub" in page and "quebrado.epub" in page
    assert f"/work/{work_id_for(epub)}" in page


def test_batch_needs_the_shared_claim_before_signing_anything():
    node = Node("shelf")
    reader = Reader(node)
    files = [("a.txt", b"um\n"), ("b.txt", b"dois\n")]
    for fields in (
            {"license": "", "confirm_shared_license": "1"},
            {"license": "Public domain"},          # box not ticked
            {"license": "Public domain",
             "confirm_shared_license": "1", "language": "!!"},
            {"license": "Public domain",
             "confirm_shared_license": "1", "kind": "lixo"},
    ):
        with pytest.raises(ValueError):
            reader.add_many_uploads(fields, files)
    with pytest.raises(ValueError):
        reader.add_many_uploads(dict(BATCH), [])
    with pytest.raises(ValueError):
        reader.add_many_uploads(dict(BATCH), [
            (f"f{i}.txt", f"texto {i}\n".encode())
            for i in range(MAX_BATCH_FILES + 1)])
    assert node.records == {}


def shelf_with_books():
    node = Node("shelf")
    curator = Identity.generate()
    one = node.add_work(b"Um.\n", curator, title="Um Livro",
                        language="pt", format="txt")
    two = node.add_work(b"Dois.\n", curator, title="Dois Livros",
                        language="pt", format="txt")
    return node, curator, one, two


def fork(node, identity, base, one, two):
    leaders = []
    for name, work in (("Lista da casa", one), ("Lista da casa", two)):
        rival = Collection(
            name=name, description="A lista.",
            work_ids=[work.work_id], series=base.series,
            version=2, previous=base.collection_id)
        rival.sign_with(identity)
        assert node.add_collection(rival)
        leaders.append(rival)
    return leaders


def test_own_fork_continues_as_a_new_signed_series():
    node, _curator, one, two = shelf_with_books()
    reader = Reader(node)
    own = reader._curator_identity()
    base = node.publish_collection(own, "Lista da casa", [one.work_id])
    leaders = fork(node, own, base, one, two)
    page = reader.collection_page(leaders[1].collection_id).decode()
    assert "Continue from this version" in page
    assert "Lista da casa (continued)" in page
    assert "Nothing is erased" in page
    assert "yours" in reader.collections_page().decode()

    continued = reader.continue_collection(
        leaders[1].collection_id,
        {"name": "Lista da casa (continued)",
         "submission_id": "c" * 32})
    new = node.collections[continued]
    assert new.version == 1 and new.series != base.series
    assert new.work_ids == [two.work_id] and new.verify()
    assert new.description == "A lista."
    # History is untouched, and a double click signs no twin.
    assert leaders[0].collection_id in node.collections
    assert reader.continue_collection(
        leaders[1].collection_id,
        {"name": "Outra", "submission_id": "c" * 32}) == continued
    # The new list is editable like any list of your own.
    edited = reader.change_work_collection(one.work_id, continued, "add")
    assert node.collections[edited].work_ids == [two.work_id, one.work_id]
    # A name another list of yours already uses is refused plainly.
    with pytest.raises(ValueError, match="already"):
        reader.continue_collection(
            leaders[0].collection_id, {"name": "lista DA casa (continued)"})


def test_continue_is_only_for_your_own_fork():
    node, curator, one, two = shelf_with_books()
    reader = Reader(node)
    theirs = node.publish_collection(curator, "Alheia", [one.work_id])
    leaders = fork(node, curator, theirs, one, two)
    with pytest.raises(ValueError, match="someone else"):
        reader.continue_collection(
            leaders[0].collection_id, {"name": "Minha"})
    mine = reader.create_collection({"name": "Sã"}, [one.work_id])
    with pytest.raises(ValueError, match="not forked"):
        reader.continue_collection(mine, {"name": "Cópia"})


def test_follower_sees_the_follow_paused_and_can_stop():
    node, curator, one, two = shelf_with_books()
    reader = Reader(node)
    base = node.publish_collection(curator, "Para guardar", [one.work_id])
    reader.follow_collection(base.collection_id, "follow")
    leaders = fork(node, curator, base, one, two)
    page = reader.collection_page(leaders[0].collection_id).decode()
    assert "paused" in page and "Stop following" in page
    assert "following paused" in reader.collections_page().decode()
    # Stopping still works while forked, and deletes no book.
    reader.follow_collection(leaders[0].collection_id, "unfollow")
    assert base.follow_id not in node.pledges
    assert node.has_work(one.work_id)
    page = reader.collection_page(leaders[0].collection_id).decode()
    assert "Stop following" not in page
    assert "Following is not offered" in page


def test_duplicate_name_asks_first_and_twins_can_be_told_apart():
    node, _curator, one, two = shelf_with_books()
    reader = Reader(node)
    first = reader.create_collection(
        {"name": "Clássicos", "description": "Os de sempre."},
        [one.work_id, two.work_id])
    # Case, accents, and spacing do not sneak a twin past.
    with pytest.raises(ValueError, match="already have"):
        reader.create_collection({"name": "  classicos "}, [])
    assert len(node.collections) == 1
    # The form handed back carries the explicit confirmation.
    form = reader.collection_form_page(
        values={"name": "classicos", "work_ids": []}).decode()
    assert 'name="confirm_duplicate_name"' in form
    second = reader.create_collection(
        {"name": "Clássicos", "description": "Os novos.",
         "confirm_duplicate_name": "1"}, [])
    assert second != first
    # On a work's page the twins carry their counts and descriptions.
    page = reader.work_page(one.work_id).decode()
    section = page.split("Your collections", 1)[1]
    assert "2 works" in section and "0 works" in section
    assert "Os de sempre." in section and "Os novos." in section
    # Renaming into a twin asks too; keeping a name does not.
    other = reader.create_collection({"name": "Outra"}, [])
    with pytest.raises(ValueError, match="already have"):
        reader.edit_collection(other, {"name": "CLÁSSICOS"}, [])
    assert reader.edit_collection(
        first, {"name": "Clássicos", "description": "Os de sempre."},
        [one.work_id, two.work_id]) == first
    # The starter name is protected however it is spelled.
    with pytest.raises(ValueError, match="starter"):
        reader.create_collection(
            {"name": "cypherlibrary starter commons",
             "confirm_duplicate_name": "1"}, [])


def test_double_click_is_success_but_a_stale_tab_is_still_refused():
    node, _curator, one, two = shelf_with_books()
    reader = Reader(node)
    cid = reader.create_collection({"name": "Lista"}, [])
    added = reader.change_work_collection(one.work_id, cid, "add")
    # The identical resent form names the old version: already so
    # is success, and no content-free version is signed.
    assert reader.change_work_collection(one.work_id, cid, "add") == added
    assert len(node.collections) == 2
    removed = reader.change_work_collection(one.work_id, added, "remove")
    assert reader.change_work_collection(
        one.work_id, added, "remove") == removed
    # A genuinely stale tab: the list moved on differently, and the
    # old form's wish is not what the current list says.
    current = reader.edit_collection(
        removed, {"name": "Lista renomeada"}, [two.work_id])
    with pytest.raises(ValueError, match="older version"):
        reader.change_work_collection(one.work_id, removed, "add")
    assert node.collections[current].work_ids == [two.work_id]


def _request(base, method, path, body=None, headers=None):
    host, port = base.removeprefix("http://").split(":")
    conn = http.client.HTTPConnection(host, int(port), timeout=10)
    conn.request(method, path, body=body, headers=headers or {})
    response = conn.getresponse()
    text = response.read().decode()
    location = response.getheader("Location") or ""
    conn.close()
    return response.status, text, location


def test_batch_and_continue_over_http_with_the_form_token(tmp_path):
    node = Node("shelf", path=tmp_path / "shelf")
    curator = Identity.generate()
    one = node.add_work(b"Um.\n", curator, title="Um Livro",
                        language="pt", format="txt")
    two = node.add_work(b"Dois.\n", curator, title="Dois Livros",
                        language="pt", format="txt")
    server, base = serve_reader_in_thread(node)
    boundary = "----liv-batch-test"
    try:
        status, page, _ = _request(base, "GET", "/add")
        assert status == 200
        assert 'name="books"' in page and "multiple" in page
        token = re.search(
            r'name="token" value="([^"]+)"', page).group(1)

        def multipart(fields, files):
            chunks = [
                f"--{boundary}\r\nContent-Disposition: form-data; "
                f'name="{name}"\r\n\r\n{value}\r\n'.encode()
                for name, value in fields.items()]
            for filename, data in files:
                chunks.append(
                    f"--{boundary}\r\nContent-Disposition: form-data; "
                    f'name="books"; filename="{filename}"\r\n'
                    "Content-Type: application/octet-stream\r\n\r\n"
                    .encode() + data + b"\r\n")
            chunks.append(f"--{boundary}--\r\n".encode())
            return b"".join(chunks)

        headers = {"Content-Type":
                   f"multipart/form-data; boundary={boundary}"}
        files = [("um-conto.txt", "Conto.\n".encode()),
                 ("outro.txt", "Outro.\n".encode()),
                 ("<script>.exe", b"MZ\x00\x00x")]
        # Another website cannot read the token, so it cannot stock.
        status, _text, _ = _request(base, "POST", "/add", body=multipart(
            {"token": "forged", "batch": "1", **BATCH}, files),
            headers=headers)
        assert status == 403 and len(node.records) == 2
        status, report, _ = _request(base, "POST", "/add", body=multipart(
            {"token": token, "batch": "1", **BATCH}, files),
            headers=headers)
        assert status == 200
        assert "um-conto.txt" in report and "outro.txt" in report
        assert "<script>.exe" not in report      # escaped, never raw
        assert len(node.records) == 4

        # A fork of your own, continued through its own form.
        reader_page = _request(base, "GET", "/collections/new")[1]
        assert token in reader_page
        # On disk, a fresh Reader loads the same curator key the
        # window signed the batch with.
        own = Reader(node)._curator_identity()
        base_c = node.publish_collection(own, "Da casa", [one.work_id])
        leaders = fork(node, own, base_c, one, two)
        status, page, _ = _request(
            base, "GET", f"/collection/{leaders[0].collection_id}")
        assert status == 200 and "Continue from this version" in page
        submission = re.search(
            r'name="submission_id" value="([^"]+)"', page).group(1)
        body = urllib.parse.urlencode(
            {"token": token, "submission_id": submission,
             "name": "Da casa (continued)"}).encode()
        status, _text, location = _request(
            base, "POST",
            f"/collections/continue/{leaders[0].collection_id}",
            body=body,
            headers={"Content-Type":
                     "application/x-www-form-urlencoded"})
        assert status == 303 and location.endswith("?created=1")
        status, page, _ = _request(base, "GET", location)
        assert status == 200 and "Da casa (continued)" in page
    finally:
        server.shutdown()
        server.server_close()


def test_portuguese_batch_fork_and_duplicate(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    node, _curator, one, two = shelf_with_books()
    reader = Reader(node)
    add = reader.add_page().decode()
    assert "Adicionar vários arquivos" in add
    assert "você" in add
    assert "Add several" not in add
    own = reader._curator_identity()
    base = node.publish_collection(own, "Lista da casa", [one.work_id])
    leaders = fork(node, own, base, one, two)
    page = reader.collection_page(leaders[0].collection_id).decode()
    assert "Continuar a partir desta versão" in page
    assert "Lista da casa (continuação)" in page
    reader.create_collection({"name": "Favoritos"}, [])
    with pytest.raises(ValueError, match="já tem"):
        reader.create_collection({"name": "favoritos"}, [])
    report = reader.add_many_uploads(
        {"license": "Domínio público",
         "confirm_shared_license": "1"},
        [("conto.txt", "Conto.\n".encode()), ("x.exe", b"MZ\x00\x00x")])
    page = reader.batch_report_page(report).decode()
    assert "conto.txt" in page and "recusado" in page.lower()


def test_batch_at_the_cap_and_continuation_past_the_checklist():
    node, _curator, one, _two = shelf_with_books()
    reader = Reader(node)
    report = reader.add_many_uploads(dict(BATCH), [
        (f"conto-{i}.txt", f"Conto numero {i}.\n".encode())
        for i in range(MAX_BATCH_FILES)])
    assert [row["status"] for row in report] == \
        ["added"] * MAX_BATCH_FILES
    # A forked list past the form's checklist cap continues whole:
    # the signed list already named every work, known here or not.
    own = reader._curator_identity()
    works = [one.work_id] + [f"cl1-{i:064x}" for i in range(600)]
    base = node.publish_collection(own, "Enorme", works)
    leaders = []
    for extra in (works, works[:-1]):
        rival = Collection(name="Enorme", work_ids=list(extra),
                           series=base.series, version=2,
                           previous=base.collection_id)
        rival.sign_with(own)
        assert node.add_collection(rival)
        leaders.append(rival)
    continued = reader.continue_collection(
        leaders[0].collection_id, {"name": "Enorme (continued)"})
    assert node.collections[continued].work_ids == works
