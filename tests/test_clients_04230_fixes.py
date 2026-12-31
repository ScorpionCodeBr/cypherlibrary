"""Hidden-client failures from the 0.42.30 round, fixed in 0.42.31.

(1) MEDIUM, convergent (common + hurried): after the showcase's
    "Read now" shelved its one book successfully, the home page,
    the shelf and the work page still carried the strip "Putting
    the starter works here was interrupted. It stopped before the
    first work was ready" -- false, and its "Continue" button
    would have stocked all 49 starter works the reader had just
    declined. The one-book shelving never settled the consent it
    left on disk, and the strip read a showcase consent in the
    starter works' words. A finished showcase run now clears its
    consent, and the strip answers a showcase consent about that
    one book only.

(2) HIGH (hurried F1): reading without pressing "Mark here"
    saved no place -- walk to part 4 of 7, go home, reopen, and
    the book started at part 1 with no Continue card. An explicit
    part navigation now records the place (forward only, marked
    places and finished books untouched).

(3) MEDIUM (technical F1): a peer answering a non-HTTP status
    line crashed a one-address sync with a raw BadStatusLine
    traceback. The fetch now refuses in integrity words.

(4) LOW (technical F3/F4): the showcase's own files ignored
    Range, and no byte door emitted a validator, so If-Range
    could not be honoured. Every byte door now shares the ranged
    answer with a strong ETag, and a mismatched If-Range earns
    the whole current body.
"""

import re
import socket
import threading

import pytest

from cypherlibrary import Identity, Node, serve_reader_in_thread
from cypherlibrary.reader import Reader
from cypherlibrary.showcase import SHOWCASE_TITLE
from cypherlibrary.starter import (note_stocking_consented,
                                   stocking_consented,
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


def test_showcase_success_settles_its_consent(tmp_path):
    reader = Reader(Node(name="vitrine", path=tmp_path / "s"))
    note_stocking_consented(reader.node, "showcase")
    result = reader.run_stocking("showcase")
    assert result[0] == "redirect"
    assert reader.node.has_work(
        starter_work_id_for_title(SHOWCASE_TITLE))
    assert stocking_consented(reader.node) is None
    assert reader._stocking_strip() == ""


def test_showcase_consent_is_never_told_as_starter_works(tmp_path):
    reader = Reader(Node(name="vitrine", path=tmp_path / "s"))
    note_stocking_consented(reader.node, "showcase")
    strip = _text(reader._stocking_strip())
    assert "obras iniciais aqui foi interrompido" not in strip
    assert "este livro" in strip
    assert "/showcase/read" in reader._stocking_strip()


def _long_book(tmp_path):
    node = Node(name="parts", path=tmp_path / "s")
    paragraph = ("Uma frase comprida para encher a pagina. " * 8) + "\n\n"
    record = node.add_work(
        (paragraph * 900).encode(), Identity.generate(),
        title="Livro Comprido", author="Ana Autora", format="txt",
        license="Public domain")
    return node, record.work_id


def test_walking_parts_saves_the_place(tmp_path):
    node, work_id = _long_book(tmp_path)
    reader = Reader(node)
    assert reader.reading.get(work_id) is None
    reader.read_page(work_id, part=3)
    entry = reader.reading.get(work_id)
    assert entry is not None and entry.status == "reading"
    assert entry.part == 3 and entry.part_total >= 3
    assert 0 < entry.percent < 100
    # Going back to re-read never rolls the place back.
    reader.read_page(work_id, part=2)
    assert reader.reading.get(work_id).part == 3
    # Merely opening the book records nothing new.
    fresh_node, fresh_id = _long_book(tmp_path / "other")
    fresh = Reader(fresh_node)
    fresh.read_page(fresh_id)
    assert fresh.reading.get(fresh_id) is None


def test_part_visit_keeps_a_marked_place_and_a_finished_book(tmp_path):
    node, work_id = _long_book(tmp_path)
    reader = Reader(node)
    reader.reading.set(work_id, "finished", 100)
    reader.read_page(work_id, part=2)
    assert reader.reading.get(work_id).status == "finished"


def test_sync_refuses_a_non_http_peer_in_words(tmp_path):
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    port = listener.getsockname()[1]

    def serve_once():
        conn, _ = listener.accept()
        conn.recv(4096)
        conn.sendall(b"HELLO NOT HTTP AT ALL\r\n\r\n")
        conn.close()
        listener.close()

    threading.Thread(target=serve_once, daemon=True).start()
    node = Node(name="sync", path=tmp_path / "s")
    with pytest.raises(Exception) as caught:
        node.sync_from_url(f"http://127.0.0.1:{port}")
    assert "did not answer as an HTTP shelf" in str(caught.value)


def test_showcase_files_answer_ranges_and_validators(tmp_path):
    node = Node(name="vitrine", path=tmp_path / "s")
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, data = request(
            base, "GET", "/showcase/book.epub",
            headers={"Range": "bytes=0-99"})
        assert status == 206
        assert len(data) == 100
        assert headers["Accept-Ranges"] == "bytes"
        assert headers["Content-Range"].startswith("bytes 0-99/")
        etag = headers["ETag"]
        # A matching If-Range keeps the slice; a stale one earns
        # the whole current body instead.
        status, _, sliced = request(
            base, "GET", "/showcase/book.epub",
            headers={"Range": "bytes=0-99", "If-Range": etag})
        assert status == 206 and sliced == data
        status, _, whole = request(
            base, "GET", "/showcase/book.epub",
            headers={"Range": "bytes=0-99",
                     "If-Range": '"some-other-bytes"'})
        assert status == 200 and len(whole) > 100
        status, headers, data = request(
            base, "GET", "/showcase/machado.jpg",
            headers={"Range": "bytes=-50"})
        assert status == 206 and len(data) == 50
        assert "ETag" in headers
    finally:
        server.shutdown()


def test_download_carries_the_work_id_as_its_validator(tmp_path):
    node = Node(name="dl", path=tmp_path / "s")
    record = node.add_work(b"0123456789" * 10, Identity.generate(),
                           title="Livro Sonda", author="Ana Autora",
                           format="txt", license="Public domain")
    server, base = serve_reader_in_thread(node)
    try:
        status, headers, _ = request(
            base, "GET", f"/download/{record.work_id}")
        assert status == 200
        assert headers["ETag"] == f'"{record.work_id}"'
        status, _, data = request(
            base, "GET", f"/download/{record.work_id}",
            headers={"Range": "bytes=0-9",
                     "If-Range": '"not-this-work"'})
        assert status == 200 and len(data) == 100
    finally:
        server.shutdown()
