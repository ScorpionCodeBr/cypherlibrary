"""The non-book question on the receiving side, and an honest network.

Reproduced by hidden clients against the published 0.9.0: a
confirmed ``.exe`` replicated to another shelf as a book --
"available on the network, download to read", one button, no
warning -- so the person most exposed was the only one never
asked, and a followed curator's program would have downloaded
with no click at all. The network page also never mentioned the
site catalog checked each round or that no living network exists
yet, and counted "0 shelves known" right after reaching the one
manual peer.

Now a declared non-book replicates as catalog only in the sync
engine itself (followed curator, policy, pledge, operator sync),
its work page asks the same separate question the importer got,
and the network page says the whole decision. The format is the
cataloguer's claim, so this is a question before fetching, never
a security gate.
"""

import hashlib
import json
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.channel import ChannelError, build_catalog, parse_catalog
from cypherlibrary.network import NetworkError, NetworkService
from cypherlibrary.peers import announce
from cypherlibrary.reader import Reader
from test_network import make_service, shelf
from test_reader_upload import request, token_from

EXE = b"MZ\x90\x00" + bytes(500)
TEXT = "Um livro comum da rede, com palavras.\n".encode()


@pytest.fixture(autouse=True)
def _pt_br_and_no_outside(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)
    # The periodic loop checks the site catalog each round; these
    # tests talk to loopback shelves only, never outside.
    monkeypatch.setattr(NetworkService, "_channel_round",
                        lambda self: None)


def _origin(tmp_path, name="a"):
    node = shelf(tmp_path, name)
    curator = Identity.generate()
    program = node.add_work(
        EXE, curator, title="Programa Guardado", author="Alguém",
        language="pt", format="exe", license="Declared public domain")
    book = node.add_work(
        TEXT, curator, title="Livro da Rede", author="Autora",
        language="pt", format="txt", license="Public domain")
    return node, curator, program, book


def test_a_program_never_downloads_by_itself_and_asks_first(tmp_path):
    a, curator, program, book = _origin(tmp_path)
    b = shelf(tmp_path, "b")
    # Following the curator is the automatic path: the book must
    # arrive whole, the program as catalog only.
    b.follow_curator(curator.public_key_hex)
    sa = make_service(a, allow_lan=False)
    sb = make_service(b, allow_lan=False)
    server = None
    try:
        sa.set_enabled(True)
        sb.set_enabled(True)
        sb.add_manual_peer(f"http://127.0.0.1:{sa.actual_port}")
        sb.sync_now()
        assert b.records_for(program.work_id)
        assert b.has_work(book.work_id)
        assert not b.has_work(program.work_id)
        assert program.work_id not in b.pending
        # The manual peer is a known shelf, not "0 known" after a
        # round that reached it.
        assert sb.status()["peers_known"] == 1

        server, base = serve_reader_in_thread(b)
        server.reader.network = sb
        token, _ = token_from(base)

        status, _, body = request(base, "GET", "/shelf")
        page = body.decode()
        assert status == 200
        assert "Outros arquivos (não são livros)" in page
        assert ("disponível na rede — não é um livro; baixar pede "
                "confirmação antes") in page
        assert "baixe para ler" not in page
        # One book in the Books count; the program never swells it.
        assert 'Livros<span class="count">1</span>' in page

        status, _, body = request(
            base, "GET", f"/work/{program.work_id}")
        page = body.decode()
        assert status == 200
        assert "parece um programa, não um livro" in page
        assert "nunca executa" in page and ".bin" in page
        assert "não uma garantia" in page
        assert 'name="confirm_non_book"' in page
        assert "Baixar este arquivo mesmo assim" in page
        assert "Baixar da rede e ler" not in page

        def fetch(ticked):
            fields = {"token": token}
            if ticked:
                fields["confirm_non_book"] = "1"
            return request(
                base, "POST", f"/network/fetch/{program.work_id}",
                body=urllib.parse.urlencode(fields).encode(),
                headers={"Content-Type":
                         "application/x-www-form-urlencoded"})

        # The button alone downloads nothing.
        status, _, body = fetch(ticked=False)
        assert status == 400 and "marque a caixa" in body.decode()
        assert not b.has_work(program.work_id)
        # Nor does a caller that forgets the question entirely.
        with pytest.raises(NetworkError):
            sb.fetch_work(program.work_id)
        assert not b.has_work(program.work_id)

        status, headers, _ = fetch(ticked=True)
        assert status == 303, headers
        assert b.get_work(program.work_id) == EXE
        status, _, body = request(
            base, "GET", f"/work/{program.work_id}?fetched=1")
        assert "o LIV nunca executa" in body.decode()
        assert "lê offline" not in body.decode()
    finally:
        if server is not None:
            server.shutdown()
        sa.set_enabled(False)
        sb.set_enabled(False)


