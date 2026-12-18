"""Honest import: damage stays local, kept is not readable, blank
is not a book, and a duplicate applies nothing new.

The hidden clients measured all four on the exact artifact: twenty
invalid bytes turned a whole UTF-8 book into mojibake in silence;
HTML, MOBI, and RTF landed with no "Read here" and no word why,
and their reading address answered a false 404; a text of spaces
only was signed and read as an empty page; and the same bytes sent
again under a new title, kind, and license heard only "already on
your shelf", so a person could walk away believing a CC0 record
had been corrected. Each fix keeps its other half: a real legacy
text still reads as its words, kept formats stay kept, and a text
with words is never called blank.
"""

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary.bulk import plan_bulk_import
from cypherlibrary.cli import main
from cypherlibrary.formatcheck import (
    ClaimedFormatError,
    check_claimed_format,
    decode_plain_text,
    decode_plain_text_report,
    plain_text_is_blank,
)
from cypherlibrary.reader import Reader
from cypherlibrary.work import work_id_for
from test_reader_upload import post_add, request, token_from

TYPED = {"title": "Livro Digitado", "license": "Public domain"}
BATCH = {"license": "Public domain", "confirm_shared_license": "1",
         "language": "", "tags": "", "kind": ""}
GOOD = ("Texto bom, coração. A mãe não esquece a lição.\n" * 50)
DAMAGED = (GOOD.encode() + b"\xff\xfe\x80\x81" * 5
           + ("Fim bom, lição.\n" * 10).encode())
LEGACY = ("Capítulo um. O coração da mãe não esquece a "
          "“lição” — nunca, à tarde, no órgão.\n" * 50)


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


# -- a damaged passage never ruins the whole book ---------------------

def test_few_invalid_bytes_stay_local_in_a_utf8_book():
    text, unreadable = decode_plain_text_report(DAMAGED)
    assert "coração" in text and "lição" in text
    assert "Ã" not in text               # no mojibake anywhere
    assert unreadable == 20
    assert text.count("�") == 20


def test_damaged_book_reads_with_its_damage_named():
    node = Node(name="estrago")
    reader = Reader(node)
    work_id, _ = reader.add_upload(dict(TYPED), "velho.txt", DAMAGED)
    page = reader.read_page(work_id).decode()
    assert "coração" in page and "coraÃ" not in page
    assert "20 lugares que não puderam ser lidos" in page
    assert "o download verificado é o arquivo exato" in page
    # Search meets the same words the reading shows.
    assert node.search_full_text("coração").total_hits == 1


def test_real_legacy_text_still_reads_as_its_words():
    for data in (LEGACY.encode("cp1252"),
                 ("coração mãe lição órgão à\n" * 30).encode("latin-1"),
                 LEGACY.encode("utf-16")):
        text, unreadable = decode_plain_text_report(data)
        assert "coração" in text and unreadable == 0
    text = decode_plain_text(LEGACY.encode("cp1252"))
    assert "“lição” — nunca" in text
    node = Node(name="legado")
    reader = Reader(node)
    work_id, _ = reader.add_upload(
        dict(TYPED), "legado.txt", LEGACY.encode("cp1252"))
    page = reader.read_page(work_id).decode()
    assert "coração da mãe" in page
    assert "não puderam ser lidos" not in page


def test_whole_text_counts_no_damage_even_with_a_typed_mark():
    text, unreadable = decode_plain_text_report(
        "Um texto sobre o sinal �, coração.\n".encode() * 5)
    assert unreadable == 0 and "coração" in text


# -- kept, but it does not open here ------------------------------------

@pytest.mark.parametrize("filename,data,words,path", [
    ("livro.html", b"<html><body><p>Era uma vez</p></body></html>" * 10,
     "ainda não lê páginas HTML", "troque o final para .html"),
    ("livro.htm", b"<html><body>Era uma vez</body></html>" * 10,
     "ainda não lê páginas HTML", "salve o livro em EPUB"),
    ("livro.mobi", b"BOOKMOBI" + b"\x00" * 100 + b"texto" * 50,
     "ainda não lê livros MOBI", "converta o livro para EPUB"),
    ("livro.azw3", b"BOOKMOBI" + b"\x00" * 90 + b"outro" * 50,
     "ainda não lê livros MOBI", ".mobi"),
    ("livro.rtf", rb"{\rtf1\ansi Era uma vez}" * 10,
     "ainda não lê documentos RTF", "troque o final para .rtf"),
    ("livro.djvu", b"AT&TFORM" + b"\x00" * 80 + b"pagina" * 40,
     "ainda não lê DJVU", "volte o final para .djvu"),
])
def test_unreadable_book_explains_itself_with_the_way_out(
        filename, data, words, path):
    node = Node(name="guardado")
    reader = Reader(node)
    work_id, _ = reader.add_upload(dict(TYPED), filename, data)
    page = reader.work_page(work_id).decode()
    assert "Guardado, mas ainda não abre aqui dentro." in page
    assert words in page and path in page
    assert ".bin" in page                # the step nobody guesses
    assert "Ler aqui" not in page
    # The reading address tells the same truth, never a false 404.
    reading = reader.read_page(work_id)
    assert reading is not None
    reading = reading.decode()
    assert "está nesta prateleira, guardada inteira" in reading
    assert words in reading
    assert "Isso não está nesta prateleira" not in reading
    assert f"/download/{work_id}" in reading


