"""Honest words and small network frictions, from hidden clients.

A bundled classic that only arrived in a catalog was called an
incomplete copy to "bring back", although this shelf could prove
nothing about its past; the public /info handed the operator's
statistics to anyone who asked; a peer address pasted without a
scheme was refused, the shelf's own address was saved in silence,
the invite only existed while connected, the download counter
spoke in an English decimal of GiB, starter works in English sat
unlabelled beside the Portuguese ones, the 404 was a polite dead
end, and a declared program catalogued as a legal article dressed
as one. Each was reproduced over real loopback HTTP before the fix;
these are the regressions.
"""

import http.client
import json
import re
import threading
import urllib.parse

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.network import NetworkError
from cypherlibrary.reader import Reader
from cypherlibrary.starter import seed_starter


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")


def _request(base, method, path, fields=None):
    conn = http.client.HTTPConnection(base.split("://", 1)[1],
                                      timeout=30)
    body = (urllib.parse.urlencode(fields)
            if fields is not None else None)
    conn.request(method, path, body=body, headers=(
        {"Content-Type": "application/x-www-form-urlencoded"}
        if body is not None else {}))
    response = conn.getresponse()
    text = response.read().decode("utf-8", "replace")
    status = response.status
    conn.close()
    return status, text


def _token(page):
    return re.search(r'name="token" value="([^"]+)"', page).group(1)


def test_never_placed_classic_is_not_incomplete_nor_coming_back():
    origin = Node(name="honest-origin")
    seed_starter(origin, Identity.generate())
    classic = min((r for r in origin.records.values()
                   if "classic" in r.tags), key=lambda r: r.size)
    receiver = Node(name="honest-receiver",
                    accept_work=lambda r: False)
    receiver.sync_from(origin)  # catalog only, never placed here
    # The state the words must follow: no held manifest, no chunk.
    assert classic.work_id not in receiver.manifests
    assert not receiver.has_work(classic.work_id)
    reader = Reader(receiver)
    card = reader.search(classic.title).decode()
    page = reader.work_page(classic.work_id).decode()
    assert "vem com o LIV — ainda não está na sua prateleira" in card
    assert "Colocar na minha prateleira" in card
    assert "ainda não está na sua prateleira" in page
    assert "Colocar na minha prateleira" in page
    for text in (card, page):
        assert "incompleta" not in text
        assert "não está completa" not in text
        assert "Trazer de volta do próprio LIV" not in text


def test_proven_partial_classic_keeps_the_incomplete_words(tmp_path):
    node = Node(path=tmp_path / "shelf", name="honest-partial")
    seed_starter(node, Identity.generate())
    classic = min((r for r in node.records.values()
                   if "classic" in r.tags), key=lambda r: r.size)
    chunk = node.manifests[classic.work_id].chunk_ids[0]
    (node.path / "chunks" / chunk).unlink()
    reopened = Node(path=node.path, name="honest-partial")
    assert classic.work_id in reopened.manifests  # it was held here
    reader = Reader(reopened)
    card = reader.search(classic.title).decode()
    # A held manifest with a piece gone is damage, not a copy
    # that never finished arriving (2026-12-18): card and record
    # say the same thing, and the bundled way back stays.
    assert "danificado neste disco" in card
    assert "Ele esteve aqui inteiro" in card
    assert "Trazer de volta do próprio LIV" in card
    page = reader.work_page(classic.work_id).decode()
    assert "danificado neste disco" in page
    assert "só no catálogo" not in page
    assert "Trazer de volta do próprio LIV" in page


def test_public_info_names_a_shelf_and_nothing_about_the_operator():
    node = Node(name="honest-info")
    node.add_work("Texto.\n".encode(), Identity.generate(),
                  title="Livro", format="txt", language="pt",
                  license="Public domain")
    server = node.make_server("127.0.0.1", 0)
    threading.Thread(target=server.serve_forever,
                     daemon=True).start()
    try:
        conn = http.client.HTTPConnection(
            "127.0.0.1", server.server_address[1], timeout=10)
        conn.request("GET", "/info")
        info = json.loads(conn.getresponse().read())
        conn.close()
    finally:
        server.shutdown()
    # Exactly what the address probe consumes: name and protocol.
    assert info == {"name": "honest-info",
                    "protocol": "cypherlibrary/0.1"}
    # The statistics still exist locally, for this machine alone.
    assert node.stats()["records"] == 1


