"""Hidden clients on 0.42.31, technical F1: a dripping peer.

The socket timeout a sync sets is an *inactivity* timeout: it
restarts with every byte that arrives. A peer dripping one byte
at a time -- each byte honestly inside that window -- therefore
held a sync for exactly as long as it cared to drip, and the
catalog's 64 MiB byte cap made that unbounded for any human
purpose; ``sync-known`` would meet such peers one after another.
The technical client measured a 1-byte/second drip refused only
when the peer itself gave up, 35.7 seconds in.

One response now has a total time bound as well
(``RESPONSE_TOTAL_TIMEOUT_FACTOR`` inactivity windows, checked
between arrivals of bytes), so a body that never finishes fails
the round like a body that fails integrity, and its works stay
pending for another peer. An honest peer that is merely slow --
every byte arriving, the whole body inside the bound -- syncs
exactly as before, byte for byte.

Honest limit, stated rather than smoothed over: the bound covers
a response's body. A peer that drips its *headers* one byte at a
time is still bounded only by the inactivity timeout inside the
HTTP parser, because the opener returns no control until the
headers are complete.
"""

import socket
import threading
import time
import urllib.request

import pytest

from cypherlibrary import Identity, IntegrityError, Node, serve_in_thread
from cypherlibrary.node import _read_response_body

DATA = b"Capitu olhou para Bentinho. " * 40


def _serve_raw(handler):
    """A one-address raw HTTP server on loopback; returns its URL.

    ``handler(path)`` returns the full response bytes to send, or
    a callable that sends on the socket itself (the drip)."""
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(8)
    port = server.getsockname()[1]

    def run():
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            threading.Thread(
                target=_answer, args=(conn, handler), daemon=True).start()

    threading.Thread(target=run, daemon=True).start()
    return f"http://127.0.0.1:{port}", server


def _answer(conn, handler):
    try:
        request = b""
        while b"\r\n\r\n" not in request:
            block = conn.recv(4096)
            if not block:
                return
            request += block
        path = request.split(b" ")[1].decode("latin-1")
        result = handler(path)
        if callable(result):
            result(conn)
        elif result is not None:
            conn.sendall(result)
    except OSError:
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass


def _http_response(body: bytes) -> bytes:
    return (b"HTTP/1.0 200 OK\r\nContent-Type: application/json\r\n"
            + f"Content-Length: {len(body)}\r\n\r\n".encode() + body)


def test_body_drip_is_refused_within_the_total_bound():
    def drip(conn):
        conn.sendall(b"HTTP/1.0 200 OK\r\nContent-Type: "
                     b"application/json\r\nContent-Length: "
                     b"100000\r\n\r\n{")
        while True:  # one byte every 50 ms, forever
            conn.sendall(b" ")
            time.sleep(0.05)

    url, server = _serve_raw(lambda path: drip)
    try:
        reader = Node("reader")
        started = time.monotonic()
        with pytest.raises(IntegrityError) as caught:
            reader.sync_from_url(url, timeout=0.5)
        elapsed = time.monotonic() - started
        # The bound at this timeout is 3 seconds; before the fix
        # this call ended only when the peer closed the socket,
        # which this peer never does.
        assert "total" in str(caught.value)
        assert elapsed < 15
        assert reader.records == {}
    finally:
        server.close()


def test_slow_but_honest_peer_syncs_byte_for_byte():
    origin = Node("origin")
    record = origin.add_work(DATA, Identity.generate(), title="T")
    server, base = serve_in_thread(origin)
    try:
        with urllib.request.urlopen(base + "/catalog") as reply:
            catalog = reply.read()
        chunk_id = origin.manifests[record.work_id].chunk_ids[0]
        with urllib.request.urlopen(base + f"/chunk/{chunk_id}") as reply:
            chunk_payload = reply.read()
    finally:
        server.shutdown()

    bodies = {"/catalog": catalog, f"/chunk/{chunk_id}": chunk_payload}

    def slow(path):
        body = bodies.get(path)
        if body is None:
            return b"HTTP/1.0 404 Not Found\r\nContent-Length: 0\r\n\r\n"

        def send(conn):
            head = (b"HTTP/1.0 200 OK\r\nContent-Type: "
                    b"application/json\r\n"
                    + f"Content-Length: {len(body)}\r\n\r\n".encode())
            conn.sendall(head)
            for at in range(0, len(body), 256):  # ~13 KB/s, honestly slow
                conn.sendall(body[at:at + 256])
                time.sleep(0.02)

        return send

    url, raw = _serve_raw(slow)
    try:
        reader = Node("reader")
        report = reader.sync_from_url(url, timeout=2.0)
        assert report["works"] == 1
        assert reader.get_work(record.work_id) == DATA
    finally:
        raw.close()


class _FakeResponse:
    """read1-only response: each call returns the next arrival."""

    def __init__(self, arrivals):
        self._arrivals = list(arrivals)

    def read1(self, _size):
        return self._arrivals.pop(0) if self._arrivals else b""


def test_read_response_body_returns_exact_bytes_and_cap_contract():
    body = bytes(range(256)) * 40
    arrivals = [body[i:i + 1000] for i in range(0, len(body), 1000)]
    assert _read_response_body(_FakeResponse(arrivals), len(body),
                               timeout=10.0) == body
    # Over the cap the caller sees cap + 1 bytes, exactly what a
    # plain read(max_bytes + 1) returned before.
    arrivals = [body[i:i + 1000] for i in range(0, len(body), 1000)]
    assert len(_read_response_body(
        _FakeResponse(arrivals), 500, timeout=10.0)) == 501


def test_read_response_body_bounds_a_drip():
    class Drip:
        def read1(self, _size):
            time.sleep(0.05)
            return b"x"

    with pytest.raises(IntegrityError):
        _read_response_body(Drip(), 10**6, timeout=0.2)