def test_reading_address_of_a_kept_mobi_is_200_over_http(tmp_path):
    node = Node(name="mobi", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    try:
        token, _ = token_from(base)
        status, headers, _ = post_add(
            base, {"token": token, **TYPED}, "livro.mobi",
            b"BOOKMOBI" + b"\x00" * 100 + b"texto" * 50)
        assert status == 303
        work_id = headers["Location"].split("/work/")[1].split("?")[0]
        status, _, body = request(base, "GET", f"/read/{work_id}")
        assert status == 200
        assert "guardada inteira" in body.decode()
        # A work this shelf truly does not hold is still not found.
        absent = "cl1-" + "0" * 64
        assert request(base, "GET", f"/read/{absent}")[0] == 404
    finally:
        server.shutdown()


# -- spaces only is not a book, at every door ---------------------------

@pytest.mark.parametrize("data", [
    b"  \n\t \r\n" * 500,
    "\u00a0\u3000 \n".encode() * 50,       # unicode spaces only
    ("  \n" * 100).encode("utf-16"),      # Notepad, no words
    b"",
])
def test_blank_text_is_refused_by_the_shared_gate(data):
    for claim in (".txt", ".md"):
        with pytest.raises(ClaimedFormatError) as caught:
            check_claimed_format(claim, data)
        assert caught.value.blank
    assert plain_text_is_blank(data)


@pytest.mark.parametrize("data", [
    "coração\n".encode(), "Привет мир\n".encode(),
    "coração".encode("cp1252"), b"  \n.  \n",
    ("  palavra  \n").encode("utf-16"),
])
def test_text_with_words_is_never_blank(data):
    assert not plain_text_is_blank(data)
    assert check_claimed_format(".txt", data) is None


def test_blank_text_signs_nothing_in_the_window_or_batch():
    node = Node(name="branco")
    reader = Reader(node)
    with pytest.raises(ValueError, match="não tem palavra nenhuma"):
        reader.add_upload(dict(TYPED), "vazio.txt", b" \n" * 1500)
    assert not node.pinned and not node.records
    report = reader.add_many_uploads(dict(BATCH), [
        ("vazio.txt", b" \n" * 1500),
        ("bom.txt", "Um conto inteiro, coração.\n".encode())])
    by_name = {item["filename"]: item for item in report}
    assert by_name["vazio.txt"]["status"] == "refused"
    assert "não tem palavra nenhuma" in by_name["vazio.txt"]["reason"]
    assert by_name["bom.txt"]["status"] == "added"   # neighbour fine


def test_blank_text_signs_nothing_in_bulk_or_cli(tmp_path, capsys):
    folder = tmp_path / "livros"
    folder.mkdir()
    (folder / "vazio.txt").write_bytes(b" \n" * 1500)
    (folder / "bom.txt").write_bytes("Um conto, coração.\n".encode())
    plan = plan_bulk_import(folder, license="Public domain")
    reasons = {item.path.name: item.reason for item in plan.items}
    assert "no words in it" in reasons["vazio.txt"]
    assert [item.path.name for item in plan.ready] == ["bom.txt"]
    assert main(["--data", str(tmp_path / "shelf"), "add",
                 str(folder / "vazio.txt"),
                 "--title", "Typed"]) == 1
    assert "carries no words" in capsys.readouterr().err
    node = Node(name="after", path=tmp_path / "shelf")
    assert not node.pinned


# -- a duplicate applies nothing new, out loud --------------------------

def test_duplicate_says_the_new_words_were_not_applied(tmp_path):
    node = Node(name="dup", path=tmp_path / "shelf")
    server, base = serve_reader_in_thread(node)
    data = "Um texto de verdade, coração.\n".encode() * 20
    try:
        token, _ = token_from(base)
        assert post_add(base, {"token": token, "title": "Original",
                               "license": "CC0"},
                        "x.txt", data)[0] == 303
        status, headers, _ = post_add(
            base, {"token": token, "title": "Outro título",
                   "license": "Todos os direitos reservados",
                   "kind": "legal"}, "x.txt", data)
        assert status == 303
        page = request(base, "GET", headers["Location"])[2].decode()
        assert "Nada do que você digitou desta vez foi aplicado" in page
        assert "o título, o tipo e a licença" in page
        assert "antes de confiar que ela foi corrigida" in page
        record = node.records_for(work_id_for(data))[0]
        assert (record.title, record.license, record.kind) == (
            "Original", "CC0", "")
        assert len(node.records_for(work_id_for(data))) == 1
    finally:
        server.shutdown()


def test_batch_duplicate_row_says_the_batch_words_were_not_applied():
    node = Node(name="lote")
    reader = Reader(node)
    data = "Um conto inteiro, coração.\n".encode()
    reader.add_upload({"title": "Original", "license": "CC0"},
                      "conto.txt", data)
    report = reader.add_many_uploads(
        {**BATCH, "license": "Todos os direitos reservados",
         "kind": "legal"}, [("conto.txt", data)])
    assert report[0]["status"] == "already"
    assert "NÃO foram aplicados" in report[0]["reason"]
    record = node.records_for(work_id_for(data))[0]
    assert (record.title, record.license) == ("Original", "CC0")


def test_blank_text_signs_nothing_from_a_fetch_list():
    import json

    from cypherlibrary.fetchlist import apply_fetch_list, parse_fetch_list
    from cypherlibrary.identity import Identity

    plan = parse_fetch_list(json.dumps({
        "format": "cypherlibrary-fetch-list/1",
        "works": [{"url": "https://example.org/vazio.txt",
                   "title": "Vazio", "license": "CC0"}]}).encode())
    node = Node(name="lista")
    report = apply_fetch_list(
        node, Identity.generate(), plan,
        downloader=lambda entry: b" \n" * 1500)
    assert report.added == []
    assert "carries no words" in report.skipped[0][1]
    assert not node.pinned
