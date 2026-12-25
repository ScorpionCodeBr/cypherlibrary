"""Collection channel, showcase home, organised shelves."""

import hashlib
import os

import pytest

@pytest.fixture(autouse=True)
def _pt_br(monkeypatch):
    monkeypatch.setenv("CYPHERLIBRARY_READER_LANGUAGE", "pt-BR")

from cypherlibrary import Identity, Node, seed_starter
from cypherlibrary.channel import (
    ChannelError, build_catalog, check_channel, download_book,
    new_books, parse_catalog)
from cypherlibrary.reader import Reader
from cypherlibrary.showcase import portrait_bytes


def _catalog(identity, data=b"fake epub bytes"):
    row = {
        "title": "Livro Novo de Teste", "author": "Autora Antiga",
        "year": 1900, "language": "pt", "format": "epub",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "edition": "Original Portuguese text",
        "license": "Public domain: author died in 1920.",
        "provenance": "Test catalog.",
        "file": "books/livro-novo.epub",
    }
    return build_catalog([row], identity, 1_700_000_000), data


def test_signed_catalog_verifies_and_tampered_is_refused():
    identity = Identity.generate()
    catalog, _data = _catalog(identity)
    import json
    raw = json.dumps(catalog).encode()
    books = parse_catalog(raw, identity.public_key_hex)
    assert [b.title for b in books] == ["Livro Novo de Teste"]
    tampered = raw.replace(b"Livro Novo", b"Livro Xovo")
    with pytest.raises(ChannelError):
        parse_catalog(tampered, identity.public_key_hex)
    other = Identity.generate()
    with pytest.raises(ChannelError):
        parse_catalog(raw, other.public_key_hex)


def test_channel_download_verifies_hash_and_shelves(tmp_path):
    identity = Identity.generate()
    catalog, data = _catalog(identity)
    import json
    books = check_channel(
        "https://example.invalid/acervo.json",
        identity.public_key_hex,
        fetcher=lambda url: json.dumps(catalog).encode())
    node = Node(str(tmp_path))
    assert len(new_books(node, books)) == 1
    report = download_book(
        node, Identity.generate(), books[0],
        "https://example.invalid/acervo.json",
        fetcher=lambda url: data)
    assert node.get_work(report["work_id"]) == data
    assert new_books(node, books) == []
    # Already held: a second ask (a double click, a retry) does
    # not fetch or sign again — it reports the held copy, so the
    # tampered fetcher below is never even consulted.
    again = download_book(
        node, Identity.generate(), books[0],
        "https://example.invalid/acervo.json",
        fetcher=lambda url: b"different bytes!")
    assert again["already_held"] is True
    assert len([r for r in node.records.values()
                if r.work_id == report["work_id"]]) == 1
    # On a shelf that does not hold it, different bytes are
    # refused by the signed hash, as before.
    fresh = Node(str(tmp_path / "fresh"))
    with pytest.raises(ChannelError):
        download_book(
            fresh, Identity.generate(), books[0],
            "https://example.invalid/acervo.json",
            fetcher=lambda url: b"different bytes!")


def test_showcase_is_the_home_and_reads_offline(tmp_path):
    node = Node(str(tmp_path))
    reader = Reader(node)
    vitrine = reader.vitrine_page().decode()
    assert "Vitrine" in vitrine
    assert "Memórias Póstumas de Brás Cubas" in vitrine
    assert "Ler agora" in vitrine and "Baixar EPUB" in vitrine
    assert "/shelf?kind=legal" in vitrine
    assert portrait_bytes()[:2] == b"\xff\xd8"
    work_id = reader.showcase_read_work_id()
    assert node.has_work(work_id)
    assert reader.read_page(work_id) is not None


def test_books_sit_on_labelled_shelves_in_order(tmp_path):
    node = Node(str(tmp_path))
    seed_starter(node, Identity.generate())
    reader = Reader(node)
    home = reader.home().decode()
    assert "Clássicos de domínio público" in home
    assert "Minha prateleira" in home
    # Alphabetical by author inside the classics shelf:
    # Alencar before Machado before Eça is wrong alphabetically,
    # so check the real order of first appearances.
    assert home.index("Cinco minutos") < home.index("Dom Casmurro")
    assert "Quincas Borba" in home
