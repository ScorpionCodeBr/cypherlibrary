"""Hidden-client failures from the 0.42.29 round, fixed in 0.42.30.

(1) HIGH (hurried) / MEDIUM (common): the showcase's "Read now"
    stocked all 49 starter works before the one book clicked
    could be read -- two waiting pages before its first line.
    Now the click shelves that book alone; the starter button
    still stocks the whole shelf, and a later full stocking
    publishes the starter collection over every work held.

(2) MEDIUM (technical F1): HEAD answered 405 on every route,
    including the download -- the probe every resuming client
    makes against the very Range support 0.42.29 shipped. HEAD
    now answers for the byte doors (a book's download, the
    showcase's own files) with the GET's headers and no body,
    and stays a refusal everywhere else, where a GET can claim
    a consented step or prepare a book.

(3) LOW (technical F5): a catalog-only work's reading and
    download addresses answered the generic "may have been
    removed" 404. They now name the state the shelf knows:
    only in the catalog here, never removed, and the doors a
    copy can arrive through.
"""

import re

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader
from cypherlibrary.showcase import SHOWCASE_TITLE
from cypherlibrary.starter import (seed_starter, seed_starter_one,
                                   starter_planned_count,
                                   starter_work_id_for_title)
from test_reader_upload import request


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def _text(html):
    text = re.sub(r"<style.*?</style>", "", html, flags=re.S)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text)


def test_seed_one_shelves_only_that_work(tmp_path):
    node = Node(name="one", path=tmp_path / "s")
    identity = Identity.generate()
    showcase_id = starter_work_id_for_title(SHOWCASE_TITLE)
    report = seed_starter_one(node, identity, showcase_id)
    assert report == {"works": 1, "added": 1, "already": 0,
                      "total_bytes": report["total_bytes"]}
    assert node.has_work(showcase_id)
    # Exactly one work, one record, and NO collection: the
    # starter collection lists the whole commons, so a one-book
    # click must not sign a one-book list under its name.
    assert len(node.manifests) == 1
    assert len(node.records) == 1
    assert not node.collections
    assert starter_planned_count() > 40
    # Idempotent: a second seeding signs and pins nothing new.
    report = seed_starter_one(node, identity, showcase_id)
    assert report["added"] == 0 and report["already"] == 1
    assert len(node.records) == 1


def test_seed_one_refuses_a_work_that_is_not_bundled(tmp_path):
    node = Node(name="one", path=tmp_path / "s")
    with pytest.raises(ValueError):
        seed_starter_one(node, Identity.generate(),
                         "cl1-" + "0" * 64)
    assert not node.records and not node.manifests


def test_full_stocking_after_seed_one_publishes_whole_collection(tmp_path):
    node = Node(name="one", path=tmp_path / "s")
    identity = Identity.generate()
    showcase_id = starter_work_id_for_title(SHOWCASE_TITLE)
    seed_starter_one(node, identity, showcase_id)
    report = seed_starter(node, identity, respect_declined=True)
    assert report["works"] == starter_planned_count()
    held = [w for w in node.manifests if node.has_work(w)]
    assert len(held) == starter_planned_count()
    current = node.current_collections()
    assert len(current) == 1
    assert len(current[0].work_ids) == starter_planned_count()
    assert showcase_id in current[0].work_ids


def test_showcase_read_shelves_only_the_showcase_book(tmp_path):
    reader = Reader(Node(name="vitrine", path=tmp_path / "s"))
    # The vitrine's own words no longer promise the whole shelf.
    home = _text(reader.vitrine_page().decode())
    assert "só este livro é colocado na sua prateleira" in home
    assert "as obras iniciais vêm junto" not in home
    work_id = reader.showcase_read_work_id()
    assert reader.node.has_work(work_id)
    assert len(reader.node.manifests) == 1
    assert not reader.node.collections


def test_showcase_stocking_page_counts_one_book(tmp_path):
    reader = Reader(Node(name="vitrine", path=tmp_path / "s"))
    page = _text(reader.stocking_page("showcase").decode())
    assert "0 de 1 obra pronta" in page
    assert "este livro" in page


@pytest.fixture()
def shelf(tmp_path):
    node = Node(name="head", path=tmp_path / "shelf")
    record = node.add_work(b"0123456789" * 10, Identity.generate(),
                           title="Livro Sonda", author="Ana Autora",
                           format="txt", license="Public domain")
    server, base = serve_reader_in_thread(node)
    yield record.work_id, base
    server.shutdown()


def test_head_download_answers_headers_without_body(shelf):
    work_id, base = shelf
    status, headers, data = request(base, "HEAD", f"/download/{work_id}")
    assert status == 200
    assert data == b""
    assert headers["Content-Length"] == "100"
    assert headers["Accept-Ranges"] == "bytes"
    # The same probe with a range asks what a resume would get.
    status, headers, data = request(
        base, "HEAD", f"/download/{work_id}",
        headers={"Range": "bytes=10-19"})
    assert status == 206 and data == b""
    assert headers["Content-Range"] == "bytes 10-19/100"
    assert headers["Content-Length"] == "10"


def test_head_stays_a_refusal_off_the_byte_doors(shelf):
    work_id, base = shelf
    for path in ("/", "/shelf", f"/read/{work_id}", f"/work/{work_id}",
                 "/search?q=livro"):
        status, headers, data = request(base, "HEAD", path)
        assert status == 405, path
        assert data == b""
        # 0.42.50: Allow is honest per route; HEAD is refused here,
        # so it is not announced off the byte doors.
        assert headers["Allow"] == "GET, POST"


def test_catalog_only_addresses_name_the_state(tmp_path):
    origin = Node(name="origin", path=tmp_path / "o")
    record = origin.add_work(b"longe", Identity.generate(),
                             title="Longe Daqui", format="txt")
    node = Node(name="reader", path=tmp_path / "r",
                accept_work=lambda r: False)
    node.sync_from(origin)
    assert not node.has_work(record.work_id)
    server, base = serve_reader_in_thread(node)
    try:
        for path in (f"/download/{record.work_id}",
                     f"/read/{record.work_id}"):
            status, _, body = request(base, "GET", path)
            assert status == 404, path
            text = _text(body.decode())
            assert "só no catálogo aqui" in text, path
            assert "não foi removido" in text, path
            assert "pode ter sido removido" not in text, path
    finally:
        server.shutdown()
