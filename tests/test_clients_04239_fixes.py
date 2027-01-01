"""Hidden clients on 0.42.39: a cheap 304 on the showcase.

Technical (LOW): a 304 from ``/showcase/book.epub`` cost
33-81 ms against 1-2 ms on the shelf download, because the
route unpacked the bundled book and hashed it before
``_send_ranged`` ever read the ``If-None-Match`` header.
The bundled entry already pins the exact bytes' sha256, and
the portrait's copy is pinned in the showcase module, so a
conditional request is now answered from the pinned tag
alone -- nothing is unpacked, decoded, or hashed to say
"you already have these bytes". A mismatched validator
still earns the whole body, hash re-checked by unpack.
"""

import hashlib

import pytest

from cypherlibrary import Node, serve_reader_in_thread
from cypherlibrary import classics_bundled, showcase
from cypherlibrary.showcase import SHOWCASE_TITLE
from test_reader_upload import request


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def _showcase_entry():
    return next(e for e in classics_bundled.BUNDLED_CLASSICS
                if e[0] == SHOWCASE_TITLE)


def test_showcase_book_etag_is_the_pinned_hash():
    entry = _showcase_entry()
    data = classics_bundled.unpack(entry)
    assert hashlib.sha256(data).hexdigest() == entry[7]
    assert len(data) == entry[8]


def test_showcase_book_304_never_unpacks(tmp_path, monkeypatch):
    def _boom(entry):
        raise AssertionError("unpack called for a 304")

    monkeypatch.setattr(classics_bundled, "unpack", _boom)
    node = Node(name="cheap304", path=tmp_path / "s")
    server, base = serve_reader_in_thread(node)
    try:
        etag = '"' + _showcase_entry()[7] + '"'
        status, headers, data = request(
            base, "GET", "/showcase/book.epub",
            headers={"If-None-Match": etag})
        assert status == 304
        assert data == b""
        assert headers["ETag"] == etag
        assert headers["Content-Security-Policy"] == "sandbox"
        assert "attachment" in headers["Content-Disposition"]
    finally:
        server.shutdown()


def test_showcase_book_mismatch_still_serves_whole_book(tmp_path):
    node = Node(name="cheap304b", path=tmp_path / "s2")
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, data = request(
            base, "GET", "/showcase/book.epub",
            headers={"If-None-Match": '"not-the-book"'})
        assert status == 200
        assert data == classics_bundled.unpack(_showcase_entry())
        assert headers["ETag"] == '"' + _showcase_entry()[7] + '"'
    finally:
        server.shutdown()


def test_portrait_etag_is_the_pinned_hash_and_bytes_cached():
    assert showcase.portrait_etag() == (
        '"' + hashlib.sha256(
            showcase.portrait_bytes()).hexdigest() + '"')
    assert showcase.portrait_bytes() is showcase.portrait_bytes()


def test_portrait_304_and_200(tmp_path):
    node = Node(name="cheap304c", path=tmp_path / "s3")
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, data = request(
            base, "GET", "/showcase/machado.jpg",
            headers={"If-None-Match": showcase.portrait_etag()})
        assert status == 304
        assert data == b""
        assert headers["ETag"] == showcase.portrait_etag()
        status, headers, data = request(
            base, "GET", "/showcase/machado.jpg")
        assert status == 200
        assert data == showcase.portrait_bytes()
        assert headers["ETag"] == showcase.portrait_etag()
    finally:
        server.shutdown()
