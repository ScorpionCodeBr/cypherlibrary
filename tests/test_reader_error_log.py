"""A reader handler bug must leave a durable trace.

Hidden clients, 2026-12-24: one session answered 500 on every
work/read page while home, search, and download stayed fine,
and the only trace of the exception was a line on stderr --
which the windowed launch had sent nowhere, so the failure
stayed undiagnosable and only a new process ended it. These
tests lock in the durable record: the exception lands, with
its traceback, in reader-errors.log in the shelf folder, and
the 500 page says so in plain words, without showing any
internals itself.
"""

import threading
import urllib.error
import urllib.request

from cypherlibrary import Identity, Node
from cypherlibrary.reader import Reader, make_reader_server

DATA = b"A document worth keeping, copied many times over. " * 10


def _serve(node):
    server = make_reader_server(node, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, server.server_address[1]


def test_handler_error_is_recorded_with_traceback(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    node.add_work(DATA, Identity.generate(), title="Worth Keeping",
                  author="A. Writer", format="txt")

    def boom(self):
        raise RuntimeError("kaboom-marker-123")

    monkeypatch.setattr(Reader, "vitrine_page", boom)
    server, port = _serve(node)
    try:
        try:
            urllib.request.urlopen(
                f"http://127.0.0.1:{port}/", timeout=10)
            raise AssertionError("expected a 500")
        except urllib.error.HTTPError as error:
            assert error.code == 500
            page = error.read().decode("utf-8")
        # The page names the record, never the internals.
        assert "reader-errors.log" in page
        assert "kaboom-marker-123" not in page
        assert "Traceback" not in page
    finally:
        server.shutdown()
        server.server_close()
    log = (shelf / "reader-errors.log").read_text(encoding="utf-8")
    assert "RuntimeError" in log
    assert "kaboom-marker-123" in log
    assert "Traceback" in log
    assert "GET /" in log


def test_healthy_requests_write_no_error_log(tmp_path):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    node.add_work(DATA, Identity.generate(), title="Worth Keeping",
                  author="A. Writer", format="txt")
    server, port = _serve(node)
    try:
        with urllib.request.urlopen(
                f"http://127.0.0.1:{port}/", timeout=10) as response:
            assert response.status == 200
    finally:
        server.shutdown()
        server.server_close()
    assert not (shelf / "reader-errors.log").exists()


def test_full_error_log_is_not_claimed_as_recorded(tmp_path, monkeypatch):
    shelf = tmp_path / "shelf"
    node = Node("shelf", path=shelf)
    node.add_work(DATA, Identity.generate(), title="Worth Keeping",
                  author="A. Writer", format="txt")
    # A log already over the cap: nothing more is written, and
    # the 500 page must say so instead of claiming a record.
    (shelf / "reader-errors.log").write_bytes(b"x" * 1_000_001)

    def boom(self):
        raise RuntimeError("kaboom-marker-456")

    monkeypatch.setattr(Reader, "vitrine_page", boom)
    server, port = _serve(node)
    try:
        try:
            urllib.request.urlopen(
                f"http://127.0.0.1:{port}/", timeout=10)
            raise AssertionError("expected a 500")
        except urllib.error.HTTPError as error:
            assert error.code == 500
            page = error.read().decode("utf-8")
        assert "could not be recorded" in page
        assert "was recorded in the file" not in page
        assert "kaboom-marker-456" not in page
    finally:
        server.shutdown()
        server.server_close()
    log = (shelf / "reader-errors.log").read_bytes()
    assert b"kaboom-marker-456" not in log
