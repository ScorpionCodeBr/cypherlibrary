"""An address too long gets the reader's own page (hidden
clients, 2026-12-24, on 0.40.8; fixed in this cycle).

``?parte=`` with a hundred thousand digits produced a request
line past the HTTP server's own limit, and the answer was the
stock server's bare English 414 page -- no Portuguese, no way
back, nothing a person could act on (the work itself was fine:
the same request at twenty digits landed on the last part with
its honest notice). The reader's handler now answers 414 with
its own page: what happened, that nothing changed, and the way
back to the shelf. The limit itself does not move -- the answer
is bounded and fast, which is the point of the limit.
"""

import http.client
import time

import pytest

from cypherlibrary import Node, serve_reader_in_thread


@pytest.fixture(autouse=True)
def _portuguese(monkeypatch):
    monkeypatch.delenv("CYPHERLIBRARY_READER_LANGUAGE", raising=False)


def test_hundred_thousand_digit_part_gets_a_friendly_414(tmp_path):
    node = Node(path=tmp_path / "shelf", name="too-long")
    server, base = serve_reader_in_thread(node)
    try:
        host = base.split("://", 1)[1]
        started = time.monotonic()
        conn = http.client.HTTPConnection(host, timeout=30)
        conn.request("GET", "/read/cl1-x?parte=" + "9" * 100_000)
        response = conn.getresponse()
        body = response.read().decode("utf-8", "replace")
        elapsed = time.monotonic() - started
        conn.close()
    finally:
        server.shutdown()
    assert response.status == 414
    assert "Este endereço é comprido demais" in body
    assert "nada foi aberto e nada foi mudado" in body
    assert 'href="/shelf"' in body
    assert "URI Too Long" not in body
    assert elapsed < 10  # bounded, never a hang
