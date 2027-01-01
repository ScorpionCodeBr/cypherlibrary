"""Hidden clients on 0.42.35: the ETag that was never read back.

Technical F1 (LOW): every byte door sent a strong ``ETag``, but an
exact ``If-None-Match`` still received 200 with the whole body
(244,281 bytes in the measured case) instead of 304 with none.
Conditional requests now answer 304 when the client's validator
names the current body -- exact, in a list, weak-prefixed, or
``*`` -- and the full body when it names anything else. The 304
answer also wins over a Range riding beside it, as RFC 9110
13.2.2 prescribes, on the shelf download and the showcase
download alike.

Hurried (LOW): POST /starter-works answered in 1.09-1.14 s --
the first click in a fresh process paid the bundled classics'
import (measured 0.67-0.73 s from the shipped .pyz, 0.06-0.10 s
from source). The reader server now warms the starter-works
build in a background thread at startup, like the text
extractors, so the click no longer pays it.
"""

import time

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary import starter as starter_module
from test_reader_upload import request


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE",
                       raising=False)


def _shelf_with_book(tmp_path):
    node = Node(name="etag", path=tmp_path / "s")
    record = node.add_work(b"0123456789" * 100, Identity.generate(),
                           title="Livro Sonda", author="Ana Autora",
                           format="txt", license="Public domain")
    return node, record


def test_download_if_none_match_exact_answers_304_no_body(tmp_path):
    node, record = _shelf_with_book(tmp_path)
    server, base = serve_reader_in_thread(node)
    try:
        etag = f'"{record.work_id}"'
        status, headers, data = request(
            base, "GET", f"/download/{record.work_id}",
            headers={"If-None-Match": etag})
        assert status == 304
        assert data == b""
        assert headers["ETag"] == etag
    finally:
        server.shutdown()


def test_download_if_none_match_mismatch_answers_whole_body(tmp_path):
    node, record = _shelf_with_book(tmp_path)
    server, base = serve_reader_in_thread(node)
    try:
        status, _, data = request(
            base, "GET", f"/download/{record.work_id}",
            headers={"If-None-Match": '"some-other-work"'})
        assert status == 200
        assert len(data) == 1000
    finally:
        server.shutdown()


def test_download_if_none_match_list_weak_and_star(tmp_path):
    node, record = _shelf_with_book(tmp_path)
    server, base = serve_reader_in_thread(node)
    try:
        etag = f'"{record.work_id}"'
        for header in (f'"other", {etag}',
                       f"W/{etag}",
                       "*"):
            status, _, data = request(
                base, "GET", f"/download/{record.work_id}",
                headers={"If-None-Match": header})
            assert status == 304, header
            assert data == b""
    finally:
        server.shutdown()


def test_if_none_match_wins_over_range(tmp_path):
    node, record = _shelf_with_book(tmp_path)
    server, base = serve_reader_in_thread(node)
    try:
        status, _, data = request(
            base, "GET", f"/download/{record.work_id}",
            headers={"If-None-Match": f'"{record.work_id}"',
                     "Range": "bytes=0-9"})
        assert status == 304
        assert data == b""
    finally:
        server.shutdown()


def test_reader_warms_starter_works_before_any_click(tmp_path):
    """Hurried on 0.42.35: POST /starter-works took 1.09-1.14 s
    because the first click paid the bundled classics' import
    (0.67-0.73 s from the .pyz). The server now warms that build
    in the background at startup, as it already did for the text
    extractors, so the list is ready before anyone clicks."""
    starter_module._STARTER_WORKS = None
    node = Node(name="warm", path=tmp_path / "s3")
    server, base = serve_reader_in_thread(node)
    try:
        end = time.monotonic() + 30
        while starter_module._STARTER_WORKS is None \
                and time.monotonic() < end:
            time.sleep(0.05)
        assert starter_module._STARTER_WORKS is not None, (
            "starter works were never warmed after the reader "
            "started serving")
        assert len(starter_module._STARTER_WORKS) == 49
    finally:
        server.shutdown()


def test_showcase_download_if_none_match_answers_304(tmp_path):
    node = Node(name="etag-showcase", path=tmp_path / "s2")
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, data = request(base, "GET",
                                        "/showcase/book.epub")
        assert status == 200 and data
        etag = headers["ETag"]
        status, headers, data = request(
            base, "GET", "/showcase/book.epub",
            headers={"If-None-Match": etag})
        assert status == 304
        assert data == b""
        assert headers["ETag"] == etag
    finally:
        server.shutdown()