def test_peer_without_scheme_own_address_invite_off_and_gb():
    node = Node(name="honest-network")
    server, base = serve_reader_in_thread(node)
    try:
        _, page = _request(base, "GET", "/network")
        token = _token(page)
        # Human size, Portuguese, no GiB and no English decimal.
        assert "Baixado da rede até agora: 0 bytes, de um limite " \
               "de 5 GB." in page
        assert "GiB" not in page and "0.00" not in page
        # The invite is reachable while off, with its limits stated.
        assert 'href="/network/invite"' in page
        assert "com a rede desligada" in page
        assert "deixa de valer depois de um dia" in page
        status, invite = _request(base, "GET", "/network/invite")
        assert status == 200
        assert json.loads(invite)  # a real signed directory file
        # Pasted exactly as a person pastes it.
        status, page = _request(
            base, "POST", "/network/add-peer",
            {"token": token, "address": "192.168.0.10:8788"})
        assert status == 200
        assert "http://192.168.0.10:8788" in page
        # The shelf's own address is named, never saved in silence.
        port = re.search(r'name="serve_port"[^>]*value="(\d+)"',
                         page).group(1)
        for own in (f"http://127.0.0.1:{port}", f"localhost:{port}"):
            status, page = _request(
                base, "POST", "/network/add-peer",
                {"token": token, "address": own})
            assert status == 400
            assert "sua própria prateleira" in page
            assert "nada foi salvo" in page
        # Prefixing a scheme widens nothing: credentials, fragments,
        # other schemes and rubbish are still refused.
        for bad in ("user:pass@192.168.0.10:8788",
                    "192.168.0.10:8788#frag",
                    "javascript://alert(1)",
                    "ftp://192.168.0.10:8788",
                    "192.168.0.10:99999", "not an address"):
            status, _ = _request(
                base, "POST", "/network/add-peer",
                {"token": token, "address": bad})
            assert status == 400, bad
    finally:
        server.shutdown()


def test_own_address_refusal_is_the_engine_not_the_page():
    reader = Reader(Node(name="honest-own"))
    port = reader.network.settings.serve_port
    with pytest.raises(NetworkError, match="own shelf"):
        reader.network.add_manual_peer(f"127.0.0.1:{port}")
    assert reader.network.settings.manual_peers == []
    # Another port on this machine is another shelf, still welcome.
    assert reader.network.add_manual_peer(
        f"127.0.0.1:{port + 1}") == f"http://127.0.0.1:{port + 1}"


def test_404_offers_the_way_back_and_language_is_labelled():
    node = Node(name="honest-card")
    node.add_work(b"Copies keep a library alive.\n",
                  Identity.generate(), title="A Work in English",
                  format="txt", language="en", license="CC0")
    node.add_work("Texto em português.\n".encode(),
                  Identity.generate(), title="Obra em Português",
                  format="txt", language="pt", license="CC0")
    server, base = serve_reader_in_thread(node)
    try:
        status, page = _request(base, "GET", "/nao-existe")
        assert status == 404
        body = page[page.find("Isso não está"):]
        assert 'href="/shelf">Voltar para a sua prateleira</a>' in body
        assert 'href="/search">' in body
        _, card = _request(base, "GET", "/search?q=A+Work+in+English")
        assert "em inglês" in card
        _, card = _request(
            base, "GET",
            "/search?q=" + urllib.parse.quote("Obra em Português"))
        assert "em português" not in card  # the reader's own language
    finally:
        server.shutdown()


def test_declared_program_is_never_an_article():
    node = Node(name="honest-exe")
    node.add_work(b"MZ not a book", Identity.generate(),
                  title="Programa Disfarçado", format="exe",
                  language="pt", license="CC0", kind="legal")
    reader = Reader(node)
    legal = reader.home(kind="legal").decode()
    books = reader.home().decode()
    assert "Programa Disfarçado" not in legal
    # Findable under its own label, counting as neither.
    assert "Programa Disfarçado" in books
    assert "Outros arquivos" in books
    assert "Artigo jurídico</span>" not in books
    counts = dict(re.findall(
        r'(Livros|Artigos jurídicos)<span class="count">(\d+)', books))
    assert counts == {"Livros": "0", "Artigos jurídicos": "0"}