def test_pledge_and_operator_sync_do_not_fetch_a_non_book(tmp_path):
    a, curator, program, book = _origin(tmp_path)
    collection = a.publish_collection(
        curator, "Guardados", [program.work_id, book.work_id])
    pledged = Node("pledged")
    pledged.pledge_collection(collection.follow_id)
    pledged.sync_from(a, fetch_accept=lambda record: False)
    assert pledged.has_work(book.work_id)  # the pledge still binds
    assert not pledged.has_work(program.work_id)
    assert pledged.records_for(program.work_id)

    # A plain operator sync pins everything offered -- except this.
    operator = Node("operator")
    operator.sync_from(a)
    assert operator.has_work(book.work_id)
    assert not operator.has_work(program.work_id)
    # Only the person's confirmation for that work opens it.
    operator.sync_from(
        a, confirmed_non_book_works=(program.work_id,))
    assert operator.get_work(program.work_id) == EXE


def test_no_stated_format_is_not_judged():
    a = Node("a")
    old = a.add_work(TEXT, Identity.generate(), title="Antigo",
                     language="pt", license="Public domain")
    b = Node("b")
    b.sync_from(a)
    assert b.has_work(old.work_id)


def test_the_signed_channel_refuses_a_non_book_row():
    identity = Identity.generate()
    row = {
        "title": "Programa", "author": "Alguém", "year": 2020,
        "language": "pt", "format": "exe", "size": len(EXE),
        "sha256": hashlib.sha256(EXE).hexdigest(),
        "edition": "x", "license": "x", "provenance": "x",
        "file": "books/programa.exe",
    }
    raw = json.dumps(build_catalog([row], identity, 1_700_000_000)).encode()
    with pytest.raises(ChannelError):
        parse_catalog(raw, identity.public_key_hex)


def test_known_shelves_count_manual_and_discovered_once(tmp_path):
    node = shelf(tmp_path, "b")
    service = make_service(node)
    node.add_peer_announcement(announce(
        Identity.generate(), "shelf-a", ["http://127.0.0.1:9101"]))
    service.settings.manual_peers = [
        "http://127.0.0.1:9101",   # the announced shelf, once
        "http://127.0.0.1:9102"]
    service.settings.discovered_peers = [
        "http://127.0.0.1:9102/",  # the manual shelf, once
        "http://127.0.0.1:9103"]
    service.settings.meeting_points = [
        "https://example.invalid/directory.json"]  # a file, no shelf
    assert service.status()["peers_known"] == 3


def test_network_page_says_the_whole_decision(tmp_path):
    node = shelf(tmp_path, "a")
    service = make_service(node, allow_lan=False)
    reader = Reader(node, network=service)
    page = reader.network_page().decode()
    # Before switching on: the site catalog and the IP, no living
    # network yet, staying on, non-books never by themselves.
    assert "catálogo assinado publicado junto do site" in page
    assert "hospedeiro do site a cada rodada" in page
    assert "Ainda não existe uma rede viva de voluntários" in page
    assert "fica ligado nas próximas vezes" in page
    assert "nunca baixa sozinha" in page
    assert "Ninguém encontrado ainda" not in page
    try:
        service.set_enabled(True)
        page = reader.network_page().decode()
        assert "Conectado à rede." in page
        assert "Ninguém encontrado ainda." in page
        assert "Convide alguém" in page
        # The shelf header says it too, not only "connected".
        assert "Ninguém encontrado ainda" in reader.home().decode()
    finally:
        service.set_enabled(False)
